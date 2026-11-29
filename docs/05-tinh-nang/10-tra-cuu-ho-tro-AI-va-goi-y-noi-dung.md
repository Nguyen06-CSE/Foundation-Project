---
title: "Tra cứu, hỗ trợ AI và gợi ý nội dung"
sidebar_label: "Tra cứu AI"
sidebar_position: 10
---

# Tra cứu, hỗ trợ AI và gợi ý nội dung

## 1. Mục đích & bối cảnh

Sáu chức năng phục vụ sinh viên/giảng viên: hybrid search, Q&A citation, summary, tag suggestions, related và interest stats. Đây là **RAG căn bản có dẫn nguồn**, không phải mô hình sinh văn bản tự do. Câu trả lời và tóm tắt được chọn từ câu gốc trong tài liệu; embedding chỉ dùng để biểu diễn ngữ nghĩa.

## 2. Luồng nghiệp vụ

```mermaid
sequenceDiagram
 actor User
 participant UI
 participant API
 participant Worker
 participant PG
 User->>UI: upload/query
 UI->>API: request
 API->>PG: queue/retrieve
 Worker->>PG: chunks + embeddings + publish
 API-->>UI: result/citation/summary
```

## 3. Quy tắc

Index lifecycle là pending/retry/ready/empty/failed/obsolete; retry reset attempts. Summary hiển thị cùng mô tả gốc trong khu vực Mô tả, không persist overwrite `documents.description`. Tag phải confirm-before-write; related permission-safe; stats nhận 7 hoặc 30 ngày.

## 4. Dữ liệu

Run/chunk/vector theo [kiến trúc AI/vector](../03-kien-truc/ai-vector-va-rag-co-ban.md) và [ERD](../04-co-so-du-lieu/mo-hinh-thuc-the-erd.md); kế hoạch gốc được lưu tại [99-luu-tru](../99-luu-tru/ke-hoach/AI-Vector/ke-hoach-AI-chi-tiet.md). FTS dùng `tsvector`/GIN/unaccent.

## 5. API & UI

Search badges dựa trên `match.methods` (`lexical_title`, `lexical_content`, `semantic`); Q&A `/questions`; summary/tag/related dưới `/documents/{id}`; stats `/stats/me`.

## 6. Trạng thái nghiệm thu

| Chức năng | Trạng thái |
|---|---|
| Tìm kiếm kết hợp | Đã tích hợp FTS + semantic + RRF |
| Q&A có dẫn nguồn | Có citation và từ chối khi chưa đủ căn cứ |
| Tóm tắt theo mục | Chọn câu gốc và hiển thị coverage |
| Gợi ý tag | Có tag sẵn có/tag mới, confirm trước khi ghi |
| Tài liệu liên quan | Có lọc quyền và checksum trùng |
| Thống kê chủ đề | Có khoảng 7/30 ngày |

Chi tiết số đo đọc trong báo cáo nghiệm thu tương ứng; bảng này không thay thế bằng chứng.

## 7. Giới hạn

Embedding phụ thuộc provider OpenAI-compatible và quota; worker phải chạy riêng. OCR/convert hiện là tiền xử lý, chưa có phần trăm từng stage. Một số tài liệu cũ có thể thiếu file nguồn. OCR chuyên biệt là Phase 7; advanced QA/generative là Phase 8.

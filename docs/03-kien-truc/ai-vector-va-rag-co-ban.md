# Kiến trúc AI/vector và RAG căn bản

## 1. Mục tiêu và ranh giới

Hệ thống lập chỉ mục nội dung từ Markdown và `document.content`, chia thành các đoạn có vị trí, sau đó lưu FTS và vector trong PostgreSQL. RAG căn bản chỉ truy xuất và trích câu gốc; không tự suy diễn ngoài tài liệu.

## 2. Thành phần

```mermaid
flowchart LR
 U[Upload] --> D[(documents)]
 D --> Q[(document_index_runs)]
 Q --> W[index_worker]
 W --> C[(document_chunks)]
 W --> E[Embedding API]
 C --> S[FTS tsvector/GIN]
 C --> V[pgvector]
 S --> R[Hybrid/RRF]
 V --> R
 R --> A[Q&A / Summary / Related / Tags]
```

## 3. Vòng đời index

`pending → retry → ready|empty|failed`; bộ cũ chuyển `obsolete`. Chỉ run có checksum đúng và `is_active=true` được phục vụ. Worker khóa việc bằng `FOR UPDATE SKIP LOCKED`, ghi chunk trước, embedding theo lô rồi mới publish.

## 4. Nguồn nội dung và dẫn nguồn

Markdown làm khung mục; text OCR trong `document.content` bổ sung phần còn thiếu và được loại trùng. Chunk giữ `body`, `ordinal`, `heading`, `source`, `location`, `coverage`. PDF/PPTX có thể kèm trang/slide khi xác định được.

## 5. Phân quyền và phụ thuộc vận hành

Q&A, related, tag suggestions và chunk context đều kiểm tra quyền tài liệu; summary không ghi đè mô tả gốc. PostgreSQL cần `vector` và `unaccent`. Embedding cần `EMBEDDING_BASE_URL`, model, API key và số chiều. Worker không tự chạy cùng API server; phải khởi động riêng theo [hướng dẫn local](../02-huong-dan-local/khoi-chay-he-thong.md).

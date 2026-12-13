# Báo cáo cải thiện RAG cơ bản và gợi ý câu hỏi

Ngày thực hiện: **03/12/2026**  
Phạm vi: **tầng hỏi đáp trích xuất có dẫn nguồn; chưa triển khai LLM nâng cao**

## 1. Mục tiêu

Khắc phục các trường hợp hỏi đáp tiếng Việt trả câu giới thiệu, mất nghĩa do bỏ dấu, thiếu phần tiếp theo của định nghĩa hoặc cắt rời danh sách. Bổ sung một điểm vào để người dùng nhận các câu hỏi gợi ý được tạo từ nội dung đã lập chỉ mục.

## 2. Nguyên nhân trước khi sửa

- `terms()` bỏ dấu trước khi loại từ dừng. Vì vậy `lá` trở thành `la` và bị loại cùng `là`.
- Bộ chọn chỉ chấm từng câu độc lập, chưa ghép câu kết thúc bằng “như sau:” với phần định nghĩa kế tiếp.
- Bộ tách câu cắt dòng đánh số thành các mảnh như `1.` và phần văn bản.
- Khi điểm trùng nhau, câu giới thiệu xuất hiện trước có thể thắng câu định nghĩa.
- Khi hỏi đáp dùng `plainto_tsquery` trên toàn bộ câu hỏi, nhiều chunk liên quan có thể cùng bị điểm toàn văn thấp trước khi bộ chọn câu chạy.

## 3. Thay đổi đã thực hiện

### Backend

| Tệp | Thay đổi |
|---|---|
| `backend/app/services/evidence_text.py` | Sửa chuẩn hóa thuật ngữ; giữ danh sách đánh số; ghép span định nghĩa/liệt kê; cộng ưu tiên cho cấu trúc “... là ...” khi hỏi định nghĩa; thêm `question_suggestions()`. |
| `backend/app/services/evidence_search.py` | Hỏi đáp tạo truy vấn OR có tiền tố từ thuật ngữ nội dung; thêm `question_suggestions_for_document()` dùng chung quyền, active run và citation hiện có. |
| `backend/app/routers/document_insights.py` | Thêm `GET /documents/{document_id}/question-suggestions`. |

### Frontend

| Tệp | Thay đổi |
|---|---|
| `frontend/digital-library/src/types/ai.ts` | Khai báo kiểu gợi ý câu hỏi và response. |
| `frontend/digital-library/src/services/insightService.ts` | Khai báo client gọi endpoint gợi ý. |
| `frontend/digital-library/src/components/shared/ai/QuestionAnswerPanel.tsx` | Tải tối đa các gợi ý đã tạo trước; hiển thị dạng nút; chọn nút chỉ điền vào ô hỏi, người dùng vẫn chủ động gửi. |

Không thêm bảng hoặc cột mới. Không gọi embedding/LLM theo từng phím gõ. Gợi ý được tạo từ các chunk đang hoạt động và vẫn chịu kiểm tra quyền ở backend.

## 4. Hợp đồng API mới

`GET /documents/{id}/question-suggestions`

```json
{
  "status": "ready",
  "items": [
    {
      "question": "Nút lá là gì?",
      "answer": "Nút lá là nút không có con.",
      "citation": { "chunk_id": 11, "run_id": 2 }
    }
  ],
  "index_status": "ready"
}
```

Khi chưa có active run, `status` là `not_ready`, `items` là mảng rỗng và trả thêm trạng thái index. Gợi ý không được coi là câu trả lời đã xác minh cho tới khi người dùng gửi câu hỏi và nhận citation.

## 5. Kiểm thử

Đã chạy:

```text
PYTHONPATH=backend .venv/bin/pytest -q backend/tests/test_document_insights.py backend/tests/test_document_preview_and_summary.py backend/tests/test_phase4_suggestions.py
38 passed
npm run build  (frontend/digital-library)
TypeScript và Vite build thành công
```

| Ca kiểm thử | Kết quả |
|---|---|
| “Nút lá là gì?” | Chọn đúng câu định nghĩa, không mất thuật ngữ `lá`. |
| “Docker image là gì?” khi có câu giới thiệu đứng trước | Ưu tiên câu “Docker image là khuôn mẫu...” thay vì câu giới thiệu. |
| “Cây là gì?” với câu dẫn “như sau:” | Ghép câu dẫn và mệnh đề định nghĩa kế tiếp. |
| Hỏi quy trình có ba bước đánh số | Trả một span gồm cả ba bước. |
| Các ca hồi quy Phase 3 và quyền/citation | 27 test backend liên quan đạt. |

## 6. Đánh giá và giới hạn

Kết quả tốt hơn ở nhóm câu hỏi định nghĩa, thuật ngữ tiếng Việt có dấu và nội dung dạng danh sách. Đây chưa phải đánh giá chất lượng trên toàn bộ kho; chưa đo p50/p95 endpoint gợi ý trên nhiều người dùng và chưa kiểm thử trực tiếp với mọi loại OCR/PDF.

Các giới hạn còn lại:

- Câu hỏi yêu cầu suy luận, so sánh nhiều nguồn hoặc đọc thông tin chỉ có trong hình vẫn có thể thiếu căn cứ.
- Heuristic “... là ...” có thể cần bổ sung cho các dạng câu mô tả khác.
- Tầng LLM nâng cao, lựa chọn local/cloud và model tối ưu tiếng Việt chưa được quyết định.
- Truy vấn OR cải thiện cơ hội đưa chunk vào tập ứng viên nhưng không thay thế bộ đánh giá câu trả lời.

## 7. Bước tiếp theo

Đối chiếu bộ câu hỏi tiếng Việt có dấu/không dấu, lỗi gõ, phủ định và câu không có đáp án; đo riêng tìm đúng chunk, trả đúng câu, từ chối đúng và độ trễ. Sau đó mới đánh giá việc chuyển một số yêu cầu sang LLM nâng cao theo lựa chọn chủ động của người dùng.

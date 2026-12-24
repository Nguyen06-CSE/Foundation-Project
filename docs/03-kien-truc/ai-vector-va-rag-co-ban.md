# Kiến trúc AI/vector và RAG căn bản

## 1. Mục tiêu và ranh giới

Hệ thống lập chỉ mục nội dung từ Markdown và `document.content`, chia thành các đoạn có vị trí, sau đó lưu FTS và vector trong PostgreSQL. RAG căn bản chỉ truy xuất và trích câu gốc; không tự suy diễn ngoài tài liệu.

## 2. Thành phần

Luồng hiện tại sử dụng embedding phục vụ truy xuất và thuật toán trích xuất phục vụ trả lời. Trong tài liệu dự án, tên “RAG căn bản” chỉ luồng hỏi đáp dựa trên bằng chứng này; chưa có bước LLM sinh câu trả lời.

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

## 6. Từ câu hỏi đến câu trả lời cơ bản

1. Nội dung Markdown và văn bản trích xuất/OCR được lập chỉ mục trước; các đoạn lưu văn bản gốc, vị trí, dữ liệu toàn văn và vector trong PostgreSQL.
2. Khi nhận câu hỏi, API kiểm tra quyền đọc và phiên bản chỉ mục đang được phục vụ của tài liệu. Chưa có chỉ mục hợp lệ thì trả trạng thái chưa sẵn sàng.
3. Hệ thống tạo embedding cho câu hỏi khi provider khả dụng, kết hợp tín hiệu vector và toàn văn để truy xuất các đoạn ứng viên trong tài liệu. Embedding dùng để tìm đoạn gần nghĩa, không trực tiếp tạo đáp án.
4. Bộ xử lý câu trích xuất so khớp câu hỏi với các câu trong đoạn ứng viên, xếp hạng và áp dụng điều kiện chọn đáp án. Đây là thuật toán lựa chọn câu gốc, chưa phải bộ hiểu ngôn ngữ hoặc suy luận tổng quát.
5. Nếu bộ chọn tìm được câu đạt điều kiện, API trả câu trích dẫn và định danh nguồn; nếu không, trả trạng thái thiếu căn cứ. Khi mở nguồn, hệ thống kiểm tra lại quyền và phiên bản đoạn.

Điểm truy xuất cao chỉ thể hiện sự liên quan. Câu trả lời vẫn có thể sai chủ thể hoặc thiếu ngữ cảnh nếu OCR, chia đoạn hoặc bộ chọn câu chưa tốt. Vì vậy đánh giá chất lượng đáp án phải tách khỏi đánh giá tìm đúng tài liệu.

Bộ chọn hiện tại giữ một số quy tắc cấu trúc: loại từ dừng trước khi bỏ dấu để bảo toàn tiếng Việt, giữ dòng danh sách đánh số, ghép câu dẫn với mệnh đề kế tiếp và ưu tiên cấu trúc định nghĩa khi câu hỏi có dạng “... là gì?”. Đây là các heuristic có thể kiểm thử và giải thích, không phải suy luận ngữ nghĩa đầy đủ.

Gợi ý câu hỏi được tạo từ các câu định nghĩa đã có trong chunk. Gợi ý gắn với `run_id` và citation của chunk thông qua truy vấn hiện tại; không ghi thêm dữ liệu vào tài liệu và không vượt quyền đọc.

## 7. Hướng mở rộng hai tầng — chưa triển khai

Tầng cơ bản được ưu tiên cho nhu cầu có đáp án trực tiếp để tránh gọi mô hình sinh văn bản không cần thiết. Tầng nâng cao dự kiến truy xuất các nguồn trong phạm vi được phép rồi cung cấp ngữ cảnh cho LLM để giải thích hoặc tổng hợp. Không mặc định mở rộng ra Internet hay gửi toàn bộ kho tài liệu cho model.

Cơ chế phân loại nhu cầu và chuyển tầng cần được thiết kế, kiểm thử riêng. Khi thiếu căn cứ, trước hết cần phân biệt câu hỏi mơ hồ, lỗi xử lý nội dung và nhu cầu suy luận thực sự. Lựa chọn LLM cục bộ hay đám mây còn mở, ưu tiên chất lượng tiếng Việt và chi phí đo được. Các cải tiến nhận diện, gợi ý câu hỏi và tiêu chí đánh giá được lưu tại [hồ sơ định hướng](../99-luu-tru/ke-hoach/AI-Vector/dinh-huong-hoi-dap-hai-tang-va-nhan-dien-cau-hoi.md).

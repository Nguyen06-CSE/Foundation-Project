# AI insights backend review

## Kết luận

Rà soát `evidence_search`, `evidence_text`, `index_worker` và `document_insights` không tìm thấy lỗi backend có bằng chứng cần sửa trong phạm vi này.

- Q&A trả lời trích nguyên câu từ chunk có quyền truy cập; khi run chưa sẵn sàng trả `status=not_ready` và không suy đoán.
- Summary dùng cùng evidence/citation path, cache có checksum + active-run guard; `coverage` chỉ phản ánh dữ liệu worker ghi.
- Tag suggestions phân biệt `existing` (tag đã có trong thư viện nhưng chưa gắn) và `new` (heading grounded), nên runner chỉ đọc một trường có thể báo count bằng 0 dù API vẫn có kết quả ở trường kia.
- Related yêu cầu document visible và active run; loại chính tài liệu, checksum trùng và tài liệu đã xoá/ngoài quyền.
- `document_index_runs` không có `updated_at`, stage hay heartbeat. Vì vậy index-status hiện chỉ trả status/coverage; không thêm phần trăm, elapsed hoặc heartbeat giả tạo. UI nên hiển thị loading/elapsed phía client và timeout riêng.

## Kiểm thử

`pytest -q backend/tests/test_document_insights.py backend/tests/test_phase6_local_insights.py -k 'not local_db'`: **23 passed, 3 skipped**. Local PostgreSQL acceptance cần chạy ngoài sandbox với `PHASE6_LOCAL_DATABASE_URL`.

## Gaps

Chưa có cột bền vững để báo stage/last-update đáng tin; nếu cần contract đó, thêm migration + worker cập nhật atomically trước khi mở rộng API.

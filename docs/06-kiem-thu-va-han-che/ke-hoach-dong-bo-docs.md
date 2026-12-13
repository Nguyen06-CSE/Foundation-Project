---
title: Kế hoạch đồng bộ tài liệu trước bảo vệ
---

# Kế hoạch đồng bộ tài liệu trước bảo vệ

**Rà soát ngày 13/12/2026** trên cây làm việc, gồm cả thay đổi chưa commit. Giữ cấu trúc 01–06. Hướng dẫn local đã tách API và worker đúng với cách chạy hiện tại. Mục 05/04 đã mô tả tìm kiếm kết hợp và trường khớp phù hợp với `backend/app/schemas/search.py`. Từ điển đã có `progress_at`. Cần đồng bộ các trang liên quan trước khi dùng số liệu và API để bảo vệ.

Phạm vi là đối chiếu tĩnh các luồng chính, tài liệu API, migration, điều hướng và build Docusaurus. Chưa kiểm thử ứng dụng với dữ liệu thật, xác minh từng yêu cầu trong requirements hoặc đánh giá lại các báo cáo lịch sử.

## Kết quả ngày 13/12/2026

Các mục đã đánh dấu bên dưới ghi lại vấn đề **trước khi sửa** tại `548f068a`. Kết quả nghiệm thu sau khi sửa như sau.

- FastAPI xuất 175 thao tác trên 139 đường dẫn. JSON và YAML tương đương. FastAPI vẫn cảnh báo trùng operation ID khi đăng ký tạo nhóm.
- PostgreSQL 18.7 với pgvector chạy từ DB trống qua 23 revision đến `b7d8e9f0a1b2`. Có 24 bảng nghiệp vụ, 4 bảng kỹ thuật và 62 khoá ngoại.
- Website có 10 bài tính năng, mục minh hoạ riêng và không còn cảnh báo liên kết hỏng khi build.
- **97 kiểm thử đạt** trên sáu tệp bên dưới. Ca `test_shared_copy_evidence_with_worker_offline` kiểm tra quyền, trạng thái chờ, câu trả lời, thiếu căn cứ, tìm kết hợp và lỗi provider. Dùng vector cố định để kiểm tra truy vấn khi worker dừng.
- [Năm ảnh giao diện](../07-co-che-cot-loi/minh-chung.md) dùng hai tài khoản thử và dữ liệu chuẩn bị sẵn. Chưa kiểm thử trọn luồng tải PDF, OCR và embedding bên ngoài trong lần chạy này.

### Cách chạy lại trên DB thử đã nâng cấp tới head

Đặt `DATABASE_URL` trỏ riêng tới PostgreSQL tạm dùng driver asyncpg. Chạy từ thư mục gốc bằng Bash hoặc Zsh.

```bash
export TEST_DATABASE_URL="${DATABASE_URL:?Cần URL của DB thử}"
export PHASE6_LOCAL_DATABASE_URL="$TEST_DATABASE_URL"
PYTHONPATH=backend .venv/bin/python -m pytest -q backend/tests/test_{hybrid_search,document_insights,index_progress,index_progress_integration,embedding_rate_limit,phase6_local_permissions}.py
```

## Đợt 1 · Sửa các nguồn dễ gây hiểu sai

- [x] **API.** `backend/app/routers/document_insights.py` được đăng ký trong `backend/app/main.py`. Cả tám đường dẫn dưới `/documents/{document_id}/` đều thiếu trong `docs/api/openapi.json` và `openapi.yaml`. Danh mục `API_CATALOG.md` đã có bảy mục nhưng thiếu GET `question-suggestions`. Xuất lại cả hai định dạng từ cùng một phiên bản FastAPI. So khớp phương thức và đường dẫn sau khi chuẩn hoá tên tham số cho index-status, index-retry, chunks/{chunk_id}, questions, question-suggestions, summary, tag-suggestions và related. Kiểm tra thêm các trường phản hồi tìm kiếm trong schema.
- [x] **Cơ sở dữ liệu.** Bổ sung vào `04-co-so-du-lieu/alembic-va-tien-hoa-schema.md` hai revision `b2c3d4e5a6b8` và `b7d8e9f0a1b2`. Đối chiếu ERD và từ điển với hai bảng `embedding_quota_windows`, `embedding_query_cache` cùng cột `document_index_runs.progress_at`. Dựng DB thử trống, chạy `alembic upgrade head`, so `alembic current` với `alembic heads`. Đếm bảng nghiệp vụ và bảng kỹ thuật riêng, loại bảng quản lý migration. Chỉ cập nhật số 26 ở cổng giới thiệu và chương 04 sau khi chốt cách đếm. Giữ kết quả kiểm thử cũ kèm ngày và revision.

## Đợt 2 · Thống nhất cách trình bày

- [x] **Mục lục.** Cuối `05-tinh-nang/README.md` gọi AI là cả 10 và 08. Đề xuất dùng 10 làm số bài, gọi chức năng là “Tra cứu và hỗ trợ AI”, giữ nguyên tên tệp. Đối chiếu lại con số 7 trên `README.mdx` và sidebar. Nghiệm thu khi người đọc từ trang chủ đến đúng bài mà không gặp hai số phân hệ khác nhau.
- [x] **Chạy local.** Trong `02-huong-dan-local/khoi-chay-he-thong.md`, thay đường dẫn cá nhân bằng chỉ dẫn từ thư mục gốc. Phân biệt worker tạo chỉ mục với truy vấn trên vector đã có. Thử riêng tệp mới và tệp đã lập chỉ mục khi dừng worker, sau đó thử khi dịch vụ embedding không khả dụng. Ghi trạng thái và trường tìm kiếm còn dùng được theo từng ca.
- [x] **Liên kết.** Build phát hiện một liên kết hỏng từ `99-luu-tru/README.md` tới `./bao-cao/report-codex`. Trỏ đến một bài hoặc tạo trang mục lục cho thư mục báo cáo. Chạy `npm run build` trong `docs-site` và kiểm tra log không còn cảnh báo broken links dù mã thoát trước đó đã là 0.

## Đợt 3 · Chốt minh chứng

- [x] Chạy [kịch bản bảo vệ](../07-co-che-cot-loi/bao-ve.md) với hai tài khoản. Lưu ảnh trước và sau chia sẻ, kết quả có nguồn, trường hợp thiếu căn cứ và trạng thái đang xử lý. Ghi ngày, phiên bản mã, dữ liệu mẫu và kết quả thực tế vào chương 06. Phân biệt rõ ảnh chạy thật với ví dụ minh hoạ.

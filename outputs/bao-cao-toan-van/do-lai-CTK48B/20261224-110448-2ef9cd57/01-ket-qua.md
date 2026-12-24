# Kết quả chạy lại CTK48B

Phiên mới bắt đầu lúc 2026-12-24 11:04:48 +07 trên commit `2ef9cd57`. Không sửa Word, mã ứng dụng, migration, dữ liệu gốc hoặc kết quả cũ.

## Kiểm thử chức năng

Pytest mục tiêu đã chạy thực tế: **28 passed, 2 failed, 34 skipped**, 12 warnings, 2,58 giây. Hai test lỗi là `test_batch2_booleans_and_timestamps` và `test_batch2_check_constraints_and_fks`; traceback cho thấy asyncpg không kết nối được `::1:5432` và nhận `PermissionError`. Đây là lỗi điều kiện chạy/kết nối, chưa phải bằng chứng constraint sai. Test đạt có phần mock/non-DB; không diễn giải thành kiểm chứng tích hợp PostgreSQL.

## Benchmark mới

`run_hybrid_benchmark.py --k 5 --offline --require-pgvector` đã được gọi mới nhưng dừng trước khi tạo cluster ở bước bind loopback (`PermissionError`). Không có latency, Hit@5, EXPLAIN, GIN, vector hoặc hybrid mới hợp lệ. Benchmark stats, migration sạch, storage/lifecycle thật, library HTTP, OCR end-to-end, localhost load và UI chưa đủ điều kiện vì thiếu DB/cụm tạm.

## Được phép sử dụng

Bằng chứng mới về môi trường, việc lệnh đã chạy, JUnit XML và traceback; luôn giữ phân biệt mock/non-DB với DB-dependent.

## Không được dùng làm kết quả mới

Số liệu trong Word, review, reports cũ, slide cũ và cache vector cũ chỉ là đối tượng đối chiếu.

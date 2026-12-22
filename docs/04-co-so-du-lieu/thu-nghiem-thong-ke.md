---
title: Đo hiệu năng và kiểm chứng thống kê
sidebar_label: Kiểm thử và số liệu gốc
sidebar_position: 9
---

# Đo hiệu năng và kiểm chứng thống kê

**Kết luận có thể dùng khi báo cáo.** Trên cùng bộ thử ngày 19/12, với 100 tài liệu đang hoạt động, việc chuyển từ vòng lặp Python sang một lệnh xử lý cả lô giảm thời gian trung vị từ 218,611 ms xuống khoảng 8,3 ms. Hai cách gửi SQL theo lô cho thời gian gần nhau. Nhóm chọn hàm trong PostgreSQL để dùng chung công thức và quản lý cập nhật đồng thời.

Bản tích hợp ngày 20/12 có một phép đo riêng. Không lấy số của ngày trước chia cho số của ngày sau để công bố mức tăng tốc, vì cả môi trường lẫn dữ liệu đã đổi.

## 1. So sánh ba cách trên cùng dữ liệu ngày 19/12/2026

Phiên bản `cd084d76`. PostgreSQL 18.6 cục bộ qua Unix socket, SQLAlchemy 2.0.31 và asyncpg 0.29.0. Tạo bảng từ mô hình ORM, chưa áp toàn bộ Alembic. Bộ thử có 500 tài liệu, 50 người dùng và 50.000 sự kiện giả. Mỗi lượt khởi tạo lại thống kê với 90% tài liệu đã có dòng và 10% cần thêm mới.

| Cách | Công việc phía backend | Công việc phía PostgreSQL |
|---|---|---|
| A | Chạy hàm Python cũ. Lặp, tính tuổi tài liệu và điểm. | Đếm và ghi cho từng tài liệu. |
| B | Gửi một câu SQL xử lý theo lô. | Chọn, nhóm, đếm, tính điểm và cập nhật cả tập. |
| C | Gọi hàm SQL với thời điểm tham chiếu cố định. | Chạy cùng nội dung SQL như B. |

| Tài liệu có hoạt động trong 48 giờ | A (ms) | B (ms) | C (ms) | Số câu SQL từ backend A / B / C |
|---:|---:|---:|---:|---:|
| 10 | 21,234 | 3,948 | 4,144 | 61 / 1 / 1 |
| 100 | 218,611 | 8,227 | 8,277 | 601 / 1 / 1 |
| 400 | 848,063 | 21,747 | 21,385 | 2.401 / 1 / 1 |

**Cách đọc.** Mỗi cách có một lượt làm nóng và chín lượt đo ở mỗi mức. Đổi thứ tự A, B, C giữa các lượt. Sắp chín thời gian tăng dần rồi lấy số thứ năm làm trung vị. Thời gian bao gồm commit. Phần chuẩn bị dữ liệu và đối chiếu kết quả nằm ngoài đồng hồ đo. Bảng có tổng cộng 81 lần đo sau làm nóng. Có thể tính lại từ [CSV của nguyên mẫu](./benchmark-thong-ke.csv).

**Vì sao lại có 601 câu?** SQLAlchemy ghi nhận một lệnh lấy danh sách và sáu lệnh cho mỗi tài liệu, gồm đếm lịch sử, đọc tài liệu, đọc chủ sở hữu, đọc thẻ, đọc đánh giá và ghi thống kê. Ba truy vấn quan hệ phát sinh từ `lazy="selectin"`. Với 100 tài liệu đã thử, `1 + 6 × 100 = 601`. Số này không tính điều khiển giao dịch ở trình điều khiển và có thể thay đổi theo dữ liệu. Một lệnh gọi hàm vẫn có nhiều thao tác bên trong máy chủ.

**Cách tính mức giảm.** `(218,611 − 8,277) / 218,611 × 100 = 96,2%`. Đó là phần trăm thời gian tiết kiệm cho tác vụ nền A so với C trên bộ thử này. Chênh lệch B và C ở cùng mức chỉ là 0,050 ms. Ở mức 400 tài liệu, thứ tự hai phương án đảo lại.

Mỗi lần chạy đều đối chiếu các dòng kết quả, kể cả tài liệu ngoài lô. Điểm có sai số cho phép tuyệt đối và tương đối `10⁻¹²`. Nguyên mẫu có cả tên sự kiện cũ. Migration `e0f1a2b3c4d5` đã chuẩn hóa chúng và ràng buộc `chk_download_logs_action` từ chối ghi mới `view` và `download`. Đây là lý do bộ đo tích hợp dùng tên chuẩn. CSV lưu kết quả lịch sử, chương trình chạy lại bên dưới đo bản tích hợp.

## 2. Đo hàm sau khi tích hợp ngày 20/12/2026

PostgreSQL 18.7, pgvector, Alembic `d4e5f6a7b8c9`, chạy trong container qua localhost. Đo bằng psycopg2 từ ngay trước `SELECT refresh_document_stats()` đến khi đọc được số dòng trả về. Không cộng thời gian tạo mẫu, đối chiếu, hoàn tác hoặc commit. Mỗi trường hợp có một lượt làm nóng và chín số đo.

| Tài liệu trong lô | Nhỏ nhất (ms) | Trung vị (ms) | Lớn nhất (ms) |
|---:|---:|---:|---:|
| 10 | 4,069 | 4,445 | 4,978 |
| 100 | 9,183 | 9,966 | 12,041 |
| 400 | 28,010 | 28,916 | 36,233 |

[CSV của 27 lần đo bản tích hợp](./benchmark-tich-hop.csv). Tổng 500 tài liệu, 50 người dùng và 50.000 dòng nhật ký. Mỗi tài liệu có 100 sự kiện. Lệnh chèn chạy qua trigger thật. Chương trình kiểm tra đủ 500 hàng thống kê, 10.000 lượt xem và 20.000 lượt chia sẻ tính cả đóng góp trước khi đo.

**Ví dụ đối chiếu một dòng.** Mỗi tài liệu có 20 lần xem từ 10 người, 20 lần tải, 20 lần lưu, 20 lần chia sẻ và 20 lần đóng góp. Bộ đếm chia sẻ là 40. Tổng điểm tạm là `20 + 3 × 20 + 5 × 20 + 2 × 40 = 260`. Tài liệu được chọn có tuổi 240 giờ và hoạt động mới nhất ở thời điểm đo. Điểm sau tính lại phải bằng `200 × 1,5 / 242^1,5`. Tài liệu ngoài lô phải giữ 260. Chương trình kiểm tra cả hai trường hợp sau **mỗi lượt** và hoàn tác về cùng dữ liệu ban đầu.

Không dùng các kết quả này để suy ra tốc độ mở trang, chất lượng tìm kiếm hay hiệu năng khi nhiều người truy cập. Thử đồng thời bên dưới kiểm chứng tính đúng, chưa đo thông lượng tối đa.

## 3. Chạy lại trên DB thử nghiệm

Thực hiện từ thư mục gốc. Dùng PostgreSQL trống, riêng cho kiểm thử, có đủ phần mở rộng và quyền tạo chúng. Ví dụ sau dùng hai biến kết nối tới **cùng DB tạm**. Đổi cổng, tên và thông tin đăng nhập theo môi trường. `PG_TEST_URL` dành cho psql. Tuyệt đối không trỏ phép đo về DB đang phục vụ người dùng.

```sh
export STATS_TEST_DATABASE_URL='postgresql+asyncpg://user:password@127.0.0.1:55432/test_db'
export PG_TEST_URL='postgresql://user:password@127.0.0.1:55432/test_db'
export DATABASE_URL="$STATS_TEST_DATABASE_URL"
export TEST_DATABASE_URL="$STATS_TEST_DATABASE_URL"
export PHASE6_LOCAL_DATABASE_URL="$STATS_TEST_DATABASE_URL"
export PYTHONPATH=backend
backend/.venv/bin/python -m alembic upgrade head
backend/.venv/bin/python backend/tests/evaluation/benchmark_document_stats.py > /tmp/benchmark-stats.csv
backend/.venv/bin/python -m pytest -q backend/tests/test_postgresql_activity.py backend/tests/test_phase6_local_permissions.py
psql "$PG_TEST_URL" -v ON_ERROR_STOP=1 -f backend/tests/evaluation/rls_read_demo.sql
```

Chạy benchmark trước khi nạp dữ liệu khác vì chương trình từ chối chạy khi đã có tài liệu hoặc người dùng. Phép đo dùng `SAVEPOINT` cho từng lượt và rollback sau từng mức. Trình tự có thể làm tăng giá trị sequence trong DB thử. Thử RLS cần quyền tạo vai trò. Tệp SQL tự rollback.

### Đọc các kiểm thử tích hợp

| Hàm kiểm thử | Dấu hiệu đạt |
|---|---|
| `test_batch_and_refresh` | Một lệnh thêm nhiều dòng. Ghi chia sẻ không cộng hai lần. Tạo lại hàng bị thiếu, chạy lại vẫn cho kết quả cũ, giữ lịch sử 3 ngày khi có tương tác mới và loại tài liệu đúng biên 48 giờ. |
| `test_guarded_and_unrestricted_views` | Các cửa sổ 30, 30, 0, 0 phút cho ba lượt được tính. |
| `test_overlap_boundary_and_concurrent_refresh` | Xác nhận truy vấn thứ hai chờ khóa bằng `pg_blocking_pids`. Kiểm tra hai lượt đồng thời, biên 15 và 30 phút, khóa tác vụ và lượt mới khi vừa tính lại. |
| `test_community_and_visibility` | Chủ sở hữu đọc được, tài liệu đã xóa hoặc công khai bị loại khỏi tra cứu cá nhân. Hai tài liệu, mười phiếu cho 1,4 sao. Hai lượt tải vẫn là hai khi nối với nhiều đánh giá. |
| `test_personal_stats_and_semantic_search_share_visibility` | Một lượt mở từ tìm kiếm được tính đúng. PostgreSQL so khớp vector hai chiều cố định, chủ sở hữu thấy tài liệu và người ngoài không thấy. Không gọi dịch vụ AI. |
| `test_phase6_evidence_visibility_and_retry_permissions` | Kiểm tra quyền chủ nhóm, người xem, người chỉnh sửa, thành viên bị thu hồi và người ngoài. |

Lịch sử kiểm tra migration gồm dựng lược đồ từ DB trống và đi một vòng `b7d8e9f0a1b2 → d4e5f6a7b8c9 → b7d8e9f0a1b2 → d4e5f6a7b8c9`. Để kiểm tra lại từ đầu, đặt `CLEAN_CHAIN_DATABASE_URL` trỏ tới **một DB tạm trống khác** rồi chạy `backend/.venv/bin/python -m pytest -q backend/tests/test_migration_clean_chain.py`.

Xem [hướng dẫn triển khai, đối soát và quay lui](./thong-ke-va-tuong-tac.md) nếu dữ liệu thực tế khác với kết quả mong đợi.

## 4. Nhật ký kiểm chứng khi bàn giao

| Lượt kiểm tra ngày 20/12/2026 | Kết quả và điều kiện |
|---|---|
| Tạo DB từ đầu | Alembic có một head. Đủ 24 revision. Hàm thống kê trả 0 khi chưa có tài liệu. |
| Chạy đồng thời | Hai kết nối thực sự chờ nhau. Tác vụ tính lại không ghi đè lượt mới đến. Thử RLS trên bảng tạm thành công và không để lại vai trò thử. |
| Bộ kiểm thử backend | 275 bài đạt trong lượt chưa cấu hình dịch vụ embedding. Ba bài tra cứu còn thiếu dữ liệu. Lượt cuối có 278 bài đạt và 24 cảnh báo, dùng dữ liệu mô phỏng như mô tả bên dưới. |
| Dữ liệu trình diễn | Chạy `backend/db/seed_activity_heat.py` hai lần liên tiếp trên DB tạm riêng. Bốn mức có 2, 7, 14 và 25 lượt xem. Số dòng nhật ký khớp với bộ đếm ở cả bốn mức sau lần chạy thứ hai. |
| Trang tài liệu | `npm --prefix docs-site run build` tạo đủ ba bài bàn giao và hai tệp CSV. |

**Điều kiện để hiểu đúng con số 278.** Đây là kết quả trên container tạm có nạp dữ liệu cho các kiểm thử cũ, gồm khoa, môn, 5 tài liệu công khai, nhóm, thành viên và thẻ. Một số bài cũ đòi hỏi đúng các ID đã định sẵn như tài liệu 50, nhóm 10, thẻ 39. Chạy toàn bộ trên DB trống sẽ cho kết quả khác. Các lệnh ở mục 3 chỉ yêu cầu DB trống cho phép đo và các kiểm thử mới tự tạo dữ liệu.

Riêng ba bài trong `test_phase6_local_insights.py` dùng một đoạn có vector `[1, 0]`. Trong tiến trình pytest thử ngoại tuyến, thay `embedding_gateway.embed_for_search` bằng hàm trả `[[1, 0]]` và `embedding_service.model_key` bằng hàm trả `local-proof-2d` cho đúng ba bài đó. PostgreSQL vẫn lọc quyền và tính khoảng cách thật. Các vector giống nhau nên kết quả chỉ kiểm tra luồng truy vấn, không chứng minh chất lượng xếp hạng của mô hình. Không có yêu cầu gửi đến dịch vụ embedding bên ngoài.

Các lần chạy ban đầu phát hiện hai lỗi ở dữ liệu kiểm thử. Phiên kiểm thử tải tệp đã tái sử dụng kết nối qua các vòng lặp bất đồng bộ khác nhau và thiếu ID chủ sở hữu khi đếm tài liệu cá nhân. Bộ thử tra cứu dùng lại tài khoản, làm tài liệu từ lần trước lọt vào kết quả, đồng thời thiếu một tài liệu liên quan hợp lệ sau khi lọc bản trùng. Đã tách phiên, bổ sung điều kiện đếm, tạo tài khoản tạm theo từng lần chạy và hoàn tác dữ liệu sau kiểm thử.

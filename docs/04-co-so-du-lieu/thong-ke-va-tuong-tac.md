---
title: Thống kê tài liệu và chống trùng lượt xem
sidebar_label: Hàm, trigger và thống kê
sidebar_position: 8
---

# Thống kê tài liệu và chống trùng lượt xem

**Điểm bàn giao ngày 20/12/2026** · Mã cũ `cd084d76` · Migration `d4e5f6a7b8c9`. Đã thử trên PostgreSQL 18.7 tạm. Muốn biết một máy chủ đã nhận bản này hay chưa, kiểm tra `alembic current` trên đúng môi trường.

Một lần xem có hai hệ quả. Trang tài liệu cần hiện bộ đếm vừa tăng. Mỗi giờ, hệ thống còn cần biết có bao nhiêu người khác nhau đã xem và tài liệu nào đang được quan tâm. Nhật ký `download_logs` là nguồn để tính lại. Bảng `document_stats` giữ kết quả theo tài liệu. Bản tổng hợp `community_subject_stats` phục vụ danh sách khoa và môn.

## 1. Những gì đã chuyển

| Trước đây | Hiện tại | Vì sao |
|---|---|---|
| Scheduler Python đọc từng tài liệu để tính điểm | `refresh_document_stats` trong Python gọi hàm PostgreSQL cùng tên | Giảm số lần gửi SQL. Python vẫn quản lý lịch, kết quả và lỗi. |
| `_do_log_activity` và `_record_share_log` cùng sửa thống kê | Mỗi bên chỉ ghi sự kiện. Trigger `trg_document_activity` gọi `apply_document_activity()` | Mỗi dòng được chấp nhận chỉ góp vào bộ đếm một lần. |
| Kiểm tra nhật ký trước khi ghi | Giữ kiểm tra lịch sử và thêm `excl_activity_window` khi có yêu cầu chống trùng | Hai giao dịch có thể cùng thấy lịch sử trống. Ràng buộc quyết định lần ghi nào hợp lệ. |
| API tự tổng hợp khoa, môn mỗi lần mở | Đọc `community_subject_stats` đã được làm mới định kỳ | Tái sử dụng kết quả tính trước và giữ tên môn, tên khoa theo dữ liệu hiện tại. |
| Tra cứu và thống kê lặp lại điều kiện chủ sở hữu, nhóm | Dùng `owned_or_group_documents` trong truy vấn đoạn và hai truy vấn sở thích | Dùng chung điều kiện cơ bản, giữ bộ lọc riêng cho từng luồng. Xem [phân quyền và thử nghiệm RLS](./phan-chia-backend-postgresql.md). |

Mã SQL đầy đủ nằm trong `alembic/versions/d4e5f6a7b8c9_document_activity.py`. Các đoạn bên dưới chỉ trích phần cần đọc. Khi hệ thống đã được triển khai, thay đổi tiếp theo nên đi cùng một migration mới.

## 2. Từ yêu cầu xem đến một dòng nhật ký

```mermaid
flowchart TD
    A["API xác thực và kiểm tra quyền"] --> B{"Có khoảng chống trùng?"}
    B -->|Có| C["Kiểm tra lịch sử gần đây"]
    C -->|Đã có| D["Kết thúc, không cộng"]
    C -->|Chưa có| E["INSERT kèm khoảng thời gian"]
    E -->|Xung đột| D
    E -->|Chấp nhận| F["download_logs"]
    B -->|Không| F
    F --> G["Trigger nhóm dòng mới theo tài liệu"]
    G --> H["Cộng vào document_stats"]
    F --> I["Mỗi giờ tính lại từ lịch sử"]
    I --> H
```

### Các hàm backend

| Hàm | Nơi gọi và tác dụng | Giao dịch |
|---|---|---|
| `log_activity` | `backend/app/services/document_service.py`. Tác vụ nền mở phiên riêng rồi gọi `_do_log_activity`. | Lỗi được ghi vào log. API trả thành công chưa chứng minh nhật ký nền đã được ghi. |
| `_do_log_activity` | Chuẩn bị người, tài liệu, hành động, phạm vi và `extra_data`. Nếu có khoảng chống trùng, kiểm tra các lượt trước và chèn có điều kiện. | Hoàn tất giao dịch ghi nhật ký. Khi chèn lỗi, phần tăng thống kê cũng không được lưu. |
| `_record_share_log` | `backend/app/routers/shares.py`. Thêm sự kiện gửi hoặc nhận vào phiên của nghiệp vụ chia sẻ. | Lệnh lưu thuộc giao dịch chia sẻ. Nếu hủy giao dịch, nhật ký và thống kê liên quan cũng bị hủy. |
| `log_download` | Hàm tương thích cũ tạo `DownloadLog` và gọi `flush`. | Bên gọi quyết định lưu hay hủy. Trigger vẫn hoạt động khi PostgreSQL nhận lệnh chèn. |

### Vì sao dùng khoảng thời gian?

Với luồng có 30 phút chống trùng, lượt lúc 10:00 nhận khoảng `[10:00, 10:30)`. Dấu ngoặc vuông bao gồm thời điểm đầu và ngoặc tròn loại thời điểm kết thúc.

```sql
EXCLUDE USING gist (
    document_id WITH =, user_id WITH =, action WITH =, dedup_window WITH &&
)
WHERE (dedup_window IS NOT NULL)
```

`btree_gist` bổ sung phép so sánh bằng cho các cột số và chuỗi trong GiST. PostgreSQL dùng `tstzrange` để lưu khoảng gồm hai thời điểm có múi giờ. Dấu `&&` kiểm tra hai khoảng có giao nhau hay không. Khi cả ba khóa trùng và khoảng giao nhau, `ON CONFLICT ON CONSTRAINT excl_activity_window DO NOTHING` bỏ qua dòng mới. Điều kiện chỉ áp dụng cho hai bản ghi có khoảng. [Giải thích về ràng buộc loại trừ](https://www.postgresql.org/docs/18/rangetypes.html#RANGETYPES-CONSTRAINT).

| Cùng tài liệu và cùng người | Kết quả ghi | Lượt tích lũy |
|---|---|---:|
| Hai giao dịch cùng bắt đầu lúc 10:00 | Một giao dịch chờ. Sau khi giao dịch đầu lưu thành công, giao dịch sau bỏ qua. | 1 |
| Xem lại lúc 10:15 | Khoảng mới giao với khoảng đầu. Không kéo dài thời gian chờ. | 1 |
| Xem lại lúc 10:30 | Hai khoảng chỉ tiếp giáp nhau. | 2 |

**Phạm vi áp dụng.** Chi tiết học liệu cộng đồng và luồng xem nội dung tệp có đặt 30 phút. Chi tiết kho cá nhân, nhóm và tải tệp có luồng truyền 0. Khi bằng 0, cột khoảng để trống và mỗi lần đều được ghi. Kiểm tra lịch sử ở backend giúp lần xem có bảo vệ nhìn thấy cả dữ liệu cũ hoặc lượt không có khoảng đã lưu trước đó. Nếu một yêu cầu 0 phút và một yêu cầu 30 phút cùng đến, ràng buộc chỉ bảo vệ cặp có khoảng. Không áp quy tắc 30 phút cho mọi màn hình.

## 3. Trigger cập nhật thống kê tức thời

```sql
CREATE TRIGGER trg_document_activity AFTER INSERT ON download_logs
REFERENCING NEW TABLE AS new_activity
FOR EACH STATEMENT EXECUTE FUNCTION apply_document_activity();
```

`AFTER INSERT` chạy sau khi chèn và trước khi giao dịch hoàn tất. `new_activity` là tập dòng thực sự được chèn trong câu lệnh, gồm cả trường hợp chèn nhiều dòng. `FOR EACH STATEMENT` gọi hàm một lần cho cả lệnh. Lệnh bị bỏ qua hoàn toàn có tập dòng mới trống nên không tăng bộ đếm. [Cách PostgreSQL cung cấp tập dòng mới cho trigger](https://www.postgresql.org/docs/18/sql-createtrigger.html).

Hàm nhóm theo `document_id`. Mỗi `FILTER` đếm một loại hoạt động. Nếu đã có hàng thống kê, `ds` đại diện cho giá trị đang lưu và `excluded` là lượng vừa tổng hợp từ lô mới.

```sql
ON CONFLICT (document_id) DO UPDATE SET
    view_count = ds.view_count + excluded.view_count,
    download_count = ds.download_count + excluded.download_count
```

Ví dụ tài liệu đang có 12 lượt xem và 2 lượt tải. Một lệnh thêm 3 lượt xem và 1 lượt tải. PostgreSQL cộng thành 15 và 3. Nếu hai người cùng mở một tài liệu, mỗi phép cộng dựa trên giá trị của hàng đang cập nhật. [Quy tắc UPSERT của PostgreSQL](https://www.postgresql.org/docs/18/sql-insert.html).

| Hành động | Bộ đếm | Điểm cộng ngay | Trọng số tính lại |
|---|---|---:|---:|
| `DOCUMENT_VIEWED` | `view_count` | 1 | 1 |
| `DOCUMENT_DOWNLOADED` | `download_count` | 3 | 2 |
| `DOCUMENT_SAVED` | `save_count` | 5 | 3 |
| `DOCUMENT_SHARED` hoặc `DOCUMENT_CONTRIBUTED` | `share_count` | 2 | 2 |
| Hoạt động hợp lệ khác, ví dụ `DOCUMENT_RECEIVED` | Không tăng bốn bộ đếm | 2 | 0 |

Giữ hai cách tính điểm sẵn có để phản ánh nhanh tương tác trước khi xếp hạng theo tuổi tài liệu. Đóng góp được tính vào chia sẻ ở cả hai nơi để bộ đếm không giảm sau lần tính lại. Các hoạt động khác vẫn có thể đổi mốc hoạt động gần nhất. Cần xác nhận lại quy ước này nếu sau này muốn tách đóng góp thành chỉ số riêng.

`unique_viewers` đếm **người khác nhau**. Khi tạo mới hàng thống kê, trigger có thể đếm số người trong lô đầu. Khi đã có hàng, trigger không cộng số người từ lô mới vì họ có thể từng xem. Số chính xác được tính lại theo giờ. Trigger chỉ nghe thao tác chèn. Nếu sửa hoặc xóa lịch sử thủ công, cần đối soát lại những tài liệu bị ảnh hưởng.

## 4. Tác vụ hằng giờ

`register_jobs` trong `backend/app/jobs/scheduler.py` đăng ký công việc vào phút 0 mỗi giờ. Hàm Python gửi một câu `SELECT refresh_document_stats()`. Hàm PL/pgSQL nhận `p_at`, mặc định là thời điểm hiện tại. Tên giống nhau nhưng hàm Python quản lý giao dịch và ghi kết quả, hàm PostgreSQL xử lý dữ liệu.

```sql
WITH active AS (
    SELECT DISTINCT document_id FROM download_logs
    WHERE created_at > p_at - interval '48 hours'
)
SELECT l.document_id,
       count(*) FILTER (WHERE action = 'DOCUMENT_VIEWED') AS views,
       count(DISTINCT user_id) FILTER (WHERE action = 'DOCUMENT_VIEWED') AS viewers
FROM download_logs l JOIN active a ON a.document_id = l.document_id
GROUP BY l.document_id;
```

Đây là phần rút gọn bên trong hàm. `active` chọn tài liệu có hoạt động **mới hơn** 48 giờ. Phép nối sau đó lấy **toàn bộ lịch sử** của các tài liệu đã chọn. Nếu An xem hôm trước và xem lại hôm nay, kết quả là hai lượt của một người. Tài liệu có lần cuối đúng 48 giờ trước sẽ không vào lô. Điểm cũ của tài liệu ngoài lô giữ nguyên đến lần hoạt động tiếp theo.

```text
Tổng = xem + 2 × tải + 3 × lưu + 2 × chia sẻ
Điểm = Tổng × hệ số gần đây / (tuổi theo giờ + 2)^1,5
```

Tuổi được tính từ lúc tạo tài liệu và chặn dưới ở 0,001 giờ. Hệ số là 1,5 nếu hoạt động gần nhất mới hơn 24 giờ, còn lại là 1. Tài liệu 2 giờ tuổi có 4 lượt xem, 1 lượt tải và 2 lượt lưu cho tổng 12. Điểm sau khi tính lại là `12 × 1,5 / 4^1,5 = 2,25`. Điểm này **thay thế** điểm tạm thời.

### Khi hai tác vụ chạy cùng lúc

1. `pg_try_advisory_xact_lock(748291038593)` giới hạn một tác vụ tính lại ở một thời điểm. Nếu khóa đang bận, hàm trả `NULL`. Khóa tự nhả khi giao dịch kết thúc.
2. Trong lúc tổng hợp, một yêu cầu xem có thể tăng bộ đếm. Hàm so sánh `xmin` của dòng đang cập nhật với phiên bản nhìn thấy khi bắt đầu câu SQL. Nếu phiên bản thay đổi, hàm bỏ qua dòng để giữ lượt vừa ghi. Dòng sẽ được tính lại ở đợt sau nếu vẫn thuộc cửa sổ 48 giờ. `xmin` chỉ dùng để so sánh phiên bản trong câu lệnh này. [Cột hệ thống PostgreSQL](https://www.postgresql.org/docs/18/ddl-system-columns.html).
3. `GET DIAGNOSTICS ... ROW_COUNT` trả số dòng đã thêm hoặc cập nhật. Kết quả 0 là đã chạy và không ghi dòng nào. Phân biệt với `NULL` do tiến trình khác đang giữ khóa.

## 5. Bảng tổng hợp học liệu cộng đồng

`_community_stats(original=False)` trong migration tạo lại materialized view và chỉ mục duy nhất trên `subject_id`. Bảng tổng hợp giữ `document_count`, `total_downloads` và `avg_rating` theo môn. Điều kiện chỉ lấy tài liệu công khai chưa xóa. Lượt tải và phiếu đánh giá được nhóm riêng trước khi nối, tránh trường hợp 2 lượt tải × 3 phiếu đánh giá biến thành 6 lượt tải.

**Ví dụ tính trung bình.** Tài liệu A có một phiếu 5 sao. Tài liệu B có chín phiếu 1 sao. Cách cũ của view lấy trung bình hai điểm tài liệu được 3,0. API tính theo từng phiếu nên cần `(5 + 9) / 10 = 1,4`. Công thức mới là `sum(stars_sum) / nullif(sum(votes), 0)`. `nullif` tránh chia cho 0, `coalesce` trả 0 khi chưa có đánh giá.

- `get_faculties` cộng số tài liệu của các môn. `get_subjects_by_faculty` lấy số tài liệu và điểm của từng môn. Cả hai nằm trong `backend/app/routers/library.py`.
- `LEFT JOIN` từ bảng gốc giúp khoa và môn mới vẫn xuất hiện khi chưa có dòng tổng hợp. Danh sách tài liệu và kiểm tra quyền vẫn truy vấn dữ liệu hiện tại.
- `refresh_community_subject_stats` dùng khóa riêng `748291038592` và `REFRESH MATERIALIZED VIEW CONCURRENTLY` mỗi giờ. Người dùng vẫn đọc được bản cũ khi làm mới. Số liệu có thể trễ một chu kỳ hoặc lâu hơn nếu tác vụ lỗi. [Điều kiện làm mới đồng thời](https://www.postgresql.org/docs/18/sql-refreshmaterializedview.html).

## 6. Triển khai, kiểm chứng và quay lui

1. Xác nhận DB đích và bản sao lưu. Cần PostgreSQL có sẵn `vector`, `unaccent`, `pg_trgm`, `btree_gist` và quyền cài phần mở rộng còn thiếu. Kiểm tra quyền đọc đã cấp riêng cho materialized view và các đối tượng phụ thuộc trước khi tạo lại. Migration không dùng `CASCADE`.
2. Tạm ngừng các tiến trình ghi nhật ký và scheduler cũ. Nếu backend cũ chạy cùng trigger mới, bộ đếm có thể tăng hai lần. Dự trù thời gian khóa bảng khi thêm ràng buộc GiST và tạo lại view.
3. Từ gốc dự án, sau khi chọn đúng `DATABASE_URL`, dùng `backend/.venv/bin/python -m alembic upgrade head` rồi `backend/.venv/bin/python -m alembic current`. Mốc của thay đổi này là `d4e5f6a7b8c9`. Cấp lại quyền đọc view nếu cấu hình có vai trò riêng. Khởi động backend cùng phiên bản.
4. Kiểm tra một lượt xem, một lượt chia sẻ, các chỉ số khoa/môn và quyền nhóm. Đối chiếu theo [hướng dẫn kiểm thử](./thu-nghiem-thong-ke.md). Số liệu lịch sử ngoài 48 giờ không tự được tính lại trong lần triển khai.
5. Nếu phải quay lui, dừng ứng dụng mới rồi dùng `backend/.venv/bin/python -m alembic downgrade b7d8e9f0a1b2` từ đúng revision này và chạy lại backend cũ. Migration khôi phục công thức view cũ, bỏ các hàm mới, trigger, ràng buộc và cột khoảng. Các dòng nhật ký còn nguyên, giá trị khoảng bị mất, các bộ đếm đã cập nhật không tự trở lại giá trị cũ. Giữ `btree_gist` vì đối tượng khác có thể đang sử dụng.

**Khi kết quả bất thường**, kiểm tra nhật ký trước rồi mới kiểm tra bộ đếm. Câu truy vấn sau chỉ đọc và có thể thay 42 bằng ID cần kiểm tra.

```sql
SELECT s.document_id, s.view_count, s.unique_viewers,
       count(*) FILTER (WHERE l.action = 'DOCUMENT_VIEWED') AS log_views,
       count(DISTINCT l.user_id) FILTER (WHERE l.action = 'DOCUMENT_VIEWED') AS log_people
FROM document_stats s LEFT JOIN download_logs l ON l.document_id = s.document_id
WHERE s.document_id = 42
GROUP BY s.document_id;
```

Nếu thiếu cả hàng thống kê, tra `download_logs` trực tiếp. Khi có nhật ký mới mà bộ đếm không tăng, kiểm tra `trg_document_activity` và phiên bản Alembic. Khi chỉ số khoa/môn cũ, kiểm tra lần làm mới view. Khi số người xem khác nhau chưa khớp, kiểm tra lần chạy gần nhất của `refresh_document_stats`.

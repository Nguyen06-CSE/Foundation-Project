---
title: Kiểm thử PA3 khi xóa vĩnh viễn tài liệu
sidebar_label: Kiểm thử xóa tài liệu
sidebar_position: 10
---

# Kiểm thử PA3 khi xóa vĩnh viễn tài liệu

**PA3 đã tích hợp vào thùng rác cá nhân ở migration `e5f6a7b8c9d0`.** Xóa một tài liệu qua `DELETE /trash/{document_id}/purge`, xóa mục đã chọn qua `POST /trash/purge` hoặc dọn thùng rác qua `DELETE /trash/empty`. FastAPI lấy ID người dùng đã xác thực. Khi một tham chiếu chặn xóa, API trả HTTP 409, hoàn tác toàn bộ lựa chọn và không lên lịch dọn tệp.

Trong `backend/app/services/document_lifecycle.py`, thao tác xóa vĩnh viễn cá nhân chuyển tạm sang `foundation_purge_api` rồi gọi `public.personal_apply_trash(actor, requested)`. Hàm chạy dưới quyền `foundation_purge_owner` và dùng lại `apply_trash` cùng `purge_document_rows`. Hai role đều NOLOGIN. Chỉ backend tin cậy được truyền `actor`. Không cấp role này cho người dùng cuối. Tài khoản quản trị kết nối ban đầu vẫn giữ quyền riêng của nó.

Migration cần quyền tạo role và chuyển chủ hàm. Hai tên role phải chưa tồn tại trong cụm. Nếu chạy backend bằng tài khoản khác tài khoản migration, cần cấu hình quyền chuyển role và thực thi các hàm vòng đời phù hợp. Schema `public` phải được bảo vệ khỏi người tạo đối tượng không đáng tin cậy.

Bộ thử gồm 18 ca đối chứng dùng hàm riêng `pa3.permanently_delete_document` và một ca gọi hàm tích hợp. Chỉ container thử nghiệm có các tài khoản `pa3_an`, `pa3_binh` và `pa3_guard`. Dữ liệu V2–V6 là mẫu kiểm thử. Xóa tài liệu không tạo lịch sử hay tự giới hạn số bản.

## 1. Chạy lại từ thư mục gốc

Cần Docker đang chạy, image `pgvector/pgvector:pg18` có sẵn trên máy và môi trường Python của backend đã cài các gói trong `backend/requirements.txt`. Lần kiểm chứng dùng Python 3.12.16, pytest 8.4.2 và psycopg2 2.9.9.

```bash
PA3_TEST=1 backend/.venv/bin/python -m pytest --noconftest -v -s backend/tests/test_postgresql_pa3.py
```

Nếu thiếu image, tải bằng `docker pull pgvector/pgvector:pg18`. Bộ thử dùng `--pull=never`. Không đặt `PA3_TEST=1` thì pytest bỏ qua các ca này.

- `backend/tests/test_postgresql_pa3.py` khởi tạo container riêng với cổng ngẫu nhiên trên `127.0.0.1`, mật khẩu ngẫu nhiên và DB `pa3_test`. Nó truyền URL của container cho Alembic, không sử dụng URL DB ứng dụng. `--noconftest` tránh khởi tạo FastAPI trong bộ thử SQL này.
- `backend/tests/evaluation/pa3_delete.sql` cài role và hàm thử nghiệm trong một giao dịch. Role có phạm vi toàn cụm PostgreSQL. Chỉ chạy qua bộ thử, không chạy tệp SQL trên cụm dùng chung.
- Khi kết thúc, bộ thử đóng các kết nối và dừng container đã tạo. Docker tự dọn container bằng `--rm`. Không cần tạo bảng nghiệp vụ mới hoặc dùng dữ liệu thật.

## 2. Lỗi giữa giao dịch và bằng chứng hoàn tác

Ca `test_rollback_on_favorite` tạo tài liệu cá nhân đã vào thùng rác của An. Tài liệu có một nhãn, một việc cần làm, một lượt yêu thích của Bình và năm hàng lịch sử V2–V6. V6 là bản hiện tại. Năm hàng là dữ liệu mẫu để kiểm tra mất lịch sử. Trigger giới hạn năm bản được cài bởi [migration quản lý phiên bản](./phien-ban-tai-lieu.md).

| Mốc quan sát | Tài liệu | Phiên bản | Lượt yêu thích |
|---|---:|---:|---:|
| Trước khi gọi hàm | 1 | 5 | 1 |
| Trong hàm sau khi xóa lịch sử, trước khi xóa tài liệu | 1 | 0 | 1 |
| Sau khi bên gọi hoàn tác giao dịch | 1 | 5 | 1 |

1. Kết nối của An mở giao dịch qua psycopg2. Hàm `pa3.permanently_delete_document(integer)` khóa dòng tài liệu bằng `FOR UPDATE`, kiểm tra chủ sở hữu, trạng thái thùng rác và phạm vi tài liệu.
2. Hàm xóa các hàng `document_versions` của đúng tài liệu, đếm lại tài liệu và phiên bản rồi phát `RAISE NOTICE`. Mốc 1/0 là trạng thái tạm trong phiên đang ghi. Một phiên khác không thể dùng truy vấn thông thường để đọc hai thay đổi chưa xác nhận này.
3. Lệnh xóa `documents` vi phạm `favorites_document_id_fkey`. Hàm để lỗi gốc `23503` truyền ra ngoài. Khối quản lý kết nối psycopg2 thực hiện `ROLLBACK` khi có ngoại lệ hoặc `COMMIT` khi thành công. Hàm không tự kết thúc giao dịch.
4. Kết nối kiểm chứng đọc lại dữ liệu sau rollback. Phép so sánh toàn bộ hàng kiểm tra cả ID, số phiên bản, đường dẫn, checksum và các liên kết trên bảy bảng gồm `documents`, `document_versions`, `document_tags`, `tags`, `user_todos`, `favorites` và `document_index_runs`.

Trích đầu ra thực tế của hai nhánh kiểm thử

```text
COMMIT documents, versions, links, tags, unlinked todos: (0, 0, 0, 1, 1)
pa3_an 23503 update or delete on table "documents" violates foreign key constraint "favorites_document_id_fkey" on table "favorites"
V2–V6 -> NOTICE:  PA3 documents=1 versions=0 -> ROLLBACK: V2–V6, identical rows
```

## 3. Bốn khóa ngoại, ba cách xử lý

`test_foreign_keys` đọc `pg_constraint` và kiểm tra `confdeltype`, `condeferrable`, `condeferred`. Cả bốn FK dưới đây đều là `NOT DEFERRABLE` trên schema đã chạy. Lỗi phát sinh ngay ở câu lệnh xóa cha. Với FK cho phép trì hoãn, phải xem chế độ kiểm tra của giao dịch trước khi kết luận thời điểm lỗi.

| Quan hệ đến `documents.id` | Khi xóa cha | Kết quả kiểm chứng |
|---|---|---|
| `document_versions.document_id` | `NO ACTION` | Role đối chứng có quyền xóa cha vẫn bị chặn với `23503` khi còn lịch sử. Hàm phải xóa lịch sử trước. |
| `favorites.document_id` | `NO ACTION` | Lượt yêu thích còn nguyên và chặn xóa ngay cả sau khi hàm đã xóa lịch sử. |
| `document_tags.document_id` | `CASCADE` | Khi thành công, liên kết biến mất, bản thân nhãn vẫn còn. |
| `user_todos.document_id` | `SET NULL` | Việc cần làm vẫn giữ nguyên ID, chỉ mất tham chiếu đến tài liệu. |

Nhánh thành công dùng tài liệu khác không có lượt yêu thích. Hàm trả về số phiên bản đã xóa là 5. Phép thử không xóa hộ các hàng bảo vệ để vượt qua FK.

## 4. Phân quyền và danh tính

Hai kết nối đăng nhập độc lập bằng `pa3_an` và `pa3_binh`, cùng kế thừa quyền gọi hàm từ `pa3_client`. Bộ thử xác nhận danh tính từng phiên và kiểm tra quyền ghi hữu hiệu trên `users`, `documents`, `document_versions`. Tài khoản quản trị chỉ dựng môi trường, chuẩn bị mẫu và đối chiếu dữ liệu.

- **SECURITY INVOKER.** Ca đối chứng đổi tạm cùng hàm sang quyền người gọi. An gặp `42501` khi truy cập bảng. Bộ thử trả hàm về `SECURITY DEFINER` trong khối `finally`.
- **SECURITY DEFINER.** Chủ hàm `pa3_owner` không đăng nhập, không phải superuser. Hàm dùng tên bảng đủ schema và `search_path = pg_catalog, pg_temp`. Chủ hàm có quyền đọc các cột cần kiểm tra, xóa trên hai bảng và quyền cập nhật một cột để lấy khóa dòng. Hàm không sửa trạng thái thùng rác.
- **Quyền gọi hàm.** Thu hồi `EXECUTE` từ `PUBLIC`, cấp cho `pa3_client`. Role đối chứng `pa3_guard` được đọc ID và xóa cha, nhưng không có quyền gọi hàm. Nhờ vậy có thể phân biệt lỗi quyền `42501` và lỗi khóa ngoại `23503`.
- **Quyền sở hữu.** Trong hàm, `current_user` là chủ hàm. Thử nghiệm so sánh `session_user` với `users.username` của chủ tài liệu, bằng các tên đăng nhập đã ghép sẵn trong dữ liệu mẫu. Bên gọi chỉ truyền ID tài liệu. FastAPI dùng kết nối DB chung không thể áp dụng trực tiếp cách ánh xạ này cho người dùng cuối.

## 5. Phạm vi 19 ca đã chạy

| Nhóm pytest | Số ca | Kết quả |
|---|---:|---|
| `test_foreign_keys` | 1 | Đúng bốn FK và chế độ kiểm tra |
| `test_function_privileges`, `test_invoker_cannot_act_with_client_privileges` | 2 | Đúng quyền thực thi, chủ hàm và đường tìm kiếm, INVOKER bị từ chối |
| `test_no_direct_write` | 5 | Từ chối xóa tài liệu, sửa trạng thái và ba thao tác ghi lịch sử |
| `test_commit`, `test_rollback_on_favorite`, `test_version_fk_without_function` | 3 | Kiểm chứng xóa thành công và hai lỗi FK độc lập |
| `test_scope` | 6 | Từ chối người khác, tài liệu đang dùng, công khai, mồ côi, dạng bộ hoặc thuộc nhóm |
| `test_bundle_relationship_blocks_both_ends` | 1 | Từ chối cả tài liệu con và cha có con dù cờ bộ đang tắt |
| `test_live_purge_role_and_atomic_batch` | 1 | Role API không thể xóa bảng trực tiếp, sai chủ bị từ chối, còn yêu thích gây rollback, thành công trả đủ đường dẫn |

## 6. Giới hạn áp dụng vào dự án

Ca HTTP `test_personal_purge_rollback_and_commit` trong `backend/tests/test_document_lifecycle_http.py` kiểm tra 409 khi có lượt yêu thích, vẫn đủ năm phiên bản và chưa gọi dọn tệp. Sau khi bỏ tham chiếu trong dữ liệu thử, API trả 204 và chuyển đủ đường dẫn cho tác vụ dọn. Trên ứng dụng, khôi phục tài liệu trước nếu cần sửa ghi chú hoặc bỏ yêu thích. Từ migration `f6a7b8c9d0e1`, nhật ký còn lại được giữ với `document_id` bằng NULL khi xóa thành công.

**Rollback chỉ bảo vệ dữ liệu trong PostgreSQL.** Sau commit, `storage_cleanup.collect_files` kiểm tra cả tài liệu và phiên bản dưới khóa trước khi dọn nếu bật `DOCUMENT_CLEANUP_ENABLED`. Không thử xóa tệp thật trên kho lưu trữ backup/R2 (nhánh minh hoạ triển khai thực tế sau này). Tác vụ hết hạn thử riêng từng tài liệu nếu một FK chặn cả lô. Xem [quy tắc liên quan](./xoa-va-giai-tan.md).

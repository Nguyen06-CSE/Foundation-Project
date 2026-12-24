---
title: Bàn giao nội dung xóa vĩnh viễn và giải tán nhóm
sidebar_label: Bàn giao nội dung vòng đời tài liệu
sidebar_position: 13
---

# Bàn giao nội dung cho phiên làm slide

Tài liệu này là bản tóm tắt để phiên tiếp theo xây dựng slide. Nó không phải kịch bản slide, không quy định số lượng slide và không chứa lời thuyết trình. Nội dung được tổng hợp từ [báo cáo kỹ thuật](./xoa-va-giai-tan.md), [đặc tả nghiệp vụ](../05-tinh-nang/09-thung-rac-va-giai-tan-nhom.md), mã nguồn, migration và các ca kiểm thử đã chạy.

## 1. Kết luận cần truyền đạt

Hệ thống cũ có hai nhóm rủi ro chính.

1. Luồng xóa tệp vật lý chạy trước khi PostgreSQL xác nhận giao dịch. Nếu xóa bản ghi thất bại và rollback, DB có thể còn dòng nhưng tệp đã mất.
2. Luồng giải tán nhóm phân loại sai bản đã lưu. Nó có thể đưa bản cá nhân vào thùng rác, bỏ sót chiều liên kết từ bản gốc cá nhân vào nhóm và không xử lý nhất quán tài liệu đã ở thùng rác nhóm.

Các vấn đề liên quan gồm hạn khôi phục phụ thuộc vào lịch chạy dọn, yêu cầu giải tán có thể bị đặt lại hạn, quyền chỉ xem có thể bị kiểm tra chưa thống nhất và đường dẫn tệp cũ có thể vượt qua kiểm tra quyền nếu được phục vụ trực tiếp.

Thiết kế mới tách trách nhiệm như sau.

| Lớp | Trách nhiệm chính |
|---|---|
| PostgreSQL | Trạng thái, thời hạn 720 giờ, phạm vi dữ liệu, quyền theo thành viên, khóa đồng thời, quan hệ nguồn, phân loại tài liệu và xóa trong giao dịch |
| FastAPI | Xác thực danh tính, ánh xạ API, thông báo, ánh xạ lỗi HTTP, cấp nội dung sau khi kiểm tra quyền |
| Scheduler | Chạy giải tán sau 24 giờ, dọn tài liệu quá hạn, thử lại và đối soát kho |
| Storage service | Dọn tệp sau commit, kiểm tra tham chiếu lại dưới advisory lock và xử lý lỗi kho |

Giới hạn cấu trúc đã chốt là không tạo bảng mới và không thêm quan hệ mới. Migration chỉ sửa hai khóa ngoại hiện hữu, thêm hàm và trigger PostgreSQL.

## 2. Quy tắc nghiệp vụ đã chốt

### Thùng rác và xóa vĩnh viễn

- Tài liệu bị xóa mềm giữ nguyên dòng DB, đặt `is_deleted = true` và ghi `deleted_at`.
- Hạn khôi phục là đúng 720 giờ từ `deleted_at`. Hết hạn thì API khôi phục và cập nhật trực tiếp đều bị từ chối, dù scheduler chưa chạy.
- Xóa vĩnh viễn thủ công được phép trước hạn nếu người gọi đúng quyền và tài liệu đã ở thùng rác.
- Tài liệu, tệp con, phiên bản, ghi chú, yêu thích, thông báo, chia sẻ chờ và các liên kết phụ thuộc được xử lý trong cùng giao dịch DB.
- Tệp vật lý chỉ là ứng viên dọn sau commit. Service phải kiểm tra lại tất cả tham chiếu, gồm bản đang hoạt động, bản đã xóa, bản công khai và phiên bản.
- Lỗi storage không làm khôi phục lại bản ghi đã xóa. Hệ thống ghi log và để lần đối soát sau tìm lại ứng viên.

### Giải tán nhóm

- Chủ nhóm tạo yêu cầu, hệ thống ghi một `dissolve_at` cố định sau 24 giờ.
- Gửi lại yêu cầu không gia hạn thời điểm. Chủ nhóm có thể hủy trước hạn.
- Trong thời gian chờ, mọi người được xem. Chủ nhóm và thành viên quyền `full` được lưu về cá nhân. Thành viên chỉ xem không được lưu. Không được sửa, tải xuống, đổi thành viên, xóa hoặc khôi phục trong nhóm.
- Tác vụ xử lý phải kiểm tra lại cả ID nhóm và `dissolve_at`, để lịch cũ không tác động lên lịch mới.

### Quyết định tài liệu sau khi nhóm kết thúc

| Tình trạng | Kết quả |
|---|---|
| Người tải đã rời nhóm | Xóa vĩnh viễn bản nhóm. Người đó vẫn được ghi nhận là uploader nhưng không nhận tài liệu |
| Bản nhóm đã ở thùng rác và còn hạn | Chuyển về thùng rác cá nhân của uploader, giữ nguyên `deleted_at` |
| Bản nhóm đã ở thùng rác và hết hạn | Xóa vĩnh viễn |
| Bản đang hoạt động đã có bản cá nhân còn tồn tại | Xóa bản nhóm, giữ bản cá nhân |
| Bản đang hoạt động chưa có bản cá nhân, uploader còn trong nhóm | Chuyển bản nhóm về thùng rác cá nhân của uploader |
| Bản đã duyệt trên thư viện cộng đồng | Giữ nguyên bản công khai |

Bản cá nhân trong thùng rác vẫn được tính là bản đã lưu cho tới khi bị xóa vĩnh viễn. Bản gốc được chia sẻ từ kho cá nhân vào nhóm cũng được tính khi bản gốc còn tồn tại. Trùng tên, trùng checksum hoặc dùng chung `file_path` không đủ để kết luận là bản đã lưu.

## 3. Thay đổi kỹ thuật đã triển khai

Migration `alembic/versions/e5f6a7b8c9d0_document_lifecycle.py` nối sau `d4e5f6a7b8c9`.

| Thay đổi | Ý nghĩa |
|---|---|
| `documents.source_document_id` chuyển sang `ON DELETE SET NULL` | Giữ bản độc lập sau khi nguồn bị xóa |
| `community_submissions.source_document_id` cho phép `NULL` và chuyển sang `ON DELETE SET NULL` | Giữ hồ sơ đóng góp và bản đã xuất bản |
| `trash_deadline`, `apply_trash`, `purge_document_rows` | Chuẩn hóa thời hạn, xóa theo phạm vi và xóa phụ thuộc |
| `group_transition`, `finish_dissolution` | Khóa và phân loại vòng đời nhóm |
| `guard_restore`, `guard_workspace`, `guard_group_write` | Chặn cập nhật trái quy tắc khi bản ghi hoặc nhóm đang chờ |
| `document_file_key`, `document_file_used`, `lock_document_files` | Chuẩn hóa đường dẫn, kiểm tra tham chiếu và phối hợp dọn tệp |

Các API chính gồm thùng rác cá nhân và nhóm, khôi phục, purge, dọn toàn bộ, yêu cầu hoặc hủy giải tán, lưu tài liệu nhóm về cá nhân và endpoint nội dung có kiểm tra `document_id`, `scope`, trạng thái và quyền.

## 4. Bằng chứng đã có

- Alembic nâng từ DB trống đến `e5f6a7b8c9d0`, hạ một revision rồi nâng lại thành công trên DB thử.
- Đối chiếu cấu trúc giữ nguyên bảng, cột, chỉ mục và hai đầu khóa ngoại. Hành vi `NULL` và `ON DELETE` thay đổi theo thiết kế.
- Toàn bộ backend đã ghi nhận 283 ca đạt, 30 ca bỏ qua và 13 cảnh báo trong môi trường thử.
- `test_dissolution_matrix` kiểm tra 9 tài liệu mẫu. Tập kết quả có 4 bản chuyển về thùng rác cá nhân và 5 bản nhóm bị xóa.
- Kiểm thử HTTP xác nhận URL nhóm trả 404 sau khi xóa trong khi URL cá nhân còn tồn tại vẫn đọc được.
- Kiểm thử storage mô phỏng lỗi gỡ tệp cho kết quả đối soát `(1,0)`, lần dọn lại `(1,1)`, lần chạy tiếp `(0,0)`.
- `test_trash.py` kiểm tra commit thành công phải xảy ra trước đăng ký dọn tệp và commit thất bại không được đăng ký dọn.

Các số liệu trên là kết quả môi trường thử, không phải số liệu production. Chưa có kiểm chứng trực tiếp trên kho lưu trữ backup/R2 (nhánh minh hoạ triển khai thực tế sau này), CDN thật, dữ liệu thật hoặc tải lớn.

## 5. Những nội dung phiên làm slide cần tìm hiểu sâu

### A. Câu chuyện vấn đề

- Chọn một ví dụ xuyên suốt gồm bản nhóm, bản cá nhân, bản công khai và một tệp vật lý dùng chung.
- Trình bày riêng hai lỗi cốt lõi: xóa storage trước commit và bản đã lưu bị đưa vào thùng rác khi giải tán.
- Không nói “đã mất dữ liệu production”. Bằng chứng hiện có mới chứng minh rủi ro từ code cũ và kết quả kiểm thử.

### B. Quy tắc phân loại tài liệu

- Làm rõ vì sao bản cá nhân trong thùng rác vẫn được tính là đã lưu.
- Làm rõ trường hợp uploader đã rời nhóm. `owner_id` còn để truy vết, nhưng không tạo quyền nhận lại.
- Làm rõ chiều liên kết `P.source_document_id = G.id` và chiều bản gốc cá nhân chia sẻ vào nhóm `G.source_document_id = P.id`.
- Làm rõ bundle cha, tệp con đã xóa trước đó và việc giữ nguyên hạn riêng của từng con.

### C. Ranh giới DB và backend

- Giải thích quy tắc dữ liệu phải nằm trong DB để API và scheduler dùng chung một nguồn quyết định.
- Giải thích backend vẫn cần để xác thực người dùng, trả HTTP, tạo thông báo và gọi storage.
- Nêu giới hạn `actor` được backend truyền vào hàm DB. Quyền tài khoản DB và RLS/SECURITY DEFINER chưa nằm trong phạm vi triển khai này.

### D. An toàn storage

- Diễn giải thứ tự `DB commit → collect_files → kiểm tra tham chiếu → xóa storage`.
- Giải thích advisory lock giữa luồng ghi và luồng dọn.
- Phân biệt thu hồi URL ứng dụng với tệp đã tải về thiết bị, cache CDN và bucket public.
- Nêu rõ `DOCUMENT_CLEANUP_ENABLED=false` là mặc định và điều kiện cần trước khi bật.

### E. Bằng chứng và giới hạn

- Khi dùng số 283, phải nói đây là toàn bộ backend, không phải 283 ca riêng cho chức năng này.
- Phân biệt ca DB thật, ca HTTP ASGI, ca storage cục bộ và ca PA3 cũ chỉ kiểm tra rollback DB.
- Không suy diễn hiệu năng từ các ca chức năng. Cần đo nhóm lớn, nhiều phiên bản, nhiều phiên đồng thời và kho lưu trữ backup/R2, CDN thật (nếu triển khai nhánh minh hoạ).

### F. Vận hành và quay lui

- Trước migration phải kiểm kê nhóm đang chờ, tài liệu thiếu `deleted_at`, dữ liệu mồ côi và bundle public thiếu con.
- Phải đóng đường dẫn storage trực tiếp, kiểm tra CDN và chạy đối soát chỉ đọc.
- Hạ migration không phục hồi bản ghi hoặc tệp đã xóa. Nếu đã có `community_submissions.source_document_id IS NULL`, cần xử lý dữ liệu trước khi hạ.

## 6. Câu hỏi cần chốt trước khi làm slide

1. Slide hướng tới hội đồng kỹ thuật, người dùng nghiệp vụ hay cả hai?
2. Có được trình bày tên hàm, revision và mã lỗi PostgreSQL hay chỉ trình bày luồng nghiệp vụ?
3. Có muốn dùng số liệu 283/30/13 trong slide chính hay đưa vào phụ lục?
4. Có cần thêm bằng chứng trực quan từ Graphify, screenshot giao diện hoặc log kiểm thử không?
5. Phạm vi slide có bao gồm phần storage local, phương án server backup/R2 minh hoạ và vận hành phát hành không?

## 7. Tài liệu và mã nguồn tham chiếu

- Báo cáo đầy đủ: `docs/04-co-so-du-lieu/xoa-va-giai-tan.md`
- Quy tắc nghiệp vụ: `docs/05-tinh-nang/09-thung-rac-va-giai-tan-nhom.md`
- Migration: `alembic/versions/e5f6a7b8c9d0_document_lifecycle.py`
- Luồng DB/service: `backend/app/services/document_lifecycle.py`, `backend/app/services/group_service.py`
- Luồng scheduler/storage: `backend/app/jobs/scheduler.py`, `backend/app/services/storage_cleanup.py`
- Kiểm thử: `backend/tests/test_document_lifecycle_pg.py`, `backend/tests/test_document_lifecycle_http.py`, `backend/tests/test_trash.py`

Tài liệu [đề cương slide cũ](./de-cuong-slide-xoa-va-giai-tan.md) được giữ lại như artefact của lần làm trước. Phiên làm slide có thể dùng hoặc bỏ nó sau khi chốt phạm vi, nhưng nội dung bàn giao chuẩn là tài liệu này.

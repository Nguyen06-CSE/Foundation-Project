# Bàn giao cho AI làm thuyết trình PostgreSQL

## Phạm vi và thông điệp

Đặt phần này trong chủ đề **Quản lý vòng đời tài liệu và bảo đảm toàn vẹn dữ liệu khi xóa**. Trong 15 phút cho 26 slide, dành một slide chính khoảng 45–60 giây cho phân quyền và rollback. Dùng 2–3 trang dự phòng cho phiên bản, cập nhật đồng thời và giới hạn của lưu trữ ngoài. Slide 13 đã nói về cô lập và khóa dòng, chỉ cần dẫn chiếu khi giải thích xung đột.

Câu hỏi trung tâm là **nếu hệ thống đã xóa cả năm phiên bản rồi mới phát hiện tài liệu còn được yêu thích, người dùng có mất lịch sử không?** PostgreSQL hoàn tác cả thao tác xóa lịch sử khi giao dịch thất bại. Quyền gọi hàm giới hạn người được thực hiện nghiệp vụ. Khóa ngoại bảo vệ quan hệ còn tồn tại. Giao dịch bảo vệ những thay đổi đã thực hiện trước khi phát sinh lỗi.

## Bằng chứng nên trình bày

Dùng tài liệu gốc cá nhân đã vào thùng rác, còn một lượt yêu thích và năm phiên bản V2–V6. Biểu diễn bằng ba trạng thái của cùng một tài liệu.

| Thời điểm | Tài liệu | Phiên bản | Bằng chứng |
|---|---:|---:|---|
| Trước khi xóa | 1 | 5 | Đọc dữ liệu mẫu trước giao dịch |
| Hàm vừa xóa lịch sử | 1 | 0 | NOTICE trong hàm thử PA3, chỉ phiên ghi thấy trạng thái trung gian |
| Xóa cha gặp FK và bên gọi rollback | 1 | 5 | Đọc lại và đối chiếu cả ID, checksum, đường dẫn |

Nhánh đối chứng dùng dữ liệu không còn tham chiếu chặn. API trả 204, tài liệu và lịch sử đều còn 0 hàng. Khi bị chặn API trả 409. Phân biệt mã lỗi PostgreSQL 23503 do FK với 42501 do thiếu quyền. Không dùng ảnh giao diện để chứng minh trạng thái trung gian. Hàm thử có NOTICE, hàm ứng dụng không cần phát NOTICE. FastAPI quản lý giao dịch, hàm PostgreSQL thông thường không tự COMMIT hay ROLLBACK.

## Các chủ đề cần tìm hiểu sâu trước khi bảo vệ

### 1. Ai được xóa và ai xác nhận danh tính?

- Đọc SECURITY INVOKER, SECURITY DEFINER, quyền EXECUTE mặc định của PUBLIC, quyền kế thừa và search_path. Tại sao chủ hàm dùng NOLOGIN? Schema trong đường tìm kiếm có cho role không tin cậy tạo đối tượng không?
- Đối chiếu hai môi trường. Bộ thử PA3 dùng tài khoản đăng nhập riêng của An và Bình. Ứng dụng nhận danh tính từ FastAPI và truyền actor vào personal_apply_trash. Role foundation_purge_api được gọi hàm, foundation_purge_owner sở hữu hàm. Đầu vào actor phải đến từ backend đáng tin cậy.
- Kiểm chứng bằng role hạn chế. Thử DELETE trực tiếp, sửa lịch sử, xóa tài liệu người khác, xóa hợp lệ và xóa bị FK chặn. Role thử bị từ chối không chứng minh tài khoản kết nối backend đang chạy đã bị thu hồi toàn bộ quyền. Tài khoản quản trị có thể vượt qua ranh giới này.

### 2. Vì sao chọn PA3 và mỗi FK bảo vệ điều gì?

| Quan hệ | Chính sách và lý do |
|---|---|
| document_versions → documents | NO ACTION. Hàm xóa phiên bản tường minh trước khi xóa cha, thu đường dẫn để dọn sau commit. FK chỉ chặn khi vẫn còn hàng tham chiếu. |
| favorites và notes của tài liệu gốc cá nhân đơn | Giữ tham chiếu để chặn xóa. Đây là điều kiện cố ý gây lỗi trong ca kiểm chứng với favorites. |
| document_tags → documents | CASCADE dọn liên kết phụ thuộc, giữ thực thể tag. |
| user_todos → documents | SET NULL giữ việc cần làm và bỏ liên kết đến tài liệu. Đây là ví dụ SET NULL được kiểm chứng trong bộ thử PA3. |
| download_logs → documents | SET NULL với nhật ký còn lại khi xóa cha. Hàm vẫn chủ động dọn nhật ký ở một số nhánh khác. |

Tìm hiểu thời điểm kiểm tra NO ACTION và DEFERRABLE, khác biệt với RESTRICT. Nếu đổi riêng FK phiên bản sang CASCADE, mọi DELETE đủ quyền có thể lan sang lịch sử. Nếu không còn hàng con, NO ACTION cũng không thay thế kiểm soát quyền. Tránh suy rộng chính sách tài liệu gốc sang bản sao, bộ tệp hoặc nhóm.

### 3. Phiên bản và chống ghi đè

- Demo ở **Tài liệu cá nhân → ⋮ → Tải bản mới và xem lịch sử**. Tải tệp cùng phần mở rộng. V1 được tạo khi upload. Bảng document_versions lưu tham chiếu tệp và metadata của từng bản. Không tạo bảng phiên bản mới.
- Trigger AFTER INSERT gọi trim_document_versions, sắp theo version_no giảm dần và loại hàng sau OFFSET 5 cho cùng tài liệu. CHECK yêu cầu số dương, UNIQUE chống trùng số trong từng tài liệu. Mốc 5 là lựa chọn sản phẩm, tính cả bản hiện tại, không bảo đảm giới hạn dung lượng.
- V2–V6 → khôi phục V2 → V3–V7. V7 dùng lại tệp V2 sau khi kiểm tra checksum. Không khôi phục tên, nhãn hay quyền cũ. Nếu giao dịch lỗi, việc loại bản cũ cũng rollback.
- Hai yêu cầu cùng đọc V1. Backend khóa hàng cha FOR UPDATE, đọc lại lịch sử và so với expected_version_no. Yêu cầu thắng ghi V2, yêu cầu còn lại nhận 409. Khóa tuần tự hóa lượt ghi, số phiên bản gốc phát hiện ý định sửa đã cũ. Đối chiếu ca test_two_writers_from_same_version.
- Phân biệt chức năng của API và trigger. API kiểm tra chủ sở hữu, phiên bản gốc và tệp. Trigger duy trì giới hạn khi INSERT. Không tuyên bố trigger chặn mọi thay đổi trực tiếp bằng SQL.

### 4. PostgreSQL và tệp vật lý

Rollback không thể hoàn tác thao tác ghi tệp ngoài DB (đĩa cục bộ hiện hành; kho lưu trữ backup/R2 chỉ là minh hoạ triển khai thực tế sau này). Việc dọn sau commit phụ thuộc DOCUMENT_CLEANUP_ENABLED và kiểm tra lại tham chiếu dưới khóa. Một bản khôi phục có thể dùng chung đường dẫn với bản đã rời lịch sử. Nếu upload thành công nhưng giao dịch lỗi, cần đối soát tệp mồ côi. Transactional outbox là hướng phát triển để lưu bền yêu cầu dọn và thử lại. Chưa triển khai outbox.

## Số liệu và tài liệu nguồn

- Tại thời điểm nâng DB foundation cục bộ lên f6a7b8c9d0e1 đã tạo 923 hàng V1, không có sai lệch đường dẫn hoặc checksum so với documents. Đây là đối chiếu các cột DB, chưa đọc lại 923 tệp vật lý.
- Đợt kiểm tra phiên bản gồm 21 ca vòng đời, API và thùng rác trên môi trường PostgreSQL tạm cùng 11 ca lưu trữ. Frontend build thành công. Không diễn đạt thành 32 ca riêng cho phiên bản. Chưa kiểm thử thao tác trình duyệt và kho lưu trữ backup/R2 thật (nhánh minh hoạ triển khai thực tế sau này).
- Đọc [kiểm thử PA3](./kiem-thu-pa3-xoa-tai-lieu.md), [luồng phiên bản](./phien-ban-tai-lieu.md) và [vòng đời nhóm](./ban-giao-noi-dung-xoa-va-giai-tan.md). Khi tài liệu cũ khác schema, ưu tiên migration e5f6a7b8c9d0 và f6a7b8c9d0e1 trong alembic/versions.
- Đối chiếu backend/tests/evaluation/pa3_delete.sql và backend/tests/test_postgresql_pa3.py cho phân quyền, NOTICE và rollback. Dùng backend/tests/test_document_lifecycle_http.py cho API thật với DB thử. Đọc backend/app/routers/document_versions.py và backend/app/services/storage_cleanup.py để phân định trách nhiệm.
- Nếu AI làm slide chỉ nhận một tệp, chuyển nguyên văn tài liệu này. Yêu cầu AI ghi rõ đâu là dữ liệu thử, đâu là ứng dụng đã tích hợp và đâu là hướng phát triển. Chỉ chạy demo phá hủy trên dữ liệu thử riêng.

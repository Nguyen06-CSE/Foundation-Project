# Phiên bản tệp cá nhân

Trong **Tài liệu cá nhân**, mở **⋮ → Tải bản mới và xem lịch sử** trên một tệp đơn. Bấm **Chọn tệp mới**, chọn tệp cùng phần mở rộng, nhập ghi chú nếu cần rồi bấm **Tải phiên bản mới lên**. Dùng **Tải xuống** để kiểm tra bản cũ trước khi bấm **Khôi phục**. Chức năng ghi chỉ dành cho chủ tài liệu cá nhân riêng tư đang hoạt động, ngoài nhóm và ngoài bộ tài liệu.

## Dữ liệu được giữ

Migration `f6a7b8c9d0e1` dùng lại `document_versions`, bổ sung kích thước, loại tệp và ràng buộc số phiên bản dương, duy nhất trên từng tài liệu. Tài liệu cá nhân đủ điều kiện chưa có lịch sử được ghi V1 từ tệp hiện tại, không sao chép dữ liệu vật lý. Tài liệu tải lên mới nhận V1 trong cùng giao dịch. Bản sao chưa có lịch sử sẽ nhận V1 khi cập nhật lần đầu.

Giới hạn 5 bản gồm bản hiện tại và 4 bản trước để giới hạn số tham chiếu lưu lại cho mỗi tài liệu. Đây không phải hạn mức dung lượng. Khi đang có V2–V6, khôi phục V2 sẽ tạo V7 dùng lại tệp V2. Lịch sử còn V3–V7. Tên, nhãn, ghi chú cá nhân và quyền chia sẻ không quay về trạng thái cũ. Hệ thống tạo lại ảnh thu nhỏ, văn bản và Markdown sau khi ghi thành công.

## API và giao dịch

- `GET /document-versions/{id}` trả lịch sử mới nhất trước. Dùng đường dẫn có xác thực trong `file_path` để tải tệp.
- `POST /document-versions/{id}` nhận multipart gồm `file`, `expected_version_no` và `note` tùy chọn, tối đa 255 ký tự. Gửi 0 nếu danh sách trống.
- `POST /document-versions/{id}/{version_id}/restore` nhận `expected_version_no` của bản hiện tại. Đường dẫn dùng ID của hàng lịch sử cần khôi phục.

Backend khóa hàng tài liệu bằng `SELECT FOR UPDATE`, đối chiếu số phiên bản người dùng đã đọc rồi mới ghi. Nếu hai yêu cầu cùng xuất phát từ V1, chỉ một yêu cầu tạo V2. Yêu cầu còn lại nhận 409. Mở lại lịch sử để kiểm tra trước khi gửi lại. Tệp trùng nội dung hiện tại cũng bị từ chối.

Trigger `trg_trim_document_versions` gọi `trim_document_versions()` sau INSERT để bỏ các hàng ngoài 5 bản mới nhất của tài liệu. Thay đổi tệp hiện tại, thêm phiên bản và loại hàng cũ cùng rollback nếu giao dịch lỗi. PostgreSQL không hoàn tác ghi tệp ngoài DB (đĩa cục bộ hiện hành; kho lưu trữ backup/R2 chỉ là minh hoạ cho triển khai thực tế sau này). Khi bật `DOCUMENT_CLEANUP_ENABLED`, tác vụ dọn kiểm tra lại tham chiếu sau commit. Tệp ghi trước giao dịch thất bại cần được đối soát.

Khi xóa vĩnh viễn tài liệu gốc cá nhân có phiên bản, hàm xóa lịch sử tường minh. Ghi chú hoặc lượt yêu thích có thể chặn xóa và khiến lịch sử được hoàn tác. FK của `download_logs.document_id` dùng SET NULL để giữ nhật ký còn lại mà không chặn xóa. Nếu đã có nhật ký không còn liên kết, downgrade về cột NOT NULL sẽ bị chặn.

## Kiểm chứng

Hai ca trong `backend/tests/test_document_lifecycle_http.py` dùng PostgreSQL tạm và tệp cục bộ. `test_personal_versions_upload_conflict_restore_and_purge` kiểm tra quyền, nội dung tải xuống, V1 đến V7 và nhật ký sau xóa. `test_two_writers_from_same_version` gửi hai yêu cầu đồng thời qua hai phiên DB độc lập.

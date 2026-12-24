---
title: Phân Hệ 01 — Kho Cá Nhân & Quản Lý Tài Liệu
sidebar_label: 01. Kho Cá Nhân
sidebar_position: 3
---

# 📁 PHÂN HỆ 01: KHO CÁ NHÂN & QUẢN LÝ TÀI LIỆU (PERSONAL REPOSITORY)

## 1. Mục Đích & Bối Cảnh Nghiệp Vụ
Kho cá nhân là không gian lưu trữ tài liệu riêng tư của từng giảng viên và sinh viên, giúp họ quản lý học liệu cá nhân, ghi chú, tổ chức danh mục môn học mà không bị lộ dữ liệu ra bên ngoài.

---

## 2. Luồng Nghiệp Vụ Tải Lên & Khử Trùng Lặp (Upload & Deduplication Workflow)

```mermaid
sequenceDiagram
    autonumber
    actor User as Người Dùng
    participant UI as Personal Dashboard (React)
    participant API as FastAPI Router (/documents/upload)
    participant Svc as DocumentService
    participant DB as PostgreSQL
    participant FS as Local Filesystem (storage/)

    User->>UI: Chọn tệp tin và nhấn "Tải lên"
    UI->>API: Gửi POST /documents/upload (multipart/form-data)
    API->>Svc: Tính mã băm SHA-256 từ nội dung nhị phân
    Svc->>DB: Tra cứu tệp: SELECT file_path FROM documents WHERE checksum = :hash AND owner_id = :owner_id
    alt Đã tồn tại bản ghi có cùng Checksum
        DB-->>Svc: Trả về đường dẫn vật lý hiện có
        Svc->>DB: INSERT INTO documents (title, file_path, checksum)
        Note over Svc,FS: Tái sử dụng tệp vật lý, không ghi thêm đĩa
    else Tệp tin mới hoàn toàn
        Svc->>FS: Ghi file vào storage/{owner_id}/{uuid}.{ext}
        FS-->>Svc: Ghi thành công
        Svc->>DB: INSERT INTO documents (title, file_path, checksum)
    end
    Svc->>DB: INSERT INTO document_stats (document_id, views_count = 0)
    Svc->>DB: INSERT INTO download_logs / activities (Action: UPLOAD)
    DB-->>API: Hoàn tất Transaction
    API-->>UI: HTTP 201 Created (Document Metadata)
    UI-->>User: Hiển thị thẻ tài liệu mới kèm thông báo thành công
```

### Quy trình xử lý tải lên tài liệu (Document Upload Flow)

**1. Khởi tạo và tiếp nhận yêu cầu**

Bước 1: Người dùng thao tác trên giao diện Personal Dashboard (React), chọn tệp tin từ thiết bị và nhấn nút "Tải lên".

Bước 2: Giao diện (UI) đóng gói dữ liệu tệp tin theo định dạng multipart/form-data và gửi yêu cầu POST /documents/upload tới FastAPI Router.

Bước 3: FastAPI tiếp nhận yêu cầu và chuyển giao dữ liệu cho tầng nghiệp vụ DocumentService để thực hiện băm nội dung nhị phân của tệp bằng thuật toán SHA-256, tạo ra chuỗi định danh duy nhất (checksum).

**2. Kiểm tra trùng lặp (Deduplication) và lưu trữ vật lý**

Bước 4: DocumentService truy vấn cơ sở dữ liệu PostgreSQL (SELECT file_path FROM documents WHERE checksum = :hash AND owner_id = :owner_id) nhằm kiểm tra xem người dùng này đã từng tải lên tệp tin có nội dung giống hệt trước đó hay chưa. Hệ thống rẽ thành 2 nhánh xử lý:

*Trường hợp 1 – Đã tồn tại bản ghi có cùng Checksum (Tệp trùng lặp):*

Bước 5 & 6: PostgreSQL trả về đường dẫn tệp vật lý hiện có (file_path). DocumentService bỏ qua bước lưu trữ đĩa để tiết kiệm dung lượng, đồng thời tạo một bản ghi metadata mới trong bảng documents trỏ tới đường dẫn tệp vật lý cũ.

*Trường hợp 2 – Tệp tin mới hoàn toàn:*

Bước 7 & 8: DocumentService ghi tệp tin mới vào hệ thống lưu trữ cục bộ (Local Filesystem) theo cấu trúc thư mục storage/{owner_id}/{uuid}.{ext}.

Bước 9: Sau khi hệ thống tệp xác nhận ghi thành công, DocumentService thực hiện lưu thông tin metadata của tài liệu (tiêu đề, đường dẫn vật lý mới, mã băm) vào bảng documents trong PostgreSQL.

**3. Khởi tạo thống kê, ghi nhật ký và phản hồi**

Bước 10: DocumentService tiếp tục tạo bản ghi thống kê ban đầu cho tài liệu trong bảng document_stats với lượt xem mặc định bằng 0 (views_count = 0).

Bước 11: Hệ thống ghi nhận lịch sử thao tác tải lên (Action: UPLOAD) vào bảng nhật ký hoạt động (download_logs / activities).

Bước 12: PostgreSQL xác nhận hoàn tất toàn bộ giao dịch (Transaction), đảm bảo tính toàn vẹn dữ liệu giữa các bảng.

Bước 13 & 14: FastAPI Router trả về mã trạng thái HTTP 201 Created kèm theo thông tin metadata của tài liệu vừa tạo cho Personal Dashboard. Giao diện lập tức cập nhật, hiển thị thẻ tài liệu mới và thông báo tải lên thành công cho người dùng.

---

## 3. Quy Tắc Nghiệp Vụ & Ràng Buộc (Business Rules)
1. **Cô lập dữ liệu riêng tư**: Mọi tài liệu cá nhân bắt buộc có `workspace_id IS NULL`. Người dùng chỉ có quyền truy xuất tài liệu có `owner_id == current_user.id`.
2. **Hạn ngạch dung lượng (Storage Quota)**: Tổng dung lượng tệp tin của người dùng được kiểm tra trước khi ghi; mặc định hạn ngạch là 15GB.
3. **Quy trình Thùng rác hai cấp (Trash Lifecycle)**:
   - *Xóa mềm (Soft Delete)*: Cập nhật `is_deleted = true` và `deleted_at = now()`. Tài liệu biến mất khỏi danh sách chính nhưng vẫn còn trong CSDL và đĩa cứng.
   - *Khôi phục (Restore)*: Đưa `is_deleted = false`.
   - *Xóa vĩnh viễn (Purge)*: Chỉ người sở hữu mới được xóa hoàn toàn bản ghi khỏi bảng `documents`. Nếu không còn bản ghi nào khác trỏ tới cùng `file_path`, tệp vật lý trên đĩa cứng mới bị gỡ bỏ (`os.remove`).

---

## 4. Mô Hình Dữ Liệu Liên Quan
- `documents`: Lưu trữ thông tin tài liệu (`title`, `file_path`, `checksum`, `file_size`, `mime_type`, `is_deleted`).
- `tags` & `document_tags`: Bảng liên kết N-N quản lý thẻ nhãn cá nhân.
- `folders`: Phân cấp thư mục cá nhân.
- `favorites`: Danh sách tài liệu yêu thích của người dùng.
- `user_todos`: Danh sách việc cần làm cá nhân trên Dashboard.

---

## 5. Tương Tác API & Giao Diện Người Dùng
- `GET /documents`: Lấy danh sách tài liệu cá nhân (hỗ trợ phân trang, lọc theo tag, thư mục).
- `POST /documents/upload`: Tải lên tài liệu mới.
- `DELETE /documents/{id}`: Xóa mềm đưa vào thùng rác.
- `POST /documents/{id}/restore`: Phục hồi từ thùng rác.
- `DELETE /documents/{id}/purge`: Xóa vĩnh viễn.
- **Giao diện**: Trang `PersonalDashboard.tsx` tích hợp 3 chế độ xem (Grid/List/Detail), thanh thống kê dung lượng và danh sách đọc gần đây.

---

## 6. Giới Hạn Kỹ Thuật & Đánh Đổi
- Quá trình tính băm SHA-256 thực thi trực tiếp trên luồng I/O của máy chủ Backend; với các tệp tin cực lớn (>500MB), có thể làm tăng thời gian chờ của request.

---
title: Hướng Dẫn Vận Hành Cục Bộ (Localhost Guide)
sidebar_label: 💻 Hướng dẫn Local
sidebar_position: 1
---

# 💻 HƯỚNG DẪN VẬN HÀNH CỤC BỘ (LOCALHOST-FIRST)

Chào mừng bạn đến với khu vực hướng dẫn cài đặt và vận hành hệ thống **Foundation Project** trên môi trường máy tính cá nhân. Phần lõi chạy local; tìm kiếm semantic/AI cần provider embedding nếu được bật.

Tài liệu này được biên soạn đặc biệt phục vụ các thành viên nhóm phát triển, giảng viên hướng dẫn và Hội đồng chấm đồ án có thể thiết lập, chạy thử và kiểm tra toàn bộ các tính năng của nền tảng mà không cần kết nối mạng Internet hay bất kỳ tài khoản dịch vụ đám mây thương mại nào.

---

## 🧭 Lộ Trình Triển Khai 4 Bước

```
  [ Bước 1: Chuẩn Bị ]       [ Bước 2: Khởi Tạo DB ]       [ Bước 3: Chạy Backend ]       [ Bước 4: Chạy Frontend ]
  Cài Python 3.10+,          Tạo CSDL PostgreSQL           Chạy Alembic migration,        npm install, npm run dev,
  Node.js 18+, PostgreSQL   local: elibrary_db            khởi động Uvicorn :8000        truy cập :5173
```

---

## 📚 Danh Mục Tài Liệu Chi Tiết

| Tài liệu | Nội dung hướng dẫn |
| :--- | :--- |
| [**Yêu Cầu Môi Trường (Prerequisites)**](./cai-dat-moi-truong.md) | Danh mục công cụ bắt buộc: Python, Node.js, PostgreSQL và cách cài đặt trên macOS / Linux / Windows |
| [**Khởi Chạy Hệ Thống Từng Bước**](./khoi-chay-he-thong.md) | Hướng dẫn chi tiết từng dòng lệnh từ clone code, cấu hình `.env`, chạy migration đến bật server |
| [**Chuẩn Hóa Biến Môi Trường**](./cau-hinh-va-bien-moi-truong.md) | Bảng tra cứu toàn bộ các tham số cấu hình trong tệp `.env` cho chế độ Localhost |
| [**Khắc Phục Sự Cố Thường Gặp**](./xu-ly-su-co-local.md) | Xử lý lỗi kết nối DB, lỗi cổng mạng 8000/5173, xung đột migration và quyền ghi file `storage/` |

---

## ⚡ Điểm Cần Nhớ Khi Chạy Môi Trường Cục Bộ

1. **Chế độ lưu trữ tệp tin**: Hệ thống hiện dùng **hoàn toàn local** — đặt `STORAGE_BACKEND=local` trong `.env` (giá trị mặc định). Tệp tin tải lên được lưu tại thư mục `storage/{owner_id}/` của project root. Phần Cloudflare R2/S3 trong tài liệu chỉ là phương án minh hoạ cho lần triển khai thực tế sau này khi dùng thêm một server lưu trữ backup; hiện không cần cấu hình.
2. **Cơ sở dữ liệu**: Có thể dùng PostgreSQL local hoặc Neon. Với container nghiệm thu hiện tại: `foundation-local-postgres`, cổng `5433`, database `foundation`, user/password `admin/admin`.
3. **Frontend API Endpoint**: Trỏ `VITE_API_URL=http://localhost:8000` trong `frontend/digital-library/.env`.

4. **Embedding và worker**: API server không tự chạy worker. Khi bật AI/vector, mở terminal riêng tại project root và chạy `PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker`. Ghi lại provider/model/dimension trong báo cáo kiểm thử.
# AI/vector local

Xem [cấu hình embedding](./cau-hinh-va-bien-moi-truong.md), [khởi động worker](./khoi-chay-he-thong.md) và [xử lý sự cố AI/vector](./xu-ly-su-co-local.md). PostgreSQL local verification vẫn deferred; Neon không thay đổi kiến trúc triển khai.

## Sau khi khởi chạy

- Kiểm tra API tại `http://localhost:8000/docs` và giao diện tại `http://localhost:5173`.
- Nếu cần hiểu luồng dữ liệu, đọc [quy trình hoạt động hệ thống](../03-kien-truc/quy-trinh-hoat-dong-he-thong.md).
- Nếu cần nghiệm thu, chuyển sang [kịch bản kiểm thử](../06-kiem-thu-va-han-che/kich-ban-kiem-thu.md); không dùng tài liệu triển khai cũ trong archive làm lệnh mặc định.

---
title: Khởi Chạy Toàn Bộ Hệ Thống Localhost
sidebar_label: 🚀 Khởi chạy hệ thống
sidebar_position: 3
---

# 🚀 KHỞI CHẠY TOÀN BỘ HỆ THỐNG LOCALHOST (STEP-BY-STEP)

Mở mỗi terminal tại thư mục gốc chứa `alembic.ini`. API trả lời truy vấn, còn worker lập chỉ mục cho tài liệu mới hoặc thay đổi. Khi worker dừng, vector đã có vẫn tra cứu được nếu phiên bản nội dung và model khớp và có vector truy vấn. Nếu dịch vụ embedding gặp lỗi, tìm kết hợp có thể dùng các trường từ khoá đã chọn. Chỉ chọn ngữ nghĩa thì không tự chuyển sang trường khác.

---

## Bước 1: Tạo Cơ Sở Dữ Liệu PostgreSQL

Mở Terminal và tạo CSDL mới có tên `elibrary_db`:

```bash
# Cách 1: Sử dụng tiện ích dòng lệnh PostgreSQL
createdb -U postgres elibrary_db

# Cách 2: Truy cập psql để tạo CSDL
psql -U postgres -c "CREATE DATABASE elibrary_db ENCODING 'UTF8';"
```

---

## Bước 2: Thiết Lập & Khởi Động Backend (FastAPI)

1. Mở cửa sổ Terminal thứ nhất và di chuyển vào thư mục dự án:
   ```bash
   cd "$(git rev-parse --show-toplevel)"
   ```

2. Tạo và kích hoạt môi trường ảo Python (Virtual Environment):
   ```bash
   # Tạo môi trường ảo
   python3 -m venv .venv

   # Kích hoạt môi trường ảo:
   # Trên macOS / Linux:
   source .venv/bin/activate
   # Trên Windows PowerShell:
   # .\.venv\Scripts\Activate.ps1
   ```

3. Cài đặt các thư viện phụ thuộc:
   ```bash
   pip install --upgrade pip
   pip install -r backend/requirements.txt
   ```

4. Nếu đã có `.env`, chỉ bổ sung các biến thiếu. Với dự án mới, tạo tệp cấu hình môi trường `.env` tại thư mục gốc dự án (backend đọc đúng
   tệp này qua `ROOT_DIR`):
   ```bash
   cat << 'EOF' > .env
   # Kết nối CSDL PostgreSQL qua asyncpg
   DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/elibrary_db

   # Khóa bí mật ký JWT
   SECRET_KEY=local_development_super_secret_key_change_me_in_production_123456
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=1440

   # Chế độ lưu trữ tệp tin Cục Bộ
   STORAGE_BACKEND=local
   STORAGE_QUOTA_BYTES=16106127360

   # Cho phép kết nối từ Frontend Vite
   CORS_ORIGINS=["http://localhost:5173", "http://127.0.0.1:5173"]

   # API embedding tương thích OpenAI; để trống nếu chỉ dùng FTS
   EMBEDDING_BASE_URL=https://provider.example/v1
   EMBEDDING_API_KEY=
   EMBEDDING_MODEL=
   # Phải đúng bằng số chiều provider thực sự trả về
   EMBEDDING_DIMENSIONS=0
   EMBEDDING_BATCH_SIZE=8
   EOF
   ```

   > [!NOTE]
   > Cấu hình trên chỉ dùng local. Không cần khai báo `MINIO_*`/`BUCKET_NAME`; phần Cloudflare R2 trong tài liệu chỉ là minh hoạ cho phương án triển khai thực tế sau này khi dùng thêm một server lưu trữ backup.

5. Đảm bảo máy chủ PostgreSQL đã cài pgvector và tài khoản có quyền tạo extension. Chạy di chuyển lược đồ CSDL bằng Alembic:
   ```bash
   # Tạo kho đoạn nội dung và bật extension pgvector cho Phase 2
   alembic upgrade head
   ```

   > **Đã xác minh (25/11/2026):** `upgrade head` chạy được từ database hoàn toàn trống, không cần `create_all` hay `stamp` thủ công. Có thể tự kiểm tra trên DB disposable riêng bằng lệnh dưới đây (chỉ chạy khi biến môi trường trỏ tới DB local/disposable, không dùng DB production):
   >
   > ```bash
   > CLEAN_CHAIN_DATABASE_URL=<url DB trống> .venv/bin/python -m pytest backend/tests/test_migration_clean_chain.py -q
   > ```
   >
   > Xem chi tiết tại [Lịch sử Migration Alembic](../04-co-so-du-lieu/alembic-va-tien-hoa-schema.md).

6. Khởi động máy chủ Backend API:
   ```bash
   PYTHONPATH=backend .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   > 🌐 Kiểm tra API hoạt động tại: `http://localhost:8000/docs` (Swagger UI).

## Bước 3: Khởi động index worker (terminal riêng)

Từ project root, chạy worker liên tục:

```bash
cd "$(git rev-parse --show-toplevel)"
PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker
```

Kiểm tra một tài liệu riêng trước khi xử lý backlog:

```bash
PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker --once --document-id <DOCUMENT_ID>
```

Log thành công cần có `embedding_done` và `outcome=ready_or_empty`. Khi provider trả `429`, chờ theo `Retry-After`; không khởi động nhiều worker đồng thời để né quota.

---

## Bước 4: Thiết Lập & Khởi Động Frontend (React Vite)

1. Mở cửa sổ Terminal thứ hai và di chuyển vào thư mục Frontend:
   ```bash
   cd frontend/digital-library
   ```

2. Cài đặt các gói phụ thuộc:
   ```bash
   npm install
   ```

3. Tạo tệp cấu hình môi trường `frontend/digital-library/.env`:
   ```bash
   cat << 'EOF' > .env
   # Địa chỉ máy chủ Backend API
   VITE_API_URL=http://localhost:8000
   EOF
   ```

4. Khởi chạy máy chủ giao diện người dùng:
   ```bash
   npm run dev
   ```
   > 💻 Truy cập ứng dụng tại: `http://localhost:5173`

---

## Bước 5: Kiểm Tra Toàn Diện Hệ Thống (Health Check)

1. Mở trình duyệt web tại `http://localhost:5173`.
2. Đăng ký tài khoản người dùng mới (ví dụ: `demo_user` / mật khẩu `Password123!`).
3. Đăng nhập và thử tải lên một tệp tin PDF bất kỳ vào **Kho cá nhân**.
4. Kiểm tra thư mục vật lý `storage/` ở thư mục gốc dự án trên máy tính để thấy tệp tin đã được lưu trữ an toàn.
5. Mở trang chi tiết tài liệu và kiểm tra trạng thái lập chỉ mục chuyển sang **Đã lập chỉ mục**.

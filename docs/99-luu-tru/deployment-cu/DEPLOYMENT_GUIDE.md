---
id: DEPLOYMENT_GUIDE
title: Hướng Dẫn Triển Khai Thực Tế (Minh Hoạ — Lịch Sử)
sidebar_position: 2
---

> [!WARNING] TÀI LIỆU LƯU TRỮ LỊCH SỬ
> Tài liệu này mô tả hạ tầng thử nghiệm điện toán đám mây trước đây (Neon Database, Vercel); riêng phần Cloudflare R2 là **minh hoạ cho phương án triển khai thực tế sau này với một server lưu trữ backup** (object storage tương thích S3).
> **Không phản ánh hiện trạng vận hành chính thức của hệ thống.** Hiện trạng đồ án hoạt động 100% trên môi trường Cục bộ (Localhost), lưu trữ tệp local hoàn toàn (`STORAGE_BACKEND=local`), không cấu hình Cloudflare R2.
> Vui lòng tham khảo: [Hướng dẫn Localhost](../../02-huong-dan-local/README.md) và [Kiến trúc lưu trữ](../../03-kien-truc/he-thong-luu-tru-tap-tin.md).

---


# 🚀 Hướng Dẫn Minh Hoạ Triển Khai Thực Tế Sau Này (Production Deployment Guide — Hồ sơ lịch sử)

Tài liệu này ghi lại quy trình từng bước trong hồ sơ lịch sử/minh hoạ cho phương án triển khai thực tế sau này với một **server lưu trữ backup tương thích S3** (ví dụ Cloudflare R2), bao gồm FastAPI Backend, React Frontend SPA, PostgreSQL Serverless, kho lưu trữ backup và Website tài liệu GitHub Pages. Hiện tại đồ án chạy 100% cục bộ và lưu trữ local, không cấu hình Cloudflare R2.

---

## 🗺️ Kiến Trúc Hạ Tầng Triển Khai Thực Tế

```mermaid
graph TB
    subgraph Users["Người Dùng Trực Tuyến"]
        Browser["Trình Duyệt Web (Client)"]
    end

    subgraph CDN["Cloudflare Edge Network"]
        CF_DNS["Cloudflare DNS & SSL"]
        CF_R2["Cloudflare R2 Bucket (Storage CDN)<br/>Tải file 0đ Egress"]
        CF_Pages["Cloudflare Pages / Vercel<br/>(Hosting Frontend SPA React 19)"]
    end

    subgraph AppServer["Máy Chủ Ứng Dụng (VPS / Cloud Server)"]
        Nginx["Nginx Reverse Proxy (Port 80/443)<br/>SSL Termination · Rate Limiting"]
        Gunicorn["Gunicorn Process Manager"]
        UvicornWorkers["Uvicorn Workers (uvloop)<br/>FastAPI Stateless Backend :8000"]

        Nginx --> Gunicorn --> UvicornWorkers
    end

    subgraph CloudDB["Dữ Liệu Đám Mây (Managed Database)"]
        PostgresDB[("Neon / AWS RDS PostgreSQL 15<br/>Connection Pooling · SSL Enforced")]
    end

    Browser -- "1. Truy cập Web SPA" --> CF_Pages
    Browser -- "2. Gọi API HTTPS" --> CF_DNS --> Nginx
    Browser == "3. Tải trực tiếp tài liệu từ CDN" ==> CF_R2
    UvicornWorkers -- "4. Truy vấn CSDL bất đồng bộ" --> PostgresDB
    UvicornWorkers -- "5. Upload file qua S3 API" --> CF_R2
```

---

## 1. Triển Khai Cơ Sở Dữ Liệu PostgreSQL Đám Mây (Neon / RDS)

1. **Khởi tạo Database:** Tạo cơ sở dữ liệu PostgreSQL (phiên bản 15+) trên dịch vụ quản lý như **Neon Tech** hoặc **AWS RDS**.
2. **Kích hoạt phần mở rộng bắt buộc:**
   ```sql
   CREATE EXTENSION IF NOT EXISTS pg_trgm;
   CREATE EXTENSION IF NOT EXISTS unaccent;
   ```
3. **Thực thi bản di chuyển lược đồ (Alembic Migrations):**
   Từ máy tính quản trị viên hoặc trong bước build container:
   ```bash
   export DATABASE_URL="postgresql+asyncpg://<USER>:<PASS>@<HOST>/<DB>?sslmode=require"
   alembic upgrade head
   python backend/apply_fts.py
   ```

---

## 2. Cấu Hình Hạ Tầng Lưu Trữ Cloudflare R2

1. **Tạo Bucket:** Đăng nhập Cloudflare Dashboard $\rightarrow$ **R2** $\rightarrow$ **Create Bucket** đặt tên `elibrary-bucket`.
2. **Cấu hình Public Access:** Bật tính năng **Public URL** (hoặc gán Custom Domain) để Client có thể tải tệp trực tiếp.
3. **Thiết lập CORS Policy:** Cho phép tên miền Frontend gửi yêu cầu tải dữ liệu nhị phân:
   ```json
   [
     {
       "AllowedOrigins": ["https://your-domain.edu.vn", "https://*.pages.dev"],
       "AllowedMethods": ["GET", "HEAD"],
       "AllowedHeaders": ["*"],
       "MaxAgeSeconds": 86400
     }
   ]
   ```
4. **Tạo R2 API Tokens:** Tạo cặp khóa `R2_ACCESS_KEY_ID` và `R2_SECRET_ACCESS_KEY` với quyền *Object Read & Write*.

---

## 3. Triển Khai Máy Chủ Backend FastAPI (Docker / Systemd)

### Cách 1: Triển khai bằng Docker Compose (Khuyến nghị)
Tạo file `docker-compose.prod.yml`:
```yaml
version: '3.8'

services:
  backend:
    build:
      context: .
      dockerfile: backend/Dockerfile
    restart: always
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - SECRET_KEY=${SECRET_KEY}
      - STORAGE_BACKEND=r2
      - MINIO_ENDPOINT=${MINIO_ENDPOINT}
      - MINIO_ACCESS_KEY=${MINIO_ACCESS_KEY}
      - MINIO_SECRET_KEY=${MINIO_SECRET_KEY}
      - MINIO_PUBLIC_URL=${MINIO_PUBLIC_URL}
      - BUCKET_NAME=elibrary-bucket
    ports:
      - "8000:8000"
    command: >
      sh -c "alembic upgrade head && gunicorn backend.app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000 --access-logfile -"
```

### Cách 2: Triển khai trực tiếp qua Systemd Service (Linux Server)
Tạo file `/etc/systemd/system/elibrary-backend.service`:
```ini
[Unit]
Description=Digital Library FastAPI Backend
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/Foundation-Project
EnvironmentFile=/var/www/Foundation-Project/.env
# Chạy migration đồng bộ schema trước khi worker khởi động
ExecStartPre=/var/www/Foundation-Project/.venv/bin/alembic upgrade head
ExecStart=/var/www/Foundation-Project/.venv/bin/gunicorn backend.app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 127.0.0.1:8000

[Install]
WantedBy=multi-user.target
```
Kích hoạt dịch vụ:
```bash
sudo systemctl daemon-reload
sudo systemctl enable elibrary-backend
sudo systemctl start elibrary-backend
```

---

## 4. Triển Khai Frontend Client (React 19 Vite SPA)

### Bước 1: Biên dịch mã nguồn Frontend
```bash
cd frontend/digital-library
# Cấu hình URL Backend chính thức
export VITE_API_URL="https://api.your-domain.edu.vn"
npm run build
```
*Kết quả xuất bản nằm trong thư mục `frontend/digital-library/dist/`.*

### Bước 2: Cấu hình Nginx Reverse Proxy & Phục Vụ Tệp Tĩnh
Tạo file `/etc/nginx/sites-available/elibrary.conf`:
```nginx
server {
    listen 80;
    server_name your-domain.edu.vn;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.edu.vn;

    ssl_certificate /etc/letsencrypt/live/your-domain.edu.vn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.edu.vn/privkey.pem;

    # Phục vụ Frontend React SPA
    root /var/www/Foundation-Project/frontend/digital-library/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    # Chuyển tiếp yêu cầu API sang Backend FastAPI
    location /api/ {
        rewrite ^/api/(.*) /$1 break;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## 5. Triển Khai Website Tài Liệu Docusaurus Lên GitHub Pages

Quy trình xuất bản website tài liệu được tự động hóa hoàn toàn bằng **GitHub Actions**:
1. Workflow [.github/workflows/deploy-docs.yml](../../../.github/workflows/deploy-docs.yml) tự động kích hoạt khi có commit đẩy vào nhánh `main`.
2. Pipeline thực thi:
   ```bash
   cd docs-site
   npm ci
   npm run build
   ```
3. Action `peaceiris/actions-gh-pages@v4` tự động đẩy thư mục build lên nhánh `gh-pages`.
4. Trang web tài liệu được cập nhật tức thì tại:  
   👉 **`https://Nguyen06-CSE.github.io/Foundation-Project/`**

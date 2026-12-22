---
title: Lưu Trữ — Tài Liệu Triển Khai Cloud Cũ
sidebar_label: 📦 Deployment Cũ (Archive)
---

# ⚠️ TÀI LIỆU LƯU TRỮ LỊCH SỬ — MINH HOẠ TRIỂN KHAI VỚI SERVER LƯU TRỮ BACKUP

> **LƯU Ý QUAN TRỌNG:**  
> Toàn bộ tài liệu trong thư mục này là **tài liệu lưu trữ lịch sử**. Phần Cloudflare R2 được dùng làm **minh hoạ cho phương án triển khai thực tế sau này với một server lưu trữ backup** (object storage tương thích S3); các thành phần cloud khác (Neon Database, Vercel, Supabase) là hạ tầng thử nghiệm lịch sử.
> **Không phản ánh hiện trạng vận hành chính thức của đồ án.**  
> Hiện trạng sản phẩm được thiết kế và vận hành theo mô hình **100% Cục bộ (Localhost)** — lưu trữ tệp dùng local hoàn toàn (`STORAGE_BACKEND=local`), không cấu hình Cloudflare R2 — phục vụ báo cáo và bảo vệ đồ án.
> Vui lòng tham khảo tài liệu chính thức tại:
> - [Hướng dẫn khởi chạy Local](../../02-huong-dan-local/README.md)
> - [Kiến trúc lưu trữ tập tin cục bộ](../../03-kien-truc/he-thong-luu-tru-tap-tin.md)

---

### Danh mục tài liệu lưu trữ:
- `DEPLOYMENT_GUIDE.md`: Hướng dẫn triển khai cloud trước đây
- `ENVIRONMENT_CONFIGURATION.md`: Cấu hình môi trường cloud
- `ENV_VARIABLES.md`: Danh sách biến môi trường cloud cũ
- `RELEASE_AND_ROLLBACK.md`: Quy trình release & rollback cũ
- `STORAGE_R2.md`: Minh hoạ cấu hình server lưu trữ backup tương thích S3 (ví dụ Cloudflare R2) cho triển khai thực tế sau này
- `TROUBLESHOOTING.md`: Khắc phục sự cố môi trường cloud cũ
- `BUG_FIX_REPORT.md`: Báo cáo sửa lỗi môi trường cloud cũ

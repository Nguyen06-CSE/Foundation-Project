---
title: Kiến Trúc Dữ Liệu & Cơ Sở Dữ Liệu PostgreSQL
sidebar_label: 🗄️ Tổng quan CSDL
sidebar_position: 1
---

# 🗄️ KIẾN TRÚC DỮ LIỆU & CƠ SỞ DỮ LIỆU — FOUNDATION PROJECT

[Quản lý phiên bản tệp cá nhân](./phien-ban-tai-lieu.md)

Chào mừng bạn đến với khu vực tài liệu cơ sở dữ liệu chuyên sâu của **Foundation Project**. Hệ thống sử dụng hệ quản trị cơ sở dữ liệu quan hệ **PostgreSQL 15+** kết hợp với kiến trúc bất đồng bộ **SQLAlchemy 2.0 (AsyncSession)**, bộ điều khiển cấp thấp hiệu năng cao **asyncpg** và bộ công cụ quản lý phiên bản di chuyển schema **Alembic**.

> **Phạm vi hiện hành:** Các trang trong phân hệ này mô tả schema/migration đang được repository sử dụng. SQL và sơ đồ trong `99-luu-tru` là tài liệu lịch sử để đối chiếu, không phải nguồn chạy migration.

---

## Đọc khi tiếp nhận phần PostgreSQL

1. [Ranh giới xử lý](./phan-chia-backend-postgresql.md) giải thích từ lưu tệp đến xử lý vector, quyền đọc và phạm vi thử RLS.
2. [Thống kê và tương tác](./thong-ke-va-tuong-tac.md) đi từ một lượt xem qua trigger, ràng buộc GiST, công thức tính điểm, bảng tổng hợp và hướng dẫn quay lui.
3. [Thử nghiệm và số liệu gốc](./thu-nghiem-thong-ke.md) phân biệt thử nghiệm ba phương án với phép đo trên bản đã tích hợp.
4. [Kiểm thử PA3 khi xóa tài liệu](./kiem-thu-pa3-xoa-tai-lieu.md) kiểm tra quyền PostgreSQL, bốn khóa ngoại và việc hoàn tác đủ năm phiên bản khi xóa thất bại.

## 1. Nguồn Chuẩn Xác Thực (Single Source of Truth)

Nhằm tránh mọi mâu thuẫn giữa tài liệu mô tả và mã nguồn thực thi thực tế, toàn bộ kiến trúc cơ sở dữ liệu trong đồ án được quy định nguồn chuẩn theo thứ tự ưu tiên:

| Đối tượng kiểm chứng | Vị trí trong Repository | Vai trò & Mức độ ưu tiên |
| :--- | :--- | :--- |
| **SQLAlchemy ORM Models** | `backend/app/models/` | **Ánh xạ ORM**: Định nghĩa cấu trúc bảng, kiểu dữ liệu từng cột, quan hệ khóa ngoại (Relationship) và tính toàn vẹn tầng ứng dụng. |
| **Lịch sử Migration Alembic** | `alembic/versions/` (24 bản migration tuyến tính) | **Nguồn chuẩn tiến hóa schema**: Xác thực lịch sử thay đổi DDL, chỉ mục (Index), ràng buộc duy nhất có điều kiện (Partial Unique Index) và Trigger FTS. Head là `d4e5f6a7b8c9`, đã kiểm tra trên DB tạm. |
| **Tài liệu tham khảo lịch sử** | `99-luu-tru/tai-lieu-ky-thuat-cu/references/sql/` | **Tài liệu tham chiếu cũ**: Dùng để đối chiếu thiết kế ban đầu; tuyệt đối không dùng làm nguồn thực thi tự động. |

> [!IMPORTANT]
> Đối chiếu model với DB trống sau khi chạy Alembic. Một số bảng kỹ thuật được tạo bằng SQL trực tiếp trong migration.

---

## 2. Bản Đồ Tài Liệu Cơ Sở Dữ Liệu

| Tài liệu | Nội dung chi tiết | Đối tượng tham chiếu |
| :--- | :--- | :--- |
| [**Sơ Đồ Thực Thể Quan Hệ (ERD)**](./mo-hinh-thuc-the-erd.md) | Sơ đồ Mermaid ERD trực quan biểu diễn mối quan hệ 1-N, N-N giữa 28 bảng dữ liệu chia theo 6 miền | Giảng viên, Hội đồng, Developers |
| [**Từ Điển Dữ Liệu (Data Dictionary)**](./tu-dien-du-lieu.md) | Bảng mô tả chi tiết 28 bảng, kiểu dữ liệu từng cột, ràng buộc PK/FK, Nullable và chỉ mục | Fullstack Devs, QA, Auditors |
| [**Bản Đồ Lược Đồ CSDL Cho AI & Dev**](./db-schema-map.md) | Mô tả toàn bộ 28 bảng bằng lời: cột, FK, index, catalog trạng thái, quy tắc nghiệp vụ, mẫu query và các bẫy thường gặp | AI Agents, Backend Developers |
| [**Lịch Sử Migration Alembic**](./alembic-va-tien-hoa-schema.md) | Chuỗi 24 bản migration Alembic từ lúc khởi tạo đến hiện tại, cẩm nang lệnh vận hành an toàn | DevOps, SRE, Lead Developers |
| [**Chuyên Đề PostgreSQL Chuyên Sâu**](./postgresql-chuyen-sau.md) | Phân tích sâu về Full-Text Search (tsvector/GIN), Partial Indexes, Connection Pooling asyncpg, ACID và so sánh có cơ sở với MongoDB/MySQL/Elasticsearch | Hội đồng chấm, Phản biện đồ án |

---

## 3. Thống Kê Tổng Quan Về Lược Đồ (Schema Metrics)

- **28 bảng ứng dụng** gồm 24 bảng nghiệp vụ và 4 bảng kỹ thuật phục vụ lập chỉ mục, hạn mức và bộ nhớ đệm. Không tính `alembic_version` và các view.
- **Hệ thống ràng buộc khóa ngoại (Foreign Keys)**: `62` ràng buộc liên kết toàn vẹn dữ liệu (`ON DELETE CASCADE` / `ON DELETE SET NULL`).
- **Chỉ mục chuyên dụng (Specialized Indexes)**:
  - Chỉ mục GIN (`ix_documents_search_vector`) trên cột `search_vector` (`tsvector`) phục vụ Full-Text Search tiếng Việt không dấu.
  - Chỉ mục Partial Unique Index (`uq_document_share_pending`) chống trùng lặp chia sẻ tài liệu đang chờ duyệt.
  - Chỉ mục Partial Index (`ix_documents_source_owner`) tăng tốc tra cứu nguồn gốc tài liệu đã clone mà chưa bị xóa mềm.
  - Chỉ mục B-Tree trên các cột tra cứu tần suất cao: `workspace_id`, `owner_id`, `created_at`, `status`.
## Dữ liệu AI và tìm kiếm

Phần AI dùng `document_index_runs` và `document_chunks`, hai bảng `embedding_quota_windows`, `embedding_query_cache`, pgvector, FTS/unaccent và queue trigger. Xem [ERD](./mo-hinh-thuc-the-erd.md), [từ điển](./tu-dien-du-lieu.md), [migration](./alembic-va-tien-hoa-schema.md) và [PostgreSQL nâng cao](./postgresql-chuyen-sau.md).

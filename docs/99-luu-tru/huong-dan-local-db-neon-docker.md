# Hướng dẫn sao chép Neon PostgreSQL sang Docker trên macOS

Tài liệu này hướng dẫn tạo một PostgreSQL local độc lập để phát triển dự án Foundation từ dữ liệu đang có trên Neon.

Sau bước hoàn tất:

- Neon vẫn giữ dữ liệu production.
- Docker chạy một bản sao logical của database.
- Thay đổi local không tự động đồng bộ về Neon.
- Backend local dùng SQLAlchemy asyncpg thông qua `DATABASE_URL`.
- Dữ liệu và file trong thư mục `storage/` không được sao chép cùng database bởi `pg_dump`.

## 1. Phạm vi sao lưu

Lệnh `pg_dump -Fc` có thể sao lưu schema và dữ liệu trong một database PostgreSQL, gồm:

- Tables, columns, primary keys và foreign keys.
- Indexes, sequences và sequence values.
- Views, functions và triggers.
- Full-text search data.
- Tablespace-independent object definitions.
- Dữ liệu rows.
- Một số extension declarations có trong database.

`pg_dump` không sao lưu đầy đủ:

- PostgreSQL cluster roles và password.
- Chế độ database-wide.
- Grant/Revoke nếu dùng `--no-acl`.
- Nhiều cấu hình cluster khác.
- File vật lý nằm trong `storage/`.
- File hoặc object đang nằm trên server lưu trữ backup (minh hoạ Cloudflare R2 cho phương án triển khai thực tế sau này).

Với môi trường hiện tại, database cần đặt biệt chú ý đến các extension và tính năng PostgreSQL sau:

| Thành phần | Cách được dùng trong dự án |
|---|---|
| `pgvector`/`vector` | Lưu embedding cho chunk tài liệu |
| `unaccent` | Chuẩn hóa tìm kiếm không dấu |
| `pg_trgm` | Tìm kiếm tương tự bằng GIN/trigram |
| `tsvector` | Full-text search |
| GIN/GiST indexes | Tìm kiếm tsvector, trigram và dữ liệu khác |

Các extension trên được gọi trong Alembic migration:

- `unaccent`: `b7c8d9e0f1a2_fix_fts_unaccent_trigger_and_backfill.py`
- `pg_trgm`: `c9d0e1f2a3b4_bridge_live_baseline_before_f844.py`
- `vector`: `f2c3d4e5a6b7_add_pgvector_embeddings.py`

## 2. Yêu cầu

Môi trường đã xác nhận:

- Docker Desktop: 29.5.2.
- Neon PostgreSQL: 18.7.
- Kiến trúc source: `aarch64-unknown-linux-gnu`.
- Công cụ hiện có: `pg_dump` và `pg_restore` 19.0.
- macOS có thể dùng PostgreSQL client 18 hoặc 19 để kết nối PostgreSQL 18.

Khuyến nghị dùng client cùng major 18 để giảm rủi ro tương thích:

```bash
brew install postgresql@18

"$(brew --prefix postgresql@18)/bin/pg_dump" --version
"$(brew --prefix postgresql@18)/bin/pg_restore" --version
```

Nếu PostgreSQL 18 chưa tồn tại trong cổng Homebrew trong tương lai, có thể dùng client 19, nhưng cần kiểm tra đặc biệt phần restore và extension.

## 3. Chuẩn bị thư mục và Docker Compose

Tạo thư mục quản lý database local ngoài source nếu không muốn commit cấu hình local:

```bash
mkdir -p ~/Developer/local-foundation-postgres/backups
cd ~/Developer/local-foundation-postgres
```

Tạo `.env`:

```dotenv
POSTGRES_DB=foundation
POSTGRES_USER=dev_user
POSTGRES_PASSWORD=change_this_password
POSTGRES_PORT=5433
```

Tạo `docker-compose.yml`:

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg18
    container_name: foundation-local-postgres
    restart: unless-stopped

    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      TZ: Asia/Ho_Chi_Minh

    ports:
      - "${POSTGRES_PORT}:5432"

    shm_size: 256mb

    volumes:
      - foundation_postgres_data:/var/lib/postgresql

    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  foundation_postgres_data:
    name: foundation_local_postgres_data
```

PostgreSQL 18 thay đổi đường dẫn dữ liệu mặc định so với image cũ, nên volume được mount tại `/var/lib/postgresql`.

Tạo `.gitignore` nếu thư mục nằm trong repository:

```gitignore
.env
backups/
*.dump
```

Không commit `.env`, connection string Neon hoặc file dump chứa dữ liệu thật.

Khởi động container:

```bash
docker compose up -d
docker compose ps
docker compose logs -f postgres
```

Container phải có trạng thái `healthy` trước khi restore.

## 4. Kiểm tra extension của Neon

Kết nối vào Neon bằng SQL Editor và kiểm tra:

```sql
SELECT extname, extversion
FROM pg_extension
ORDER BY extname;
```

Các extension project cần kiểm tra tối thiểu:

```sql
SELECT extname
FROM pg_extension
WHERE extname IN ('vector', 'unaccent', 'pg_trgm');
```

Nếu Neon dùng extension không nằm trong danh sách trên, kiểm tra extension đó có tồn tại trong image `pgvector/pgvector:pg18` hay không trước khi restore.

## 5. Tạo bản dump từ Neon

Lấy direct connection string từ Neon, không dùng endpoint có `-pooler`.

Direct connection có dạng tương đương:

```text
postgresql://USER:PASSWORD@HOST/DATABASE?sslmode=require
```

Mở thư mục backup:

```bash
cd ~/Developer/local-foundation-postgres
```

Dùng client PostgreSQL 18:

```bash
"$(brew --prefix postgresql@18)/bin/pg_dump" \
  -Fc \
  -v \
  --no-owner \
  --no-acl \
  -d "NEON_DIRECT_CONNECTION_STRING" \
  -f backups/neon-foundation.dump
```

Giải thích lựa chọn:

- `-Fc`: tạo custom archive, hỗ trợ restore có kiểm tra danh sách object.
- `-v`: hiển thị tiến trình.
- `--no-owner`: không yêu cầu các owner role của Neon tồn tại trên local.
- `--no-acl`: không copy role grant/revoke từ Neon.

Kiểm tra bản backup:

```bash
ls -lh backups/neon-foundation.dump

"$(brew --prefix postgresql@18)/bin/pg_restore" \
  -l backups/neon-foundation.dump
```

Danh sách restore nên có các object quan trọng như:

- `SCHEMA`
- `TABLE`
- `TABLE DATA`
- `SEQUENCE SET`
- `CONSTRAINT`
- `INDEX`
- `FK CONSTRAINT`
- `FUNCTION`
- `TRIGGER`

## 6. Restore sang Docker

Database Docker phải là database mới hoặc đã được tạo trống. Không dùng `--clean` cho lần restore đầu.

Nạp biến môi trường:

```bash
set -a
source .env
set +a
```

Restore bằng PostgreSQL 18:

```bash
PGPASSWORD="$POSTGRES_PASSWORD" \
"$(brew --prefix postgresql@18)/bin/pg_restore" \
  -h 127.0.0.1 \
  -p "$POSTGRES_PORT" \
  -U "$POSTGRES_USER" \
  -d "$POSTGRES_DB" \
  --no-owner \
  --no-acl \
  --exit-on-error \
  --verbose \
  backups/neon-foundation.dump
```

`--exit-on-error` dừng restore ngay khi gặp lỗi. Đây là hành vi an toàn cho lần restore đầu.

Sau khi restore, cập nhật thống kê cho planner:

```bash
docker compose exec postgres \
  psql -U dev_user -d foundation -c "ANALYZE;"
```

Nếu cần restore lại vào cùng database sau khi đã từng restore, recreate database (xem mục 12), không dùng `--clean` mù quáng.

## 7. Cấu hình backend dự án

Dự án đọc `DATABASE_URL` từ file `.env` ở thư mục gốc qua `backend/app/core/config.py`.

Trong `.env` local:

```dotenv
DATABASE_URL=postgresql+asyncpg://dev_user:change_this_password@127.0.0.1:5433/foundation
```

**Không dùng `sslmode` trong URL `postgresql+asyncpg://`.** SQLAlchemy asyncpg truyền query string thẳng vào `asyncpg.connect()`, trong khi asyncpg 0.29.0 nhận tham số `ssl`, không nhận `sslmode` → `TypeError: connect() got an unexpected keyword argument 'sslmode'`. Tham số `sslmode` chỉ dùng cho client libpq (`psql`, `pg_dump`, `pg_restore`). Với local thì không cần khai báo TLS; nếu muốn rõ ràng dùng `?ssl=disable` (asyncpg hiểu giá trị này). Nếu cần ép TLS ở production, dùng `?ssl=require`.

Khuyến nghị:

- Neon production dùng URL Neon; nếu muốn bắt buộc TLS với asyncpg dùng `?ssl=require` (không phải `sslmode=require`).
- Local dùng URL `127.0.0.1:5433`, không cần tham số SSL.
- Không commit mật khẩu thật hoặc Neon connection string.
- Không chạy migration test hoặc xóa dữ liệu khi đang để URL Neon.

Sau khi đổi URL, khởi động lại backend vì SQLAlchemy engine được tạo lúc process startup.

## 8. Kiểm tra sau restore

Mở PostgreSQL CLI:

```bash
docker compose exec postgres \
  psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
```

Nếu shell không truyền biến được, thay trực tiếp:

```bash
docker compose exec postgres psql -U dev_user -d foundation
```

Chạy các truy vấn sau.

Lưu ý: `backend/app/main.py` có đoạn fallback DDL nằm trong `try/except Exception: pass` (alter `notifications`, tạo `user_todos`,...). Đoạn này có thể âm thầm đổi schema local lúc startup. Nếu kết quả đối chiếu không khớp Neon, nên tạm disable/log đoạn này trước khi kết luận lỗi restore.

### Phiên bản và extension

```sql
SELECT version();

SELECT extname, extversion
FROM pg_extension
ORDER BY extname;
```

### Số lượng bảng theo schema

```sql
SELECT table_schema, COUNT(*) AS total_tables
FROM information_schema.tables
WHERE table_type = 'BASE TABLE'
  AND table_schema NOT IN ('pg_catalog', 'information_schema')
GROUP BY table_schema
ORDER BY table_schema;
```

### Liệt kê bảng

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_type = 'BASE TABLE'
  AND table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
```

### Ràng buộc foreign key

```sql
SELECT conname, conrelid::regclass AS table_name, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE contype = 'f'
ORDER BY conrelid::regclass::text, conname;
```

### Alembic version

```sql
SELECT * FROM alembic_version;
```

Đối chiếu với `alembic heads` chạy trong repo. Head hiện tại là `f2c3d4e5a6b7` (base `dae4972dff87`). Không dùng head `b3c4d5e6f7a8` trong `docs/04-co-so-du-lieu/alembic-va-tien-hoa-schema.md` vì tài liệu đó đã cũ.

### Trigger và function tìm kiếm

```sql
SELECT tgname, tgrelid::regclass, proname
FROM pg_trigger
JOIN pg_proc ON pg_proc.oid = pg_trigger.tgfoid
WHERE NOT tgisinternal
ORDER BY tgrelid::regclass::text, tgname;
```

Kiểm tra trigger:

```sql
SELECT proname
FROM pg_proc
WHERE proname IN ('update_document_search_vector', 'queue_document_index');
```

### Materialized view

```sql
SELECT matviewname, ispopulated
FROM pg_matviews
WHERE schemaname = 'public'
ORDER BY matviewname;
```

`community_subject_stats` phải tồn tại. Scheduler dùng `REFRESH MATERIALIZED VIEW CONCURRENTLY` và advisory lock, nên index unique trên view cũng phải có:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'community_subject_stats';
```

### Index GIN

```sql
SELECT indexname, tablename, indexdef
FROM pg_indexes
WHERE indexdef ILIKE '%GIN%'
ORDER BY tablename, indexname;
```

### RLS và policy

```sql
SELECT schemaname, tablename, rowsecurity, forcerowsecurity
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY schemaname, tablename;
```

```sql
SELECT schemaname, tablename, policyname, permissive, roles, cmd
FROM pg_policies
ORDER BY schemaname, tablename, policyname;
```

Nếu dự án không có RLS trong database source, truy vấn này trả về danh sách rỗng hoặc chỉ giá trị `false`.

### Sequence

```sql
SELECT sequencename, last_value
FROM pg_sequences
ORDER BY schemaname, sequencename;
```

### Dữ liệu quan trọng

Thay tên bảng tùy schema và bảng thực tế:

```sql
SELECT COUNT(*) AS users_count FROM users;
SELECT COUNT(*) AS documents_count FROM documents;
SELECT COUNT(*) AS document_chunks_count FROM document_chunks;
```

Kết quả cần đối chiếu với một số truy vấn tương tự trên Neon.

## 9. Kiểm tra FTS và pgvector

Kiểm tra dữ liệu `search_vector`:

```sql
SELECT COUNT(*) AS indexed_documents
FROM documents
WHERE search_vector IS NOT NULL;
```

Kiểm tra tìm kiếm không dấu:

```sql
SELECT COUNT(*) AS matched_documents
FROM documents
WHERE search_vector @@ websearch_to_tsquery('simple', unaccent('kien truc'));
```

Lưu ý: số này có thể bằng `0` ngay trên Neon do lỗi đã biết B1 (`tsvector_update` ghi đè vector có title; 0/1.076 document có vector weighted — xem `docs/99-luu-tru/ke-hoach/CSDL/DB_AUDIT_REMEDIATION.md:334-353`). Tiêu chí là **kết quả local khớp Neon**, không phải bắt buộc lớn hơn 0.

Kiểm tra pgvector:

```sql
SELECT COUNT(*) AS chunk_embeddings
FROM document_chunks
WHERE embedding IS NOT NULL;
```

Nếu extension `vector` chưa tồn tại, restore hoặc migration có thể báo lỗi về kiểu `vector`. Container phải được tạo bằng image có pgvector trước khi tạo lại database.

## 10. Chạy Alembic

Trước khi chạy Alembic, đảm bảo URL local đang dùng. Có thể override biến môi trường `DATABASE_URL` vì pydantic-settings ưu tiên env var hơn file `.env` — cách này giúp giữ nguyên `.env` production:

```bash
DATABASE_URL='postgresql+asyncpg://dev_user:<pass>@127.0.0.1:5433/foundation' \
  alembic current
```

Kiểm tra đầu migration:

```bash
cd /Users/caotiendattx/Developer/Foundation-Project
alembic current
alembic heads      # f2c3d4e5a6b7
alembic history
```

**Không chạy `alembic upgrade head` tự động** sau khi restore. Bản dump đã mang theo `alembic_version`, nhưng repo đang có nợ migration P0: `docs/99-luu-tru/ke-hoach/CSDL/DB_AUDIT_REMEDIATION.md:357-371` ghi rõ upgrade fail tại `create_table('user_todos')`, migration chỉ tạo 19/26 bảng và thiếu 10 cột của `documents`. Một số migration còn hardcode ID live (`d9e0f1a2b3c4`, `f1a2b3c4d5e6`, `a2b3c4d5e6f7`).

Hành vi đúng:

1. Kiểm tra `alembic_version` trên Neon bằng SQL Editor.
2. Kiểm tra `alembic_version` sau restore — phải giống Neon.
3. Nếu khác `alembic heads`: **dừng lại**, đối chiếu và xử lý nợ M0.4 trước; không upgrade bừa.
4. Dùng URL local trong mọi lệnh kiểm tra.
5. Không dùng `backend/entrypoint.sh` để chạy backend local bản restore, vì entrypoint này tự `alembic upgrade head` (`backend/entrypoint.sh:6`).

Nếu cần xác nhận model và schema:

```bash
alembic check
```

`alembic check` chỉ kiểm tra chênh lệch metadata; không thay database. Với schema live đang lệch migration, lệnh có thể báo diff — chỉ đọc kết quả, không tự động sửa schema.

## 11. Sao lưu và reset

Lưu database local:

```bash
docker compose exec -T postgres \
  pg_dump -Fc -U dev_user -d foundation \
  -f /tmp/foundation-local.dump
```

Copy dump ra máy host:

```bash
docker cp foundation-local-postgres:/tmp/foundation-local.dump \
  ~/Developer/local-foundation-postgres/backups/
```

Dừng database:

```bash
docker compose stop
```

Khởi động lại database:

```bash
docker compose start
```

Xóa container nhưng giữ dữ liệu:

```bash
docker compose down
docker compose up -d
```

Xóa cả volume local và dữ liệu:

```bash
docker compose down -v
```

Chỉ chạy lệnh trên khi bạn xác nhận có backup và chấp nhận mất database local.

## 12. Đồng bộ dữ liệu định kỳ

Khi cần lấy lại dữ liệu mới từ Neon:

1. Dừng backend local **và** index worker (`python -m app.services.index_worker`) — worker là tiến trình riêng dùng chung `DATABASE_URL`.
2. Dump Neon ra file mới.
3. Recreate database local, giữ nguyên container/volume:

   ```bash
   docker compose exec postgres dropdb -U dev_user --if-exists foundation
   docker compose exec postgres createdb -U dev_user foundation
   ```

   Hoặc nếu muốn xóa cả dữ liệu cũ: `docker compose down -v` rồi `docker compose up -d`. Chạy `down -v` mà không `up` lại sẽ không có database để restore.
4. Restore như mục 6, rồi chạy `ANALYZE;`.
5. Kiểm tra extension, trigger, materialized view và migration.
6. Kiểm tra `alembic_version` so với Neon.
7. Chạy test liên quan database — nhưng **không** trỏ `TEST_DATABASE_URL` / `CLEAN_CHAIN_DATABASE_URL` vào snapshot này (`backend/tests/conftest.py:19-24`, `backend/tests/test_migration_clean_chain.py:35-58`).
8. Khởi động lại backend và index worker.

Không xóa dump Neon sau restore nếu chưa xác minh dữ liệu local bằng truy vấn so sánh.

## 13. Storage dữ liệu file

Database không lưu nội dung PDF hoặc file markdown hoàn chỉnh trong mọi trường hợp. Cần kiểm tra riêng:

- `STORAGE_BACKEND=local` (hiện hành) thì thư mục `storage/` và đường dẫn file trong database phải tồn tại cùng máy.
- `STORAGE_BACKEND=r2` (minh hoạ cho phương án triển khai thực tế sau này với server lưu trữ backup) thì file trên R2 không được đưa xuống chỉ bằng database dump.
- Nếu đổi `STORAGE_BACKEND`, không dùng đồng thời production và local storage.

Tài liệu cấu hình storage cũ có thể tham khảo trong `docs/99-luu-tru/deployment-cu/`.

## 14. Các lỗi thường gặp

### Extension `vector` không tồn tại

Nguyên nhân:

- Container dùng `postgres:<major>` thay vì image pgvector.
- Database chưa chạy migration.
- Restore extension declaration không được kích hoạt.

Cách xử lý:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Nếu PostgreSQL báo image không hỗ trợ, recreate container bằng `pgvector/pgvector:pg18`.

### `role "..." does not exist`

Nguyên nhân: dump restore owner hoặc ACL từ Neon.

Cách xử lý:

- Bắt buộc dùng `--no-owner --no-acl`.
- Nếu role là role nghiệp vụ bắt buộc, tạo role tương ứng sau khi restore.
- Sau đó cấp lại Grant/Revoke bằng SQL quản trị local.

### Restore lỗi kiểu dữ liệu hoặc extension

Kiểm tra:

```bash
"$(brew --prefix postgresql@18)/bin/pg_restore" \
  --list backups/neon-foundation.dump
```

Sau đó kiểm tra:

- Major PostgreSQL source và destination.
- Extension source/destination.
- Order object trong custom dump.
- Log dòng đầu tiên xuất hiện lỗi.

Không xóa backup trước khi xác định nguyên nhân.

### `TypeError: connect() got an unexpected keyword argument 'sslmode'`

Nguyên nhân: URL `postgresql+asyncpg://` có `?sslmode=...`. SQLAlchemy asyncpg truyền query string thành connect arg, nhưng asyncpg 0.29.0 chỉ nhận `ssl`.

Cách xử lý: bỏ query param SSL trong URL local. Nếu cần khai báo rõ dùng `?ssl=disable` (hoặc `connect_args={"ssl": False}` trong `backend/app/core/database.py`). Client libpq như `psql`/`pg_dump` thì vẫn dùng `sslmode`.

### Application vẫn kết nối Neon

Kiểm tra process environment và file `.env`:

```bash
grep -n '^DATABASE_URL=' .env
```

Kiểm tra URL đang có `127.0.0.1:5433` và không trùng hostname Neon.

### Restore thành công nhưng app lỗi role hoặc permission

Database đã có object, nhưng `--no-acl` không cấp quyền:

```sql
GRANT USAGE ON SCHEMA public TO dev_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO dev_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO dev_user;
```

Nếu database owner là `dev_user`, các grant trên thường không cần thiết, nhưng vẫn cần kiểm tra nếu user chạy app khác owner.

## 15. Checklist hoàn thành

- Docker container chạy và trạng thái `healthy`.
- Database local dùng PostgreSQL 18.
- Image local hỗ trợ pgvector.
- Neon được kết nối bằng direct connection.
- Backup custom dump được đọc bằng `pg_restore -l`.
- Restore hoàn tất bằng `--exit-on-error`.
- Số bảng local khớp Neon.
- Foreign keys, indexes và sequences tồn tại.
- `alembic_version` khớp migration thực tế.
- Extension `vector`, `unaccent`, `pg_trgm` tồn tại.
- Trigger FTS hoạt động.
- Tìm kiếm không dấu hoạt động.
- pgvector được kích hoạt nếu chức năng embedding được sử dụng.
- Số dòng bảng quan trọng đã được đối chiếu.
- `.env` local trỏ đúng `127.0.0.1:5433`.
- Backend local đã khởi động lại sau khi đổi environment.
- Storage file đã được sao chép hoặc trỏ đến storage local phù hợp.
- URL local không chứa `sslmode`.
- `community_subject_stats` và trigger `queue_document_index` tồn tại.
- Không chạy `alembic upgrade head` tự động; đã đối chiếu `alembic_version` với Neon.
- Backend local không dùng `backend/entrypoint.sh` (tránh tự upgrade).
- Không commit `.env` hoặc file backup dữ liệu thật.

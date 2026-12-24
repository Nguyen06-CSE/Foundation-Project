# Nhật ký lỗi và bản sửa — AI Vector / Embedding

Tài liệu này ghi lại các lỗi phát sinh trong quá trình triển khai, nguyên nhân, cách sửa và trạng thái kiểm chứng.

- **Kế hoạch gốc:** [ke-hoach-vuot-block.md](./ke-hoach-vuot-block.md) (mục 0–9, Phụ lục B/C)
- **Hướng dẫn vận hành:** [huong-dan-van-hanh-AI-vector.md](./huong-dan-van-hanh-AI-vector.md)
- **Phạm vi:** chỉ các thay đổi liên quan đến rate-limit / embedding / lease / cache. Các file khác đang sửa trong working tree (nhóm, thùng rác, frontend) **không** thuộc phạm vi tài liệu này và không bị chỉnh sửa ở đây.

---

## 1. Tóm tắt nhanh

| ID | Triệu chứng | Nguyên nhân | Cách sửa | Trạng thái |
|---|---|---|---|---|
| E1 | `GET /documents/` trả 500 | Query sort dùng cột `created_at` không tồn tại | Đổi sang sort theo `id` | Đã sửa, HTTP 200 / `total=19` |
| E2 | Run embedding mới bị `failed` ngay, `ConfigError` | Bật RPM/TPM/RPD nhưng `GEMINI_PROJECT_ID` để trống | Điền `gen-lang-client-0143621441`; khôi phục run 1123 về `pending` | Đã sửa |
| E3 | Chạy worker liên tục nhưng terminal "không thấy gì" | Log ra `stderr`; chế độ liên tục chỉ log 1 dòng lúc start | Thêm `event=worker_idle` mỗi 60s | Đã sửa |
| E4 | Run `1125` bị hủy, tạo run `1126` | Trigger `queue_document_index` thấy `documents` bị update lúc đang index | Đây là thiết kế có chủ đích; worker dừng ghi là đúng | Đã xác nhận, không đổi code |
| E5 | **Batch ≥2 chunk trả 200 nhưng `lease_lost`, vector không được lưu** | asyncpg trả `rowcount=-1` cho `executemany`; code nhầm thành ghi thất bại | Verify bằng `SELECT count(...)`; thêm guard số vector; thêm test regression | **Đã sửa** |
| E6 | 1 test thất bại sau khi bật quota thật | Test dùng fallback project giả định quota đang tắt | Patch limits về 0 trong test | Đã sửa |
| E7 | `.venv/bin/alembic` báo `bad interpreter` | Đường dẫn interpreter cũ trong shebang | Dùng `.venv/bin/python -m alembic` | Ghi chú vận hành |

---

## 2. Chi tiết từng lỗi

### E1 — `GET /documents/` 500

- **Triệu chứng:** endpoint danh sách tài liệu lỗi 500.
- **Nguyên nhân:** câu query sắp xếp dùng `created_at`, trong khi bảng `documents` không có cột này.
- **Sửa:** đổi sang `id`.
- **Kiểm chứng:** `GET /documents/` → 200, `total=19`; contract test liên quan passed.

### E2 — Thiếu `GEMINI_PROJECT_ID` khi đã bật quota

- **Triệu chứng (log thực tế):**

```text
run=1123 event=embedding_start batch=1 chunks=1 est_tokens=3
run=1123 status=failed
last_error = ConfigError: GEMINI_PROJECT_ID bắt buộc khi bật quota limiter
```

- **Nguyên nhân:** `quota_scope()` trong [`embedding_rate_limit.py`](../../../../backend/app/services/embedding_rate_limit.py) từ chối scope rỗng khi `EMBEDDING_RPM_LIMIT / TPM / RPD` khác 0. Mục đích: tránh gộp nhầm quota giữa các project.
- **Sửa:** người dùng điền vào `.env`:

```env
GEMINI_PROJECT_ID=gen-lang-client-0143621441
```

- **Xử lý dữ liệu:** run `1123` bị mình reproduce vô tình chuyển sang `failed` đã được khôi phục về `pending`, `attempts=0`, `last_error=NULL`. Không xoá run, không xoá chunk.
- **Cấu hình quota hiện tại** (từ AI Studio: 100 RPM / 30K TPM / 1K RPD):

```env
EMBEDDING_RPM_LIMIT=100     # limiter tự nhân 0.85 → 85 RPM hiệu dụng
EMBEDDING_TPM_LIMIT=30000   # limiter tự nhân 0.85 → 25.500 TPM hiệu dụng
EMBEDDING_RPD_LIMIT=850     # RPD KHÔNG nhân self → tự tính 1000 × 0.85
```

> Lưu ý: AI Studio báo mức cao nhất 28 ngày là `996/1K RPD` và có thông báo "đạt giới hạn dữ liệu" (giới hạn gói cước, không phải RPM/TPM/RPD). Client limiter không giải quyết được giới hạn gói cước; cần nâng cấp hoặc đợi reset.

### E3 — Worker chạy nhưng tưởng như treo

- **Triệu chứng:** terminal chỉ hiện `event=worker_started`, sau đó im lặng rất lâu.
- **Nguyên nhân:**
  1. `logging.basicConfig()` ghi ra **`stderr`**.
  2. Vòng lặp ở `run()` chỉ log khi có việc hoặc khi `--once`; khi rảnh thì `sleep(2)` không log.
- **Sửa** trong [`index_worker.py`](../../../../backend/app/services/index_worker.py):

```text
event=worker_idle document_id=None   # mỗi 60 giây
```

- **Ghi chú vận hành:** nếu redirect log ra file, dùng `2>&1`.

### E4 — Trigger obsolete run đang xử lý

- **Log thực tế:**

```text
run=1125 event=collected chunks=8
event=lease_lost run=1125 owner=cc35966b...
run=1126 event=start owner=c6da7f16...
```

- **DB xác nhận:** `1125 = obsolete`, `1126 = processing`.
- **Nguyên nhân:** trigger `queue_document_index` trên `documents` kích hoạt khi `checksum / content / markdown_path / file_path` thay đổi; nó chủ động đánh dấu mọi run chưa obsolete thành `obsolete` rồi INSERT run mới. Có thao tác cập nhật document 1113 trong lúc worker đang chạy.
- **Kết luận:** hành vi đúng thiết kế trong kế hoạch (mọi ghi phải bị guard lease chặn). Worker dừng ngay là đúng; không sửa trigger.

### E5 — Lỗi nghiêm trọng: `rowcount=-1` gây mất vector (đã sửa)

- **Triệu chứng:** API trả `200 OK`, gateway log `outcome=ok`, nhưng ngay sau đó `event=lease_lost` và **không có** `event=embedding_done`. Chunk vẫn `embedding IS NULL` (run `1128`: 17/17 chunk missing).

```text
15:56:30,855 INFO  app.services.embedding_gateway ... http_status=200 outcome=ok
15:56:30,904 WARNING __main__ event=lease_lost run=1128 owner=43fd04dc...
```

- **Nguyên nhân:** `_store_vectors()` thực hiện:

```python
result = await db.execute(UPDATE ... , [params, params, ...])  # executemany
if result.rowcount != len(batch):
    raise LeaseLost()
```

  Với asyncpg, `rowcount` cho `executemany` là `-1` khi số param set > 1. Vì vậy `-1 != 8` → tự ném `LeaseLost` dù DB đã nhận lệnh ghi. Với batch 1 chunk (run `1124`) `rowcount=1` nên publish thành công — đó là lý do lỗi chỉ xuất hiện ở batch nhiều chunk.

- **Kiểm chứng trực tiếp DB** (transaction đã rollback):

```text
executemany 8 param set → rowcount = -1
executemany 1 param set → rowcount = 1
```

- **Sửa** trong `_store_vectors()`:
  1. Kiểm tra `len(vectors) == len(batch)`, nếu lệch → `EmbeddingResponseError`.
  2. Bỏ phụ thuộc vào `rowcount`; sau `UPDATE` dùng:

```sql
SELECT count(*) FROM document_chunks
WHERE run_id=:id AND id = ANY(CAST(:ids AS bigint[]))
  AND embedding IS NOT NULL
```

  3. So sánh count với `len(batch)`; mới ném `LeaseLost` nếu không khớp.

- **Regression test:** `test_step_commits_multi_chunk_batch_with_rowcount_minus_one` trong [`test_document_indexing.py`](../../../../backend/tests/test_document_indexing.py) giả lập `rowcount=-1` với batch 2 chunk; kỳ vọng vector được commit và `SET is_active=true` được thực thi.
- **Bổ sung quan sát:** khi guard lease từ chối, giờ log thêm:

```text
event=lease_guard_failed run=... owner=... state={status, lease_owner, lease_live}
```

  (Lần trước log này không xuất hiện vì lỗi nằm ở `rowcount`, không phải guard.)

### E6 — Test phụ thuộc vào `.env` thật

- **Triệu chứng:** `test_quota_scope_never_uses_url_or_key` thất bại sau khi điền quota thật vào `.env`.
- **Nguyên nhân:** test kỳ vọng `quota_scope("", model) == "default|model"`, nhưng với limits > 0, code đúng luật phải ném `EmbeddingConfigurationError`.
- **Sửa:** thêm `_configure(monkeypatch, rpm=0, tpm=0, rpd=0)` ngay đầu test để test độc lập môi trường.

### E7 — Alembic CLI

- `.venv/bin/alembic` có shebang trỏ tới đường dẫn Python cũ (`.../Do_An_Co_So/...`), báo `bad interpreter`.
- Dùng thay thế:

```bash
.venv/bin/python -m alembic upgrade head
```

---

## 3. Kiểm chứng tổng hợp

```text
221 passed, 13 skipped, 22 warnings
```

Lệnh chạy (cần DB test có sẵn):

```bash
TEST_DATABASE_URL='postgresql+asyncpg://test:test@127.0.0.1:5433/test' \
  PYTHONPATH=backend .venv/bin/python -m pytest -q backend/tests
```

DB production/local:

- Alembic head: `b2c3d4e5a6b8`
- Migration chỉ thêm cột/bảng; không xoá dữ liệu
- Không có open-run trùng lặp cho một document (`uq_document_open_run`)
- Smoke limiter: 5 acquire đầu chờ `0.0s`, acquire thứ 6 chờ `~1.16s`
- Smoke cache: `put → get` hit, miss trả `None`
- Trigger check (trên DB copy, rollback): document update → run cũ `obsolete`, run mới `pending`, đúng 1 open run

Log worker sau bản sửa E5 (kỳ vọng):

```text
event=lease_recovered run=1126 / run=1128
event=embedding_start batch=1 chunks=8
event=embedding_done batch=1 ...
event=published document_id=...
```

---

## 4. Liên kết với tiêu chí nghiệm thu của kế hoạch gốc

| Tiêu chí trong [kế hoạch gốc](./ke-hoach-vuot-block.md) | Trạng thái |
|---|---|
| 429 không đánh dấu `failed`, không retry dày, không tăng `attempts` | Đã implement + test |
| Batch đã commit không bị embed lại | Đã implement + test (E5 đảm bảo batch thực sự được commit) |
| Publish conflict không re-embed | Đã implement + test |
| Lease owner + heartbeat, mọi ghi đều guard | Đã implement + test; E4/E5 là hai tình huống guard hoạt động đúng / bị bug |
| Search fallback keyword khi quota chờ/429 | Đã implement + test |
| FIFO `ORDER BY next_attempt, id` | Đã implement; `INDEX_NEW_PER_BACKLOG=0` |
| Không đổi model/dimension/chunk size, không xoá data | Giữ nguyên |

---

## 5. Trạng thái hiện tại

- Worker đang **dừng** (người dùng đã `Ctrl+C` sau lần test E5).
- Các run `1126`, `1128` đang `processing` với lease đã hết hạn; khi khởi động lại worker, `recover_stale_leases()` sẽ đưa về `retry` và xử lý tiếp.
- `1126` đã có vector từ trước nên sẽ bỏ qua embed; `1128` sẽ embed lại 17 chunk vì lần trước chưa lưu được.
- Chưa commit/push; toàn bộ thay đổi nằm trong working tree.

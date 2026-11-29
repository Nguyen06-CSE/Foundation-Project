# Kế hoạch vượt rate limit Gemini Embedding

- **Ngày lập:** 2026-11-29
- **Bản:** 2 — sau đánh giá thiết kế
- **Phạm vi:** backend indexing/embedding, worker và search-time embedding
- **Mục tiêu:** upload tài liệu lớn/liên tục không bị `429` làm `failed`, không retry dày, không gọi lại batch đã commit, hàng đợi vẫn tiến triển
- **Trạng thái:** đề xuất, **chưa triển khai**

**Mục lục**

- [0. Tóm tắt thay đổi so với bản 1](#0-tóm-tắt-thay-đổi-so-với-bản-1)
- [1. Tóm tắt điều hành](#1-tóm-tắt-điều-hành)
- [2. Hiện trạng](#2-hiện-trạng)
- [3. Mục tiêu và nguyên tắc thiết kế](#3-mục-tiêu-và-nguyên-tắc-thiết-kế)
- [4. Thiết kế đề xuất](#4-thiết-kế-đề-xuất)
- [5. Kế hoạch sửa file chi tiết](#5-kế-hoạch-sửa-file-chi-tiết)
- [6. Lộ trình triển khai theo phase](#6-lộ-trình-triển-khai-theo-phase)
- [7. Tiêu chí nghiệm thu](#7-tiêu-chí-nghiệm-thu)
- [8. Rủi ro và cách giảm](#8-rủi-ro-và-cách-giảm)
- [9. Những việc không làm](#9-những-việc-không-làm-trong-kế-hoạch-này)
- Phụ lục A–E: pseudo-code, SQL kiểm tra, checklist, nguồn tham khảo, tóm tắt một trang

---

## 0. Tóm tắt thay đổi so với bản 1

Bản 1 đi đúng hướng nhưng có vài giả định chưa phù hợp với hệ thống thực tế. Bản 2 sửa các điểm sau:

| # | Bản 1 | Bản 2 |
|---|---|---|
| 1 | Mặc định 100 RPM / 30.000 TPM / 1.000 RPD | **Không hardcode quota.** Giá trị phải lấy từ AI Studio cho đúng project/model; cấu hình `0` = tắt giới hạn phía client |
| 2 | Chỉ giới hạn RPM/TPM | Thêm **RPD**, phân biệt 429 theo `quotaId`/`retryDelay`; 429 theo ngày chờ đến **midnight Pacific**, không retry mỗi vài phút |
| 3 | Limiter trong process của worker | **Limiter dùng chung ở DB**, vì `evidence_search` trong API cũng gọi embedding; nếu chỉ worker tự giới hạn thì vẫn vượt quota |
| 4 | Chưa xét search-time embedding | `evidence_search.vectors()` là caller thứ hai, đang **nuốt lỗi 429** và trả về keyword search; thêm cache query embedding + log + degrade rõ ràng |
| 5 | `processing` + `locked_at`, stale cố định 30 phút | **Lease có owner token + heartbeat**, mọi lần ghi batch/publish đều kiểm tra owner; hết lease mới recovery |
| 6 | Chỉ thêm `processing` | Phải sửa **unique index** `pending/retry` → `pending/retry/processing`, rà trigger, `schedule_model_change()`, endpoint retry và status API/frontend |
| 7 | Ưu tiên tài liệu mới tuyệt đối | **Mặc định FIFO**. Nếu cần ưu tiên, dùng weighted 5:1 hoặc aging có giới hạn; không newest-first tuyệt đối |
| 8 | Key pool nhiều project trong lộ trình mặc định | **Đưa ra khỏi lộ trình mặc định.** Paid tier hoặc Batch API cho backlog được cân nhắc trước |
| 9 | Tiêu chí “không có 429” | 429 có thể vẫn xuất hiện; thành công là **không `failed`, không retry dày, không re-embed, queue tiến** |
| 10 | Phase 1 làm retry, Phase 2 limiter | **Đo trước** → chặn lãng phí → commit theo batch/lease → limiter dùng chung → mở rộng công suất |

---

## 1. Tóm tắt điều hành

Luồng hiện tại:

```text
Upload → document_index_runs(pending)
       → worker mở 1 transaction
       → đọc toàn bộ chunk
       → gửi từng batch 8 chunk tới Gemini
       → ghi embedding
       → publish
       → commit
```

Nếu bất kỳ batch nào hoặc bước publish lỗi, **toàn bộ transaction rollback**, kể cả các vector đã tạo thành công trước đó. Lần retry sau gọi lại API từ đầu. Đây là lý do `document_id=1089` liên tục gọi embedding dù publish chắc chắn lỗi.

Bốn vấn đề gốc:

1. **Không có điều tiết quota chung.** Worker và API search cùng gọi một project Gemini nhưng không biết nhau đang dùng bao nhiêu RPM/TPM/RPD.
2. **`embed()` tự retry mù.** `Retry-After` chỉ đọc được dạng số; không đọc HTTP-date, không đọc `retryDelay` trong body, không phân biệt 429 theo phút/ngày. Worker lại retry thêm lần nữa.
3. **429 bị tính là lỗi tài liệu.** Sau 5 lần 429, run chuyển `failed`, dù chỉ cần chờ.
4. **Không có lease.** Bản 1 dùng `locked_at` + stale 30 phút; tài liệu lớn hoặc đang chờ quota có thể vượt 30 phút, khiến recovery cấp run cho worker khác trong khi worker cũ vẫn đang chạy.

Hướng làm mới:

```text
Phase 0: đo 429 thực tế, quota AI Studio, số chunk, số query search
Phase 1: bỏ retry trong embed(); phân loại lỗi; 429 không tăng attempts
Phase 2: commit từng batch; lease có heartbeat; publish transaction riêng
Phase 3: limiter DB dùng chung RPM/TPM/RPD; cache query embedding; search degrade
Phase 4: chỉ mở rộng công suất sau khi đo (paid tier / Batch API / key pool có kiểm soát)
```

---

## 2. Hiện trạng

### 2.1 Hai nguồn gọi embedding, hai process

| Caller | Process | Vị trí | Hành vi khi lỗi |
|---|---|---|---|
| Index worker | worker riêng | `backend/app/services/index_worker.py:91` | Transaction rollback, `attempts += 1`, retry sau backoff |
| Search | uvicorn/FastAPI | `backend/app/services/evidence_search.py:47-51` | Bắt `httpx.HTTPError`, `ValueError`, ... rồi **trả về `[]`**, âm thầm chuyển sang keyword search |

Hệ quả:

- Quota Gemini là **theo project**, không theo process hay API key. Worker và search dùng chung quota.
- Limiter đặt trong process worker **không bảo vệ** được request embedding từ API search.
- 429 ở search hiện **không hiện ra** ở đâu cả; người dùng chỉ thấy kết quả keyword kém hơn.
- Mỗi câu hỏi search là một request embedding, cũng tiêu tốn RPD. Nếu RPD thấp, search có thể đốt hết quota trước khi worker kịp index.

Đã rà toàn bộ `backend/app`: ngoài `index_worker.py` và `evidence_search.py`, không có caller nào khác gọi `embedding_service.embed()`.

### 2.2 Cấu hình hiện tại

| Biến | Giá trị hiện tại | Ghi chú |
|---|---|---|
| `EMBEDDING_MODEL` | `gemini-embedding-001` | `.env` dòng 7 |
| `EMBEDDING_DIMENSIONS` | `3072` | `.env` dòng 8 |
| `EMBEDDING_BATCH_SIZE` | `8` | `.env` dòng 9; default code là `32` |
| `INDEX_MAX_RETRIES` | `5` | `backend/app/core/config.py:21` |
| `EMBEDDING_RPM_LIMIT` | chưa có | — |
| `EMBEDDING_TPM_LIMIT` | chưa có | — |
| `EMBEDDING_RPD_LIMIT` | chưa có | — |
| `INDEX_LEASE_SECONDS` | chưa có | — |

**Không dùng con số quota mặc định trong code.** Google yêu cầu xem giới hạn thực tế trong AI Studio; giới hạn thay đổi theo project, tier, model và có thể bị ảnh hưởng bởi dung lượng phục vụ. Cấu hình `0` nghĩa là “không giới hạn phía client”, chỉ xử lý 429 phản ứng.

### 2.3 `embedding_service.embed()` hiện tại

`backend/app/services/embedding_service.py:14-50`:

```python
async with httpx.AsyncClient(timeout=45) as client:
    for attempt in range(3):
        try:
            response = await client.post(...)
            response.raise_for_status()
            break
        except (TimeoutException, ConnectError, RemoteProtocolError):
            if attempt == 2:
                raise
            await asyncio.sleep(2**attempt)
        except HTTPStatusError as exc:
            if attempt == 2 or status not in {429, 500, 502, 503, 504}:
                raise
            retry_after = exc.response.headers.get("Retry-After", "")
            await asyncio.sleep(
                float(retry_after) if retry_after.isdigit() else 2**attempt
            )
```

Đặc điểm:

- Retry tối đa **3 lần bên trong** `embed()`.
- Chỉ hiểu `Retry-After` dạng số nguyên (`"60"`).
- Không hiểu HTTP-date (`"Sun, 29 Nov 2026 10:00:00 GMT"`).
- Không đọc `retryDelay` trong JSON lỗi của Google (`error.details[].retryDelay`).
- Không đọc `quotaId` để biết 429 do phút hay ngày.
- Không có jitter.
- Header thiếu hoặc không phải số → sleep `1/2/4` giây, quá ngắn so với yêu cầu 50–60 giây của Gemini.
- Không log status/header/body.
- Worker không biết `retry_after` để đặt `next_attempt`.

### 2.4 `index_worker.step()` hiện tại

`backend/app/services/index_worker.py:36-129`:

- Một transaction `AsyncSessionLocal.begin()` bao trọn từ claim đến publish.
- `SELECT ... FOR UPDATE OF r SKIP LOCKED` chọn run `pending/retry` đến hạn.
- Vòng lặp batch gọi `embedding_service.embed()` rồi `UPDATE document_chunks SET embedding=...` trong cùng transaction.
- Publish deactivate run cũ, set run hiện tại `is_active=true`, `status=ready|empty`.
- Exception: `attempts += 1`; `next_attempt = now() + min(900, 5 * 2^attempts)`; `last_error = type(exc).__name__`.
- 429 cũng đi vào nhánh này → tăng `attempts` → sau 5 lần thành `failed`.
- `last_error` chỉ lưu tên class, không phân biệt 429/500/400.
- `ORDER BY next_attempt, id` → FIFO, backlog cũ trước.
- `--once` thoát khi không còn việc; `--document-id` giới hạn một tài liệu.

### 2.5 Schema, index và trigger liên quan

`alembic/versions/ea41b38547bc_document_index.py`:

```sql
CREATE UNIQUE INDEX uq_document_active_run
  ON document_index_runs(document_id) WHERE is_active;

CREATE UNIQUE INDEX uq_document_pending_run
  ON document_index_runs(document_id) WHERE status IN ('pending','retry');
```

Trigger `queue_document_index`:

- Khi `documents` đổi `checksum/content/markdown_path/file_path`:
  - set `is_active=false, status='obsolete'` cho **mọi** run chưa obsolete của document;
  - sau đó insert run mới `pending` với `ON CONFLICT DO NOTHING`.
- Khi document mới được insert: insert run `pending`.

`schedule_model_change()` trong `index_worker.py:17-33`:

- Insert run mới nếu active run có `model` khác model hiện tại;
- chỉ khi **không có** run `pending/retry` cho document đó.

`document_insights.retry_index()` (`backend/app/routers/document_insights.py:40-44`):

- Chỉ update run `failed` → `pending`, reset `attempts`, `next_attempt`, `last_error`.

`document_query_service.py:388-393`:

- Lấy status gần nhất: `ORDER BY document_id, is_active DESC, id DESC`.

Frontend:

- `TabInsights.tsx:106` coi `["pending", "retry"]` là đang xử lý.
- `AiSummarySection.tsx:49`, `QuestionAnswerPanel.tsx:51` cũng dựa vào status chuỗi.

**Hệ quả khi thêm `processing`:**

- Unique index `pending/retry` không còn bao phủ run đang xử lý → trigger hoặc `schedule_model_change()` có thể tạo thêm một run mới cho cùng document.
- `schedule_model_change()` phải coi `processing` là “đang có run”, nếu không sẽ queue trùng.
- Trigger phải obsolete run `processing` trước khi insert run mới; worker phải phát hiện mất quyền sở hữu và dừng, không ghi tiếp.
- `retry_index()` có thể update `failed` → `pending` trong khi đã có run `processing` → vi phạm unique index.
- API/frontend chưa biết status `processing`; cần map về `pending` hoặc cập nhật UI.

### 2.6 Các điểm gây 429 và lãng phí quota

| # | Vấn đề | Hệ quả |
|---|---|---|
| 1 | Worker và search không chia sẻ quota | Tổng request vượt project limit dù mỗi bên tự thấy “ổn” |
| 2 | Search nuốt lỗi embedding | 429 không được log; người dùng nhận kết quả keyword mà không biết |
| 3 | `embed()` retry 3 lần | Một lần worker retry có thể thành 3 request; cộng với retry của worker = tối đa 15 request cho một lỗi |
| 4 | 429 làm tăng `attempts` | Sau 5 lần 429 → `failed`, mất việc dù chỉ cần chờ |
| 5 | Không đọc `Retry-After`/`retryDelay` đúng | Retry quá sớm, bị 429 tiếp |
| 6 | Không có RPD | Hết quota ngày vẫn retry mỗi vài phút, tạo 429 liên tục |
| 7 | Một transaction cho cả document | Batch 1–4 thành công, batch 5 lỗi → rollback hết, gọi lại API |
| 8 | Publish lỗi `IntegrityError` | Rollback embedding, retry gọi lại từ đầu (ca `1089`) |
| 9 | Không có lease | Không phân biệt worker chết với worker đang chạy lâu |
| 10 | `last_error` chỉ có tên class | Không biết 429 hay 500, không biết chờ bao lâu |
| 11 | Không có metric | Không thể chọn batch size/limit theo dữ liệu thật |

### 2.7 Những điểm đang tốt, nên giữ

- `document_index_runs` đã có `attempts`, `next_attempt`, `last_error`, `is_active`, `status` → đủ chỗ để mở rộng.
- `document_chunks` lưu chunk trước khi embed; query `embedding IS NULL` đã là nền tảng để resume nếu commit từng batch.
- `UNIQUE(run_id, ordinal)` cho phép insert chunk idempotent.
- `FOR UPDATE SKIP LOCKED` chống hai worker claim cùng run.
- `embedding_service.model_key()` phân biệt model/dimension, tránh trộn vector sai.
- `evidence_search._ACTIVE` chỉ dùng run `is_active` và checksum khớp → search vẫn dùng vector cũ trong khi run mới đang xử lý. Đây là điểm tốt, nên giữ.
- Test hiện có (`test_embedding_service.py`, `test_document_indexing.py`) là nền để mở rộng.

---

## 3. Mục tiêu và nguyên tắc thiết kế

### 3.1 Mục tiêu

1. **429 không làm tài liệu `failed`.** 429 là tín hiệu chờ, không phải lỗi nội dung.
2. **Không retry dày.** Tôn trọng `Retry-After`/`retryDelay`; 429 theo ngày chờ đến hết ngày, không retry mỗi vài phút.
3. **Không gọi lại batch đã commit.** Retry chỉ xử lý chunk còn `embedding IS NULL`.
4. **Mọi caller dùng chung một góc nhìn quota.** Worker và search cùng đi qua một cổng/limiter.
5. **Crash-safe.** Lease có owner + heartbeat; worker cũ không thể ghi đè sau khi mất lease.
6. **Publish tách khỏi embed.** Lỗi publish không làm mất vector đã tạo.
7. **Quan sát được.** Log đủ caller, run, batch, token ước lượng, HTTP status, `retry_after`, `quota_id`, thời gian chờ.
8. **Không giảm chất lượng vector.** Giữ nguyên model, dimension, chunk size; chỉ điều chỉnh batch size và nhịp gửi.
9. **Hàng đợi tiến triển** kể cả khi upload liên tục; không để backlog cũ chờ vô hạn.

### 3.2 Nguyên tắc

- **Đo trước, chỉnh sau.** Không đặt quota mặc định khi chưa xem AI Studio.
- **Một nơi quyết định retry:** worker/gateway, không phải cả `embedding_service` lẫn worker.
- **Quota là tài nguyên toàn cục** theo project/model, không phải theo process hay API key.
- **Commit theo đơn vị nhỏ** (batch), không giữ transaction qua lời gọi API.
- **Lease thay vì đoán stale timeout.**
- **FIFO mặc định.** Ưu tiên chỉ khi có nhu cầu đo được và phải có giới hạn.
- **Không log API key, không log toàn bộ nội dung tài liệu.**

### 3.3 Cách hiểu đúng về “thành công”

Không đặt mục tiêu “không bao giờ có 429”, vì 429 có thể xuất hiện ngay cả khi client tự giới hạn (project khác dùng chung, Google điều chỉnh dung lượng, burst tạm thời). Thành công là:

- 429 **không** làm run `failed`;
- không có vòng retry dày;
- không gọi lại batch đã commit;
- search vẫn trả kết quả (keyword fallback) thay vì 500;
- hàng đợi vẫn tiến triển sau khi quota hồi.

---

## 4. Thiết kế đề xuất

### 4.1 Kiến trúc tổng thể

```text
Upload / document update
        │
        ▼
document_index_runs(status=pending)
        │
        ▼
Worker claim (transaction ngắn)
  - SELECT ... FOR UPDATE SKIP LOCKED
  - status=processing, lease_owner, lease_expires_at
  - commit
        │
        ▼
Collect + lưu chunk (transaction riêng, commit)
        │
        ▼
Lặp từng batch:
  - SELECT chunk WHERE embedding IS NULL
  - QuotaLimiter.acquire(scope=project_id+model, tokens, caller=worker)
  - embedding_service.embed()   ← 1 HTTP call, không tự retry
  - UPDATE chunk + commit (guard lease_owner)
        │
        ├── 429 ──► release lease, status=retry,
        │           next_attempt=now+wait, attempts không tăng
        │
        ├── 4xx/FileNotFoundError ──► status=failed, last_error rõ ràng
        └── OSError khác ──────────► status=retry (disk tạm thời)
        │
        ▼
Publish (transaction riêng)
  - khóa row và guard status=processing + lease_owner + lease_expires_at > now()
  - deactivate run cũ, set is_active=true, ready|empty
  - clear lease, attempts=0
        │
        ▼
Search (uvicorn)
  - query cache hit? → dùng luôn
  - QuotaLimiter.acquire(caller=search, max_wait=1.5s)
  - embed query → cache → search
  - 429/quota wait → keyword fallback + log
```

### 4.2 Phase 0 — Đo và ghi nhận trước khi sửa

Mục tiêu: có số liệu thật để chọn batch size, quota và mức ưu tiên. Không đoán.

**Cần ghi nhận:**

1. **Quota thực tế trong AI Studio** cho đúng project/model đang dùng:
   - RPM, TPM, RPD;
   - ngày reset (Google ghi RPD reset lúc midnight Pacific);
   - ghi lại thời điểm đo và project ID (không ghi API key).
2. **429 thực tế:** số lần/ngày, theo caller (worker/search), theo scope (phút/ngày/không rõ), `Retry-After`/`retryDelay` thực nhận.
3. **Khối lượng tài liệu:** số chunk/tài liệu, token ước lượng/batch, thời gian embed/tài liệu.
4. **Lưu lượng search:** số câu hỏi/ngày, tỷ lệ cache hit nếu có, số lần search phải fallback keyword.
5. **Trạng thái hàng đợi:** pending/retry/failed theo `last_error`; số run có `attempts` cao.

**Log đề xuất (key=value, cùng style hiện tại):**

```text
event=embedding_request caller=worker run=1115 document_id=1089 batch=3
chunks=8 est_tokens=4120 http_status=429 retry_after=60 retry_delay=60s
quota_id=...PerDay... wait_s=43200 outcome=rate_limited
```

```text
event=embedding_request caller=search query_hash=ab12... cache=miss
http_status=200 est_tokens=18 outcome=ok
```

```text
event=embedding_skipped caller=search reason=quota_wait wait_s=12.4
outcome=keyword_fallback
```

**SQL kiểm tra nhanh:**

> Các cột `rate_limit_count`, `last_rate_limited_at`, `publish_attempts`,
> `recovery_count` được thêm ở Phase 2. Trong Phase 0, đếm 429 qua log;
> các query dưới đây dùng được sau migration Phase 2.

```sql
-- Run đang chờ/đang xử lý
SELECT id, document_id, status, attempts, rate_limit_count,
       next_attempt, last_error
FROM document_index_runs
WHERE status IN ('pending','retry','processing')
ORDER BY next_attempt, id;

-- Lỗi gần đây theo loại
SELECT last_error, count(*)
FROM document_index_runs
WHERE status = 'failed'
GROUP BY last_error
ORDER BY count(*) DESC;

-- Tài liệu có nhiều lần bị rate limit
SELECT document_id, sum(rate_limit_count) AS limited
FROM document_index_runs
GROUP BY document_id
ORDER BY limited DESC
LIMIT 20;
```

> Phase 0 chỉ thêm log quan sát. Không đổi hành vi retry, không đổi transaction.
> Các cột đếm (`rate_limit_count`, ...) được thêm ở migration Phase 2.

### 4.3 Parser `Retry-After`, `retryDelay` và nguyên nhân 429

Tạo module mới:

```text
backend/app/services/embedding_rate_limit.py
```

#### 4.3.1 Cấu trúc dữ liệu

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class RetryDecision:
    seconds: float
    source: str          # "header-seconds" | "header-date" | "body-retryDelay" | "fallback"
    scope: str           # "minute" | "day" | "unknown"
    quota_id: str | None = None
    raw: str | None = None
```

#### 4.3.2 Hàm parse

```python
def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    """Trả về số giây cần chờ, hoặc None nếu không parse được."""

def parse_retry_delay_from_body(payload: dict | None) -> float | None:
    """Đọc error.details[].retryDelay dạng '37s'."""

def parse_quota_scope(payload: dict | None) -> tuple[str, str | None]:
    """Trả về (scope, quota_id) từ QuotaFailure.violations[].quotaId."""

def retry_decision(
    response: httpx.Response | None,
    *,
    attempt: int,
    now: datetime | None = None,
    base: float = 5.0,
    rate_limit_fallback: float = 60.0,
    cap: float = 900.0,
    fallback_jitter: float = 0.2,
) -> RetryDecision:
    """Ưu tiên header → body retryDelay → fallback."""
```

#### 4.3.3 Quy tắc parse

| Dạng | Ví dụ | Cách xử lý |
|---|---|---|
| Số nguyên/float | `Retry-After: 60` | `float(value)` |
| HTTP-date | `Retry-After: Sun, 29 Nov 2026 10:00:00 GMT` | `parsedate_to_datetime`, trừ `now`; date quá khứ → 0 |
| Google JSON | `error.details[].retryDelay: "37s"` | regex `^([0-9]+(?:\.[0-9]+)?)s$` |
| Google quota | `violations[].quotaId` chứa `PerDay` / `PerMinute` | `scope=day` / `scope=minute` |
| Thiếu/không hợp lệ | — | 429: `rate_limit_fallback` + fallback jitter (mặc định 60s); 5xx: `min(cap, base * 2^attempt)` |

**Quy tắc quan trọng:**

- Nếu `scope=day` (hoặc RPD local đã hết) → **không dùng `retryDelay` ngắn**; đặt `next_attempt` tới **midnight Pacific** kế tiếp + jitter.
- Nếu `scope=minute` → dùng `Retry-After`/`retryDelay`; nếu thiếu, dùng 60s + jitter.
- Nếu `scope=unknown` → dùng `Retry-After`/`retryDelay`; nếu thiếu, 60s + jitter.
- Với `Retry-After`, `retryDelay` và thời điểm reset RPD, chỉ cộng jitter không âm (ví dụ `uniform(0, jitter_seconds)`), không trừ vào thời hạn server.
- Không cắt ngắn thời hạn do server trả về bằng `cap`; `cap` chỉ áp dụng cho exponential fallback của lỗi 5xx/transient. Fallback 429 không có hướng dẫn dùng `rate_limit_fallback + fallback_jitter` riêng.
- `seconds = max(1.0, seconds)`; worker chỉ lưu `next_attempt`, không sleep trong process.
- Nếu `response.json()` lỗi, bỏ qua body, dùng header/fallback.

#### 4.3.4 Tính midnight Pacific

```python
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

def seconds_until_pacific_midnight(now: datetime) -> float:
    local = now.astimezone(PACIFIC)
    next_midnight = (local + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return max(1.0, (next_midnight - local).total_seconds())
```

Dùng `zoneinfo` để tự xử lý PST/PDT. Không tự cộng 24h cố định vì DST.
`now` phải là `datetime` aware (UTC); nếu nhận naive, gán UTC trước khi tính.

#### 4.3.5 Log khi parse

Log tối thiểu:

```text
event=retry_decision http_status=429 source=body-retryDelay scope=minute
retry_after_raw=None retry_delay_raw=37s quota_id=... wait_s=37.4
```

Không log toàn bộ body; cắt 300 ký tự nếu cần.

### 4.4 Limiter dùng chung cho worker và search

#### 4.4.1 Vì sao không chỉ đặt limiter trong process worker

Hệ thống có ít nhất hai process gọi Gemini:

- worker indexing;
- uvicorn/FastAPI, qua `evidence_search.vectors()`.

Limiter trong process worker chỉ thấy request của worker. Nếu search đang chạy 20 request/phút và worker giới hạn 100 RPM, tổng vẫn có thể vượt quota project. Vì vậy limiter phải nằm ở nơi cả hai cùng thấy: **DB** (đang có sẵn) hoặc Redis.

Ở quy mô hiện tại (vài chục đến vài trăm request/phút), một bảng DB với row lock là đủ và ít vận hành hơn Redis. Khi lên hàng nghìn RPM mới cần Redis.

#### 4.4.2 Bảng quota

```sql
CREATE TABLE embedding_quota_windows (
  scope text PRIMARY KEY,                    -- project_id + model; không dùng model_key URL
  request_tokens double precision NOT NULL,  -- token bucket cho request
  request_refilled_at timestamptz NOT NULL DEFAULT now(),
  token_tokens double precision NOT NULL,    -- token bucket cho input token
  token_refilled_at timestamptz NOT NULL DEFAULT now(),
  day date NOT NULL,                         -- ngày Pacific
  day_requests integer NOT NULL DEFAULT 0,
  blocked_until timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);
```

Ghi chú:

- `scope` là **project_id + model**, không phải API key và không phải `model_key()`/URL (ví dụ `project-a|gemini-embedding-001`).
- Không lưu API key trong bảng.
- Row được tạo lazy bằng `INSERT ... ON CONFLICT DO NOTHING`.
- Nếu quota thay đổi, chỉ cần sửa config; bucket được clamp lại khi acquire.

#### 4.4.3 Token bucket, không phải fixed window

Fixed window 60 giây cho phép burst gấp đôi ở ranh giới phút (100 request ở giây 59 + 100 request ở giây 61). Token bucket làm mượt hơn:

- `request_tokens` nạp thêm `rpm_effective / 60` mỗi giây, tối đa `request_burst` (mặc định 5).
- `token_tokens` nạp thêm `tpm_effective / 60` mỗi giây, tối đa `tpm_effective`.
- `rpm_effective = rpm * safety_factor`, `tpm_effective = tpm * safety_factor` (mặc định 0.85).
- `request_burst` nhỏ để không dồn 100 request vào một giây; batch size và vòng lặp tự nhiên sẽ giữ nhịp.
- Nếu `rpm=0` hoặc `tpm=0` → bỏ qua chiều đó. Nếu cả hai và `rpd=0` → limiter tắt, chỉ còn xử lý 429 phản ứng.
   - Nếu `tokens > token_capacity`, chia batch nhỏ hơn trước; đây là giới hạn capacity của bucket, không phải lý do để `failed`.
   - Nếu một chunk đơn lẻ vẫn lớn hơn capacity của bucket, đặt run `failed` với `last_error='ConfigRequired: single chunk exceeds client TPM bucket capacity'`, phát cảnh báo và yêu cầu đổi cấu hình/chunk rồi manual retry. Đây là lỗi cấu hình có thể khắc phục, không phải lỗi nội dung và không retry tự động vô hạn.
   - Chỉ khi batch vượt `EMBEDDING_MAX_TOKENS_PER_REQUEST` (giới hạn input của request/model, độc lập với TPM) mới chia batch. Nếu một chunk đơn lẻ vẫn vượt giới hạn input này, cũng `failed` với `ConfigRequired`, không gọi đó là lỗi nội dung.

#### 4.4.4 API limiter

```python
class QuotaLimiter:
    async def acquire(
        self,
        *,
        scope: str,
        tokens: int,
        caller: str,              # "worker" | "search"
        max_wait: float,
    ) -> float:
    """Acquire trong deadline tổng max_wait; trả 0 chỉ sau khi đã trừ quota.
    Nếu không đạt được trong deadline, raise EmbeddingQuotaWait."""

    async def penalize(
        self,
        *,
        scope: str,
        seconds: float,
        reason: str,              # "minute" | "day" | "unknown"
    ) -> None:
        """Chặn toàn bộ request tới scope này đến hết cooldown."""
```

Thuật toán `acquire` (một transaction ngắn):

```text
1. INSERT row nếu chưa có; SELECT ... FOR UPDATE.
2. Refill request_tokens/token_tokens theo thời gian trôi qua.
3. Nếu ngày Pacific đổi → reset day_requests = 0, day = hôm nay.
4. Tính wait:
   - blocked_until > now → wait = blocked_until - now
   - day_requests >= rpd → wait = max(wait, seconds_until_pacific_midnight)
   - request_tokens < 1 → wait = max(wait, (1 - request_tokens) / refill_rate)
   - token_tokens < tokens → wait = max(wait, (tokens - token_tokens) / token_refill_rate)
5. Nếu wait > 0:
     - cập nhật lại token đã refill
     - COMMIT (không trừ quota)
     - trả wait
6. Nếu đủ:
     - request_tokens -= 1; token_tokens -= tokens; day_requests += 1
     - COMMIT
     - trả 0
```

Điểm quan trọng: **không giữ row lock trong lúc gọi HTTP**. Lock chỉ tồn tại vài mili giây. Nếu giữ lock qua lời gọi Gemini, toàn bộ hệ thống sẽ bị nghẽn.

#### 4.4.5 Xử lý khi phải chờ lâu

- Gateway phải coi `max_wait` là **deadline tổng**, không phải mỗi lần acquire. Nếu acquire trả `wait > 0`, sleep rồi gọi acquire lại với `remaining_deadline`; chỉ gọi provider sau lần acquire trả `0` (đã reserve quota). Nếu deadline hết, raise `EmbeddingQuotaWait`.
- Worker: nếu deadline tổng vượt `EMBEDDING_INLINE_WAIT_SECONDS` (mặc định 90s) → release lease, set `status=retry`, `next_attempt=now()+wait`, `last_error='RateLimited: ...'`; không sleep giữ lease.
- Search: deadline tổng `1.5s`; hết deadline thì fallback keyword và log, không hứa reserve quota hay bảo đảm quota riêng cho search.
- Nếu limiter/DB lỗi: worker coi là transient (retry sau), search degrade; **không gọi thẳng provider** khi chưa biết quota.

#### 4.4.6 Ưu tiên search trong quota

Search là tương tác người dùng, không nên xếp sau hàng trăm chunk indexing. Có hai cách:

Chưa đưa reserve headroom vào phiên bản đầu vì cần thuật toán phân bổ công bằng riêng. Phiên bản đầu chỉ dùng deadline chờ ngắn cho search (1.5s), rồi fallback keyword; không hứa bảo đảm quota search.

#### 4.4.7 Cache query embedding cho search

Mỗi câu hỏi search là một request embedding. Với RPD thấp, search có thể đốt quota. Thêm cache:

```sql
CREATE TABLE embedding_query_cache (
  query_hash text NOT NULL,
  model_key text NOT NULL,
  embedding vector NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (query_hash, model_key)
);

CREATE INDEX ix_embedding_query_cache_created
  ON embedding_query_cache(created_at);
```

Cách làm:

- Giữ nguyên chính xác input gửi provider (không `lower`, không gộp khoảng trắng); chỉ chuẩn hóa Unicode NFC nếu đó cũng là input thực sự gửi provider.
- `query_hash = sha256(model_key + "\n" + exact_provider_input)`; `model_key` dùng cho cache/vector, không dùng làm quota scope.
- Chỉ lưu hash + vector, **không lưu raw query**.
- TTL mặc định 7 ngày; cleanup định kỳ (SQL hoặc 1% request).
- Cache hit → không gọi API, không tiêu quota.
- Cache miss → embed → `INSERT ... ON CONFLICT DO NOTHING` → dùng vector.
- Nếu model/dimension đổi, `model_key` đổi → cache cũ không dùng; cleanup theo TTL.

#### 4.4.8 Cập nhật `evidence_search.vectors()`

Hiện tại:

```python
async def vectors(inputs):
    try:
        return await embedding_service.embed(inputs)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        return []
```

Vấn đề: khi `embed()` raise `EmbeddingRateLimited`/`EmbeddingQuotaWait` (không phải `httpx.HTTPError`), exception sẽ **không được bắt** → 500. Phải sửa:

```python
async def vectors(inputs):
    try:
        return await embedding_gateway.embed_for_search(inputs)
    except EmbeddingError as exc:
        log.warning("event=embedding_skipped caller=search reason=%s", type(exc).__name__)
        return []
```

Đồng thời log `query_hash`, `cache=hit|miss`, `wait_s`, `http_status`. Không log nội dung query.

### 4.5 Phân loại lỗi và chính sách retry

Tạo module `backend/app/services/embedding_errors.py` để tránh circular import:

```python
class EmbeddingError(Exception): ...
class EmbeddingConfigurationError(EmbeddingError): ...
class EmbeddingRateLimited(EmbeddingError):
    def __init__(self, seconds, scope, quota_id=None, raw=None): ...
class EmbeddingQuotaWait(EmbeddingError):
    def __init__(self, seconds): ...
class EmbeddingTransientError(EmbeddingError):
    def __init__(self, status=None, message=""): ...
class EmbeddingClientError(EmbeddingError):
    def __init__(self, status, body=""): ...
class EmbeddingResponseError(EmbeddingError): ...
class EmbeddingRequestTooLarge(EmbeddingError): ...
```

Chính sách:

| Lỗi | Hành động | `attempts` | `next_attempt` | `last_error` |
|---|---|---|---|---|
| 429 scope `minute` | `status=retry` | **không tăng** | `now + retry_after + jitter` | `RateLimited: scope=minute wait=...` |
| 429 scope `day` | `status=retry` | **không tăng** | `next Pacific midnight + jitter` | `RateLimited: scope=day wait=...` |
| 429 scope `unknown` | `status=retry` | **không tăng** | `retryDelay` hoặc 60s + jitter | `RateLimited: scope=unknown wait=...` |
| Quota limiter phải chờ > inline | `status=retry` | **không tăng** | `now + wait` | `QuotaWait: wait=...` |
| 500/502/503/504 | `status=retry` | tăng | exponential + jitter | `Transient: 503` |
| Timeout/Connect | `status=retry` | tăng | exponential + jitter | `Transient: timeout` |
| 400/401/403/404 | `status=failed` | tăng 1 lần | — | `Client: 400 <body>` |
| Thiếu cấu hình model/key/dimension | `status=failed` | tăng 1 lần | — | `ConfigError: ...` |
| TPM client không đủ cho thời điểm hiện tại | chờ/refill hoặc `status=retry`; **không failed** | không tăng nếu chỉ quota wait | `now + wait` | `QuotaWait: tpm=...` |
| Batch vượt input limit per request/model | chia batch; nếu 1 chunk vẫn vượt → `failed` cấu hình, manual retry | tăng 1 lần | — | `ConfigRequired: input_limit=...` |
| Response sai số lượng/vector | `status=retry` | tăng | exponential | `ResponseInvalid: ...` |
| `FileNotFoundError` / thiếu file nguồn | `status=failed` | tăng 1 lần | — | `SourceMissing: <path>` |
| `OSError` khác (disk tạm thời) | `status=retry` | tăng | exponential + jitter | `OSError: ...` |
| Publish conflict | `status=retry` | **không tăng `attempts`** | backoff ngắn | `PublishConflict: ...`; tăng `publish_attempts` |
| Mất lease | dừng, không ghi | — | — | Log `LeaseLost` |

Quy tắc:

- `attempts` chỉ dùng cho lỗi nội dung/transient. **429 và publish conflict không làm tài liệu `failed` theo `INDEX_MAX_RETRIES`.**
- Thêm `rate_limit_count` và `last_rate_limited_at` để quan sát 429.
- Thêm `publish_attempts`, cap `INDEX_MAX_PUBLISH_RETRIES` (mặc định 10). Hết cap → `failed` với `PublishConflict`, không gọi lại embed.
- `last_error` lưu chuỗi có ngữ cảnh, cắt tối đa 500 ký tự; không lưu body đầy đủ.
- 429 theo ngày có thể giữ run `retry` nhiều giờ/ngày. Đây là hành vi đúng; không chuyển `failed` chỉ vì chờ quota.

### 4.6 Commit theo batch và khả năng tiếp tục

Đây là phần quan trọng nhất để không gọi lại API.

#### 4.6.1 Tách `step()` thành các transaction nhỏ

```text
claim_run()            → transaction ngắn, set processing + lease, commit
collect_and_store()    → transaction riêng, insert chunk + coverage, commit
embed_pending_batches()→ mỗi batch một transaction, commit ngay
publish_run()          → transaction riêng, set active/ready, commit
mark_retry()/mark_failed() → transaction riêng, release lease
```

`step()` chỉ điều phối, không giữ transaction qua lời gọi HTTP.

#### 4.6.2 Claim

Sinh `owner = uuid.uuid4()` **trước** khi vào transaction. SELECT và lease UPDATE dưới đây bắt buộc cùng transaction; không tồn tại hàm `claim_lease()` rời sau khi claim.

```sql
SELECT r.id, r.attempts, r.checksum, r.model,
       d.id AS document_id, d.file_path, d.content,
       d.markdown_path, d.file_type
FROM document_index_runs r
JOIN documents d ON d.id = r.document_id
WHERE r.status IN ('pending','retry')
  AND r.next_attempt <= now()
  AND d.checksum = r.checksum
  AND NOT d.is_deleted
  AND (CAST(:document_id AS integer) IS NULL OR d.id = :document_id)
ORDER BY r.next_attempt, r.id
LIMIT 1
FOR UPDATE OF r SKIP LOCKED;
```

Sau đó:

```sql
UPDATE document_index_runs
SET status = 'processing',
    lease_owner = :owner,
    lease_expires_at = now() + make_interval(secs => :lease),
    heartbeat_at = now()
WHERE id = :id
  AND status IN ('pending','retry')
  AND next_attempt <= now();
-- rowcount = 0 => claim thất bại; rollback
```

Commit ngay. Không giữ lock khi gọi API.

#### 4.6.3 Collect và lưu chunk

Transaction riêng (trước khi deactivate/publish phải `SELECT ... FOR UPDATE` row run và kiểm tra `status='processing'`, `lease_owner=:owner`, `lease_expires_at > now()`; mọi update publish nằm trong cùng transaction):

- Nếu `row.model != model_key()`:
  - `UPDATE document_index_runs SET model=:model WHERE id=:id`;
  - `UPDATE document_chunks SET embedding=NULL WHERE run_id=:id`;
  - đây là lần duy nhất reset embedding; nếu crash sau đó, retry sẽ embed lại từ đầu, chấp nhận được vì model đã đổi.
- Nếu chưa có chunk:
  - `collect(row)` (chạy trong `asyncio.to_thread` để không block event loop);
  - `INSERT INTO document_chunks(...) VALUES ... ON CONFLICT (run_id, ordinal) DO NOTHING`;
  - lưu `coverage`.
- Commit.

Transaction này cũng phải khóa/check lease trước khi ghi (xem 4.7.4), để worker đã mất quyền không ghi chunk/coverage vào run đã bị trigger obsolete.

`ON CONFLICT DO NOTHING` giúp retry sau crash không bị lỗi unique.

#### 4.6.4 Embed từng batch

```python
while True:
    batch = await fetch_pending_chunks(run_id, limit=batch_size)
    if not batch:
        break

    tokens = estimate_tokens([item["body"] for item in batch])
    if max_tokens_per_request > 0 and tokens > max_tokens_per_request:
        batch = split_batch(batch)
        # cập nhật lại tokens

    # Gateway thực hiện deadline tổng, sleep/acquire lại và chỉ trả sau khi acquire=0.
    vectors = await embedding_gateway.embed_for_worker(
        [item["body"] for item in batch], run_id=run_id, batch_no=batch_no
    )

    async with AsyncSessionLocal.begin() as db:
        updated = await db.execute(text("""
            UPDATE document_chunks c
            SET embedding = CAST(:embedding AS vector)
            WHERE c.id = :chunk_id AND c.run_id = :run_id
              AND EXISTS (
                SELECT 1 FROM document_index_runs r
                WHERE r.id = :run_id
                  AND r.status = 'processing'
                  AND r.lease_owner = :owner
                  AND r.lease_expires_at > now()
              )
        """), [...])
        if updated.rowcount != len(batch):
            raise LeaseLost()
```

Điểm mấu chốt:

- Mỗi batch commit ngay → batch trước không bị rollback khi batch sau lỗi.
- Retry chỉ chọn `embedding IS NULL` → không gọi lại batch đã commit.
- Nếu provider trả thành công nhưng worker crash trước commit batch, batch đó có thể bị gọi lại; kế hoạch chỉ đảm bảo không re-embed dữ liệu đã commit.
- Guard `status='processing'` + `lease_owner` + `lease_expires_at > now()` ngăn worker cũ ghi sau khi mất lease.
- Nếu `rowcount != len(batch)` → dừng, không publish.

#### 4.6.5 Publish

Transaction riêng, **tuần tự trong cùng transaction** (không dùng CTE phụ thuộc thứ tự):

```sql
SELECT r.document_id, r.checksum, r.model
FROM document_index_runs r
JOIN documents d ON d.id = r.document_id
WHERE r.id = :id AND r.status = 'processing'
  AND r.lease_owner = :owner AND r.lease_expires_at > now()
  AND d.checksum = r.checksum AND NOT d.is_deleted
FOR UPDATE;
-- 0 row => LeaseLost/superseded; không ghi tiếp

SELECT count(*) FILTER (WHERE c.embedding IS NULL) AS missing,
       count(*) AS total
FROM document_chunks c
WHERE c.run_id = :id;
-- nếu model đã cấu hình và missing > 0: UPDATE cùng row thành retry/ CoverageIncomplete; COMMIT

UPDATE document_index_runs
SET is_active = false, status = 'obsolete'
WHERE is_active AND document_id = :document_id AND id <> :id;

UPDATE document_index_runs
SET is_active = true, attempts = 0, publish_attempts = 0,
    recovery_count = 0, last_error = NULL,
    lease_owner = NULL, lease_expires_at = NULL, heartbeat_at = NULL,
    status = CASE WHEN :total = 0 THEN 'empty' ELSE 'ready' END
WHERE id = :id AND status = 'processing'
  AND lease_owner = :owner AND lease_expires_at > now();
-- rowcount = 0 => LeaseLost; commit theo thứ tự deactivate rồi activate
```

- Nếu `RETURNING` rỗng: kiểm tra lại run dưới row lock. Nếu còn đúng owner/lease nhưng có chunk thiếu vector, chuyển `retry` với `CoverageIncomplete`; nếu checksum đổi/document bị xóa thì chuyển `obsolete` khi còn đúng owner; nếu mất lease thì dừng với `LeaseLost`. Không đổi trạng thái run của owner khác.
- Nếu còn chunk `embedding IS NULL` khi model đã cấu hình: không activate run; retry chỉ xử lý các chunk còn thiếu.
- Nếu `IntegrityError` do unique active index: rollback, sau đó trong transaction mới khóa row và chỉ khi còn `status='processing'`, đúng `lease_owner` và `lease_expires_at > now()` mới tăng `publish_attempts`, đặt `status='retry'`, `next_attempt=...`; rowcount 0 ⇒ `LeaseLost`. **Không gọi lại embed** vì chunk đã có vector.
- Nếu `publish_attempts >= INDEX_MAX_PUBLISH_RETRIES`: `status='failed'`, `last_error='PublishConflict: ...'`. Manual retry có thể reset.

#### 4.6.6 Retry sau lỗi

Mở session mới (không dùng session đã rollback):

```sql
UPDATE document_index_runs
SET status = 'retry',
    attempts = attempts + CASE WHEN :increment THEN 1 ELSE 0 END,
    next_attempt = now() + make_interval(secs => :wait),
    last_error = :error,
    lease_owner = NULL,
    lease_expires_at = NULL,
    heartbeat_at = NULL
WHERE id = :id
  AND status = 'processing'
  AND lease_owner = :owner
  AND lease_expires_at > now();
```

Mọi `mark_retry()`, `mark_rate_limited()`, `mark_failed()`, `mark_config_required()` và nhánh ghi nhận publish failure phải khóa row run bằng `SELECT ... FOR UPDATE` trong cùng transaction, rồi áp dụng guard `status='processing' AND lease_owner=:owner AND lease_expires_at > now()`. Nếu `rowcount = 0` thì ném `LeaseLost`, không đổi trạng thái hay tăng counter.

Với 429: `increment=False`, tăng `rate_limit_count`, set `last_rate_limited_at`.
Với transient: `increment=True`.
Với 4xx/`FileNotFoundError`: `status='failed'`, `attempts+1`, clear lease.
Với `OSError` khác: `status='retry'`, `attempts+1`, backoff.

### 4.7 Lease có owner, heartbeat và kiểm tra quyền sở hữu

#### 4.7.1 Vì sao không dùng `locked_at` + stale 30 phút

Một tài liệu lớn có thể:

- chunking lâu;
- chờ quota 60s nhiều lần;
- embed hàng trăm batch.

Tổng thời gian có thể vượt 30 phút. Nếu recovery dựa trên “quá 30 phút thì cấp lại”, worker cũ vẫn đang chạy và có thể ghi đè kết quả của worker mới. Lease + heartbeat + owner token giải quyết việc này.

#### 4.7.2 Cột mới

```sql
ALTER TABLE document_index_runs
  ADD COLUMN lease_owner uuid,
  ADD COLUMN lease_expires_at timestamptz,
  ADD COLUMN heartbeat_at timestamptz,
  ADD COLUMN rate_limit_count integer NOT NULL DEFAULT 0,
  ADD COLUMN last_rate_limited_at timestamptz,
  ADD COLUMN publish_attempts integer NOT NULL DEFAULT 0,
  ADD COLUMN recovery_count integer NOT NULL DEFAULT 0;

CREATE INDEX ix_document_run_lease
  ON document_index_runs(lease_expires_at)
  WHERE status = 'processing';
```

`lease_owner` là UUID sinh bằng `uuid.uuid4()` mỗi lần claim. Không dùng `pid` vì có thể trùng sau restart.

#### 4.7.3 Claim và heartbeat

Claim:

```sql
UPDATE document_index_runs
SET status = 'processing',
    lease_owner = :owner,
    lease_expires_at = now() + make_interval(secs => :lease_seconds),
    heartbeat_at = now()
WHERE id = :id;
```

Heartbeat task (chạy song song với vòng embed):

```python
async def heartbeat(run_id: int, owner: str):
    while True:
        await asyncio.sleep(settings.INDEX_HEARTBEAT_SECONDS)
        async with AsyncSessionLocal.begin() as db:
            result = await db.execute(text("""
                UPDATE document_index_runs
                SET lease_expires_at = now() + make_interval(secs => :lease),
                    heartbeat_at = now()
                WHERE id = :id
                  AND status = 'processing'
                  AND lease_owner = :owner
                  AND lease_expires_at > now()
            """), {...})
            if result.rowcount == 0:
                raise LeaseLost()
```

- `INDEX_LEASE_SECONDS` mặc định 120s.
- `INDEX_HEARTBEAT_SECONDS` mặc định 30s.
- Heartbeat dùng session riêng, không dùng session của batch.
- Có thể dùng `stop` event hoặc `task.cancel()`; nếu dùng cancel, nhớ bắt `CancelledError`.
- Nếu heartbeat thất bại (DB lỗi) → dừng công việc, không ghi tiếp; run sẽ được recovery khi hết lease.

#### 4.7.4 Guard mọi lần ghi

Mọi `UPDATE document_chunks` và publish phải kiểm tra lease. Chỉ dùng `EXISTS` có thể race với recovery, nên trong transaction ghi batch hãy khóa run row trước:

```sql
SELECT status, lease_owner, lease_expires_at
FROM document_index_runs
WHERE id = :run_id
FOR UPDATE;
```

Nếu `status <> 'processing'`, `lease_owner <> :owner` hoặc `lease_expires_at <= now()` → `LeaseLost`, rollback, không ghi chunk. Sau đó mới:

```sql
UPDATE document_chunks c
SET embedding = CAST(:embedding AS vector)
WHERE c.id = :chunk_id AND c.run_id = :run_id;
```

Publish cũng phải khóa/guard run row trong cùng transaction:

```sql
AND EXISTS (
  SELECT 1 FROM document_index_runs r
  WHERE r.id = :run_id
    AND r.status = 'processing'
    AND r.lease_owner = :owner
    AND r.lease_expires_at > now()
)
```

Nếu guard trả 0 row → `LeaseLost`:

- không publish;
- không mark failed;
- log `event=lease_lost run=... owner=...`;
- run đã bị worker khác/trigger xử lý.

#### 4.7.5 Recovery

Chạy khi worker start và định kỳ (ví dụ mỗi 60s):

```sql
UPDATE document_index_runs
SET status = CASE
      WHEN recovery_count + 1 >= :max_recoveries THEN 'failed'
      ELSE 'retry'
    END,
    last_error = CASE
      WHEN recovery_count + 1 >= :max_recoveries THEN 'LeaseRecoveryExceeded'
      ELSE last_error
    END,
    lease_owner = NULL,
    lease_expires_at = NULL,
    heartbeat_at = NULL,
    recovery_count = recovery_count + 1,
    next_attempt = now()
WHERE status = 'processing'
  AND lease_expires_at < now()
RETURNING id, document_id;
```

Quy tắc:

- Recovery **không tăng `attempts`** (crash/restart không phải lỗi nội dung).
- Nếu `recovery_count >= INDEX_MAX_RECOVERIES` (mặc định 5) → `status='failed'`, `last_error='LeaseRecoveryExceeded'`. Điều này tránh crash loop vô hạn.
- Manual retry reset `recovery_count`.
- Nếu worker cũ sống lại sau recovery, guard `lease_owner` sẽ chặn mọi ghi của nó.

#### 4.7.6 Tương tác với trigger

Khi document bị update:

- trigger set `status='obsolete'` cho run `processing`;
- heartbeat/guard của worker cũ trả 0 row → worker dừng;
- trigger insert run mới `pending` cho checksum mới.

Worker cũ không được “cố publish” run đã obsolete. Publish guard đã kiểm tra `status='processing'`, nên an toàn.

---

### 4.8 State machine, unique index và các call site

#### 4.8.1 State machine

```text
pending ──claim──► processing ──publish──► ready | empty
   ▲                    │
   │                    ├── 429/transient ──► retry
   │                    ├── 4xx/FileNotFoundError ► failed
   │                    └── superseded ─────► obsolete
   │
   └──── manual retry ── failed
```

- `ready`: có chunk + embedding, đang active.
- `empty`: không có chunk (tài liệu rỗng/không trích được nội dung).
- `obsolete`: bị thay thế bởi run mới hoặc document đổi nội dung.
- `processing`: đang có worker sở hữu lease.

#### 4.8.2 Đổi unique index

Hiện tại:

```sql
CREATE UNIQUE INDEX uq_document_pending_run
  ON document_index_runs(document_id) WHERE status IN ('pending','retry');
```

Đổi thành:

```sql
DROP INDEX uq_document_pending_run;

CREATE UNIQUE INDEX uq_document_open_run
  ON document_index_runs(document_id)
  WHERE status IN ('pending','retry','processing');
```

Lý do: nếu `processing` không nằm trong index, trigger hoặc `schedule_model_change()` có thể tạo run thứ hai cho cùng document, dẫn đến hai worker cùng embed một tài liệu.

Kiểm tra dữ liệu trước khi tạo index:

```sql
SELECT document_id, count(*)
FROM document_index_runs
WHERE status IN ('pending','retry','processing')
GROUP BY document_id
HAVING count(*) > 1;
```

Kỳ vọng: 0 row. Nếu có, xử lý thủ công trước khi migrate.

#### 4.8.3 `schedule_model_change()`

Sửa điều kiện `NOT EXISTS`:

```sql
AND NOT EXISTS (
  SELECT 1 FROM document_index_runs queued
  WHERE queued.document_id = d.id
    AND queued.status IN ('pending','retry','processing')
)
```

Ghi chú:

- Nếu đang có run `processing` với model cũ, run model mới sẽ **không được queue** cho đến khi run cũ xong. Đây là hành vi chấp nhận được: tránh hai run cùng document.
- `run()` hiện chỉ gọi `schedule_model_change()` một lần lúc start. Nếu muốn bắt model change khi worker đang chạy lâu, gọi định kỳ (ví dụ mỗi 60s) trong `run()`. Không bắt buộc trong phase đầu.

#### 4.8.4 Trigger `queue_document_index`

Trigger hiện tại đã đúng thứ tự:

1. `UPDATE ... SET status='obsolete' WHERE document_id=NEW.id AND status <> 'obsolete'` → giải phóng unique index (kể cả `processing`);
2. `INSERT ... ON CONFLICT DO NOTHING` → tạo run mới.

Cần test lại với index mới:

- document update khi đang `processing` → run cũ `obsolete`, run mới `pending`;
- worker cũ nhận `LeaseLost`, không ghi;
- run mới được xử lý bình thường.

#### 4.8.5 Endpoint retry

`document_insights.retry_index()` hiện update `failed → pending`. Với index mới, nếu đã có run `processing`/`pending`/`retry`, update này có thể vi phạm unique index. Sửa:

```sql
UPDATE document_index_runs
SET status='pending', attempts=0, publish_attempts=0,
    recovery_count=0, next_attempt=now(), last_error=NULL
WHERE document_id=:doc
  AND checksum=(SELECT checksum FROM documents WHERE id=:doc)
  AND status='failed'
  AND id = (
    SELECT id FROM document_index_runs
    WHERE document_id=:doc AND status='failed'
    ORDER BY id DESC LIMIT 1
  )
  AND NOT EXISTS (
    SELECT 1 FROM document_index_runs open
    WHERE open.document_id=:doc
      AND open.status IN ('pending','retry','processing')
  );
```

Nếu không update row nào, trả `queued=false` và status hiện tại. Không trả 500.

#### 4.8.6 API và frontend

`document_query_service.py` lấy status gần nhất. Khi run đang `processing` và chưa có active run, API sẽ trả `processing`. Frontend hiện chỉ hiểu `pending/retry` là đang xử lý.

Chọn một trong hai:

**Cách A — map ở backend (khuyến nghị, ít thay đổi):**

```sql
CASE WHEN r.status = 'processing' THEN 'pending' ELSE r.status END AS status
```

Áp dụng ở:

- `document_query_service.py` (danh sách tài liệu);
- `evidence_search.run_info()` (chi tiết/insights).

Ưu điểm: không sửa frontend; `processing` chỉ là trạng thái nội bộ.

**Cách B — thêm `processing` vào frontend:**

- `TabInsights.tsx`: `["pending", "retry", "processing"]`;
- `AiSummarySection.tsx`, `QuestionAnswerPanel.tsx`: thêm nhãn “Đang xử lý”;
- có thể hiển thị tiến độ batch nếu muốn.

Nếu chọn A, không cần sửa frontend. Nếu chọn B, phải test cả 3 component.

#### 4.8.7 Các nơi khác cần rà

- `document_query_service.py`: `DISTINCT ON` + status mapping.
- `evidence_search.run_info()`: `coalesce(active.status, latest.status, 'pending')`; map `processing`.
- `document_insights.retry_index()`: guard unique index.
- `schedule_model_change()`: thêm `processing`.
- Test `test_document_list_index_status_contract.py`: thêm case `processing` → `pending`.
- Bất kỳ query nào lọc `status IN ('pending','retry')` cần xem có nên thêm `processing` hay không.

---

### 4.9 Ưu tiên tài liệu mới: mặc định FIFO, ưu tiên có giới hạn

#### 4.9.1 Mặc định giữ FIFO

Trong Phase 1–2, giữ nguyên:

```sql
ORDER BY r.next_attempt, r.id
```

Lý do:

- FIFO không làm backlog cũ chờ vô hạn.
- Chưa có số liệu chứng minh tài liệu mới cần ưu tiên tuyệt đối.
- Ít thay đổi, ít rủi ro.

#### 4.9.2 Nếu cần ưu tiên

Không dùng “newest-first tuyệt đối” (`CASE WHEN attempts=0 THEN 0 ELSE 1 END, created_at DESC`) vì backlog cũ có thể chờ vô hạn khi upload liên tục.

Dùng **weighted lanes**:

- 5 run mới : 1 run backlog (cấu hình `INDEX_NEW_PER_BACKLOG=5`);
- Nếu lane được chọn rỗng → fallback lane còn lại;
- Có thể lưu counter trong bảng nhỏ `index_scheduler_state` hoặc trong process nếu chỉ chạy một worker.

Pseudo-code:

```text
picks += 1
if picks % (new_per_backlog + 1) == 0:
    try backlog lane
    if empty: try new lane
else:
    try new lane
    if empty: try backlog lane
```

“New lane” = `attempts = 0`; “backlog lane” = `attempts > 0`.

#### 4.9.3 Aging (tuỳ chọn, chỉ khi backlog nhỏ)

Có thể dùng công thức:

```sql
ORDER BY
  r.next_attempt
  + CASE WHEN r.attempts > 0
         THEN make_interval(secs => :backlog_penalty)
         ELSE interval '0' END
  - LEAST(
      greatest(now() - r.next_attempt, interval '0'),
      make_interval(secs => :backlog_penalty)
    ),
  r.id
```

Nhưng lưu ý: nếu backlog có hàng trăm run cũ, tất cả đều có `next_attempt` trong quá khứ và đều thắng tài liệu mới. Aging chỉ tránh starvation khi backlog nhỏ. Với backlog lớn, dùng weighted lanes.

#### 4.9.4 Không đưa priority vào Phase 1

Priority là tối ưu, không phải điều kiện đúng đắn. Làm sau khi đã có batch commit + lease + limiter ổn định.

---

### 4.10 Mở rộng công suất: paid tier trước, key pool sau

#### 4.10.1 Key pool không nằm trong lộ trình mặc định

Lý do:

- Quota tính theo **project**, không theo API key. Nhiều key cùng project không tăng quota.
- Nhiều project → phức tạp vận hành, cấu hình, giám sát.
- Search cũng tiêu quota; key pool phải chia sẻ limiter theo project, không chỉ theo key.
- Có thể vi phạm tinh thần free tier nếu tạo nhiều project chỉ để lách quota.

Chỉ cân nhắc khi:

- đã đo được throughput cần thiết;
- có nhiều project hợp lệ với quota độc lập;
- đã làm xong limiter dùng chung + lease + batch commit.

#### 4.10.2 Paid tier

Gemini embedding có giá khoảng **$0.15 / 1M input token** (kiểm tra lại tại thời điểm mua). Ví dụ:

- 1 tài liệu 1.000 chunk × 500 token = 500.000 token ≈ **$0.075**;
- 100 tài liệu tương tự ≈ **$7.5**.

Với đồ án, paid tier thường rẻ hơn nhiều so với thời gian viết key pool + vận hành nhiều project. Tier trả phí có RPM/TPM/RPD cao hơn; vẫn nên giữ limiter để tránh chi phí bất ngờ.

#### 4.10.3 Batch API cho backlog

Nếu Gemini Batch API hỗ trợ embedding tại thời điểm triển khai:

- dùng cho tài liệu cũ/backlog không cần kết quả ngay;
- không dùng cho upload cần search ngay;
- kiểm tra giới hạn và định dạng đầu ra trước khi cam kết.

#### 4.10.4 Local model

BGE-M3 hoặc multilingual-e5 hỗ trợ tiếng Việt, không quota, nhưng:

- cần CPU/GPU đủ mạnh;
- phải re-embed toàn bộ nếu đổi model/dimension;
- cần đánh giá chất lượng retrieval trước khi đổi.

Không nằm trong phạm vi bản kế hoạch này.

---

## 5. Kế hoạch sửa file chi tiết

### 5.1 Tổng hợp file thay đổi

| File | Thay đổi | Phase |
|---|---|---|
| `backend/app/services/embedding_errors.py` | **Mới**: exception typed dùng chung, tránh circular import | 1 |
| `backend/app/services/embedding_rate_limit.py` | **Mới**: parser `Retry-After`/`retryDelay`/`quotaId`, `QuotaLimiter` DB, tính midnight Pacific | 1, 3 |
| `backend/app/services/embedding_gateway.py` | **Mới**: cổng chung cho worker/search, cache query, acquire/penalize | 3 |
| `backend/app/services/embedding_service.py` | Bỏ retry nội bộ; exception typed; log lỗi; 1 HTTP call | 1 |
| `backend/app/services/index_worker.py` | Tách claim/collect/embed/publish; lease; retry policy; recovery | 2 |
| `backend/app/services/evidence_search.py` | Dùng gateway; cache; bắt `EmbeddingError`; log/degrade; map status | 3 |
| `backend/app/services/document_query_service.py` | Map `processing` → `pending` | 2 |
| `backend/app/routers/document_insights.py` | Guard unique index khi retry | 2 |
| `backend/app/core/config.py` | Thêm cấu hình quota/lease/cache | 1–3 |
| `.env.example` | Mẫu cấu hình mới | 1 |
| `.env` | Giá trị thật, lấy từ AI Studio | 1 |
| `alembic/versions/<lease>_index_run_lease.py` | Lease, counters, unique index | 2 |
| `alembic/versions/<quota>_embedding_quota_cache.py` | Quota windows, query cache | 3 |
| `backend/tests/test_embedding_rate_limit.py` | **Mới**: parser + limiter | 1, 3 |
| `backend/tests/test_embedding_gateway.py` | **Mới**: cache, degrade, quota wait | 3 |
| `backend/tests/test_embedding_service.py` | Cập nhật: không retry, typed errors | 1 |
| `backend/tests/test_document_indexing.py` | Cập nhật: 429, batch commit, lease, publish | 2 |
| `backend/tests/test_document_list_index_status_contract.py` | Thêm case `processing` | 2 |
| `docs/.../ke-hoach-vuot-block.md` | Tài liệu này | — |

### 5.2 `backend/app/services/embedding_rate_limit.py` (mới)

Nội dung:

```python
"""Retry-After parsing and shared RPM/TPM/RPD quota limiting."""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import text

from app.core.database import AsyncSessionLocal
from app.core.config import settings

PACIFIC = ZoneInfo("America/Los_Angeles")


@dataclass(frozen=True)
class RetryDecision:
    seconds: float
    source: str
    scope: str
    quota_id: str | None = None
    raw: str | None = None


def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    ...


def parse_retry_delay_from_body(payload: dict | None) -> float | None:
    ...


def parse_quota_scope(payload: dict | None) -> tuple[str, str | None]:
    ...


def retry_decision(
    response: httpx.Response | None,
    *,
    attempt: int,
    now: datetime | None = None,
    base: float = 5.0,
    rate_limit_fallback: float = 60.0,
    cap: float = 900.0,
    jitter: float = 0.2,
) -> RetryDecision:
    ...


def seconds_until_pacific_midnight(now: datetime | None = None) -> float:
    ...


class QuotaLimiter:
    async def acquire(
        self,
        *,
        scope: str,
        tokens: int,
        caller: str,
        max_wait: float,
    ) -> float:
        ...

    async def penalize(
        self,
        *,
        scope: str,
        seconds: float,
        reason: str,
    ) -> None:
        ...
```

Chi tiết parse:

- `parse_retry_after`:
  - thử `float(value)` trước;
  - nếu fail, `parsedate_to_datetime(value)`;
  - date naive → gán UTC;
  - `max(0, (date - now).total_seconds())`.
- `parse_retry_delay_from_body`:
  - duyệt `payload["error"]["details"]`;
  - tìm `"@type"` chứa `RetryInfo` hoặc key `retryDelay`;
  - regex `^([0-9]+(?:\.[0-9]+)?)s$`.
- `parse_quota_scope`:
  - duyệt `details` tìm `QuotaFailure.violations`;
  - lấy `quotaId` đầu tiên;
  - `"PerDay" in quota_id` → `day`; `"PerMinute" in quota_id` → `minute`; còn lại `unknown`.
  - Không hardcode tên quota cụ thể; Google có thể đổi.
- `retry_decision`:
  - 429: header → body `retryDelay` → `rate_limit_fallback`;
  - nếu `scope == "day"` → `seconds_until_pacific_midnight`;
  - nếu 5xx: `min(cap, base * 2**attempt)`;
  - server delay/reset: cộng jitter không âm; fallback 429 có jitter riêng; không cắt thời hạn server;
  - `max(1.0, seconds)`.
- `QuotaLimiter`:
  - đọc `settings.EMBEDDING_RPM_LIMIT`, `TPM`, `RPD`, `SAFETY_FACTOR`, `REQUEST_BURST`;
  - `scope` row lazy insert;
  - `SELECT ... FOR UPDATE`, refill, tính wait, update, commit;
  - nếu `max_wait` vượt → raise `EmbeddingQuotaWait` (import từ `embedding_service` hoặc module exceptions riêng).

```python
def quota_scope(project_id: str, model: str) -> str:
    if not project_id.strip() or not model.strip():
        raise EmbeddingConfigurationError("GEMINI_PROJECT_ID/model bắt buộc")
    return f"{project_id}|{model}"
```

**Tránh circular import:** đặt exception trong `embedding_errors.py`; `embedding_rate_limit` chỉ import exception, không import gateway. `embedding_service` import parser từ `embedding_rate_limit` và exception từ `embedding_errors`.

### 5.3 `backend/app/services/embedding_service.py`

**Giữ nguyên:**

- `model_key()`;
- Bearer auth;
- validate số lượng vector, NaN/Inf, vector toàn 0;
- sort theo `index`;
- timeout cấu hình được.

**Thay đổi:**

- `embed(texts, *, api_key: str | None = None)` chỉ gọi **một lần**, không retry.
- 429:
  ```python
  decision = retry_decision(response, attempt=0)
  raise EmbeddingRateLimited(
      seconds=decision.seconds,
      scope=decision.scope,
      quota_id=decision.quota_id,
      raw=decision.raw,
  )
  ```
- 5xx/timeout/connect:
  ```python
  raise EmbeddingTransientError(status=response.status_code)
  ```
- 4xx khác:
  ```python
  raise EmbeddingClientError(status=response.status_code, body=response.text[:500])
  ```
- Response sai:
  ```python
  raise EmbeddingResponseError("sai số lượng embedding")
  ```
- Log:
  ```python
  log.warning(
      "event=embedding_http_error status=%s retry_after=%s body=%s",
      response.status_code,
      response.headers.get("Retry-After"),
      response.text[:300],
  )
  ```
- Không log API key, không log toàn bộ input.

**Vì sao bỏ retry nội bộ:**

- Tránh 2 tầng retry (3 lần trong service × 5 lần worker).
- Worker cần biết `retry_after`/`scope` để đặt `next_attempt` và không tăng `attempts`.
- Search cần biết để fallback ngay, không chờ 3 lần.

### 5.4 `backend/app/services/embedding_gateway.py` (mới)

Cổng chung để worker và search không gọi trực tiếp `embedding_service.embed()`:

```python
async def embed_for_worker(
    texts: list[str],
    *,
    run_id: int,
    batch_no: int,
) -> list[list[float]]:
    ...

async def embed_for_search(texts: list[str]) -> list[list[float]]:
    ...
```

`embed_for_worker`:

```python
tokens = estimate_tokens(texts)
deadline = monotonic() + settings.EMBEDDING_INLINE_WAIT_SECONDS
while True:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise EmbeddingQuotaWait(settings.EMBEDDING_INLINE_WAIT_SECONDS)
    wait = await limiter.acquire(
        scope=quota_scope(settings.GEMINI_PROJECT_ID, settings.EMBEDDING_MODEL),
        tokens=tokens, caller="worker", max_wait=remaining,
    )
    if wait == 0:  # quota đã reserve; chỉ lúc này mới gọi provider
        break
    await asyncio.sleep(min(wait, remaining))

try:
    return await embedding_service.embed(texts)
except EmbeddingRateLimited as exc:
    await limiter.penalize(
        scope=quota_scope(settings.GEMINI_PROJECT_ID, settings.EMBEDDING_MODEL),
        seconds=exc.seconds,
        reason=exc.scope,
    )
    raise
```

`embed_for_search`:

```python
exact_provider_input = texts[0]
key = query_hash(embedding_service.model_key(), exact_provider_input)
cached = await query_cache.get(key)
if cached:
    return [cached]

deadline = monotonic() + settings.EMBEDDING_SEARCH_MAX_WAIT_SECONDS
while True:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise EmbeddingQuotaWait(settings.EMBEDDING_SEARCH_MAX_WAIT_SECONDS)
    wait = await limiter.acquire(
        scope=quota_scope(settings.GEMINI_PROJECT_ID, settings.EMBEDDING_MODEL),
        tokens=estimate_tokens(texts), caller="search", max_wait=remaining,
    )
    if wait == 0:
        break
    await asyncio.sleep(min(wait, remaining))

try:
    vectors = await embedding_service.embed(texts)
except EmbeddingRateLimited as exc:
    await limiter.penalize(...)
    raise

await query_cache.put(key, vectors[0])
return vectors
```

`estimate_tokens`:

```python
def estimate_tokens(texts: list[str]) -> int:
    # Ước lượng thiên về an toàn cho tiếng Việt; calibrate bằng usage nếu có.
    return sum(max(1, math.ceil(len(t) / 2.5)) for t in texts)
```

Ghi chú:

- Đây là ước lượng, không phải tokenizer chính xác. Log `est_tokens` và (nếu response có `usage.prompt_tokens`) log tỷ lệ để hiệu chỉnh.
- Nếu batch ước lượng vượt `EMBEDDING_MAX_TOKENS_PER_REQUEST`, worker phải chia batch trước khi gọi gateway.
- Search chỉ embed 1 query; cache theo `model_key`.

### 5.5 `backend/app/services/index_worker.py`

Tách `step()` thành các hàm:

```python
import contextlib
import uuid

async def claim_run(document_id: int | None, owner: str) -> dict | None: ...
async def collect_and_store(row: dict) -> None: ...
async def embed_pending_batches(row: dict, owner: str) -> None: ...
async def publish_run(row: dict, owner: str) -> bool: ...
async def mark_rate_limited(row: dict, owner: str, wait: float, error: str) -> None: ...
async def mark_retry(row: dict, owner: str, wait: float, error: str, increment: bool) -> None: ...
async def mark_failed(row: dict, owner: str, error: str) -> None: ...
async def mark_config_required(row: dict, owner: str, error: str) -> None: ...  # failed cấu hình + alert; manual retry sau khi sửa
async def recover_stale_leases() -> int: ...
```

`step()`:

```python
owner = str(uuid.uuid4())
row = await claim_run(document_id, owner)  # SELECT + processing/lease UPDATE atomic
if not row:
    return False
async def supervised_work():
    main = asyncio.create_task(run_owned_work(row, owner))
    hb = asyncio.create_task(heartbeat(row["id"], owner))
    try:
        done, _ = await asyncio.wait({main, hb}, return_when=asyncio.FIRST_COMPLETED)
        if hb in done:
            await hb  # truyền lỗi heartbeat gốc, không bọc ExceptionGroup
            raise LeaseLost()  # heartbeat không được kết thúc trước công việc
        await main
    finally:
        main.cancel()
        hb.cancel()
        await asyncio.gather(main, hb, return_exceptions=True)

try:
    await supervised_work()
except EmbeddingQuotaWait as exc:
    await mark_rate_limited(row, owner, exc.seconds, f"QuotaWait: wait={exc.seconds:.1f}s")
except EmbeddingRateLimited as exc:
    await mark_rate_limited(
        row, owner, exc.seconds,
        f"RateLimited: scope={exc.scope} wait={exc.seconds:.1f}s",
    )
except EmbeddingRequestTooLarge as exc:
    await mark_config_required(row, owner, f"ConfigRequired: input_limit={exc}")
except EmbeddingConfigurationError as exc:
    await mark_failed(row, owner, f"ConfigError: {exc}")
except EmbeddingClientError as exc:
    await mark_failed(row, owner, f"ClientError: {exc}")
except FileNotFoundError as exc:
    await mark_failed(row, owner, f"SourceMissing: {exc}")
except OSError as exc:
    await mark_retry(
        row, owner,
        settings.EMBEDDING_RETRY_BASE_SECONDS,
        f"OSError: {exc}",
        increment=True,
    )
except LeaseLost:
    log.warning("event=lease_lost run=%s owner=%s", row["id"], owner)
except Exception as exc:
    decision = retry_decision(
        getattr(exc, "response", None),
        attempt=row["attempts"] + 1,
        base=settings.EMBEDDING_RETRY_BASE_SECONDS,
        rate_limit_fallback=settings.EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS,
        cap=settings.EMBEDDING_RETRY_MAX_SECONDS,
        jitter=settings.EMBEDDING_RETRY_JITTER,
    )
    await mark_retry(
        row, owner, decision.seconds,
        f"{type(exc).__name__}: {exc}",
        increment=True,
    )
finally:
    # supervised_work đã hủy task còn lại và chờ cleanup.
    pass
return True
```

Lưu ý:

- `owner` phải sinh **trước** `claim_run(owner)`. `claim_run` bắt buộc gộp SELECT + UPDATE lease trong một transaction ngắn, lock row và commit trước khi gọi API.
- Heartbeat và công việc chính phải chạy dưới structured concurrency/supervision; heartbeat failure cancel/stop main ngay, không chỉ await trong `finally`.
- Nếu `mark_rate_limited`/`mark_retry` mở session mới, không dùng session đã rollback.
- `recover_stale_leases()` gọi ở `run()` trước vòng lặp và định kỳ mỗi 60s.
- `run()` vẫn giữ `--once` và `--document-id`.

**Thay đổi selection:**

- `status IN ('pending','retry')` (không thêm `processing`; `processing` chỉ được recovery chuyển về `retry`).
- `ORDER BY next_attempt, id` (FIFO).
- `FOR UPDATE OF r SKIP LOCKED`.

**Không gọi `schedule_model_change()` trong mỗi step** để tránh query thừa; gọi lúc start và định kỳ nếu cần.

### 5.6 `backend/app/core/config.py`

Thêm sau `INDEX_MAX_RETRIES`:

```python
# --- Embedding quota (0 = tắt giới hạn phía client) ---
EMBEDDING_RPM_LIMIT: int = Field(default=0, ge=0)
EMBEDDING_TPM_LIMIT: int = Field(default=0, ge=0)
EMBEDDING_RPD_LIMIT: int = Field(default=0, ge=0)
EMBEDDING_QUOTA_SAFETY_FACTOR: float = Field(default=0.85, gt=0, le=1)
EMBEDDING_REQUEST_BURST: int = Field(default=5, ge=1)
EMBEDDING_MAX_TOKENS_PER_REQUEST: int = Field(default=0, ge=0)
EMBEDDING_INLINE_WAIT_SECONDS: float = Field(default=90, ge=0)
EMBEDDING_SEARCH_MAX_WAIT_SECONDS: float = Field(default=1.5, ge=0)
EMBEDDING_TIMEOUT_SECONDS: float = Field(default=45, gt=0)
EMBEDDING_RETRY_BASE_SECONDS: float = Field(default=5, gt=0)
EMBEDDING_RETRY_MAX_SECONDS: float = Field(default=900, gt=0)
EMBEDDING_RETRY_JITTER: float = Field(default=0.2, ge=0, le=1)
EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS: float = Field(default=60, gt=0)
EMBEDDING_QUERY_CACHE_TTL_SECONDS: int = Field(default=604800, ge=0)
GEMINI_PROJECT_ID: str = ""  # validate không rỗng khi bật limiter/gateway quota

# --- Index worker lease ---
INDEX_LEASE_SECONDS: int = Field(default=120, ge=30)
INDEX_HEARTBEAT_SECONDS: int = Field(default=30, ge=5)
INDEX_MAX_PUBLISH_RETRIES: int = Field(default=10, ge=1)
INDEX_MAX_RECOVERIES: int = Field(default=5, ge=1)
INDEX_NEW_PER_BACKLOG: int = Field(default=0, ge=0)  # 0 = FIFO
```

Ghi chú:

- `EMBEDDING_RPM_LIMIT=0` không có nghĩa là “quota vô hạn”; nghĩa là **không giới hạn phía client**. Nếu AI Studio báo 429, vẫn xử lý phản ứng.
- `GEMINI_PROJECT_ID` là cấu hình bắt buộc của app; validate không rỗng và dùng cùng project đã khai báo trong AI Studio.
- Nên đặt `EMBEDDING_*_LIMIT` thấp hơn quota thật một khoảng an toàn (ví dụ 85–90%).
- `EMBEDDING_MAX_TOKENS_PER_REQUEST=0` → không tự suy ra từ TPM; phải lấy giới hạn input per request/model từ tài liệu model hoặc cấu hình provider. TPM thấp chỉ làm limiter chờ/retry, không biến thành `RequestTooLarge` hay `failed`.
- `INDEX_LEASE_SECONDS` phải lớn hơn thời gian một HTTP call tối đa (45s) + margin; heartbeat 30s giữ lease luôn tươi.

### 5.7 `.env.example` và `.env`

Thêm vào `.env.example`:

```env
# Lấy từ AI Studio > Rate limits cho đúng project/model.
# 0 = tắt giới hạn phía client; chỉ xử lý 429 phản ứng.
EMBEDDING_RPM_LIMIT=0
EMBEDDING_TPM_LIMIT=0
EMBEDDING_RPD_LIMIT=0
EMBEDDING_QUOTA_SAFETY_FACTOR=0.85
EMBEDDING_REQUEST_BURST=5
EMBEDDING_MAX_TOKENS_PER_REQUEST=0
EMBEDDING_INLINE_WAIT_SECONDS=90
EMBEDDING_SEARCH_MAX_WAIT_SECONDS=1.5
EMBEDDING_TIMEOUT_SECONDS=45
EMBEDDING_RETRY_BASE_SECONDS=5
EMBEDDING_RETRY_MAX_SECONDS=900
EMBEDDING_RETRY_JITTER=0.2
EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS=60
EMBEDDING_QUERY_CACHE_TTL_SECONDS=604800

INDEX_LEASE_SECONDS=120
INDEX_HEARTBEAT_SECONDS=30
INDEX_MAX_PUBLISH_RETRIES=10
INDEX_MAX_RECOVERIES=5
INDEX_NEW_PER_BACKLOG=0
GEMINI_PROJECT_ID=your-gemini-project-id
```

Trong `.env` thật:

- Điền `EMBEDDING_RPM_LIMIT`, `TPM`, `RPD` theo AI Studio.
- Giữ `EMBEDDING_BATCH_SIZE=8`; chỉ giảm xuống 4 nếu batch vượt giới hạn input per request/model. Nếu chỉ TPM thấp, limiter chờ/refill hoặc đưa run về `retry`, không đánh dấu `failed`.
- Không đặt limit cao hơn quota thật.

### 5.8 Migration

Kiểm tra head hiện tại:

```bash
cd /Users/caotiendattx/Developer/Foundation-Project
PYTHONPATH=backend .venv/bin/python -m alembic heads
# f2c3d4e5a6b7 (head)
```

#### 5.8.1 Migration A — lease, counters, unique index

File gợi ý: `alembic/versions/<new>_index_run_lease.py`

```python
"""Add lease, counters and open-run unique index."""

from alembic import op

revision = "<new_lease>"
down_revision = "f2c3d4e5a6b7"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE document_index_runs
          ADD COLUMN lease_owner uuid,
          ADD COLUMN lease_expires_at timestamptz,
          ADD COLUMN heartbeat_at timestamptz,
          ADD COLUMN rate_limit_count integer NOT NULL DEFAULT 0,
          ADD COLUMN last_rate_limited_at timestamptz,
          ADD COLUMN publish_attempts integer NOT NULL DEFAULT 0,
          ADD COLUMN recovery_count integer NOT NULL DEFAULT 0
    """)
    op.execute("DROP INDEX IF EXISTS uq_document_pending_run")
    op.execute("""
        CREATE UNIQUE INDEX uq_document_open_run
          ON document_index_runs(document_id)
          WHERE status IN ('pending','retry','processing')
    """)
    op.execute("""
        CREATE INDEX ix_document_run_lease
          ON document_index_runs(lease_expires_at)
          WHERE status = 'processing'
    """)


def downgrade():
    op.execute("DROP INDEX IF EXISTS ix_document_run_lease")
    op.execute("DROP INDEX IF EXISTS uq_document_open_run")
    op.execute("""
        CREATE UNIQUE INDEX uq_document_pending_run
          ON document_index_runs(document_id)
          WHERE status IN ('pending','retry')
    """)
    op.execute("""
        ALTER TABLE document_index_runs
          DROP COLUMN IF EXISTS recovery_count,
          DROP COLUMN IF EXISTS publish_attempts,
          DROP COLUMN IF EXISTS last_rate_limited_at,
          DROP COLUMN IF EXISTS rate_limit_count,
          DROP COLUMN IF EXISTS heartbeat_at,
          DROP COLUMN IF EXISTS lease_expires_at,
          DROP COLUMN IF EXISTS lease_owner
    """)
```

Trước khi migrate:

```sql
-- Phải trả về 0 row
SELECT document_id, count(*)
FROM document_index_runs
WHERE status IN ('pending','retry','processing')
GROUP BY document_id
HAVING count(*) > 1;
```

Nếu có duplicate, xử lý thủ công (giữ run mới nhất, obsolete run cũ) trước khi tạo unique index.

Lưu ý vận hành:

- Bảng hiện có khoảng vài nghìn row; `ALTER TABLE` và tạo index sẽ nhanh.
- Nếu muốn không khóa ghi trong production, dùng `CREATE UNIQUE INDEX CONCURRENTLY` ngoài transaction; nhưng Alembic mặc định chạy trong transaction. Với quy mô hiện tại, cách thường là đủ.
- `ADD COLUMN ... DEFAULT` trên PostgreSQL 11+ không rewrite bảng.

#### 5.8.2 Migration B — quota windows và query cache

File gợi ý: `alembic/versions/<new>_embedding_quota_cache.py`

```python
"""Add shared embedding quota windows and query embedding cache."""

from alembic import op

revision = "<new_quota>"
down_revision = "<new_lease>"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE embedding_quota_windows (
          scope text PRIMARY KEY,
          request_tokens double precision NOT NULL,
          request_refilled_at timestamptz NOT NULL DEFAULT now(),
          token_tokens double precision NOT NULL,
          token_refilled_at timestamptz NOT NULL DEFAULT now(),
          day date NOT NULL,
          day_requests integer NOT NULL DEFAULT 0,
          blocked_until timestamptz,
          updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE embedding_query_cache (
          query_hash text NOT NULL,
          model_key text NOT NULL,
          embedding vector NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (query_hash, model_key)
        )
    """)
    op.execute("""
        CREATE INDEX ix_embedding_query_cache_created
          ON embedding_query_cache(created_at)
    """)


def downgrade():
    op.execute("DROP TABLE IF EXISTS embedding_query_cache")
    op.execute("DROP TABLE IF EXISTS embedding_quota_windows")
```

`vector` extension đã được bật ở migration `f2c3d4e5a6b7`.

### 5.9 Các call site cần sửa

#### 5.9.1 `evidence_search.vectors()`

- Dùng `embedding_gateway.embed_for_search`.
- Bắt `EmbeddingError` (base class), không chỉ `httpx.HTTPError`.
- Log `event=embedding_skipped caller=search reason=...`.
- Trả `[]` để endpoint tiếp tục keyword search.
- Không log raw query; chỉ `query_hash`.

#### 5.9.2 `evidence_search.run_info()`

- Map `processing` → `pending`:
  ```sql
  CASE WHEN coalesce(active.status, latest.status, 'pending') = 'processing'
       THEN 'pending'
       ELSE coalesce(active.status, latest.status, 'pending') END AS status
  ```
- Hoặc map trong Python sau khi lấy row.

#### 5.9.3 `document_query_service.py`

- Map `processing` → `pending` trong query status gần nhất.
- Test contract danh sách tài liệu vẫn trả `pending/retry/ready/empty/failed`, không lộ `processing` nếu chọn cách A.

#### 5.9.4 `document_insights.retry_index()`

- Thêm `NOT EXISTS` open run (pending/retry/processing) như mục 4.8.5.
- Nếu không update được, trả `queued=false`, status hiện tại; không 500.

#### 5.9.5 `schedule_model_change()`

- Thêm `processing` vào `NOT EXISTS`.
- Có thể gọi định kỳ trong `run()` nếu muốn bắt model change khi worker chạy lâu.

#### 5.9.6 Frontend (chỉ nếu chọn cách B)

- `frontend/digital-library/src/components/shared/documents/DocumentDetail/tabs/TabInsights.tsx`
  - `isPending`: thêm `"processing"`.
  - `statusLabel`/`statusVariant`: thêm nhãn “Đang xử lý”.
- `frontend/digital-library/src/components/shared/documents/DocumentDetail/tabs/AiSummarySection.tsx`
- `frontend/digital-library/src/components/shared/ai/QuestionAnswerPanel.tsx`

Nếu chọn cách A (map ở backend), không cần sửa frontend.

### 5.10 Test

#### 5.10.1 `backend/tests/test_embedding_rate_limit.py` (mới)

Parser:

- `test_parse_retry_after_integer`
- `test_parse_retry_after_float`
- `test_parse_retry_after_http_date_future`
- `test_parse_retry_after_http_date_past_returns_zero`
- `test_parse_retry_after_invalid_returns_none`
- `test_parse_google_retry_delay`
- `test_parse_quota_scope_per_day`
- `test_parse_quota_scope_per_minute`
- `test_retry_decision_prefers_header`
- `test_retry_decision_uses_body_when_header_missing`
- `test_retry_decision_day_scope_uses_pacific_midnight`
- `test_retry_decision_fallback_adds_nonnegative_jitter_without_server_deadline_cap`
- `test_seconds_until_pacific_midnight_handles_dst`

Limiter (unit, fake clock/session nếu có thể):

- `test_limiter_disabled_when_limits_zero`
- `test_refill_request_tokens`
- `test_refill_token_tokens`
- `test_wait_when_rpm_exceeded`
- `test_wait_when_tpm_exceeded`
- `test_wait_until_pacific_midnight_when_rpd_exceeded`
- `test_penalize_blocks_all_acquires`
- `test_acquire_raises_quota_wait_when_wait_exceeds_max`
- `test_tpm_wait_does_not_raise_request_too_large_or_fail`
- `test_request_input_limit_is_distinct_from_tpm_limit`
- `test_single_chunk_over_bucket_capacity_fails_with_config_required_not_content_error`
- `test_estimate_tokens_is_conservative`

#### 5.10.2 `backend/tests/test_embedding_service.py` (cập nhật)

Đổi các test cũ:

- `test_embed_retries_rate_limit_after_retry_after` → `test_embed_raises_rate_limited_with_retry_after`.
- `test_embed_retries_connection_errors` → `test_embed_raises_transient_on_connect_error`.
- `test_embed_does_not_retry_client_errors` → `test_embed_raises_client_error_on_400`.
- Giữ: auth header, empty input, model key, sort index, wrong row count, invalid vector.

Thêm:

- `test_embed_parses_retry_delay_from_429_body`
- `test_embed_parses_quota_scope_day`
- `test_embed_does_not_sleep` (mock `asyncio.sleep`, assert không gọi)

#### 5.10.3 `backend/tests/test_embedding_gateway.py` (mới)

- `test_search_cache_hit_does_not_call_provider`
- `test_search_cache_miss_calls_provider_and_stores`
- `test_search_quota_wait_raises_for_fallback`
- `test_worker_rate_limited_penalizes_limiter`
- `test_worker_quota_wait_raises`
- `test_gateway_uses_project_model_quota_scope`

#### 5.10.4 `backend/tests/test_document_indexing.py` (cập nhật)

Giữ các test chunking hiện có. Cập nhật test worker:

- `test_step_rate_limited_sets_retry_without_incrementing_attempts`
- `test_step_rate_limited_day_sets_next_midnight`
- `test_step_client_error_marks_failed_immediately`
- `test_step_oserror_marks_failed_immediately`
- `test_step_commits_each_batch_before_publish_failure`
- `test_step_does_not_reembed_committed_batches`
- `test_step_publish_conflict_does_not_reembed`
- `test_publish_does_not_set_ready_with_null_embedding`
- `test_step_lease_lost_stops_writes`
- `test_mark_retry_failed_rate_limited_require_processing_owner_and_live_lease`
- `test_step_recovery_expires_lease`
- `test_step_priority_fifo_by_default`
- `test_step_does_not_claim_processing_run`
- `test_two_workers_only_one_claims`
- `test_processing_status_is_mapped_to_pending` (contract)
- `test_claim_owner_created_before_atomic_select_and_lease_update`
- `test_heartbeat_failure_cancels_main_work`
- `test_document_update_race_obsoletes_old_run_without_old_write`
- `test_recovery_race_with_old_worker_is_blocked_by_owner_and_expiry`
- `test_publish_locks_checks_freshness_completeness_then_deactivate_activate`
- `test_api_success_before_batch_commit_may_reembed_but_committed_batch_is_not_reembedded`

Với test DB:

- Các test hiện tại dùng `FakeDB`; có thể giữ cho logic selection.
- Test lease/commit cần PostgreSQL thật (pgvector). Dùng fixture DB test có sẵn trong `backend/tests/conftest.py`; nếu môi trường không có DB, skip có kiểm soát.
- Không dùng SQLite vì `FOR UPDATE SKIP LOCKED`, `jsonb`, `vector`, `make_interval` là PostgreSQL-specific.
- Bắt buộc có nhóm integration PostgreSQL thật cho race claim/recovery, heartbeat failure, document update đang processing, publish freshness/completeness và hai worker quota cùng scope; không chỉ unit test/fake DB.

#### 5.10.5 `backend/tests/test_document_list_index_status_contract.py`

- Thêm case run `processing` + không có active run → API trả `pending` (nếu chọn cách A).
- Giữ case `ready`, `retry`, `failed`.

#### 5.10.6 Chạy test

```bash
cd /Users/caotiendattx/Developer/Foundation-Project/backend
PYTHONPATH=. ../.venv/bin/python -m pytest -q \
  tests/test_embedding_service.py \
  tests/test_embedding_rate_limit.py \
  tests/test_embedding_gateway.py \
  tests/test_document_indexing.py \
  tests/test_document_list_index_status_contract.py
```

---

## 6. Lộ trình triển khai theo phase

**Trình tự an toàn khi triển khai:**

1. Backup/snapshot DB.
2. Chạy migration.
3. Chạy `--once --document-id <ID nhỏ>`; kiểm tra log + DB.
4. Chạy `--once` với một tài liệu lớn hơn; kiểm tra batch commit/lease.
5. Chỉ bật worker treo khi Phase 2 (và nếu có, Phase 3) đã pass trên tài liệu thật.

### Phase 0 — Đo và ghi nhận (0,5–1 ngày)

**Làm:**

- Ghi lại quota thật trong AI Studio (RPM/TPM/RPD, project/model, ngày đo).
- Thêm log `event=embedding_request` ở worker và search với các trường ở mục 4.2.
- Đếm số chunk/tài liệu, token ước lượng/batch, số query search/ngày.
- Chạy SQL thống kê `last_error`, `attempts`, `next_attempt`.

**Không làm:**

- Không đổi retry/transaction.
- Không đặt quota mặc định.
- Không bật worker treo nếu chưa cần.

**Xong khi:**

- Có bảng số liệu thật: 429/ngày, caller, scope, wait; chunk/tài liệu; search/ngày.
- Biết quota thật của project.

### Phase 1 — Chặn vòng lặp lãng phí (1–2 ngày)

**Làm:**

- Tạo `embedding_rate_limit.py` với parser `Retry-After`, HTTP-date, `retryDelay`, `quotaId`, midnight Pacific.
- `embedding_service.embed()` chỉ gọi một lần; raise exception typed.
- Worker:
  - 429 → `status=retry`, `next_attempt` theo parser, **không tăng `attempts`**; đếm qua log (cột `rate_limit_count` thêm ở Phase 2);
  - 4xx → `failed` ngay;
  - `FileNotFoundError` → `failed` với `SourceMissing`; `OSError` khác → retry;
  - 5xx/timeout → retry có backoff.
- Cập nhật test `test_embedding_service.py`, thêm `test_embedding_rate_limit.py`.
- Chưa cần migration, chưa cần limiter.

**Xong khi:**

- 429 với `Retry-After: 60` → log wait ~60s; `attempts` không tăng; không retry ngay.
- 429 không header → fallback 60s + jitter, không sleep 1/2/4s.
- 400 → `failed` ngay.
- Test cũ pass sau khi cập nhật.

**Rủi ro cần tránh:**

- Đừng để `embed()` vừa raise typed vừa retry nội bộ.
- `evidence_search.vectors` **bắt buộc** dùng gateway và bắt `EmbeddingError` ngay trong Phase 1; nếu không search gặp 429/QuotaWait sẽ 500. Cache chỉ để Phase 3.

### Phase 2 — Commit theo batch + lease (3–5 ngày)

**Làm:**

- Migration A: lease columns, counters, unique index `pending/retry/processing`.
- Tách `step()` thành claim/collect/embed/publish.
- Claim ngắn, commit trước khi gọi API.
- Mỗi batch commit riêng; retry chỉ lấy `embedding IS NULL`.
- Heartbeat + guard `lease_owner` ở mọi write.
- Recovery lease hết hạn; cap `recovery_count`.
- Publish transaction riêng; `publish_attempts`; không gọi lại embed khi publish lỗi.
- Mọi `mark_retry`/`mark_rate_limited`/`mark_failed` và publish-failure update đều khóa row trong cùng transaction, guard `status='processing' AND lease_owner=:owner AND lease_expires_at > now()`; `rowcount=0` là `LeaseLost`.
- Publish chỉ chuyển `ready` khi model đã cấu hình và không còn chunk `embedding IS NULL`; nếu thiếu thì `retry` với `CoverageIncomplete`, không re-embed batch đã commit.
- Sửa `schedule_model_change()`, `retry_index()`, status API.
- Test batch commit, lease, publish conflict, processing mapping.

**Xong khi:**

- Batch 1–3 thành công, batch 4 lỗi → 3 batch vẫn còn embedding; retry không gọi lại 3 batch.
- Publish lỗi → vector vẫn còn; retry chỉ publish.
- Worker crash giữa chừng → lease hết hạn, worker khác resume; worker cũ không ghi được.
- Không có hai open run cho cùng document.
- `processing` không làm hỏng list/detail/retry API.

**Chưa làm:**

- Chưa cần limiter DB; có thể vẫn dùng `EMBEDDING_BATCH_SIZE=8` và xử lý 429 phản ứng.
- Chưa cần priority.

### Phase 3 — Limiter dùng chung + RPD + cache search (3–5 ngày)

**Làm:**

- Migration B: `embedding_quota_windows`, `embedding_query_cache`.
- `QuotaLimiter` token bucket RPM/TPM + RPD.
- Scope limiter là `project_id + model`; `model_key()` chỉ dùng cho định danh vector/cache, không dùng làm quota scope.
- `embedding_gateway.py` cho worker/search.
- Search: cache query, max wait 1.5s, fallback keyword, log.
- Worker: acquire trước batch; gateway sleep/acquire lại trong deadline tổng; wait dài → release lease + retry.
- Không bật reserve headroom trong phiên bản đầu; search chỉ có max wait ngắn rồi fallback.
- Config `.env` theo quota thật.
- Test limiter/gateway/cache.

**Xong khi:**

- Không vượt RPM/TPM/RPD theo log (trong sai số an toàn).
- 429 theo ngày → `next_attempt` tới midnight Pacific, không retry mỗi phút.
- Search cache hit không gọi API; search 429 → keyword fallback, không 500.
- Worker không giữ lease khi chờ quota dài.

**Lưu ý:**

- Chạy **một worker** trong giai đoạn này. Nhiều worker vẫn dùng chung limiter DB, nhưng heartbeat/recovery cần test kỹ.
- Nếu DB limiter quá tải (hiếm ở quy mô này), mới cân nhắc Redis.

### Phase 4 — Mở rộng công suất sau khi đo (tuỳ chọn)

**Thứ tự cân nhắc:**

1. **Paid tier** nếu quota ngày/tốc độ là nút thắt thật. Tính chi phí theo số token thực tế.
2. **Batch API** cho backlog không cần kết quả ngay (nếu hỗ trợ embedding).
3. **Key pool nhiều project** chỉ khi có nhiều project hợp lệ, quota độc lập, và đã có limiter theo project.
4. **Local model** nếu muốn không phụ thuộc API lâu dài; chấp nhận re-embed toàn bộ.

**Không làm trước khi có số liệu:**

- Không thêm 4 key cùng project (vô ích).
- Không giảm chunk size để “né” quota (giảm chất lượng retrieval).
- Không tạo nhiều tài khoản chỉ để lách quota.

---

## 7. Tiêu chí nghiệm thu

1. **429 không làm `failed`:** run vẫn `retry`, `attempts` không tăng, `rate_limit_count` tăng.
2. **Thời gian chờ đúng:** request sau 429 cách ít nhất `Retry-After`/`retryDelay` (sai số ±1s + jitter); 429 theo ngày chờ tới midnight Pacific.
3. **Không retry dày:** không có chuỗi request 429 liên tiếp cách nhau vài giây cho cùng run.
4. **Không mất batch đã commit:** batch N thành công, batch N+1 lỗi → N vector vẫn còn; retry không gọi lại N.
   Crash sau khi provider trả thành công nhưng trước commit có thể gọi lại batch đó; đây là giới hạn chấp nhận được.
5. **Publish lỗi không re-embed:** `publish_attempts` tăng; sau cap → `failed` với `PublishConflict`; không gọi API embed lại.
6. **Lease an toàn:** worker crash → recovery sau lease; worker cũ không ghi đè; không publish hai lần.
7. **Không có hai open run:** unique index `pending/retry/processing` hoạt động; trigger/retry endpoint không vi phạm.
8. **Search không 500 vì 429:** fallback keyword, có log; cache hit không gọi API.
9. **Hàng đợi tiến triển:** FIFO hoặc weighted có giới hạn; không starvation.
10. **API/UI không vỡ:** `processing` được map hoặc frontend hiểu; list/detail/retry vẫn đúng.
11. **Test pass:** các test ở mục 5.10.
12. **Quan sát được:** log có caller/run/batch/est_tokens/http_status/retry_after/quota_id/wait; không lộ API key.

**Không dùng tiêu chí “không còn 429”** làm điều kiện duy nhất. 429 có thể xuất hiện; điều quan trọng là không failed, không loop, không re-embed, queue tiến.

---

## 8. Rủi ro và cách giảm

| Rủi ro | Giảm thiểu |
|---|---|
| Ước lượng token sai → vẫn 429 | Safety factor 0.85; log `est_tokens`; calibrate bằng `usage` nếu provider trả; chia batch nhỏ hơn |
| DB limiter nghẽn do row lock | Giữ transaction cực ngắn; một row/scope; ở quy mô hiện tại đủ; Redis khi cần |
| DB limiter lỗi/timeout | Worker coi là transient, không gọi provider; search fallback keyword |
| Heartbeat fail do DB | Dừng công việc; lease recovery; không ghi tiếp |
| Migration khóa bảng | Bảng nhỏ; chạy off-peak; `CREATE INDEX CONCURRENTLY` nếu cần |
| Trigger/unique index tương tác sai | Test document update khi `processing`; kiểm tra thứ tự obsolete → insert |
| `processing` lộ ra frontend | Map về `pending` ở backend, hoặc cập nhật 3 component |
| Query cache lưu dữ liệu nhạy cảm | Chỉ lưu hash + vector; không lưu raw query; TTL |
| Free tier RPD thấp | Paid tier hoặc local model; không có cách vượt hợp lệ ngoài hai hướng đó |
| Nhiều project/key | Chỉ dùng project hợp lệ; limiter theo project; không tạo account để lách |
| `Retry-After` không có | Fallback 60s + jitter; log để hiệu chỉnh |
| Clock skew | Dùng `now()` của DB cho `next_attempt`/limiter; parser dùng thời gian response với tolerance |
| `last_error` quá dài | Cắt 500 ký tự; không lưu body đầy đủ |
| Retry vô hạn khi 429 ngày | Đúng thiết kế (chờ quota); theo dõi `rate_limit_count`; alert nếu kéo dài |

---

## 9. Những việc không làm trong kế hoạch này

- Không đổi model/dimension (`gemini-embedding-001`, 3072) → tránh re-embed toàn bộ.
- Không giảm chunk size xuống quá nhỏ; chỉ giảm batch size nếu cần.
- Không thêm Redis ngay; chỉ khi chạy nhiều worker/throughput cao.
- Không đưa key pool nhiều project vào lộ trình mặc định.
- Không thiết kế lại frontend; chỉ map status hoặc thêm nhãn `processing` nếu chọn cách B.
- Không tự động tạo nhiều tài khoản Google.
- Không hứa “không bao giờ có 429”.
- Không sửa logic chunking/retrieval ngoài phạm vi quota.

---

## Phụ lục A — Pseudo-code xử lý 429 trong worker

```python
async def embed_one_batch(row, owner, batch, batch_no):
    tokens = estimate_tokens([item["body"] for item in batch])

    try:
        vectors = await embedding_gateway.embed_for_worker(
            [item["body"] for item in batch],
            run_id=row["id"],
            batch_no=batch_no,
        )
    except EmbeddingQuotaWait as exc:
        await mark_rate_limited(
            row, owner,
            wait=exc.seconds,
            error=f"QuotaWait: wait={exc.seconds:.1f}s",
        )
        raise
    except EmbeddingRateLimited as exc:
        await mark_rate_limited(
            row, owner,
            wait=exc.seconds,
            error=f"RateLimited: scope={exc.scope} wait={exc.seconds:.1f}s",
        )
        raise

    async with AsyncSessionLocal.begin() as db:
        await db.execute(text("""
            SELECT status, lease_owner, lease_expires_at
            FROM document_index_runs
            WHERE id = :run_id
            FOR UPDATE
        """), {"run_id": row["id"]})
        # status != processing, owner khác, hoặc lease_expires_at <= now() => LeaseLost
        result = await db.execute(text("""
            UPDATE document_chunks c
            SET embedding = CAST(:embedding AS vector)
            WHERE c.id = :chunk_id AND c.run_id = :run_id
              AND EXISTS (
                SELECT 1 FROM document_index_runs r
                WHERE r.id = :run_id
                  AND r.status = 'processing'
                  AND r.lease_owner = :owner
                  AND r.lease_expires_at > now()
              )
        """), [
            {
                "run_id": row["id"],
                "chunk_id": item["id"],
                "owner": owner,
                "embedding": json.dumps(vector),
            }
            for item, vector in zip(batch, vectors)
        ])
        if result.rowcount != len(batch):
            raise LeaseLost()
```

## Phụ lục B — SQL kiểm tra sau khi chạy

```sql
-- 1. Run đang xử lý và lease
SELECT id, document_id, status, attempts, rate_limit_count,
       publish_attempts, recovery_count,
       lease_owner, lease_expires_at, heartbeat_at, last_error
FROM document_index_runs
WHERE status IN ('processing','retry')
ORDER BY id DESC
LIMIT 20;

-- 2. Run bị rate limit nhiều lần
SELECT id, document_id, rate_limit_count, last_rate_limited_at, next_attempt
FROM document_index_runs
WHERE rate_limit_count > 0
ORDER BY rate_limit_count DESC
LIMIT 20;

-- 3. Chunk còn thiếu embedding trong run đang xử lý
SELECT r.id AS run_id, r.document_id,
       count(*) FILTER (WHERE c.embedding IS NULL) AS missing,
       count(*) AS total
FROM document_index_runs r
JOIN document_chunks c ON c.run_id = r.id
WHERE r.status = 'processing'
GROUP BY r.id, r.document_id;

-- 4. Không được có nhiều open run cho một document
SELECT document_id, count(*)
FROM document_index_runs
WHERE status IN ('pending','retry','processing')
GROUP BY document_id
HAVING count(*) > 1;

-- 5. Kiểm tra quota windows
SELECT scope, request_tokens, token_tokens, day, day_requests,
       blocked_until, updated_at
FROM embedding_quota_windows;

-- 6. Cache query
SELECT count(*), min(created_at), max(created_at)
FROM embedding_query_cache;
```

## Phụ lục C — Checklist thử thủ công với một tài liệu

1. Chọn một tài liệu nhỏ, chưa `ready`; chạy:
   ```bash
   cd /Users/caotiendattx/Developer/Foundation-Project
   PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker --once --document-id <ID>
   ```
2. Quan sát log:
   - `event=start`, `event=embedding_start`, `event=embedding_done`;
   - có `event=embedding_request` với `est_tokens`, `http_status`;
   - nếu 429: `RateLimited`, `wait`, `next_attempt`.
3. Kiểm tra DB:
   - run `status=ready|empty` sau publish;
   - chunk không còn `embedding IS NULL`;
   - `attempts=0`, `rate_limit_count` giữ nguyên (nếu có 429 trước đó).
4. Giả lập publish lỗi (nếu có môi trường test):
   - batch đã commit vẫn còn embedding;
   - retry không gọi lại batch cũ.
5. Giả lập worker crash:
   - kill worker giữa chừng;
   - chờ lease hết hạn;
   - chạy worker mới; run được recovery và resume từ chunk thiếu.
6. Search:
   - hỏi một câu đã hỏi trước đó → cache hit, không gọi API;
   - giả lập 429/quota wait → keyword fallback, không 500.

## Phụ lục D — Nguồn tham khảo

- Gemini API rate limits: <https://ai.google.dev/gemini-api/docs/rate-limits>
  - Rate limit tính theo project, không theo API key.
  - RPD reset lúc midnight Pacific.
- AI Studio rate limits: <https://aistudio.google.com/docs/rate-limits>
  - Nơi xem giới hạn thực tế của project/model.
- Gemini Embedding pricing: <https://developers.googleblog.com/gemini-embedding-available-gemini-api/>
- Mã hiện tại:
  - `backend/app/services/embedding_service.py`
  - `backend/app/services/index_worker.py`
  - `backend/app/services/evidence_search.py`
  - `backend/app/core/config.py`
  - `alembic/versions/ea41b38547bc_document_index.py`
  - `alembic/versions/f2c3d4e5a6b7_add_pgvector_embeddings.py`

---

## Phụ lục E — Tóm tắt một trang

```text
Vấn đề:
  - Worker + search cùng gọi Gemini, không chia sẻ quota.
  - embed() retry 3 lần, không đọc đúng Retry-After/retryDelay/RPD.
  - 429 làm tăng attempts → failed.
  - Một transaction cho cả document → publish lỗi rollback hết embedding.
  - Không có lease → không phân biệt worker chết với worker chạy lâu.

Cách làm:
  1. Đo quota thật + 429 thực tế.
  2. Bỏ retry trong embed(); typed errors; 429 không tăng attempts.
  3. Commit từng batch; lease owner + heartbeat; publish riêng.
  4. Limiter DB dùng chung RPM/TPM/RPD; cache query search; fallback keyword.
  5. Chỉ mở rộng công suất sau khi đo: paid tier → Batch API → key pool.

Không làm:
  - Không hardcode quota.
  - Không newest-first tuyệt đối.
  - Không key pool mặc định.
  - Không giảm chunk size/model/dimension.
```







# Báo cáo: tóm tắt Markdown và tiến độ xử lý AI

Ngày thực hiện: 03/12/2026. Phạm vi: trọn A–E theo `ke-hoach-ui-tom-tat-markdown-va-tien-do-ai.md`.
Trạng thái: **hoàn thành phần code + test backend + kiểm chứng logic frontend**; **chưa kiểm chứng bằng trình duyệt thật** (lý do ở §9).

Thư mục bằng chứng: `docs/99-luu-tru/bao-cao/minh-chung-ui-tom-tat-markdown-va-tien-do-ai/`.

---

## 1. Yêu cầu và nguyên nhân gốc

### 1.1 Yêu cầu

Tóm tắt tài liệu phải là **Markdown có cấu trúc** (nhóm theo tiêu đề, không lẫn frontmatter/bảng/code) và **tiến độ xử lý AI** phải bền vững, có thật, hiển thị thống nhất trên DocumentCard và DocumentDetail — giữ nguyên vị trí hỏi đáp và nút tóm tắt, tóm tắt nằm trong tab Mô tả.

### 1.2 Nguyên nhân gốc (đã xác nhận trên checkout)

| # | Triệu chứng | Nguyên nhân thật |
|---|---|---|
| 1 | Tóm tắt trả về một đoạn văn dài, không phân nhóm | `evidence_text.summarize()` nối mọi câu thành text phẳng; `summary()` chỉ trả `text` + `items` |
| 2 | Câu tóm tắt chứa cả frontmatter YAML, dòng bảng, dòng code | `summarize()` chia câu trên toàn bộ body, không lọc khối không phải văn xuôi; fallback còn chép nguyên dòng thô |
| 3 | Card hiện "Đang xử lý" chung chung, không biết đang ở bước nào | `ProcessingProgress` chỉ nhận chuỗi `status` thô, không có stage/số đoạn |
| 4 | `index_status` trả `processing` → `pending` dù worker đang chạy; reindex mới có thể bị run cũ che | `run_info()` và `_CURRENT_RUNS` ưu tiên run `is_active`, không ưu tiên run đang mở; run `failed` mới nhất bị run `ready` cũ che |
| 5 | Trạng thái run ở list và detail dễ lệch nhau | `document_query_service` dùng `DISTINCT ON` riêng; **không phải N+1** — list cũ vẫn chỉ 1 query cho cả trang |
| 6 | Không phân biệt "đang chờ quota" với "lỗi" | `last_error` chỉ là chuỗi log, không có mã lý do cho UI |
| 7 | Không có mốc "lần cuối có tiến độ" | `document_index_runs` không có cột `progress_at` |

---

## 2. Cách làm và mức tái sử dụng

### 2.1 Nguyên tắc đã theo

- **Một nguồn dữ liệu cho object `processing`**: `index_progress.for_documents()` sinh object cho list, detail và `/shares/received`. `evidence_search.run_info()` vẫn có SQL riêng cho `status`/`coverage`, nhưng dùng chung hằng `CURRENT_RUN_ORDER` để không lệch thứ tự chọn run.
- **Không thêm endpoint song song**: chỉ mở rộng `GET /documents/{id}/index-status` và payload danh sách sẵn có.
- **Không bịa số**: `percent` chỉ tính từ `vectors_stored / chunks_total` (số vector thật). Coverage trang (`read/total`) hiển thị **tách riêng**, không dùng làm phần trăm embedding. `batch_current`/`batches_total` trả `null` vì worker không phơi số batch ra DB.
- **Không parse log/emoji**: `reason_code` suy ra từ **tiền tố mã lỗi** worker đã ghi (`QuotaWait`, `RateLimited`, …), không đọc nội dung log tự do.
- **Không đổi thuật toán** Q&A, related, tag, quota, mô tả người dùng, quyền truy cập hay publish nguyên tử.
- **Không xoá file nào** của người dùng; không đụng Neon.
- **Chi phí query đã đo lại**: list dùng 2 query batch cho N tài liệu (chạy + đếm vector), không N+1. `index-status` dùng 3 query khi có run (`run_info` + `_CURRENT_RUNS` + `_COUNTS`), 2 query khi chưa có run.

### 2.2 Tái sử dụng

| Đã dùng lại | Ở đâu |
|---|---|
| `evidence_text.summarize/build_summary_text` | Giữ `build_summary_text`; `summarize()` chỉ đổi nguồn câu sang `prose_sentences()` và thêm fallback dẫn nguồn; thêm `build_summary_markdown()` |
| Cache `document_index_runs.summary` (JSONB) | Không đổi cơ chế cache; chỉ thêm khoá `markdown` vào response |
| `react-markdown` + `remark-gfm` | Đã có trong dự án, dùng cho `MarkdownText.tsx` (không thêm thư viện) |
| TanStack Query `refetchInterval` dạng hàm | Đã dùng trong dự án, áp cho cả list và detail |
| `useQueryClient` / `useMutation` | Có sẵn, dùng cho nút "Thử lại" |
| Token Tailwind (`primary-*`, `gray-*`, `amber-*`) | Không hardcode màu mới ngoài token hiện có |
| `lucide-react` icon set | `CheckCircle2`, `Loader2`, `AlertCircle`, `Circle`, `Clock`, `RefreshCw` |

### 2.3 ponytail và graphify

- **ponytail** (`~/.agents/skills/ponytail/SKILL.md`): dùng ở mức `full` khi viết/sửa code — kiểm tra trước khi thêm abstraction, ưu tiên sửa hàm có sẵn thay vì tạo lớp mới. Đã áp dụng thực chất ở: giữ `summarize()` và bổ sung hàm phụ thay vì viết lại; đặt `processingView()` là hàm thuần không state thay vì tạo context/provider.
- **graphify**: dùng để lần luồng dữ liệu `index_worker → document_index_runs → index_progress → router/list → hook → component` trước khi sửa, nhằm xác định đúng điểm chèn thay vì sửa lan man.
- **Lưu ý trung thực**: `ponytail` không nằm trong repo/home/plugin cache ở lần tìm đầu tiên; chỉ tìm thấy sau khi được nhắc, tại `~/.agents/skills/ponytail/SKILL.md`. `graphify` được dùng như công cụ lần luồng ở mức đọc mã nguồn, **không** sinh báo cáo đồ thị riêng — không có output đồ thị nào được tạo ra.

---

## 3. Contract trước / sau và migration

### 3.1 `GET /documents/{id}/index-status`

**Trước**
```json
{ "status": "pending", "coverage": { "read": 5, "total": 40, "unit": "page", "state": "partial" } }
```

**Sau** (thêm khoá `processing`, giữ nguyên `status` và `coverage`)
```json
{
  "status": "pending",
  "coverage": { "read": 5, "total": 40, "unit": "page", "state": "partial" },
  "processing": {
    "run_id": 63,
    "state": "running",
    "stage": "embedding",
    "chunks_total": 4,
    "vectors_stored": 2,
    "batch_current": null,
    "batches_total": null,
    "reason_code": null,
    "retry_at": null,
    "server_time": "2026-12-03T03:54:51.010063+00:00",
    "heartbeat_at": "2026-12-03T03:38:52.875155+00:00",
    "heartbeat_stale": true,
    "last_progress_at": "2026-12-03T03:38:34.875155+00:00",
    "can_retry": false
  }
}
```
Bằng chứng: `minh-chung-.../api-index-status-running.json`, `.../api-index-status-waiting.json`.

### 3.2 Danh sách tài liệu

`DocumentListOut.processing` giờ là `ProcessingOut` có kiểu (không còn `dict`), gồm đúng các trường ở §3.1. `index_status` (legacy) vẫn được set bằng `index_progress.legacy_status(state)` nên client cũ không vỡ. `/shares/received` cũng batch `for_documents()` và trả cùng object trong `document.processing`, nên card shared/bundle có dữ liệu tiến độ. Bằng chứng: `api-fixed-smoke.txt`.

### 3.3 `GET /documents/{id}/summary`

Thêm `markdown` (chuỗi Markdown nhóm theo tiêu đề); `text` và `items` **giữ nguyên shape**. Nội dung `text` thay đổi có chủ ý: `summarize()` chỉ lấy câu từ `prose_sentences()` nên frontmatter/bảng/code không còn; tài liệu chỉ có bảng/code nhận một câu dẫn tới nguồn thay vì dòng thô. Cache cũ vẫn được trả nguyên trạng và `build_summary_markdown()` nhóm theo `heading` (thiếu heading thì gom nhóm mặc định). Bằng chứng: `api-summary-markdown.json` (payload trước khi siết fallback) và các test `test_summary_never_leaks_*`, `test_summary_points_to_the_source_*`.

### 3.4 `POST /documents/{id}/index-retry`

**Không đổi** response (`{"status","queued"}`) — đã thử mở rộng nhưng làm vỡ `test_phase6a_contracts`, nên revert để giữ contract.

### 3.5 Migration

`alembic/versions/b7d8e9f0a1b2_index_run_progress_at.py` (`down_revision = b2c3d4e5a6b8`):

```sql
ALTER TABLE document_index_runs ADD COLUMN progress_at timestamptz;   -- upgrade
ALTER TABLE document_index_runs DROP COLUMN progress_at;              -- downgrade
```

- Chỉ **một head**: `b7d8e9f0a1b2` (`alembic heads` → `b7d8e9f0a1b2 (head)`).
- Đã chạy `alembic upgrade head` trên **DB local** `foundation` (127.0.0.1:5433) và **DB disposable** `review-pg` (127.0.0.1:55433); `alembic current` = `b7d8e9f0a1b2`, cột `progress_at` đã tồn tại. **Không** chạy trên Neon.
- Cột nullable, không backfill → không khoá bảng, không ảnh hưởng dữ liệu cũ.
- Sự cố 500 lúc đầu là do DB local còn ở `b2c3d4e5a6b8`; sau migrate, ba endpoint smoke (`/documents/`, `/documents/2/index-status`, `/shares/received`) đều trả 200 — xem `api-fixed-smoke.txt`.

### 3.6 Tương thích

| Tình huống | Hành vi |
|---|---|
| Client cũ chỉ đọc `status` | Vẫn nhận giá trị như trước (`pending`/`retry`/`ready`/`failed`/`empty`) |
| Client cũ đọc `summary.text` | Cùng shape; nội dung đã lọc frontmatter/bảng/code nên có thể ngắn hơn; cache cũ vẫn trả nguyên |
| Client cũ đọc `/shares/received` | Không đổi field cũ; chỉ thêm `document.processing` |
| Cache `summary` cũ thiếu `heading` | `build_summary_markdown()` gom vào nhóm mặc định — có test riêng |
| Row danh sách cũ không có `processing` | `processingView(null, legacyStatus)` map từ `LEGACY` — có test riêng |
| Worker đang chạy bản cũ (chưa ghi `progress_at`) | `last_progress_at` = `null`, UI bỏ qua dòng đó thay vì hiện sai |

---

## 4. Bảng file | sửa/thêm | mục đích | số dòng thêm | số dòng xóa

Số liệu lấy bằng `git diff --numstat HEAD` cho file đã track và `wc -l` cho file mới, **đã loại** hai file có thay đổi từ trước không phải việc của tôi (`backend/app/services/embedding_rate_limit.py`, `backend/tests/test_embedding_rate_limit.py`).

### 4.1 Backend

| File | Loại | Mục đích | Thêm | Xóa |
|---|---|---|---|---|
| `backend/app/services/index_progress.py` | thêm | Sinh object `processing`; batch 2 query cho danh sách; hằng `CURRENT_RUN_ORDER` dùng chung | 163 | 0 |
| `backend/app/services/evidence_text.py` | sửa | `prose_sentences()` lọc frontmatter/bảng/code (cả bảng không có pipe ngoài); fallback dẫn nguồn; `build_summary_markdown()` | 86 | 3 |
| `backend/app/services/evidence_search.py` | sửa | `run_info()` dùng `CURRENT_RUN_ORDER`; `summary()` trả thêm `markdown` | 35 | 18 |
| `backend/app/services/index_worker.py` | sửa | Ghi `progress_at` cùng transaction với batch vector | 9 | 1 |
| `backend/app/services/document_query_service.py` | sửa | Batch `processing_map`, validate `ProcessingOut` | 10 | 13 |
| `backend/app/routers/document_insights.py` | sửa | `index-status` trả thêm `processing` | 7 | 2 |
| `backend/app/routers/shares.py` | sửa | `/shares/received` batch `processing` cho shared/bundle card | 11 | 0 |
| `backend/app/schemas/document.py` | sửa | `ProcessingOut` + `DocumentListOut.processing` có kiểu | 18 | 0 |
| `alembic/versions/b7d8e9f0a1b2_index_run_progress_at.py` | thêm | Cột `progress_at` + downgrade | 24 | 0 |
| `docs/04-co-so-du-lieu/tu-dien-du-lieu.md` | sửa | Bổ sung cột lease/heartbeat/counter/`progress_at` vào từ điển dữ liệu | 3 | 1 |

### 4.2 Test backend

| File | Loại | Mục đích | Thêm | Xóa |
|---|---|---|---|---|
| `backend/tests/test_index_progress.py` | thêm | 13 test đơn vị: map reason, state/stage, legacy, `prose_sentences` (kể cả bảng không pipe ngoài), fallback dẫn nguồn, không lộ code/frontmatter, markdown nhóm | 176 | 0 |
| `backend/tests/test_index_progress_integration.py` | thêm | 7 test trên Postgres thật: đếm theo đúng run, reindex mở/failed không bị che, waiting không lộ secret, `can_retry` theo quyền, `progress_at` chỉ ghi khi thành công, lease cũ → `LeaseLost` | 310 | 0 |
| `backend/tests/test_document_insights.py` | sửa | Test mới cho route `index-status` có `processing` và giữ field cũ | 22 | 0 |
| `backend/tests/test_activity_sorting.py` | sửa | `MockResult` hỗ trợ `mappings/first`, run row dạng dict, nhánh đếm chunk | 17 | 4 |
| `backend/tests/test_migration_clean_chain.py` | sửa | Head kỳ vọng → `b7d8e9f0a1b2` | 1 | 1 |
| `backend/tests/test_batch3_deployment_and_legacy_tracing.py` | sửa | Head kỳ vọng → `b7d8e9f0a1b2` | 1 | 1 |
| `backend/tests/test_schema_sync_shares_and_community_stats.py` | sửa | Head kỳ vọng → `b7d8e9f0a1b2` | 1 | 1 |

### 4.3 Frontend

| File | Loại | Mục đích | Thêm | Xóa |
|---|---|---|---|---|
| `src/utils/processing.ts` | thêm | `processingView()` → nhãn/tone/percent/countdown/canRetry; `secondsUntil`, `listPollingInterval`, `formatWait`, map `LEGACY` | 225 | 0 |
| `src/components/.../DocumentDetail/components/IndexProgressPanel.tsx` | thêm | Thay khối "Chỉ mục nội dung": 3 bước, đếm ngược theo server, cảnh báo heartbeat, coverage tách riêng, `dl` chi tiết, nút thử lại; giữ snapshot khi refetch lỗi | 302 | 0 |
| `src/components/.../DocumentCard/ProcessingProgress.tsx` | sửa | 1 dòng trạng thái + thanh mảnh (`role="progressbar"`), `aria-live` chỉ trên nhãn (không đọc countdown), thanh tiến độ cả khi waiting, guard `motion-reduce`, `stopPropagation` | 154 | 16 |
| `src/components/.../DocumentDetail/tabs/AiSummarySection.tsx` | sửa | Nhóm theo `heading`, giới hạn 6 ý + "Xem thêm", "Sao chép Markdown", giữ kết quả cache khi reload lỗi, nhận `startedAt` để timer không reset khi đổi tab | 141 | 42 |
| `src/components/shared/ai/MarkdownText.tsx` | thêm | `ReactMarkdown` + `remark-gfm`, allowlist `safeHref` (chặn `//evil.com`), không render HTML thô | 66 | 0 |
| `src/components/.../DocumentDetail/tabs/TabInsights.tsx` | sửa | Dùng `IndexProgressPanel`, giữ Q&A và tài liệu liên quan | 12 | 119 |
| `src/hooks/useRetryCountdown.ts` | thêm | Đếm ngược từ cặp `retry_at`/`server_time`, clear interval khi đổi/unmount | 27 | 0 |
| `src/types/ai.ts` | sửa | `ProcessingState/Stage/Reason/Info`, `IndexStatus.processing`, `SummaryItem.heading`, `SummaryResponse.markdown` | 42 | 0 |
| `src/services/insightService.ts` | sửa | `retryIndex(documentId)` gọi `POST /documents/{id}/index-retry` | 13 | 0 |
| `src/services/shareService.ts` | sửa | `DocumentMini` có `index_status`/`processing` | 3 | 0 |
| `src/components/.../DocumentDetail/hooks/useDocumentInsights.ts` | sửa | `refetchInterval` theo `processing.state` | 11 | 4 |
| `src/components/.../DocumentDetail/DocumentDetail.tsx` | sửa | Lưu `summaryStartedAt` khi bắt đầu request, reset khi đổi tài liệu | 6 | 0 |
| `src/pages/personal/hooks/usePersonalDocuments.ts` | sửa | Map `processing` + `refetchInterval` cho danh sách | 5 | 0 |
| `src/pages/group/hooks/useGroupDocuments.ts` | sửa | Như trên cho danh sách nhóm | 4 | 0 |
| `src/types/document.ts` | sửa | `processing?: ProcessingInfo \| null` | 3 | 0 |
| `src/components/shared/documents/documentView.types.ts` | sửa | `index_status` + `processing` | 3 | 0 |
| `src/components/.../DocumentCard/DocumentCard.types.ts` | sửa | Prop `processing` | 2 | 0 |
| `src/components/.../DocumentCard/DocumentCard.tsx` | sửa | Truyền `processing`/`status` xuống | 2 | 0 |
| `src/components/.../DocumentCard/FileDocumentCard.tsx` | sửa | Như trên | 4 | 1 |
| `src/components/.../DocumentCard/BundleDocumentCard.tsx` | sửa | Như trên | 4 | 1 |
| `src/pages/group/components/cards/GroupDocumentCard.tsx` | sửa | Map `processing` | 1 | 0 |
| `src/pages/group/components/cards/LocalGroupDocumentCard.tsx` | sửa | Render `ProcessingProgress` trong grid nhóm; chiều cao card co giãn | 7 | 1 |
| `src/pages/group/components/sections/GroupDocumentsSection.tsx` | sửa | Map `processing` | 1 | 0 |
| `src/pages/personal/BundleDetailPage.tsx` | sửa | Map `processing` trong `mappedCardItems` | 2 | 0 |
| `src/pages/personal/SharedWithMe.tsx` | sửa | Map `processing`/`index_status` từ `/shares/received` | 2 | 0 |
| `src/pages/personal/components/PersonalDocumentsSection.tsx` | sửa | Map `processing`/`index_status` cho list, bundle children và lazy-load | 9 | 0 |

### 4.4 Tổng

| Nhóm | File | Thêm | Xóa |
|---|---|---|---|
| Backend sửa | 7 | 176 | 37 |
| Backend thêm | 2 | 187 | 0 |
| Test sửa | 5 | 42 | 7 |
| Test thêm | 2 | 486 | 0 |
| Frontend sửa | 22 | 431 | 184 |
| Frontend thêm | 4 | 620 | 0 |
| Docs | 1 | 3 | 1 |
| **Tổng** | **43** | **1945** | **229** |

Kiểm chứng: `git diff --numstat HEAD` (đã loại 2 file pre-existing) cho 35 file đã track = **652 thêm / 229 xóa**; 8 file code mới = **1293 dòng**. Cộng lại: 652 + 1293 = **1945** thêm; xóa giữ **229**. Báo cáo/plan/bằng chứng là file docs chưa track, không tính vào tổng code.

---

## 5. Test: lệnh, môi trường, kết quả

### 5.1 Môi trường

```
Docker: review-pg (pgvector/pgvector:pg18) -p 55433:5432
DB:     postgresql+asyncpg://test:test@127.0.0.1:55433/test   (disposable, không phải Neon)
Local:  foundation @ 127.0.0.1:5433 (admin) — dùng cho smoke API sau migrate
Python: backend/.venv  (3.12) — KHÔNG phải python hệ thống (3.13, không có pytest)
```

Lưu ý vận hành: `alembic.ini` nằm ở **gốc repo**, nên phải chạy pytest từ gốc với `PYTHONPATH=backend`. Chạy trong `backend/` sẽ làm 8 test migration fail với `No 'script_location' key found in configuration` — đây là lỗi đường dẫn, không phải lỗi code.

### 5.2 Lệnh và kết quả

```bash
# Migration
PYTHONPATH=backend backend/.venv/bin/python -m alembic heads
# → b7d8e9f0a1b2 (head)          (một head duy nhất)

# Áp migration lên DB local (trước đó đang ở b2c3d4e5a6b8)
PYTHONPATH=backend backend/.venv/bin/alembic upgrade head
# → Running upgrade b2c3d4e5a6b8 -> b7d8e9f0a1b2
# → alembic current = b7d8e9f0a1b2; cột document_index_runs.progress_at tồn tại

# Toàn bộ suite
PYTHONPATH=backend TEST_DATABASE_URL='postgresql+asyncpg://test:test@127.0.0.1:55433/test' \
  backend/.venv/bin/python -m pytest backend/tests -q
# → 2 failed, 251 passed, 13 skipped in 4.31s
```

Bằng chứng: `minh-chung-.../backend-pytest-summary.txt`.

### 5.3 Hai test fail — không do thay đổi này

```
FAILED backend/tests/test_library_counts.py::test_library_document_counts
        AssertionError: Khoa CNTT phải tồn tại
FAILED backend/tests/test_library_download_action_filter.py::test_batch1_tag_39_and_library_download_filter
        AssertionError: Tag 39 phải tồn tại
```

Hai test này phụ thuộc **dữ liệu seed** (khoa CNTT, tag id 39) có sẵn trên DB phát triển. DB disposable rỗng nên không có. Đã xác nhận `git status` trên chính hai file này = **0 thay đổi** → không phải tôi sửa và không phải do thay đổi của tôi.

### 5.4 Test mới của task

```bash
PYTHONPATH=backend TEST_DATABASE_URL='...' backend/.venv/bin/python -m pytest \
  backend/tests/test_index_progress.py backend/tests/test_index_progress_integration.py -q
# → 20 passed (13 unit + 7 integration)
```

### 5.5 Frontend

```bash
cd frontend/digital-library && npm run build
# → ✓ built in 833ms     (tsc strict + vite, không lỗi)
```

Bằng chứng: `frontend-build.txt`.

### 5.6 Kiểm chứng logic frontend không cần trình duyệt

Biên dịch thật `src/utils/processing.ts` bằng `tsc` (giữ alias `@/`), chạy 28 assertion trên payload thật:

```bash
node docs/99-luu-tru/bao-cao/minh-chung-ui-tom-tat-markdown-va-tien-do-ai/check-processing.mjs
# → 28 passed, 0 failed
```

Phủ: 9 nhãn trạng thái, percent (50 / null / clamp 100), đếm ngược (58s / quá hạn → 0 / thiếu dữ liệu → null), `formatWait`, nhịp polling (3000 / 10000 / false / hỗn hợp / rỗng), tương thích legacy, và **heartbeat cũ hiện trên nhãn**.

Bằng chứng: `frontend-logic-check.txt`, script `check-processing.mjs` (giữ lại để chạy lại).

### 5.7 Smoke API trên DB local đã migrate

```bash
# uvicorn app.main:app @ 127.0.0.1:8000, token user id 6
GET /documents/?page=1                -> 200
GET /documents/2/index-status         -> 200
GET /shares/received?limit=5          -> 200
```

Trước khi migrate, hai endpoint đầu trả 500 với `asyncpg.exceptions.UndefinedColumnError: column r.progress_at does not exist`. Sau migrate cả ba đều 200; payload list và shares có `processing` thật (ready/failed). Bằng chứng: `api-fixed-smoke.txt`.

---

## 6. Ma trận yêu cầu → bằng chứng

| # | Yêu cầu | Trạng thái | Bằng chứng |
|---|---|---|---|
| A1 | Contract `processing` công khai | ✅ | `api-index-status-*.json`, `api-fixed-smoke.txt` |
| A2 | Giữ `status`/`index_status` cũ | ✅ | `api-index-status-running.json` có `status: pending` song song `state: running`; `api-fixed-smoke.txt` |
| A3 | Danh sách batch, không N+1 | ✅ | `for_documents` 2 query cho N tài liệu; trước đây list vẫn 1 query `DISTINCT ON`, không phải N+1 |
| A4 | Shared/bundle card có tiến độ | ✅ | `/shares/received` batch `processing`; `api-fixed-smoke.txt` |
| B1 | Tóm tắt Markdown có cấu trúc | ✅ | `api-summary-markdown.json` → `### Tổng quan`, `### Lưu ý` |
| B2 | Loại frontmatter/bảng/code | ✅ | Citation còn frontmatter, nhưng câu tóm tắt không còn — test `test_prose_sentences_*`, `test_summary_never_leaks_*` |
| B3 | Giữ shape `summary.text/items` | ✅ | Shape không đổi; nội dung `text` đã lọc frontmatter/bảng/code — test `test_summary_*` |
| B4 | Cache cũ thiếu `heading` vẫn chạy | ✅ | `test_markdown_groups_by_heading_and_supports_old_cache` |
| C1 | Tiến độ bền vững, không suy từ log | ✅ | `index_progress.reason_code()` map tiền tố mã lỗi; test `test_reason_code_*` |
| C2 | `progress_at` ghi cùng transaction | ✅ | `test_vectors_and_progress_are_committed_together` |
| C3 | Không lộ secret trong lỗi | ✅ | `api-index-status-waiting.json` chỉ có `local_quota`; test `test_waiting_reason_does_not_leak_secret` |
| C4 | Reindex (kể cả failed) không bị run cũ che | ✅ | `test_open_reindex_run_is_not_hidden_by_the_active_one`, `test_failed_reindex_run_is_not_hidden_by_the_active_one` |
| D1 | Card hiện stage + số đoạn thật | ✅ | `check-processing.mjs` case `Đang tạo nguồn tìm kiếm · 2/4 đoạn`; mapper cá nhân/nhóm/bundle/shared |
| D2 | Detail có 3 bước | ✅ | `IndexProgressPanel.tsx` |
| D3 | Đếm ngược theo server, không theo đồng hồ client | ✅ | `secondsUntil(retry_at, server_time)`; 3 assertion |
| D4 | Coverage trang tách khỏi % vector | ✅ | Panel hiển thị "Đã đọc 5/40 trang" ở khối riêng |
| D5 | Polling 3s/10s/dừng | ✅ | 5 assertion `listPollingInterval` |
| D6 | Heartbeat cũ không kết luận là lỗi | ✅ | Nhãn "Kết nối gián đoạn" + câu "hệ thống chưa kết luận là lỗi" |
| E1 | Test đơn vị | ✅ | 13 passed |
| E2 | Test tích hợp Postgres thật | ✅ | 7 passed |
| E3 | Build frontend | ✅ | `✓ built in 833ms` |
| E4 | Kiểm chứng bằng trình duyệt | ❌ **chưa** | Xem §9 |

---

## 7. Tự đánh giá có đo lường

| Chỉ số | Giá trị | Cách đo |
|---|---|---|
| Query DB cho N tài liệu trong danh sách | **2** batch (trước: 1 query `DISTINCT ON` — không phải N+1; nay thêm 1 query đếm vector để có số thật) | Đếm `await db.execute` trong `for_documents` |
| Query cho 1 lần `index-status` | **3** khi có run (`run_info` + `_CURRENT_RUNS` + `_COUNTS`); **2** khi chưa có run | Đếm `await db.execute` trên route |
| Request mạng khi tab ẩn | **0** | React Query pause khi `document.hidden` |
| Request mạng khi mọi dòng đã kết thúc | **0** (`refetchInterval: false`) | assertion `poll ready -> dừng` |
| Chu kỳ polling | **3s** đang chạy / **10s** đang chờ | assertion |
| Thư viện mới thêm | **0** | `package.json` không đổi |
| Endpoint mới thêm | **0** | Chỉ mở rộng endpoint sẵn có |
| Test mới | **20** (13 + 7) | pytest |
| Tổng test chạy | **266** (251 passed + 2 failed + 13 skipped) | pytest |
| File/dòng thay đổi | **43 file**, **1945 thêm**, **229 xóa** | `git diff --numstat HEAD` + `wc -l` file mới |

**Điều chưa đo được**: thời gian render thực tế của `IndexProgressPanel` và số lần re-render khi polling — cần profiler trong trình duyệt thật, hiện không thực hiện được (§9).

---

## 8. Rủi ro còn lại

1. **`heartbeat_stale` là suy luận, không phải sự thật tuyệt đối.** Ngưỡng = `INDEX_LEASE_SECONDS * 2`. Nếu worker bị treo đúng lúc đang chờ provider lâu, UI sẽ báo "Kết nối gián đoạn" dù worker vẫn sống. Đã cố ý không gọi đó là lỗi, chỉ nói "chưa nhận cập nhật".
2. **`batch_current`/`batches_total` luôn `null`.** Worker không ghi số batch ra DB; tôi không bịa. Muốn có thì phải thêm cột và ghi trong `index_worker` — ngoài phạm vi đã chốt.
3. **`progress_at` chỉ được ghi từ bản worker mới.** Run đang chạy bằng code cũ sẽ có `last_progress_at = null` cho tới lần batch kế tiếp.
4. **Tóm tắt vẫn là trích xuất (extractive), không phải sinh (generative).** Đúng theo yêu cầu "không gọi provider thật hàng loạt", nhưng nghĩa là chất lượng tóm tắt phụ thuộc câu gốc trong tài liệu.
5. **Fallback cho tài liệu chỉ có bảng/code.** Không còn chép dòng thô: `summarize()` trả một câu dẫn tới nguồn (`Tài liệu chứa bảng dữ liệu…` / `Tài liệu chứa mã nguồn…`). Tài liệu chỉ có frontmatter (không có bảng/code) trả danh sách rỗng thay vì bịa câu — UI sẽ hiện trạng thái không có tóm tắt.
6. **Cache `summary` cũ có thể còn dòng thô.** `summary()` trả nguyên cache JSONB của run; tài liệu đã tóm tắt trước bản sửa này vẫn có thể hiện frontmatter/bảng/code cho tới khi cache được tạo lại (reindex hoặc xoá cache). Chưa thêm version cache vì sẽ buộc tóm tắt lại toàn kho.
7. **`run_info()` vẫn có SQL riêng.** Nó dùng chung `CURRENT_RUN_ORDER` với `_CURRENT_RUNS` nhưng vẫn là hai câu SQL; sửa một bên mà quên bên kia vẫn có thể lệch. Test tích hợp đã phủ cả hai đường (`info()` và `evidence_search.run_info()`), nhưng không có ràng buộc kiểu “một nguồn duy nhất”.
8. **Run mới nhất thắng run active cũ.** Nếu reindex mới nhất `failed`, UI hiện `failed` dù bộ vector cũ vẫn `ready` và vẫn phục vụ tìm kiếm. Đây là chủ ý để không giấu lỗi, nhưng người dùng có thể thấy “Không thể xử lý” trong khi Q&A vẫn chạy trên bản cũ.

---

## 9. Điểm chưa hoàn tất (báo cáo trung thực)

**Chưa kiểm chứng bằng trình duyệt thật.** Chrome headless trong môi trường này bị sandbox kill (exit 133 / SIGTERM), kể cả khi chỉ chạy `--screenshot` hay qua CDP. Vì vậy:

- **Chưa** có ảnh chụp màn hình DocumentCard/DocumentDetail ở các trạng thái queued/running/waiting/failed/ready/empty.
- **Chưa** kiểm chứng bằng mắt: bố cục `IndexProgressPanel`, hành vi toggle "Chi tiết", focus ring của nút "Thử lại", hành vi `aria-live` với trình đọc màn hình thật, và việc polling dừng khi chuyển tab.
- **Đã** migrate DB local lên `b7d8e9f0a1b2` và smoke 3 endpoint (`/documents/`, `/documents/2/index-status`, `/shares/received`) đều **200**; lỗi 500 `UndefinedColumnError` trước đó đã hết.
- **Đã** bù phần không có trình duyệt bằng: (a) 28 assertion chạy trên **chính module TS đã biên dịch**, không phải bản chép tay; (b) gọi API thật và lưu payload; (c) `tsc` strict + build production không lỗi.

Cần làm để đóng khoảng trống này: chạy `npm run dev`, mở `http://localhost:5174`, đăng nhập, rồi đối chiếu 6 trạng thái với ma trận §6. Kịch bản chi tiết ở §10.

**Chưa commit/push** — đúng luật số 7. Toàn bộ thay đổi còn trong worktree.

---

## 10. Hướng dẫn kiểm chứng lại

### 10.1 Dựng lại môi trường

```bash
# 1. DB disposable
docker run -d --name review-pg -p 55433:5432 pgvector/pgvector:pg18
sleep 5
DATABASE_URL='postgresql+asyncpg://test:test@127.0.0.1:55433/test' \
  PYTHONPATH=backend backend/.venv/bin/alembic upgrade head   # → b7d8e9f0a1b2

# 2. Test
PYTHONPATH=backend TEST_DATABASE_URL='postgresql+asyncpg://test:test@127.0.0.1:55433/test' \
  backend/.venv/bin/pytest backend/tests -q

# 3. Logic frontend
node docs/99-luu-tru/bao-cao/minh-chung-ui-tom-tat-markdown-va-tien-do-ai/check-processing.mjs

# 4. Build
cd frontend/digital-library && npm run build

# 5. Smoke API trên DB local đã migrate (foundation @ 5433)
PYTHONPATH=backend backend/.venv/bin/uvicorn app.main:app --port 8000
# GET /documents/?page=1, /documents/2/index-status, /shares/received?limit=5 → 200
```

### 10.2 Kịch bản kiểm tra bằng mắt (khi có trình duyệt)

| Trạng thái | Cách tạo | Kỳ vọng trên card | Kỳ vọng trên detail |
|---|---|---|---|
| queued | Upload mới, worker chưa nhận | "Đang chờ xử lý", thanh mảnh | Bước 1 chưa tick |
| collecting | Tài liệu nhiều trang đang đọc | "Đang đọc nội dung tài liệu", thanh indeterminate | Bước 1 đang quay |
| embedding | Đang tạo vector | "Đang tạo nguồn tìm kiếm · 2/4 đoạn" + % thật | Bước 2 đang quay, "2/4 đoạn đã có vector" |
| waiting | Hết quota nội bộ | "Đang chờ lượt xử lý · thử lại sau 58 giây" | Đếm ngược giảm đều, không nhảy theo đồng hồ máy |
| failed | Tệp hỏng | "Không thể xử lý" + nút "Thử lại" | Nút thử lại bấm được, có `aria-live` |
| ready | Xong | "Sẵn sàng tìm kiếm và hỏi đáp" | Cả 3 bước tick |
| heartbeat cũ | Dừng worker giữa chừng | "Kết nối gián đoạn · n/m đoạn" màu cảnh báo | Có câu "chưa kết luận là lỗi" |

Kiểm tra thêm: chuyển sang tab khác → Network **không** phát sinh request; quay lại tab → request tiếp tục.

---

## 11. Tệp bằng chứng

```
docs/99-luu-tru/bao-cao/minh-chung-ui-tom-tat-markdown-va-tien-do-ai/
├── api-index-status-running.json     # processing: running/embedding, 4 total/2 stored, heartbeat_stale true
├── api-index-status-waiting.json     # processing: waiting/local_quota + retry_at, không lộ secret
├── api-summary-markdown.json         # markdown nhóm theo heading + text legacy (payload trước khi siết fallback)
├── api-fixed-smoke.txt               # 3 endpoint 200 sau migrate DB local; list/shares có processing
├── backend-pytest-summary.txt        # 2 failed (seed) / 251 passed / 13 skipped; focused 20 passed
├── frontend-build.txt                # ✓ built in 833ms
├── frontend-logic-check.txt          # 28 passed, 0 failed
└── check-processing.mjs              # script chạy lại được cho phần logic
```

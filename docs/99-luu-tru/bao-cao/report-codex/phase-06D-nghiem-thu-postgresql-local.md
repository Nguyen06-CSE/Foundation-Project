# Phase 6D — Nghiệm thu PostgreSQL local

Ngày 2026-11-28. Chỉ ghi metadata/status/counts làm sạch; không ghi credentials, content, chunk body hay answer.

## Lệnh và index evidence

Runtime dùng `DATABASE_URL` local do người dùng cung cấp; không ghi URL. Read-only query xác nhận `SELECT 1`, document tồn tại, run/active/chunk/embedding counts. Alembic head `f2c3d4e5a6b7`; extensions `unaccent 1.1`, `vector 0.8.7`.

Worker root và từ `backend/`:

```text
PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker --once --document-id 1085
cd backend && PYTHONPATH=. ../.venv/bin/python -u -m app.services.index_worker --once --document-id 1085
```

Cả hai sau publish đều `no_available_work`. #1085 run `1066`: `ready`, attempts 0, last_error null, active_count 1, chunks 9, embeddings 9, coverage full 9/9.

## Feature results

| Feature | Result | Gap |
|---|---|---|
| keyword/unaccent | #1085 returned; lexical methods | no relevance benchmark |
| hybrid/semantic | #1085 returned with lexical+semantic methods | unrelated semantic candidates need review |
| Q&A supported/unsupported | answered + citation ID / insufficient + no citation | live UI not retested |
| summary | 9 items, full coverage | no generated text logged |
| tag suggestions | count 0 | no write mutation |
| related | count 0 | no embedding neighbors |
| stats 7/30 | counts returned | role matrix pending |

## Relevance benchmark

The query `khuôn mẫu tạo container` is valid for #1085: the fixture contains the Docker sentence. #1085 was top-1 with lexical+semantic methods; document 12 was a later semantic-only candidate and is not a failure. Five repeated hybrid searches for this Docker fixture gave hit@1/hit@5 true, p50 ~717.22 ms and p95 ~813.6 ms. This is a small fixture benchmark, not broad-corpus quality evidence.

## Benchmark

Read-only lexical smoke measurement: 5 samples, p50 ~0.38 ms, max sample ~33.83 ms; `EXPLAIN (ANALYZE, BUFFERS)` returned plan with buffers. This is a small smoke sample, not representative benchmark. hit@5, recall, hybrid p50/p95, upload-to-search, API calls, storage and cost remain TBD.

## Permission/upload gaps and verdict

Live owner/editor/reader/revoked matrix and disposable DB upload cases were not completed; automated handler tests cover empty-file contracts. Verdict: **PARTIAL PASS** for local index/retrieval and stats smoke; permission/upload matrix and full benchmark remain gaps.

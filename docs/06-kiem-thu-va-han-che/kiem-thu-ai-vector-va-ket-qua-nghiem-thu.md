# Kiểm thử AI/vector và kết quả nghiệm thu

## Strategy

Fixture/evaluation nằm tại `backend/tests/evaluation/`; regression chọn 91 tests từ indexing, insights, embedding, hybrid, phase4/5, preview và documents. Đây không phải full suite hay benchmark.

## Kết quả

`91 passed, 12 warnings`; không có DB local ready. Manual #1085 từng bị pending/collect error; code đã sửa retry limit, path resolver, empty-file và permission retry.

| Hạng mục | Expected | Actual/evidence |
|---|---|---|
| indexing/worker | ready, one active | DB deferred |
| semantic/QA/summary | evidence-backed | fixture/unit only |
| permissions | owner/editor vs reader/revoked | handler tests; live matrix deferred |
| benchmark | hit@5/p50/p95 | TBD |

Không gọi PASS vận hành. Sau khi cài DB local, chạy [runbook](../99-luu-tru/test-case/phase-06A-06B-local-db-verification.md), lưu sanitized evidence và cập nhật Phase 6A.

## Local evidence 2026-11-28

Runner `backend/tests/evaluation/run_local_phase6_acceptance.py` trên PostgreSQL local: #1085 ready, one active run, 9 chunks/9 embeddings, full coverage. Search keyword/unaccent/hybrid, Q&A answered/insufficient, summary và stats 7/30 đã chạy service-level. Tag/related không có kết quả. Permission matrix thật, upload integration và benchmark relevance vẫn deferred; không gọi toàn bộ nghiệm thu PASS.
Relevance clarification: query container đúng với fixture #1085 vì tài liệu chứa câu Docker; benchmark rộng ngoài fixture vẫn TBD.

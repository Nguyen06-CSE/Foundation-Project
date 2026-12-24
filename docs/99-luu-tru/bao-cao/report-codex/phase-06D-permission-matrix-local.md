# Phase 06D — local permission matrix

Tests are opt-in and skip when `PHASE6_LOCAL_DATABASE_URL` is unset. They use an independent async engine and a rolled-back transaction.

| Test | Matrix covered | Convention |
|---|---|---|
| `test_phase6_evidence_visibility_and_retry_permissions` | owner/reader can read active chunk; revoked/non-member get empty evidence; owner/full member may retry; reader/revoked/non-member are denied | evidence uses empty list; permission helper raises HTTP 403/404 |
| `test_phase6_tag_mutation_requires_full_permission` | owner/full member allowed; reader/revoked/non-member denied for attach/remove gate | helper raises HTTP 403/404 |

No fixture content, credentials, PII, or vector data is recorded.

# Tái lập

```sh
cd /Users/caotiendattx/Developer/Foundation-Project
.venv/bin/python -m pytest -q backend/tests/test_migration_clean_chain.py backend/tests/test_batch2_integrity_constraints.py backend/tests/test_document_storage.py backend/tests/test_storage_dedup.py backend/tests/test_shares.py backend/tests/test_document_lifecycle_pg.py backend/tests/test_document_lifecycle_http.py backend/tests/test_postgresql_pa3.py backend/tests/test_postgresql_activity.py backend/tests/test_schema_sync_shares_and_community_stats.py --junitxml=RUN/tests/pytest-junit.xml
.venv/bin/python backend/tests/evaluation/run_hybrid_benchmark.py --k 5 --offline --require-pgvector --out-dir RUN/retrieval/offline
```

`RUN=outputs/bao-cao-toan-van/do-lai-CTK48B/20261224-110448-2ef9cd57`. Không đặt DATABASE_URL theo `.env`; test fixture mặc định trỏ localhost/test nhưng trong phiên không có server.

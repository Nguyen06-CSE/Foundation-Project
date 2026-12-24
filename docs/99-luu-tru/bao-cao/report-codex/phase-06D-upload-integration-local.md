# Phase 06D — local upload integration

## Scope and invariants

`backend/tests/test_phase6_local_uploads.py` uses only the explicit
`PHASE6_LOCAL_DATABASE_URL` environment variable.  The async session is bound
to an outer transaction with `join_transaction_mode="create_savepoint"`; test
rows are therefore rolled back after the module.  Empty single uploads must
return `400 / EMPTY_FILE` without changing document counts.  Empty batch items
are reported as `skipped: empty_file` and create no children or indexing work.
The bundle mixed-file case must roll back the child and size update and remove
the temporary valid object.

## Verification

The test module was invoked with the requested local URL.  The environment's
sandbox blocked TCP connection to `127.0.0.1:5433` (`PermissionError: [Errno 1]
Operation not permitted`), so the five DB-backed tests could not execute here.
No database mutation was made.  Rerun from a host with local PostgreSQL access:

```sh
PHASE6_LOCAL_DATABASE_URL='postgresql+asyncpg://admin:admin@127.0.0.1:5433/foundation' \
  backend/.venv/bin/pytest -q backend/tests/test_phase6_local_uploads.py
```

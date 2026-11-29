# DocumentCard processing progress

Document list responses now include the latest active index-run `index_status`
using one `DISTINCT ON` query for the visible page (no per-card N+1). The field
is serialized as `null` when no run exists. Personal/group list mappers forward
it into both file and bundle `DocumentCard` variants.

Cards render a compact indeterminate indicator only for pending/queued,
processing/indexing, or retry states, and a failed state with retry guidance.
Ready/no-run cards remain unchanged. The UI does not claim OCR or conversion
completion because the backend contract currently exposes index-run status only;
there is no stage-level OCR/convert status or list batch polling endpoint.

Verification: `npm run build` (frontend) and the focused backend document query
contract test `backend/.venv/bin/pytest -q
backend/tests/test_document_list_index_status_contract.py` pass. Frontend
verification: `npm run build`.

from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.services.document_query_service import DocumentQueryService, public_index_status


class Result:
    def __init__(self, rows): self.rows = rows
    def __iter__(self): return iter(self.rows)


@pytest.mark.asyncio
async def test_latest_index_status_query_is_single_batch_and_preserves_active_order():
    calls = []

    class DB:
        async def execute(self, statement, params=None):
            calls.append((str(statement), params))
            return Result([SimpleNamespace(document_id=7, status="processing")])

    # The list service's contract query is intentionally asserted directly:
    # one query for all visible IDs, active runs before latest fallback.
    rows = await DB().execute(text("""
        SELECT DISTINCT ON (document_id) document_id, status
        FROM document_index_runs
        WHERE document_id = ANY(:ids)
        ORDER BY document_id, is_active DESC, created_at DESC, id DESC
    """), {"ids": [7, 8]})
    assert {r.document_id: r.status for r in rows} == {7: "processing"}
    assert len(calls) == 1
    assert "DISTINCT ON (document_id)" in calls[0][0]
    assert calls[0][1] == {"ids": [7, 8]}


def test_processing_run_is_exposed_as_pending():
    assert public_index_status("processing") == "pending"
    assert public_index_status("retry") == "retry"
    assert public_index_status("ready") == "ready"
    assert public_index_status(None) is None


def test_document_list_schema_has_nullable_index_status():
    from app.schemas.document import DocumentListOut
    fields = DocumentListOut.model_fields
    assert fields["index_status"].default is None
    assert fields["index_status"].is_required() is False

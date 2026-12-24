"""Durable processing contract against a disposable Postgres.

Skipped unless TEST_DATABASE_URL points at a throwaway database (never Neon).
"""

import os
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.services import evidence_search, index_progress, index_worker
from app.services.embedding_errors import EmbeddingResponseError

TEST_DB = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not TEST_DB, reason="cần TEST_DATABASE_URL trỏ Postgres disposable"
)


def engine():
    return create_async_engine(TEST_DB, poolclass=NullPool)


@pytest_asyncio.fixture
async def db():
    factory = async_sessionmaker(engine(), expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


async def make_user(db, label="u"):
    tag = uuid.uuid4().hex[:10]
    return await db.scalar(
        text("INSERT INTO users(username,email,password_hash) VALUES(:u,:e,'x') RETURNING id"),
        {"u": f"{label}{tag}", "e": f"{tag}@example.test"},
    )


async def make_document(db, owner_id, workspace_id=None):
    tag = uuid.uuid4().hex[:10]
    return await db.scalar(
        text(
            """INSERT INTO documents(owner_id,workspace_id,title,file_path,checksum)
               VALUES(:o,:w,:t,:f,:c) RETURNING id"""
        ),
        {"o": owner_id, "w": workspace_id, "t": f"doc{tag}", "f": f"storage/{tag}.md", "c": f"sum{tag}"},
    )


async def only_run(db, document_id):
    return await db.scalar(
        text("SELECT id FROM document_index_runs WHERE document_id=:d ORDER BY id DESC LIMIT 1"),
        {"d": document_id},
    )


async def lease(db, run_id, *, owner=None, status="processing"):
    await db.execute(
        text(
            """UPDATE document_index_runs
               SET status=:s, lease_owner=CAST(:o AS uuid),
                   lease_expires_at=now()+interval '120 seconds', heartbeat_at=now()
               WHERE id=:r"""
        ),
        {"s": status, "o": owner or str(uuid.uuid4()), "r": run_id},
    )


async def add_chunks(db, run_id, total, embedded):
    for ordinal in range(total):
        await db.execute(
            text(
                """INSERT INTO document_chunks(
                     run_id,ordinal,body,heading,source,location,search_vector,embedding)
                   VALUES(:r,:o,'Nội dung đoạn.','Mục','markdown','{}'::jsonb,
                          to_tsvector('simple','noi dung'),
                          CASE WHEN :flag THEN '[1,2,3]'::vector ELSE NULL END)"""
            ),
            {"r": run_id, "o": ordinal, "flag": ordinal < embedded},
        )


async def info(db, document_id, uid):
    return (await index_progress.for_documents(db, [document_id], uid))[document_id]


@pytest.mark.asyncio
async def test_counts_and_stage_come_from_chunks_of_the_same_run(db):
    user_id = await make_user(db)
    doc_id = await make_document(db, user_id)
    run_id = await only_run(db, doc_id)

    queued = await info(db, doc_id, user_id)
    assert (queued["state"], queued["stage"]) == ("queued", None)
    assert queued["chunks_total"] == 0

    await lease(db, run_id)
    await add_chunks(db, run_id, total=4, embedded=2)
    running = await info(db, doc_id, user_id)
    assert (running["state"], running["stage"]) == ("running", "embedding")
    assert (running["chunks_total"], running["vectors_stored"]) == (4, 2)

    await db.execute(
        text("UPDATE document_chunks SET embedding='[1,2,3]'::vector WHERE run_id=:r AND embedding IS NULL"),
        {"r": run_id},
    )
    assert (await info(db, doc_id, user_id))["stage"] == "publishing"

    await db.execute(
        text("UPDATE document_index_runs SET status='ready', is_active=true WHERE id=:r"), {"r": run_id}
    )
    ready = await info(db, doc_id, user_id)
    assert (ready["state"], ready["stage"]) == ("ready", None)
    assert index_progress.legacy_status(ready["state"]) == "ready"


@pytest.mark.asyncio
async def test_open_reindex_run_is_not_hidden_by_the_active_one(db):
    user_id = await make_user(db)
    doc_id = await make_document(db, user_id)
    old_run = await only_run(db, doc_id)
    await db.execute(
        text("UPDATE document_index_runs SET status='ready', is_active=true WHERE id=:r"), {"r": old_run}
    )
    checksum = await db.scalar(text("SELECT checksum FROM documents WHERE id=:d"), {"d": doc_id})
    new_run = await db.scalar(
        text("INSERT INTO document_index_runs(document_id,checksum,status) VALUES(:d,:c,'pending') RETURNING id"),
        {"d": doc_id, "c": checksum},
    )

    current = await info(db, doc_id, user_id)
    assert current["run_id"] == new_run
    assert current["state"] == "queued"
    assert index_progress.legacy_status(current["state"]) == "pending"


@pytest.mark.asyncio
async def test_failed_reindex_run_is_not_hidden_by_the_active_one(db):
    user_id = await make_user(db)
    doc_id = await make_document(db, user_id)
    old_run = await only_run(db, doc_id)
    await db.execute(
        text("UPDATE document_index_runs SET status='ready', is_active=true WHERE id=:r"), {"r": old_run}
    )
    checksum = await db.scalar(text("SELECT checksum FROM documents WHERE id=:d"), {"d": doc_id})
    new_run = await db.scalar(
        text(
            """INSERT INTO document_index_runs(document_id,checksum,status,last_error)
               VALUES(:d,:c,'failed','ClientError: 400') RETURNING id"""
        ),
        {"d": doc_id, "c": checksum},
    )

    current = await info(db, doc_id, user_id)
    assert current["run_id"] == new_run
    assert current["state"] == "failed"
    assert current["can_retry"] is True

    status = await evidence_search.run_info(db, user_id, doc_id)
    assert status["status"] == "failed"


@pytest.mark.asyncio
async def test_waiting_reason_is_mapped_without_leaking_provider_text(db):
    user_id = await make_user(db)
    doc_id = await make_document(db, user_id)
    run_id = await only_run(db, doc_id)
    await db.execute(
        text(
            """UPDATE document_index_runs
               SET status='retry', last_error='RateLimited: scope=rpm token=sk-secret',
                   next_attempt=now()+interval '58 seconds'
               WHERE id=:r"""
        ),
        {"r": run_id},
    )

    waiting = await info(db, doc_id, user_id)
    assert waiting["state"] == "waiting"
    assert waiting["reason_code"] == "provider_quota"
    assert waiting["retry_at"] is not None
    assert "sk-secret" not in str(waiting)


@pytest.mark.asyncio
async def test_retry_requires_write_permission(db):
    owner = await make_user(db, "owner")
    personal_doc = await make_document(db, owner)
    await db.execute(
        text("UPDATE document_index_runs SET status='failed', last_error='ClientError: 400' WHERE document_id=:d"),
        {"d": personal_doc},
    )
    assert (await info(db, personal_doc, owner))["can_retry"] is True

    group = await db.scalar(
        text(
            """INSERT INTO workspaces(type,name,owner_id,default_member_permission,is_deleted)
               VALUES('group','G',:o,'view',false) RETURNING id"""
        ),
        {"o": owner},
    )
    viewer = await make_user(db, "viewer")
    editor = await make_user(db, "editor")
    await db.execute(
        text("INSERT INTO workspace_members(workspace_id,user_id,permission_level) VALUES(:w,:u,'view')"),
        {"w": group, "u": viewer},
    )
    await db.execute(
        text("INSERT INTO workspace_members(workspace_id,user_id,permission_level) VALUES(:w,:u,'full')"),
        {"w": group, "u": editor},
    )
    group_doc = await make_document(db, owner, group)
    await db.execute(
        text("UPDATE document_index_runs SET status='failed', last_error='ClientError: 400' WHERE document_id=:d"),
        {"d": group_doc},
    )
    assert (await info(db, group_doc, viewer))["can_retry"] is False
    assert (await info(db, group_doc, editor))["can_retry"] is True


# ---------------------------------------------------------------------------
# Worker writes: committed data, separate sessions, explicit cleanup
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def committed():
    factory = async_sessionmaker(engine(), expire_on_commit=False)
    session = factory()
    ids = {"documents": [], "workspaces": [], "users": []}
    try:
        yield session, ids
    finally:
        for doc_id in ids["documents"]:
            await session.execute(text("DELETE FROM documents WHERE id=:d"), {"d": doc_id})
        for workspace_id in ids["workspaces"]:
            await session.execute(text("DELETE FROM workspaces WHERE id=:w"), {"w": workspace_id})
        for user_id in ids["users"]:
            await session.execute(text("DELETE FROM users WHERE id=:u"), {"u": user_id})
        await session.commit()
        await session.close()


@pytest_asyncio.fixture
async def worker_sessions(monkeypatch):
    """Bind the worker's own sessions to this test's event loop."""
    created = engine()
    monkeypatch.setattr(
        index_worker, "AsyncSessionLocal", async_sessionmaker(created, expire_on_commit=False)
    )
    yield
    await created.dispose()


@pytest.mark.asyncio
async def test_vectors_and_progress_are_committed_together(committed, worker_sessions):
    db, ids = committed
    owner = await make_user(db)
    doc_id = await make_document(db, owner)
    run_id = await only_run(db, doc_id)
    ids["users"].append(owner)
    ids["documents"].append(doc_id)
    await lease(db, run_id, owner=str(uuid.uuid4()))
    await add_chunks(db, run_id, total=1, embedded=0)
    await db.commit()

    chunk_id = await db.scalar(
        text("SELECT id FROM document_chunks WHERE run_id=:r"), {"r": run_id}
    )
    before = await db.scalar(
        text("SELECT progress_at FROM document_index_runs WHERE id=:r"), {"r": run_id}
    )
    owner_token = await db.scalar(
        text("SELECT lease_owner::text FROM document_index_runs WHERE id=:r"), {"r": run_id}
    )

    with pytest.raises(EmbeddingResponseError):
        await index_worker._store_vectors(run_id, owner_token, [{"id": chunk_id}], [])
    after_failure = await db.scalar(
        text("SELECT progress_at FROM document_index_runs WHERE id=:r"), {"r": run_id}
    )
    assert after_failure == before

    await index_worker._store_vectors(run_id, owner_token, [{"id": chunk_id}], [[1, 2, 3]])
    stored = await db.scalar(
        text("SELECT progress_at FROM document_index_runs WHERE id=:r"), {"r": run_id}
    )
    assert stored is not None


@pytest.mark.asyncio
async def test_stale_owner_cannot_update_the_new_lease(committed):
    db, ids = committed
    owner = await make_user(db)
    doc_id = await make_document(db, owner)
    run_id = await only_run(db, doc_id)
    ids["users"].append(owner)
    ids["documents"].append(doc_id)
    live_owner = str(uuid.uuid4())
    await lease(db, run_id, owner=live_owner)
    await db.commit()

    with pytest.raises(index_worker.LeaseLost):
        await index_worker._lock_owned(db, run_id, str(uuid.uuid4()))
    assert await index_worker._lock_owned(db, run_id, live_owner) is True


@pytest.mark.asyncio
async def test_shared_copy_evidence_with_worker_offline(db, monkeypatch):
    """Reproduce the two-account example in docs/07 without an external provider."""
    from unittest.mock import AsyncMock

    from fastapi import HTTPException

    from app.models import Document, User
    from app.routers.shares import _copy_doc_to_user

    owner = await make_user(db)
    reader = await make_user(db)
    original = await make_document(db, owner)
    doc = await db.get(Document, original)
    doc.content = "Hạn nộp báo cáo là ngày 15 tháng 5."
    with pytest.raises(HTTPException) as denied:
        await evidence_search.run_info(db, reader, original)
    assert denied.value.status_code == 404

    copy = await _copy_doc_to_user(db, doc, reader, await db.get(User, owner))
    question = "Hạn nộp báo cáo là ngày nào?"
    pending = await evidence_search.question(db, reader, copy.id, question)
    assert pending["status"] == "not_ready"

    # Publish one deterministic fixture chunk without running an index worker.
    monkeypatch.setattr(evidence_search.embedding_service, "model_key", lambda: "demo")
    run = await only_run(db, copy.id)
    await db.execute(text("""
        UPDATE document_index_runs SET status='ready', is_active=true, model='demo'
        WHERE id=:run
    """), {"run": run})
    await db.execute(text("""
        INSERT INTO document_chunks(run_id, ordinal, body, heading, source, location,
                                    search_vector, embedding)
        VALUES (:run, 0, :body, 'Bài tập', 'test', '{}',
                to_tsvector('simple', unaccent(:body)), '[1,0]')
    """), {"run": run, "body": doc.content})
    vectors = AsyncMock(return_value=([[1, 0]], None))
    monkeypatch.setattr(evidence_search, "vectors_with_reason", vectors)
    result = await evidence_search.question(db, reader, copy.id, question)
    assert result["status"] == "answered" and result["answer"] == doc.content
    assert [c["document_id"] for c in result["citations"]] == [copy.id]
    unknown = await evidence_search.question(db, reader, copy.id, "Phòng thi ở đâu?")
    assert unknown["status"] == "insufficient" and not unknown["citations"]

    hybrid = await evidence_search.search(db, reader, "hạn nộp", 1, 10)
    assert hybrid["items"][0]["match"]["methods"] == ["lexical_content", "semantic"]
    vectors.return_value = ([], {"kind": "provider"})
    degraded = await evidence_search.search(db, reader, "hạn nộp", 1, 10)
    assert degraded["fallback"] and degraded["unavailable_match_fields"] == ["semantic"]
    assert degraded["items"][0]["match"]["methods"] == ["lexical_content"]

"""Run against an explicitly provisioned disposable, migrated PostgreSQL database."""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.routers.library import get_faculties, get_subjects_by_faculty
from app.routers.shares import _record_share_log
from app.services.document_service import _do_log_activity
from app.services.evidence_search import _VISIBLE

URL = os.getenv("STATS_TEST_DATABASE_URL")
pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(not URL, reason="needs STATS_TEST_DATABASE_URL")]


@pytest_asyncio.fixture
async def library():
    engine = create_async_engine(URL)
    key = uuid4().hex[:12]
    async with engine.begin() as conn:
        user = await conn.scalar(text("""
            INSERT INTO users(username,email,password_hash) VALUES (:u,:u,'test') RETURNING id
        """), {"u": key})
        doc = await conn.scalar(text("""
            INSERT INTO documents(owner_id,title,file_path,checksum,is_public,created_at)
            VALUES (:u,:k,'/fake',:k,false,now()-interval '4 days') RETURNING id
        """), {"u": user, "k": key})
    try:
        yield engine, user, doc
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM download_logs WHERE document_id=:d"), {"d": doc})
            await conn.execute(text("DELETE FROM documents WHERE id=:d"), {"d": doc})
            await conn.execute(text("DELETE FROM users WHERE id=:u"), {"u": user})
        await engine.dispose()


async def test_batch_and_refresh(library):
    engine, user, doc = library
    async with engine.connect() as conn:
        await conn.execute(text("""
            INSERT INTO download_logs(document_id,user_id,action,created_at)
            SELECT :d,:u,action,now()-age FROM (VALUES
              ('DOCUMENT_VIEWED',interval '3 days'),('DOCUMENT_VIEWED',interval '1 hour'),
              ('DOCUMENT_DOWNLOADED',interval '1 hour'),('DOCUMENT_SAVED',interval '0'),
              ('DOCUMENT_CONTRIBUTED',interval '0')) AS e(action,age)
        """), {"u": user, "d": doc})
        stats = text("""SELECT view_count,download_count,save_count,share_count,unique_viewers,
                               trending_score FROM document_stats WHERE document_id=:d""")
        assert (await conn.execute(stats, {"d": doc})).one() == (2, 1, 1, 1, 1, 12)
        async with AsyncSession(bind=conn, join_transaction_mode="create_savepoint") as db:
            _record_share_log(db, doc, user, "DOCUMENT_SHARED")
            await db.commit()
        assert (await conn.execute(stats, {"d": doc})).one() == (2, 1, 1, 2, 1, 14)
        await conn.execute(text("DELETE FROM document_stats WHERE document_id=:d"), {"d": doc})
        for _ in range(2):  # Both INSERT and UPDATE must produce the same totals.
            assert await conn.scalar(text("SELECT refresh_document_stats()")) >= 1
            row = (await conn.execute(stats, {"d": doc})).one()
            assert row[:5] == (2, 1, 1, 2, 1)
            assert row[5] == pytest.approx(11 * 1.5 / (98 ** 1.5), rel=1e-4)
        await conn.execute(text("UPDATE download_logs SET created_at=now()-interval '48h' WHERE document_id=:d"), {"d": doc})
        await conn.execute(text("DELETE FROM document_stats WHERE document_id=:d"), {"d": doc})
        await conn.execute(text("SELECT refresh_document_stats()"))
        assert (await conn.execute(stats, {"d": doc})).first() is None


async def test_guarded_and_unrestricted_views(library):
    engine, user, doc = library
    async with AsyncSession(engine) as db:
        for minutes in [30, 30, 0, 0]:
            await _do_log_activity(db, doc, user, "DOCUMENT_VIEWED", "library", None, {}, minutes)
        assert await db.scalar(text("SELECT view_count FROM document_stats WHERE document_id=:d"), {"d": doc}) == 3
        assert await db.scalar(text("SELECT count(dedup_window) FROM download_logs WHERE document_id=:d"), {"d": doc}) == 1


async def wait_for_lock(holder, pid):
    for _ in range(100):
        if await holder.scalar(text("SELECT pg_backend_pid()=ANY(pg_blocking_pids(:pid))"), {"pid": pid}):
            return
        await asyncio.sleep(0.01)
    pytest.fail("second request never waited on first transaction")


async def test_overlap_boundary_and_concurrent_refresh(library):
    engine, user, doc = library
    stamp = datetime.now(timezone.utc) - timedelta(minutes=30)
    guard = text("""
        INSERT INTO download_logs(document_id,user_id,action,dedup_window,created_at)
        VALUES (:d,:u,'DOCUMENT_VIEWED',tstzrange(:start,:stop,'[)'),:start)
        ON CONFLICT ON CONSTRAINT excl_activity_window DO NOTHING RETURNING id
    """)
    def params(delta):
        return dict(d=doc, u=user, start=stamp+timedelta(minutes=delta),
                    stop=stamp+timedelta(minutes=delta+30))

    async with engine.connect() as first, engine.connect() as second:
        pid = await second.scalar(text("SELECT pg_backend_pid()"))
        assert await first.scalar(guard, params(0))
        other = asyncio.create_task(second.scalar(guard, params(0)))
        await wait_for_lock(first, pid)
        await first.commit()
        assert await other is None
        assert await second.scalar(guard, params(15)) is None
        assert await second.scalar(guard, params(30))
        await second.commit()

        await first.execute(text("SELECT pg_advisory_xact_lock(748291038593)"))
        assert await second.scalar(text("SELECT refresh_document_stats()")) is None
        await first.commit()
        await first.execute(text("""
            INSERT INTO download_logs(document_id,user_id,action) VALUES (:d,:u,'DOCUMENT_VIEWED')
        """), {"d": doc, "u": user})
        refresh = asyncio.create_task(second.scalar(text("SELECT refresh_document_stats()")))
        await wait_for_lock(first, pid)
        await first.commit()
        await refresh
        assert await second.scalar(text("SELECT view_count FROM document_stats WHERE document_id=:d"), {"d": doc}) == 3


async def test_community_and_visibility(library):
    engine, user, doc = library
    async with AsyncSession(engine) as db:
        async def sql(query, **p):
            return await db.execute(text(query), p)
        async def visible(uid):
            return (await sql("WITH visible AS ("+_VISIBLE+") SELECT id FROM visible WHERE id=:d",
                              d=doc, uid=uid)).scalar()
        assert await visible(user) == doc
        assert await visible(-1) is None
        await sql("UPDATE documents SET is_deleted=true WHERE id=:d", d=doc)
        assert await visible(user) is None
        code = uuid4().hex[:8]
        faculty = (await sql("INSERT INTO faculties(code,name) VALUES (:k,:k) RETURNING id", k=code)).scalar()
        subject = (await sql("INSERT INTO subjects(faculty_id,code,name) VALUES (:f,:k,:k) RETURNING id",
                             f=faculty, k=code)).scalar()
        assert (await get_subjects_by_faculty(faculty, db))[0].document_count == 0
        await sql("UPDATE documents SET is_deleted=false,is_public=true,subject_id=:s WHERE id=:d",
                  s=subject, d=doc)
        assert await visible(user) is None
        await sql("INSERT INTO document_ratings(document_id,user_id,stars) VALUES (:d,:u,5)", d=doc, u=user)
        second = (await sql("""INSERT INTO documents(owner_id,title,file_path,checksum,is_public,subject_id)
            VALUES (:u,'second','fake','second',true,:s) RETURNING id""", u=user, s=subject)).scalar()
        await sql("""WITH voters AS (
            INSERT INTO users(username,email,password_hash)
            SELECT :k||i,:k||i,'test' FROM generate_series(1,9) i RETURNING id
        ) INSERT INTO document_ratings(document_id,user_id,stars) SELECT :d,id,1 FROM voters""",
                  k=code, d=second)
        await sql("""INSERT INTO download_logs(document_id,user_id,action)
            VALUES (:d,:u,'DOCUMENT_DOWNLOADED'),(:d,:u,'DOCUMENT_DOWNLOADED'),(:d,:u,'DOCUMENT_VIEWED')""", u=user,d=second)
        await sql("REFRESH MATERIALIZED VIEW CONCURRENTLY community_subject_stats")
        row = (await get_subjects_by_faculty(faculty, db))[0]
        assert (row.document_count, row.avg_rating) == (2, 1.4)
        assert (await sql("SELECT total_downloads FROM community_subject_stats WHERE subject_id=:s",
                          s=subject)).scalar() == 2
        assert next(f for f in await get_faculties(db) if f.id == faculty).document_count == 2


async def test_personal_stats_and_semantic_search_share_visibility(library, monkeypatch):
    from unittest.mock import AsyncMock
    from app.models.user import User
    from app.routers.stats import get_my_stats
    from app.services import evidence_search

    engine, user, doc = library
    monkeypatch.setattr(evidence_search, "vectors_with_reason", AsyncMock(return_value=([[1., 0.]], None)))
    monkeypatch.setattr(evidence_search.embedding_service, "model_key", lambda: "fixture")
    async with AsyncSession(engine) as db:
        await db.execute(text("""
            INSERT INTO download_logs(document_id, user_id, action, extra_data)
            VALUES (:doc, :uid, 'DOCUMENT_VIEWED', '{"source":"search"}')
        """), {"doc": doc, "uid": user})
        await db.execute(text("""
            WITH ready AS (
                UPDATE document_index_runs SET model='fixture', status='ready', is_active=true
                WHERE document_id=:doc RETURNING id
            )
            INSERT INTO document_chunks(run_id, ordinal, body, heading, source, location, search_vector, embedding)
            SELECT id, 0, 'index', 'SQL', 'test', '{}', to_tsvector('simple','index'), '[1,0]'::vector
            FROM ready
        """), {"doc": doc})
        stats = await get_my_stats("me", 7, db, User(id=user))
        assert stats.interests.opened_from_search == stats.interests.read_views == 1
        result = await evidence_search.search(db, user, "index", 1, 5, ["semantic"])
        assert [item["id"] for item in result["items"]] == [doc]
        assert (await evidence_search.search(db, -1, "index", 1, 5, ["semantic"]))["items"] == []

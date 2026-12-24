"""Local PostgreSQL evidence/insights proof fixture (opt-in, rollback-only)."""
import os
import statistics
import time

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.services import evidence_search
from app.services import embedding_service


URL = os.environ.get("PHASE6_LOCAL_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set PHASE6_LOCAL_DATABASE_URL")


async def _setup(session):
    # Each run needs its own search scope so old documents cannot displace the fixtures.
    user, other = (await session.execute(text("""
        INSERT INTO users(username,email,password_hash)
        SELECT 'insight_' || k, k || '@example.invalid', 'test'
        FROM (SELECT gen_random_uuid() AS k FROM generate_series(1,2)) u RETURNING id
    """))).scalars().all()
    vector_row = (await session.execute(text("""
      SELECT c.embedding::text AS embedding, r.model FROM document_chunks c
      JOIN document_index_runs r ON r.id=c.run_id
      WHERE c.embedding IS NOT NULL ORDER BY c.id LIMIT 1
    """))).mappings().first()
    if not vector_row:
        pytest.skip("local database needs one existing embedding for semantic proof")
    model = embedding_service.model_key()
    if not model:
        pytest.skip("embedding provider is not configured")
    rows = [
        ("Phase6 binary tree", "Binary tree primary key structure; OSI layers and Docker container.", "Binary tree"),
        ("Phase6 primary key", "A primary key identifies each row in a relational table. A binary tree can index keys.", "Relational database"),
        ("Phase6 OSI", "The OSI model has seven networking layers.", "Networking OSI"),
        ("Phase6 Docker", "Docker packages applications into portable containers.", "Docker containers"),
        ("Phase6 duplicate", "Binary tree primary key structure.", "Duplicate"),
        ("Phase6 deleted", "Binary tree primary key structure.", "Deleted"),
    ]
    ids = []
    for n, (title, body, heading) in enumerate(rows):
        checksum = "phase6-local-0" if n == 4 else f"phase6-local-{n}"
        deleted = n == 5
        doc = (await session.execute(text("""
          INSERT INTO documents(owner_id,title,file_path,file_type,file_size,checksum,content,is_deleted,is_public)
          VALUES (:uid,:title,:path,'md',1,:checksum,:body,:deleted,false) RETURNING id
        """), {"uid": user, "title": title, "path": f"/tmp/{checksum}.md", "checksum": checksum,
              "body": body, "deleted": deleted})).scalar_one()
        run = (await session.execute(text("""
          INSERT INTO document_index_runs(document_id,checksum,status,is_active,model,coverage)
          VALUES (:doc,:checksum,'ready',true,:model,'{}') RETURNING id
        """), {"doc": doc, "checksum": checksum, "model": model})).scalar_one()
        await session.execute(text("""
          INSERT INTO document_chunks(run_id,ordinal,body,heading,source,location,search_vector,embedding)
          VALUES (:run,0,:body,:heading,'markdown','{}'::jsonb, to_tsvector('simple',unaccent(:body||' '||:heading)),CAST(:embedding AS vector))
        """), {"run": run, "body": body, "heading": heading, "embedding": vector_row["embedding"]})
        ids.append(doc)
    attached_tag = (await session.execute(text("INSERT INTO tags(owner_id,name) VALUES (:uid,'Networking OSI') RETURNING id"), {"uid": user})).scalar_one()
    await session.execute(text("INSERT INTO document_tags(document_id,tag_id) VALUES (:doc,:tag)"), {"doc": ids[0], "tag": attached_tag})
    await session.execute(text("INSERT INTO tags(owner_id,name) VALUES (:uid,'Binary tree')"), {"uid": user})
    ws = (await session.execute(text("""
        INSERT INTO workspaces(type,name,owner_id,default_member_permission,is_deleted,is_dissolving)
        VALUES ('group','phase6-private',:uid,'view',false,false) RETURNING id
    """), {"uid": other})).scalar_one()
    unauthorized = (await session.execute(text("""
      INSERT INTO documents(owner_id,workspace_id,title,file_path,file_type,file_size,checksum,content,is_deleted,is_public)
      VALUES (:uid,:ws,'Phase6 unauthorized','/tmp/unauth.md','md',1,'phase6-unauth','OSI Docker',false,false) RETURNING id
    """), {"uid": other, "ws": ws})).scalar_one()
    urun = (await session.execute(text("""INSERT INTO document_index_runs(document_id,checksum,status,is_active,model,coverage)
      VALUES (:doc,'phase6-unauth','ready',true,:model,'{}') RETURNING id"""), {"doc": unauthorized, "model": model})).scalar_one()
    await session.execute(text("""INSERT INTO document_chunks(run_id,ordinal,body,heading,source,location,search_vector,embedding)
      VALUES (:run,0,'OSI Docker','Networking OSI','markdown','{}'::jsonb,to_tsvector('simple','OSI Docker Networking OSI'),CAST(:embedding AS vector))"""), {"run": urun, "embedding": vector_row["embedding"]})
    return user, ids[0], ids


@pytest_asyncio.fixture
async def local_db():
    engine = create_async_engine(URL, hide_parameters=True)
    try:
        async with engine.connect() as conn:
            await conn.begin()
            async with AsyncSession(conn, expire_on_commit=False) as session:
                yield session, await _setup(session)
            await conn.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_tag_suggestions_are_grounded_and_related_nonzero(local_db):
    db, (uid, doc, ids) = local_db
    tags = await evidence_search.tag_suggestions(db, uid, doc)
    suggestions = tags["existing"] + tags["new"]
    assert suggestions and all(item["citation"]["chunk_id"] for item in suggestions)
    assert all(item["name"] != "Networking OSI" for item in tags["existing"])
    related = await evidence_search.related(db, uid, doc)
    assert related["items"]
    assert all(item["document_id"] not in {doc, ids[4], ids[5]} for item in related["items"])


@pytest.mark.asyncio
async def test_revoked_or_nonmember_cannot_read_evidence(local_db):
    db, (uid, doc, _) = local_db
    assert await evidence_search.chunks(db, uid + 999999, doc) == []
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await evidence_search.related(db, uid + 999999, doc)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_phase6_benchmark_expected_facts(local_db, tmp_path):
    db, (uid, doc, ids) = local_db
    expected = [("binary tree", ids[0]), ("primary key", ids[1]), ("OSI", ids[2]), ("Docker", ids[3])]
    metrics = {}
    for mode, fields in (("keyword", ["title", "content"]), ("hybrid", None), ("semantic-only", ["semantic"])):
        hits1 = hits5 = 0
        times = []
        for query, wanted in expected:
            started = time.perf_counter()
            result = await evidence_search.search(db, uid, query, 1, 5, fields)
            times.append((time.perf_counter() - started) * 1000)
            found = [item["id"] for item in result["items"]]
            hits1 += wanted in found[:1]
            hits5 += wanted in found[:5]
        assert hits5 == len(expected), f"{mode} missed expected fixture hit@5"
        metrics[mode] = {"hit@1": hits1, "hit@5": hits5, "p50_ms": statistics.median(times), "p95_ms": sorted(times)[-1]}
    report = tmp_path / "phase-06D-insights-benchmark-local.md"
    with open(report, "w") as fp:
        fp.write("# Phase 6D local insights benchmark\n\nCounts: 4 expected facts; fixture rows are rollback-only.\n\n" +
                      "\n".join(f"- {k}: `{v}`" for k, v in metrics.items()) +
                      "\n\nIDs intentionally omitted; semantic results depend on configured provider/vector availability.\n")

"""Phase 6 permission matrix against an explicitly supplied local PostgreSQL."""
import os
import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

pytestmark = pytest.mark.skipif(not os.getenv("PHASE6_LOCAL_DATABASE_URL"), reason="set PHASE6_LOCAL_DATABASE_URL")


@pytest_asyncio.fixture
async def fixture_db():
    engine = create_async_engine(os.environ["PHASE6_LOCAL_DATABASE_URL"], pool_pre_ping=True)
    maker = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    # Keep endpoint commits inside a savepoint and roll back all fixture rows.
    async with engine.connect() as connection, maker(
        bind=connection, join_transaction_mode="create_savepoint"
    ) as db:
        transaction = await connection.begin()
        try:
            suffix = os.urandom(6).hex()
            q = lambda sql, **p: db.execute(text(sql), p)
            users = {}
            for key in ("owner", "reader", "writer", "revoked", "outsider"):
                row = (await q("INSERT INTO users(username,email,password_hash) VALUES (:u,:e,'phase6') RETURNING id", u=f"p6_{key}_{suffix}", e=f"p6_{key}_{suffix}@invalid")).first()
                users[key] = row[0]
            ws = (await q("INSERT INTO workspaces(type,name,owner_id,default_member_permission,is_deleted,is_dissolving) VALUES ('group',:n,:o,'view',false,false) RETURNING id", n=f"p6_{suffix}", o=users["owner"])).scalar_one()
            await q("INSERT INTO workspace_members(workspace_id,user_id,permission_level) VALUES (:w,:u,'view'),(:w,:x,'full'),(:w,:r,'view')", w=ws, u=users["reader"], x=users["writer"], r=users["revoked"])
            await q("DELETE FROM workspace_members WHERE workspace_id=:w AND user_id=:u", w=ws, u=users["revoked"])
            checksum = f"p6-{suffix}"
            doc = (await q("INSERT INTO documents(owner_id,workspace_id,title,file_path,checksum,content,is_public,is_deleted) VALUES (:o,:w,:t,'/tmp/p6',:c,'phase6',false,false) RETURNING id", o=users["owner"], w=ws, t=f"p6-{suffix}", c=checksum)).scalar_one()
            run = (await q("INSERT INTO document_index_runs(document_id,checksum,model,status,is_active,attempts,next_attempt) VALUES (:d,:c,'test','ready',true,1,now()) RETURNING id", d=doc, c=checksum)).scalar_one()
            chunk = (await q("INSERT INTO document_chunks(run_id,ordinal,body,heading,source,location,search_vector) VALUES (:r,0,'phase6 evidence','Heading','test','{}',to_tsvector('simple','phase6 evidence')) RETURNING id", r=run)).scalar_one()
            fail_checksum = f"p6-fail-{suffix}"
            fail_doc = (await q("INSERT INTO documents(owner_id,workspace_id,title,file_path,checksum,content,is_public,is_deleted) VALUES (:o,:w,:t,'/tmp/p6',:c,'phase6',false,false) RETURNING id", o=users["owner"], w=ws, t=f"p6-fail-{suffix}", c=fail_checksum)).scalar_one()
            fail_run = (await q("INSERT INTO document_index_runs(document_id,checksum,model,status,is_active,attempts,next_attempt) VALUES (:d,:c,'test','failed',false,1,now()) RETURNING id", d=fail_doc, c=fail_checksum)).scalar_one()
            tag = (await q("INSERT INTO tags(owner_id,name) VALUES (:o,:n) RETURNING id", o=users["owner"], n=f"p6-tag-{suffix}")).scalar_one()
            yield db, users, ws, doc, run, chunk, tag, fail_doc, fail_run
        finally:
            await db.close()
            await transaction.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_phase6_evidence_visibility_and_retry_permissions(fixture_db):
    db, users, ws, doc, run, chunk, _, fail_doc, _ = fixture_db
    from app.services.evidence_search import chunks
    from app.services.group_service import require_write_permission
    from app.routers.document_insights import retry_index
    from app.routers.groups import add_tags_to_group_document
    from app.schemas.folder import AddTagsToFolder
    from app.models.user import User
    assert (await chunks(db, users["owner"], doc, chunk))[0]["chunk_id"] == chunk
    assert (await chunks(db, users["reader"], doc, chunk))[0]["chunk_id"] == chunk
    assert await chunks(db, users["revoked"], doc, chunk) == []
    assert await chunks(db, users["outsider"], doc, chunk) == []
    for actor in ("owner", "writer"):
        await retry_index(fail_doc, db, User(id=users[actor]))
    for actor in ("reader", "revoked", "outsider"):
        with pytest.raises(HTTPException) as exc:
            await retry_index(fail_doc, db, User(id=users[actor]))
        assert exc.value.status_code in (403, 404)


@pytest.mark.asyncio
async def test_phase6_tag_mutation_requires_full_permission(fixture_db):
    db, users, ws, doc, _, _, tag, _, _ = fixture_db
    from app.routers.groups import add_tags_to_group_document, remove_tag_from_group_document
    from app.schemas.folder import AddTagsToFolder
    from app.models.user import User
    from app.services.group_service import require_full_permission
    await add_tags_to_group_document(ws, doc, AddTagsToFolder(tag_ids=[tag]), db, User(id=users["owner"]))
    await remove_tag_from_group_document(ws, doc, tag, db, User(id=users["owner"]))
    for actor in ("reader", "revoked", "outsider"):
        with pytest.raises(HTTPException) as exc:
            await require_full_permission(db, ws, users[actor])
        assert exc.value.status_code in (403, 404)

"""ASGI + real PostgreSQL. No access to production storage."""
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import get_db
from app.core.dependencies import get_current_user, get_optional_user
from app.main import app
from app.routers import documents, groups, trash
from app.services import storage_cleanup as storage


URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(
    not URL or not os.getenv("LIFECYCLE_TEST_DSN"), reason="opt in on a disposable database")]


async def test_personal_purge_rollback_and_commit(monkeypatch):
    from app.services import document_lifecycle

    engine = create_async_engine(URL, poolclass=NullPool)
    collect = AsyncMock()
    monkeypatch.setattr(document_lifecycle, "collect_files", collect)
    actor = SimpleNamespace(id=-51)
    overrides = app.dependency_overrides.copy()
    try:
        async with engine.connect() as conn:
            await conn.begin()
            async def session():
                async with AsyncSession(bind=conn, join_transaction_mode="create_savepoint") as db:
                    yield db
            app.dependency_overrides.update({get_db:session, get_current_user:lambda:actor})
            for stmt in (
                "INSERT INTO users(id,username,email,password_hash) VALUES (-51,'owner51','51@test','x')",
                """INSERT INTO documents(id,title,file_path,checksum,owner_id,is_deleted,deleted_at)
                   VALUES (-51,'Book','/v6','v6',-51,true,now())""",
                """INSERT INTO document_versions(document_id,version_no,file_path)
                   SELECT -51,n,'/v'||n FROM generate_series(2,6) n""",
                "INSERT INTO favorites(user_id,document_id) VALUES (-51,-51)",
            ):
                await conn.execute(text(stmt))
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
                route = "/trash/-51/purge"
                assert (await client.delete(route)).status_code == 409
                collect.assert_not_awaited()
                assert await conn.scalar(text("SELECT count(*) FROM document_versions WHERE document_id=-51")) == 5
                await conn.execute(text("DELETE FROM favorites WHERE document_id=-51"))
                assert (await client.delete(route)).status_code == 204
                assert await conn.scalar(text("SELECT count(*) FROM documents WHERE id=-51")) == 0
                assert set(collect.await_args.args[0]) == {f"/v{n}" for n in range(2,7)}
    finally:
        app.dependency_overrides = overrides
        await engine.dispose()


async def test_http_permissions_cancel_save_purge_and_links(tmp_path, monkeypatch):
    engine = create_async_engine(URL, poolclass=NullPool)
    actor = SimpleNamespace(id=-11, role="personal")
    key = f"storage/11/{uuid4().hex}.pdf"
    file = tmp_path / key
    file.parent.mkdir(parents=True)
    file.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(documents, "local_storage_path", lambda path: tmp_path / path)
    monkeypatch.setattr(groups, "_log_activity", AsyncMock())
    monkeypatch.setattr(documents, "_log_activity", AsyncMock())
    monkeypatch.setattr(trash, "log_activity", AsyncMock())
    monkeypatch.setattr(storage.settings, "DOCUMENT_CLEANUP_ENABLED", False)
    async with engine.connect() as conn:
        transaction = await conn.begin()
        async def session():
            async with AsyncSession(bind=conn, join_transaction_mode="create_savepoint",
                                    expire_on_commit=False, autoflush=False) as db:
                yield db
        overrides = app.dependency_overrides.copy()
        app.dependency_overrides.update({get_current_user:lambda:actor, get_optional_user:lambda:actor, get_db:session})
        try:
            await conn.execute(text("""INSERT INTO users(id,username,email,password_hash)
                SELECT i,'http'||i,'http'||i||'@test','x' FROM generate_series(-14,-11) i"""))
            await conn.execute(text("""INSERT INTO workspaces(id,name,type,owner_id,is_deleted,default_member_permission)
                VALUES(-11,'Group','group',-11,false,'view')"""))
            await conn.execute(text("""INSERT INTO workspace_members(workspace_id,user_id,permission_level)
                VALUES(-11,-11,'full'),(-11,-12,'full'),(-11,-13,'view')"""))
            await conn.execute(text("""INSERT INTO documents(id,title,file_path,checksum,file_type,owner_id,workspace_id)
                VALUES(-11,'Book',:key,'pdf','application/pdf',-14,-11)"""),dict(key=key))
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
                url = "/groups/-11"
                group_file = "/documents/-11/content/-11/file"
                result = await client.get(url + "/documents/-11")
                assert result.status_code == 200, result.text
                assert result.json()["file_path"] == group_file[1:]
                assert key not in result.text
                assert (await client.get("/"+key)).status_code == 404
                assert (await client.head(group_file)).status_code == 200
                actor.id = -14
                assert (await client.get(group_file)).status_code == 403
                assert (await client.get("/documents/-11")).status_code == 403
                assert (await client.get("/document-versions/-11")).status_code == 403
                actor.id = -11
                scheduled = await client.delete(url)
                assert scheduled.status_code == 202, scheduled.text
                assert scheduled.json()["dissolve_at"] == (await client.delete(url)).json()["dissolve_at"]
                assert (await client.delete(url+"/documents/-11")).status_code == 409
                assert (await client.get(group_file+"?download=true")).status_code == 409
                assert (await client.get(group_file,headers={"Range":"bytes=0-3"})).content == b"%PDF"
                save = url+"/documents/-11/save-to-personal"
                actor.id = -13
                assert (await client.post(save)).status_code == 403
                actor.id = -12
                saved = await client.post(save)
                assert saved.status_code == 200, saved.text
                assert (await client.post(save)).json()["id"] == saved.json()["id"]
                assert (await client.post(url+"/cancel-dissolution")).status_code == 403
                actor.id = -11
                assert (await client.post(url+"/cancel-dissolution")).status_code == 200
                assert (await client.delete(url+"/documents/-11")).status_code == 204
                items = (await client.get(url+"/trash/")).json()
                assert items[0]["purge_at"] and items[0]["deleted_at"]
                assert (await client.delete(url+"/trash/-11/purge")).status_code == 204
                assert (await client.get(group_file)).status_code == 404
                actor.id = -12
                personal = "/"+saved.json()["file_path"]
                assert (await client.get(personal)).content == b"%PDF-1.4"
                assert (await client.delete("/documents/"+str(saved.json()["id"]))).status_code == 204
                assert (await client.delete("/trash/empty")).json()["deleted_count"] == 1
                assert (await client.get(personal)).status_code == 404
                assert file.exists()
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(overrides)
            await transaction.rollback()
    await engine.dispose()


async def test_reconcile_retry_versions_and_concurrent_writer(tmp_path, monkeypatch):
    engine = create_async_engine(URL, poolclass=NullPool)
    monkeypatch.setattr(storage, "_engine", engine)
    monkeypatch.setattr(storage, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(storage.settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(storage.settings, "DOCUMENT_CLEANUP_ENABLED", True)
    key = f"storage/11/{uuid4().hex}.pdf"
    path = tmp_path / key
    path.parent.mkdir(parents=True)
    path.write_bytes(b"data")
    os.utime(path, (1,1))
    async with engine.begin() as conn:
        await storage.lock_write(conn, key)
        assert await storage.collect_files([key]) == 0
        await conn.execute(text("INSERT INTO users(id,username,email,password_hash) VALUES(-11,'keeper','file@example.test','x')"))
        await conn.execute(text("""INSERT INTO documents(id,title,file_path,checksum,owner_id)
            VALUES(-11,'Book','__bundle__','test',-11)"""))
        await conn.execute(text("""INSERT INTO document_versions(document_id,version_no,file_path)
            VALUES(-11,1,:key)"""), dict(key="https://cdn.test/"+key))
    try:
        assert await storage.collect_files([key]) == 0
        assert path.exists()
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM document_versions WHERE document_id=-11"))
            await conn.execute(text("DELETE FROM documents WHERE id=-11"))
            await conn.execute(text("DELETE FROM users WHERE id=-11"))
    with monkeypatch.context() as m:
        def offline(_):
            raise OSError("offline")
        m.setattr(storage, "_remove", offline)
        assert await storage.collect_files([key]) == 0
    assert path.exists()
    assert await storage.reconcile_storage(dry_run=True) == (1,0)
    assert path.exists()
    assert await storage.reconcile_storage() == (1,1)
    assert not path.exists()
    assert await storage.reconcile_storage() == (0,0)
    await engine.dispose()



async def test_personal_versions_upload_conflict_restore_and_purge(tmp_path, monkeypatch):
    from app.services import file_service

    monkeypatch.setattr(file_service, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(storage.settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(storage.settings, "DOCUMENT_CLEANUP_ENABLED", False)
    monkeypatch.setattr(documents, "_process_document_background", AsyncMock())
    monkeypatch.setattr(documents, "_log_activity", AsyncMock())
    monkeypatch.setattr(trash, "log_activity", AsyncMock())
    actor = SimpleNamespace(id=-61, role="personal")
    engine = create_async_engine(URL, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            await conn.begin()
            await conn.execute(text("""INSERT INTO users(id,username,email,password_hash)
                SELECT i,'owner'||i,i||'@test','x' FROM generate_series(-62,-61) i"""))

            async def session():
                async with AsyncSession(bind=conn, join_transaction_mode="create_savepoint",
                                        expire_on_commit=False, autoflush=False) as db:
                    yield db

            for dependency in (get_current_user, get_optional_user):
                monkeypatch.setitem(app.dependency_overrides, dependency, lambda: actor)
            monkeypatch.setitem(app.dependency_overrides, get_db, session)

            def files(n):
                return {"file": ("book.txt", f"revision {n}".encode(), "text/plain")}

            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                created = await client.post("/documents/upload", data={"title": "Book"}, files=files(1))
                assert created.status_code == 201, created.text
                doc_id = created.json()["id"]
                route = f"/document-versions/{doc_id}"
                initial = (await client.get(route)).json()
                assert [v["version_no"] for v in initial] == [1]
                actor.id = -62
                assert (await client.get(route)).status_code == 404
                assert (await client.post(route, data={"expected_version_no": 1}, files=files(2))).status_code == 404
                actor.id = -61
                for n in range(2, 7):
                    result = await client.post(route, data={"expected_version_no": n-1, "note": f"edit {n}"},
                                               files=files(n))
                    assert result.status_code == 200, result.text
                assert (await client.post(route, data={"expected_version_no": 5}, files=files(9))).status_code == 409
                versions = (await client.get(route)).json()
                assert [v["version_no"] for v in versions] == [6, 5, 4, 3, 2]
                assert versions[0]["note"] == "edit 6"
                assert (await client.get(versions[-1]["file_path"])).content == b"revision 2"
                restore = f"{route}/{versions[-1]['id']}/restore"
                assert (await client.post(restore, data={"expected_version_no": 5})).status_code == 409
                restored = await client.post(restore, data={"expected_version_no": 6})
                assert restored.status_code == 200, restored.text
                history = (await client.get(route)).json()
                assert [v["version_no"] for v in history] == [7, 6, 5, 4, 3]
                assert history[0]["checksum"] == versions[-1]["checksum"]
                assert (await client.get(f"/documents/{doc_id}/content/personal/file")).content == b"revision 2"
                log_id = await conn.scalar(text("""INSERT INTO download_logs
                    (document_id,user_id,action,workspace_context,extra_data)
                    VALUES (:id,-61,'DOCUMENT_UPLOADED','personal','{}') RETURNING id"""), {"id": doc_id})
                assert (await client.delete(f"/documents/{doc_id}")).status_code == 204
                assert (await client.delete(f"/trash/{doc_id}/purge")).status_code == 204
                assert await conn.scalar(text("SELECT document_id IS NULL FROM download_logs WHERE id=:id"),
                                         {"id": log_id}) is True
                assert await conn.scalar(text("SELECT count(*) FROM document_versions WHERE document_id=:id"),
                                         {"id": doc_id}) == 0
    finally:
        await engine.dispose()


async def test_two_writers_from_same_version(tmp_path, monkeypatch):
    import asyncio
    from app.services import file_service

    monkeypatch.setattr(file_service, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(storage.settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(documents, "_process_document_background", AsyncMock())
    engine = create_async_engine(URL, poolclass=NullPool)

    async def session():
        async with AsyncSession(engine, expire_on_commit=False) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: SimpleNamespace(id=-71))
    async with engine.begin() as conn:
        await conn.execute(text("INSERT INTO users(id,username,email,password_hash) VALUES(-71,'writer71','71@test','x')"))
        await conn.execute(text("""INSERT INTO documents(id,title,file_path,checksum,owner_id)
            VALUES(-71,'Book','book.txt','original',-71)"""))
        await conn.execute(text("""INSERT INTO document_versions(document_id,version_no,file_path)
            VALUES(-71,1,'book.txt')"""))
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            route = "/document-versions/-71"
            responses = await asyncio.gather(*(client.post(route, data={"expected_version_no": 1},
                files={"file": ("book.txt", content, "text/plain")}) for content in (b"first", b"second")))
            assert sorted(r.status_code for r in responses) == [200, 409]
            assert [v["version_no"] for v in (await client.get(route)).json()] == [2, 1]
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM document_versions WHERE document_id=-71"))
            await conn.execute(text("DELETE FROM documents WHERE id=-71"))
            await conn.execute(text("DELETE FROM users WHERE id=-71"))
        await engine.dispose()

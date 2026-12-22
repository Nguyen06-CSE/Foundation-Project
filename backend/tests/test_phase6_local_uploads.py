"""Phase 6D upload invariants against an explicit disposable PostgreSQL."""

import os
from io import BytesIO
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import BackgroundTasks, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.document import Document
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember
from app.routers import documents, groups

URL = os.environ.get("PHASE6_LOCAL_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set PHASE6_LOCAL_DATABASE_URL for disposable local DB integration")


def upload(name: str, data: bytes) -> UploadFile:
    return UploadFile(filename=name, file=BytesIO(data), headers={"content-type": "text/plain"})


@pytest_asyncio.fixture
async def db_factory():
    engine = create_async_engine(URL, hide_parameters=True)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db(db_factory):
    async with db_factory.connect() as conn:
        outer = await conn.begin()
        Session = async_sessionmaker(bind=conn, class_=AsyncSession, expire_on_commit=False,
                                     join_transaction_mode="create_savepoint", autoflush=False)
        async with Session() as session:
            yield session
        await outer.rollback()


async def user_and_group(db):
    user = (await db.execute(select(User).order_by(User.id))).scalars().first()
    group = (await db.execute(select(Workspace).where(Workspace.type == "group").order_by(Workspace.id))).scalars().first()
    if not user or not group:
        pytest.skip("local DB has no user/group fixture")
    member = (await db.execute(select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == group.id, WorkspaceMember.user_id == user.id
    ))).scalars().first()
    if not member:
        pytest.skip("local DB user is not a group member")
    return user, group

async def personal_user(db):
    user = (await db.execute(select(User).order_by(User.id))).scalars().first()
    if not user:
        pytest.skip("local DB has no user fixture")
    return user


async def count(db, workspace_id=None, owner_id=None):
    q = select(func.count(Document.id))
    if workspace_id is None:
        q = q.where(Document.workspace_id.is_(None), Document.owner_id == owner_id)
    else:
        q = q.where(Document.workspace_id == workspace_id)
    return (await db.execute(q)).scalar_one()


@pytest.mark.asyncio
async def test_single_personal_empty_is_400_and_unchanged(db):
    user = await personal_user(db)
    before = await count(db, owner_id=user.id)
    with pytest.raises(HTTPException) as exc:
        await documents.upload_document(BackgroundTasks(), "empty", None, None, None, [], None, upload("e.txt", b""), db, user)
    assert exc.value.status_code == 400 and exc.value.detail["code"] == "EMPTY_FILE"
    assert await count(db, owner_id=user.id) == before


@pytest.mark.asyncio
async def test_single_group_empty_is_400_and_unchanged(db):
    user, group = await user_and_group(db)
    before = await count(db, group.id)
    with pytest.raises(HTTPException) as exc:
        await groups.upload_group_document(group.id, BackgroundTasks(), "empty", None, None, [], None, upload("e.txt", b""), db, user)
    assert exc.value.status_code == 400 and exc.value.detail["code"] == "EMPTY_FILE"
    assert await count(db, group.id) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", ["personal", "group"])
async def test_batch_empty_is_skipped_without_child_or_index_run(db, scope):
    user, group = (await user_and_group(db)) if scope == "group" else (await personal_user(db), None)
    before = await count(db, group.id if group else None, owner_id=user.id)
    fn = documents.upload_batch_documents if scope == "personal" else groups.upload_group_batch_documents
    background = BackgroundTasks()
    args = (background, "bundle", None, "", None, [upload("empty.txt", b"")], db, user)
    if scope == "group":
        args = (group.id, *args)
    result = await fn(*args)
    assert result["skipped"] == [{"filename": "empty.txt", "reason": "empty_file"}]
    assert result["bundle"].bundle_children_count == 0
    assert not background.tasks
    assert await count(db, group.id if group else None, owner_id=user.id) == before + 1


@pytest.mark.asyncio
async def test_bundle_valid_then_empty_rolls_back_and_removes_temp(db, monkeypatch, tmp_path):
    user = await personal_user(db)
    bundle = Document(owner_id=user.id, title="bundle", file_path="__bundle__", file_type="application/bundle", file_size=0, checksum="bundle", is_bundle=True, is_deleted=False, is_public=False)
    db.add(bundle)
    await db.flush()
    path = tmp_path / "valid.txt"
    async def save(file, owner):
        path.write_bytes(await file.read()); await file.seek(0); return str(path)
    monkeypatch.setattr(documents, "save_upload_file", save)
    with pytest.raises(HTTPException) as exc:
        await documents.add_files_to_bundle(bundle.id, BackgroundTasks(), [upload("valid.txt", b"ok"), upload("empty.txt", b"")], db, user)
    assert exc.value.status_code == 400 and exc.value.detail["code"] == "EMPTY_FILE"
    assert bundle.file_size == 0 and not path.exists()
    assert (await db.execute(select(func.count(Document.id)).where(Document.bundle_parent_id == bundle.id))).scalar_one() == 0

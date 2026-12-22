"""HTTP contract and the boundary between SQL commits and file collection."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import BackgroundTasks

from app.routers import groups
from app.services import document_lifecycle as lifecycle


@pytest.mark.parametrize("scope", [None, 7])
@pytest.mark.parametrize("suffix,method,ids,status", [
    ("12/purge", "DELETE", [12], 204),
    ("empty", "DELETE", None, 200),
    ("purge", "POST", [12,13], 200),
    ("restore", "POST", [12,13], 200),
])
def test_routes_commit_before_file_collection(client, fake_session, monkeypatch, scope, suffix, method, ids, status):
    events = []
    action = "restore" if suffix == "restore" else "purge"

    async def scalar(stmt, args):
        assert "apply_trash" in str(stmt)
        if scope is None and action == "purge":
            assert "personal_apply_trash" in str(stmt)
            assert args == dict(actor=1, ids=ids)
        else:
            assert args == dict(actor=1, g=scope, ids=ids, action=action)
        events.append("db")
        return {"ids": ids or [12,13], "paths": ["object"] if action == "purge" else []}

    async def collect(paths):
        assert paths == ["object"]
        events.append("storage")

    async def commit():
        events.append("commit")

    monkeypatch.setattr(groups, "require_owner", AsyncMock())
    monkeypatch.setattr(groups, "_log_activity", AsyncMock())
    monkeypatch.setattr("app.routers.trash.log_activity", AsyncMock())
    monkeypatch.setattr(fake_session, "scalar", scalar, raising=False)
    monkeypatch.setattr(fake_session, "commit", commit)
    monkeypatch.setattr(lifecycle, "collect_files", collect)
    prefix = f"/groups/{scope}" if scope else ""
    response = client.request(method, f"{prefix}/trash/{suffix}", json={"document_ids": ids} if method=="POST" else None)
    assert response.status_code == status
    assert events == ["db","commit"] + (["storage"] if action=="purge" else [])
    if status == 200:
        assert response.json() == {"deleted_count" if action == "purge" else "restored_count": 2}


@pytest.mark.asyncio
async def test_failed_commit_does_not_schedule_removal(monkeypatch):
    collect = AsyncMock()
    monkeypatch.setattr(lifecycle, "collect_files", collect)
    db = SimpleNamespace(execute=AsyncMock(), scalar=AsyncMock(return_value={"ids":[1],"paths":["object"]}),
                         commit=AsyncMock(side_effect=RuntimeError("commit failed")))
    tasks = BackgroundTasks()
    with pytest.raises(RuntimeError, match="commit failed"):
        await lifecycle.apply_trash(db,tasks,1,None,[1],"purge")
    await tasks()
    collect.assert_not_awaited()


def test_group_requires_owner(client, fake_session, monkeypatch):
    monkeypatch.setattr(fake_session, "get", AsyncMock(return_value=SimpleNamespace(
        owner_id=2, is_deleted=False, type="group")), raising=False)
    assert client.delete("/groups/7/trash/empty").status_code == 403


def test_reject_empty_selection(client):
    assert client.post("/trash/purge",json={"document_ids":[]}).status_code == 422


@pytest.mark.asyncio
async def test_expiry_retries_unblocked_documents(monkeypatch):
    from collections import namedtuple
    from fastapi import HTTPException
    from unittest.mock import MagicMock
    from app.jobs import scheduler as jobs

    Row = namedtuple("Row", ["id", "workspace_id"])
    db = MagicMock()
    db.__aenter__.return_value = db
    db.execute = AsyncMock(side_effect=[
        SimpleNamespace(all=lambda: [Row(1, None), Row(2, None)]),
        SimpleNamespace(all=lambda: []),
    ])
    calls = []

    async def expire(session, tasks, actor, group, ids, action):
        calls.append(ids)
        if 1 in ids:
            raise HTTPException(409)

    monkeypatch.setattr(jobs, "AsyncSessionLocal", lambda: db)
    monkeypatch.setattr(jobs, "apply_trash", expire)
    await jobs.cleanup_deleted_documents()
    assert calls == [[1, 2], [1], [2]]

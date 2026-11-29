from types import SimpleNamespace

import pytest

from app.routers import groups as groups_router
from app.routers import trash as trash_router
from app.services import document_service
from conftest import FakeResult


def _trashed_document(document_id=12, workspace_id=None):
    return SimpleNamespace(
        id=document_id,
        workspace_id=workspace_id,
        is_deleted=True,
        is_public=False,
        bundle_parent_id=None,
    )


def test_personal_trash_permanent_delete_route(client, fake_session, monkeypatch):
    document = _trashed_document()
    deleted = []

    async def execute(query, params=None):
        return FakeResult(document)

    async def permanently_delete(db, target):
        deleted.append(target.id)
        return {target.id}

    monkeypatch.setattr(fake_session, "execute", execute)
    monkeypatch.setattr(trash_router, "permanently_delete_document", permanently_delete)

    response = client.delete(f"/trash/{document.id}/purge")

    assert response.status_code == 204
    assert deleted == [document.id]


def test_personal_trash_empty_route(client, fake_session, monkeypatch):
    documents = [_trashed_document(12), _trashed_document(13)]
    deleted = []

    async def execute(query, params=None):
        return FakeResult(documents)

    async def permanently_delete(db, target):
        deleted.append(target.id)
        return {target.id}

    monkeypatch.setattr(fake_session, "execute", execute)
    monkeypatch.setattr(trash_router, "permanently_delete_document", permanently_delete)

    response = client.delete("/trash/empty")

    assert response.status_code == 200
    assert response.json() == {"deleted_count": 2}
    assert deleted == [12, 13]


def test_group_trash_permanent_delete_route(client, fake_session, monkeypatch):
    document = _trashed_document(workspace_id=7)
    deleted = []

    async def require_owner(db, group_id, user_id):
        return None

    async def get_document(model, document_id):
        return document

    async def permanently_delete(db, target):
        deleted.append(target.id)
        return {target.id}

    monkeypatch.setattr(groups_router, "require_owner", require_owner)
    monkeypatch.setattr(fake_session, "get", get_document, raising=False)
    monkeypatch.setattr(
        groups_router, "permanently_delete_document", permanently_delete
    )

    response = client.delete(f"/groups/7/trash/{document.id}/purge")

    assert response.status_code == 204
    assert deleted == [document.id]


def test_group_trash_empty_route(client, fake_session, monkeypatch):
    documents = [_trashed_document(12, workspace_id=7), _trashed_document(13, workspace_id=7)]
    deleted = []

    async def require_owner(db, group_id, user_id):
        return None

    async def execute(query, params=None):
        return FakeResult(documents)

    async def permanently_delete(db, target):
        deleted.append(target.id)
        return {target.id}

    monkeypatch.setattr(groups_router, "require_owner", require_owner)
    monkeypatch.setattr(fake_session, "execute", execute)
    monkeypatch.setattr(
        groups_router, "permanently_delete_document", permanently_delete
    )

    response = client.delete("/groups/7/trash/empty")

    assert response.status_code == 200
    assert response.json() == {"deleted_count": 2}
    assert deleted == [12, 13]


@pytest.mark.asyncio
async def test_permanent_delete_removes_bundle_children_and_reuses_file_guard(
    monkeypatch,
):
    child = SimpleNamespace(
        id=13,
        file_path="storage/1/child.pdf",
        thumbnail_path=None,
        markdown_path=None,
    )
    bundle = SimpleNamespace(
        id=12,
        is_bundle=True,
        file_path="__bundle__",
        thumbnail_path=None,
        markdown_path=None,
    )

    class Session:
        deleted = []

        async def execute(self, query):
            return FakeResult([child])

        async def delete(self, document):
            self.deleted.append(document.id)

    session = Session()
    checked_paths = []

    async def remove_if_unreferenced(db, path, exclude_doc_ids=None):
        if path and path != "__bundle__":
            checked_paths.append((path, exclude_doc_ids))

    monkeypatch.setattr(
        document_service, "remove_file_if_unreferenced", remove_if_unreferenced
    )

    deleted_ids = await document_service.permanently_delete_document(session, bundle)

    assert deleted_ids == {12, 13}
    assert session.deleted == [13, 12]
    assert checked_paths == [("storage/1/child.pdf", {12, 13})]

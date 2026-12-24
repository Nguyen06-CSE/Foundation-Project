from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import BackgroundTasks

from app.routers import documents
from app.services import file_service


def test_local_file_copy_preserves_existing_storage_file(tmp_path, monkeypatch):
    source = tmp_path / "document.pdf"
    source.write_bytes(b"pdf")
    monkeypatch.setattr(file_service, "local_storage_path", lambda _: source)

    with file_service.local_file_copy("storage/1/document.pdf") as resolved:
        assert resolved == source

    assert source.read_bytes() == b"pdf"


def test_local_file_copy_removes_only_downloaded_temp_file(tmp_path, monkeypatch):
    missing = tmp_path / "missing.pdf"
    downloaded = tmp_path / "downloaded.pdf"
    downloaded.write_bytes(b"pdf")
    monkeypatch.setattr(file_service, "local_storage_path", lambda _: missing)
    monkeypatch.setattr(
        file_service,
        "download_r2_to_temp_file",
        lambda key, suffix="": downloaded,
    )

    with file_service.local_file_copy("storage/1/document.pdf") as resolved:
        assert resolved == downloaded
        assert downloaded.exists()

    assert not downloaded.exists()


@pytest.mark.asyncio
async def test_document_file_endpoint_uses_absolute_storage_path(tmp_path, monkeypatch):
    source = tmp_path / "document.pdf"
    source.write_bytes(b"%PDF")
    document = SimpleNamespace(
        id=7,
        owner_id=1,
        workspace_id=None,
        is_public=False,
        is_deleted=False,
        file_path="storage/1/document.pdf",
        file_type="application/pdf",
        title="Tài liệu",
    )

    class Session:
        async def get(self, model, document_id):
            return document

    monkeypatch.setattr(documents, "local_storage_path", lambda _: source)

    response = await documents.get_document_file(
        document_id=7,
        background_tasks=BackgroundTasks(),
        download=False,
        scope="personal",
        asset="file",
        request=SimpleNamespace(method="GET", headers={}),
        db=Session(),
        bearer_user=SimpleNamespace(id=1),
    )

    assert Path(response.path) == source

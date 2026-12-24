import pytest
from app.services.storage_cleanup import managed_key


@pytest.mark.parametrize("path", [
    "__bundle__", "storage/temp/foo.md", "storage/avatars/1.jpg",
    "storage/6/../thumbnails/1.jpg", "storage/6/manual.pdf", "https://other.test/storage/thumbnails/1.jpg",
])
def test_only_managed_document_keys_can_be_collected(path):
    assert managed_key(path) is None


def test_personal_documents_filter_isolation(client, fake_session):
    """Xác nhận khi không truyền workspace_id thì câu truy vấn lọc workspace_id IS NULL"""
    res = client.get("/documents/")
    assert res.status_code == 200
    sql_queries = [str(q[0]) for q in fake_session.queries]
    assert any("documents.workspace_id IS NULL" in q for q in sql_queries)


@pytest.mark.asyncio
async def test_local_storage_save_and_url(tmp_path, monkeypatch):
    """Xác nhận khi chạy ở chế độ local thì file được ghi vào đĩa local và URL trả về dạng relative"""
    import io
    from fastapi import UploadFile
    from app.services.file_service import save_upload_file, safe_remove
    from app.core.config import settings

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")

    file_content = b"hello local storage test content"
    upload = UploadFile(
        file=io.BytesIO(file_content),
        filename="test_doc.txt"
    )

    file_key = await save_upload_file(upload, owner_id=999)
    try:
        assert file_key.startswith("storage/999/")
        from pathlib import Path
        assert Path(file_key).exists()
        assert Path(file_key).read_bytes() == file_content

        assert managed_key(file_key) == file_key
    finally:
        safe_remove(file_key)
        assert not Path(file_key).exists()



"""Prepare ZIP archives only from authorized roots and children in the same scope."""
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.models.document import Document
from app.services.file_service import download_file_from_r2


def _name(value: str) -> str:
    return value.replace("/", "_").replace("\\", "_").strip(". ") or "document"


async def document_archive(db, roots, name: str):
    bundles = {doc.id: doc for doc in roots if doc.is_bundle}
    files = {d.id: ("", d) for d in roots if not d.is_bundle}
    if bundles:
        children = await db.scalars(select(Document).where(
            Document.bundle_parent_id.in_(bundles.keys()), Document.is_deleted.is_(False),
        ).order_by(Document.id))
        seen = set()
        for child in children:
            parent = bundles[child.bundle_parent_id]
            if (child.workspace_id != parent.workspace_id or child.is_public != parent.is_public
                    or (not parent.workspace_id and not parent.is_public and child.owner_id != parent.owner_id)):
                raise HTTPException(403, "Tệp nằm ngoài phạm vi của gói")
            seen.add(parent.id)
            files[child.id] = (_name(parent.title) + "/", child)
        if seen != set(bundles):
            raise HTTPException(409, "Gói không còn tệp có thể tải xuống")
    output = io.BytesIO()
    names = set()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for folder, doc in files.values():
            filename = _name(doc.title)
            ext = Path(doc.file_path).suffix
            if ext and not filename.lower().endswith(ext.lower()):
                filename += ext
            entry = folder + filename
            while entry.casefold() in names:
                entry = f"{folder}{doc.id}_" + entry.removeprefix(folder)
            names.add(entry.casefold())
            data = download_file_from_r2(doc.file_path)
            if data is None:
                raise HTTPException(503, "Không thể đọc đủ các tệp của gói")
            archive.writestr(entry, data)
    output.seek(0)
    return StreamingResponse(output, media_type="application/zip", headers={
        "Cache-Control": "private, no-store", "Content-Disposition": f"attachment; filename={name}.zip",
    })

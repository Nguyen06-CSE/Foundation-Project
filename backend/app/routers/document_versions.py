# app/routers/document_versions.py
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from app.services.document_service import add_document_version
from app.services.file_service import local_file_copy, save_upload_file
from app.services.storage_cleanup import collect_files
from app.utils.checksum import compute_file_checksum
from app.routers import documents
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.user import User
from app.services.group_service import require_member
from app.services.document_lifecycle import check_group_open

router = APIRouter(prefix="/document-versions", tags=["document_versions"])


@router.get("/{document_id}")
async def get_document_versions(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc_res = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.is_deleted == False
        )
    )
    doc = doc_res.scalar_one_or_none()
    if doc and doc.workspace_id:
        await require_member(db, doc.workspace_id, current_user.id)
        await check_group_open(db, doc.workspace_id)
    if not doc or doc.owner_id != current_user.id or doc.is_public:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")

    result = await db.execute(
        _history(document_id)
    )
    scope = doc.workspace_id or "personal"
    return [dict(id=v.id, document_id=v.document_id, version_no=v.version_no, checksum=v.checksum,
                 file_extension=Path(v.file_path).suffix.lower(),
                 file_size=v.file_size, file_type=v.file_type, uploaded_by=v.uploaded_by, note=v.note, created_at=v.created_at,
                 file_path=f"documents/{doc.id}/content/{scope}/version?version_id={v.id}")
            for v in result.scalars().all()]


def _history(document_id: int):
    return select(DocumentVersion).where(
        DocumentVersion.document_id == document_id
    ).order_by(DocumentVersion.version_no.desc())


async def _lock_document(db, document_id, owner_id, expected):
    doc = await db.scalar(select(Document).where(
        Document.id == document_id, Document.owner_id == owner_id,
        Document.workspace_id.is_(None), Document.bundle_parent_id.is_(None),
        Document.is_deleted.is_(False), Document.is_public.is_(False),
        Document.is_bundle.is_(False), Document.is_orphaned.is_not(True),
    ).with_for_update(of=Document).execution_options(populate_existing=True))
    if not doc:
        raise HTTPException(404, "Không tìm thấy tài liệu cá nhân")
    history = (await db.scalars(_history(document_id))).all()
    if expected != (history[0].version_no if history else 0):
        raise HTTPException(409, "Tài liệu đã thay đổi. Hãy tải lại lịch sử phiên bản.")
    if history and history[0].file_path != doc.file_path:
        raise HTTPException(409, "Tệp hiện tại không khớp với lịch sử phiên bản.")
    if not history:
        history = [await add_document_version(db, doc, 1)]
    return doc, history


async def _publish(db, tasks, doc, history, path, checksum, size, mime, note):
    obsolete = [p for p in (doc.thumbnail_path, doc.markdown_path) if p]
    obsolete.extend(v.file_path for v in history[4:] if v.file_path != path)
    doc.file_path, doc.checksum = path, checksum
    doc.file_size, doc.file_type = size, mime
    doc.content = doc.thumbnail_path = doc.markdown_path = None
    number = history[0].version_no + 1
    version = await add_document_version(db, doc, number, note)
    result = {"id": version.id, "document_id": doc.id, "version_no": number}
    await db.commit()
    tasks.add_task(documents._process_document_background, result["document_id"], path, mime or "application/octet-stream")
    if obsolete:
        tasks.add_task(collect_files, obsolete)
    return result


@router.post("/{document_id}")
async def upload_version(
    document_id: int, file: UploadFile, background_tasks: BackgroundTasks,
    expected_version_no: int = Form(..., ge=0),
    note: str | None = Form(None, max_length=255),
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user),
):
    if not file.size:
        raise HTTPException(400, "Tệp rỗng")
    checksum = await run_in_threadpool(compute_file_checksum, file.file)
    doc, history = await _lock_document(db, document_id, current_user.id, expected_version_no)
    if Path(file.filename or "").suffix.lower() != Path(doc.file_path).suffix.lower():
        raise HTTPException(400, "Vui lòng chọn tệp cùng định dạng với bản hiện tại")
    if checksum == doc.checksum:
        raise HTTPException(409, "Nội dung giống phiên bản hiện tại")
    path = await save_upload_file(file, current_user.id, db=db)
    return await _publish(db, background_tasks, doc, history, path, checksum,
                          file.size, doc.file_type or file.content_type, note)


def _verify_source(source):
    with local_file_copy(source.file_path, suffix=Path(source.file_path).suffix) as path:
        if not path:
            raise HTTPException(404, "Không tìm thấy tệp gốc")
        checksum = compute_file_checksum(path)
        if source.checksum and checksum != source.checksum:
            raise HTTPException(409, "Nội dung tệp lưu trữ đã thay đổi")
        return checksum, path.stat().st_size


@router.post("/{document_id}/{version_id}/restore")
async def restore_version(
    document_id: int, version_id: int, background_tasks: BackgroundTasks,
    expected_version_no: int = Form(..., ge=1),
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user),
):
    doc, history = await _lock_document(db, document_id, current_user.id, expected_version_no)
    source = next((v for v in history if v.id == version_id), None)
    if not source:
        raise HTTPException(404, "Không tìm thấy phiên bản")
    if source.id == history[0].id:
        raise HTTPException(409, "Đây là phiên bản hiện tại")
    checksum, size = await run_in_threadpool(_verify_source, source)
    return await _publish(db, background_tasks, doc, history, source.file_path, checksum,
                          size, source.file_type or doc.file_type, f"Khôi phục từ V{source.version_no}")

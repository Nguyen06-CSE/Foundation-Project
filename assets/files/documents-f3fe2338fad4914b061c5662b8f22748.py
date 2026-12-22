# backend/app/routers/documents.py

import asyncio
import hashlib
import io
import logging
import math
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, StreamingResponse, Response
from fastapi import Request
from app.services.file_service import get_r2_key_from_path
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import s3_client, settings
from app.models.document_version import DocumentVersion
from app.services.document_lifecycle import apply_trash, check_group_open
from app.services.group_service import require_member, require_write_permission
from app.services.storage_cleanup import lock_write
from app.services.document_archive import document_archive
from app.core.database import AsyncSessionLocal, get_db
from app.core.dependencies import get_current_user, get_optional_user
from app.core.demo_logger import demo_info, demo_warning
from app.models.document import Document
from app.models.document_stats import DocumentStats
from app.models.download_log import DownloadLog
from app.models.folder import Folder
from app.models.tag import Tag
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.activity import ActivityListResponse, ActivityLogResponse, DocumentStatsResponse
from app.schemas.document import BatchUploadOut, DocumentOut, DocumentTagsUpdate, DocumentUpdate, PaginatedDocuments
from app.schemas.tag import TagOut
from app.services.document_service import create_document_from_upload, log_activity as _log_activity
from app.constants.activity_actions import ActivityAction
from app.services.file_service import (
    checksum_for_file,
    download_file_from_r2,
    get_r2_key_from_path,
    local_file_copy,
    local_storage_path,
    save_upload_file,
    upload_bytes_to_r2,
)
from app.services.file_processor import (
    create_thumbnail,
    extract_first_image_from_markdown,
    extract_text,
    generate_markdown,
)
from app.services.folder_service import get_documents_by_folder
from app.services.document_query_service import DocumentQueryService

router = APIRouter(prefix="/documents", tags=["documents"])


class AddFromPersonalPayload(BaseModel):
    document_ids: list[int] = []


async def _process_document_background(doc_id: int, file_path: str, mime_type: str):
    """Chạy nền: extract text + tạo thumbnail + generate markdown, hỗ trợ file lưu trên Cloudflare R2"""
    async with AsyncSessionLocal() as db:
        try:
            doc = await db.get(Document, doc_id)
            if not doc or doc.is_deleted or doc.file_path != file_path:
                return

            # ============================================================
            # REGION: DEMO LOGGING - DOCUMENT PROCESSING
            # ============================================================
            demo_info(f"🔄 Đang xử lý nội dung tài liệu: {doc.title}")
            # ============================================================
            # END REGION: DEMO LOGGING - DOCUMENT PROCESSING
            # ============================================================

            # Nếu tài liệu đã có đầy đủ thumbnail, markdown và content (tái sử dụng từ CAS), bỏ qua xử lý nặng
            if doc.thumbnail_path and doc.markdown_path and doc.content:
                return

            suffix = Path(file_path).suffix or (Path(doc.title).suffix if doc.title else "")
            with local_file_copy(file_path, suffix=suffix) as resolved_path:
                if not resolved_path:
                    # ============================================================
                    # REGION: DEMO LOGGING - DOCUMENT FILE MISSING
                    # ============================================================
                    demo_warning("❌ Không tìm thấy file tài liệu trong hệ thống lưu trữ")
                    # ============================================================
                    # END REGION: DEMO LOGGING - DOCUMENT FILE MISSING
                    # ============================================================
                    if os.getenv("DEMO_MODE", "").lower() not in {"1", "true", "yes", "on"}:
                        logging.getLogger(__name__).warning(
                            "Không tìm thấy file nguồn để xử lý document_id=%s", doc_id
                        )
                    return

                effective_path = str(resolved_path)
                loop = asyncio.get_event_loop()
                content = await loop.run_in_executor(
                    None, extract_text, effective_path, mime_type
                )
                artifact = uuid.uuid4().hex
                await lock_write(db, f"storage/thumbnails/{artifact}.jpg", f"storage/markdowns/{artifact}.md")
                thumbnail_path = await loop.run_in_executor(
                    None, create_thumbnail, effective_path, mime_type, artifact
                )
                markdown_path = await loop.run_in_executor(
                    None, generate_markdown, effective_path, artifact
                )

            await db.refresh(doc, with_for_update=True)
            if doc.is_deleted or doc.file_path != file_path:
                return
            # Chỉ ghi đè content nếu trích xuất được nội dung mới, không xóa trắng nội dung đã có
            if content and content.strip():
                doc.content = content

            thumbnail_local = local_storage_path(thumbnail_path)
            if thumbnail_path and thumbnail_local and thumbnail_local.exists():
                # Đồng bộ thumbnail lên Cloudflare R2
                try:
                    with thumbnail_local.open("rb") as f:
                        upload_bytes_to_r2(thumbnail_path, f.read(), "image/jpeg")
                except Exception as up_err:
                    logging.getLogger(__name__).warning(f"Lỗi upload thumbnail lên R2: {up_err}")
                doc.thumbnail_path = thumbnail_path
            elif not doc.thumbnail_path and markdown_path:
                # Nếu không convert được ảnh bìa từ file gốc và doc chưa có thumbnail, lấy ảnh đầu tiên trong markdown
                first_md_img = await loop.run_in_executor(
                    None, extract_first_image_from_markdown, markdown_path, artifact
                )
                if first_md_img:
                    first_md_img_local = local_storage_path(first_md_img)
                    if first_md_img_local and first_md_img_local.exists():
                        try:
                            with first_md_img_local.open("rb") as f:
                                upload_bytes_to_r2(first_md_img, f.read(), "image/jpeg")
                        except Exception:
                            pass
                    doc.thumbnail_path = first_md_img

            markdown_local = local_storage_path(markdown_path)
            if markdown_path and markdown_local and markdown_local.exists():
                # Đồng bộ markdown lên Cloudflare R2
                try:
                    with markdown_local.open("rb") as f:
                        upload_bytes_to_r2(markdown_path, f.read(), "text/markdown")
                except Exception as md_err:
                    logging.getLogger(__name__).warning(f"Lỗi upload markdown lên R2: {md_err}")
                doc.markdown_path = markdown_path

            await db.commit()
            # ============================================================
            # REGION: DEMO LOGGING - DOCUMENT READY
            # ============================================================
            completed = []
            if content and content.strip():
                completed.append(f"OCR {len(content):,} ký tự")
            if doc.thumbnail_path:
                completed.append("ảnh xem trước")
            if doc.markdown_path:
                completed.append("Markdown")
            if completed:
                demo_info(f"✅ Đã xử lý: {', '.join(completed)}")
            else:
                demo_warning("⚠️ Không tạo được nội dung, ảnh xem trước hoặc Markdown")
            # ============================================================
            # END REGION: DEMO LOGGING - DOCUMENT READY
            # ============================================================
        except Exception as e:
            logging.getLogger(__name__).error(
                f"Background processing lỗi doc {doc_id}: {e}"
            )



@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    title: str = Form(...),
    description: Optional[str] = Form(None),
    category_id: Optional[int] = Form(None),
    workspace_id: Optional[int] = Form(None),
    tag_ids: list[int] = Form(default=[]),
    thumbnail_path: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if workspace_id is not None:
        await require_write_permission(db, workspace_id, current_user.id)
    if thumbnail_path:
        raise HTTPException(400, "Hãy dùng chức năng đặt ảnh bìa")
    try:
        content = None
        from app.services.file_processor import get_file_group
        if get_file_group(file.content_type or "", file.filename or "") == "text":
            file_bytes = await file.read()
            content = file_bytes.decode('utf-8', errors='replace')
            await file.seek(0)
            
        document = await create_document_from_upload(
            db,
            upload=file,
            owner_id=current_user.id,
            title=title,
            description=description,
            category_id=category_id,
            workspace_id=workspace_id,
            tag_ids=tag_ids,
            thumbnail_path=thumbnail_path,
            content=content,
        )
    except ValueError as exc:
        msg = str(exc)
        if msg.startswith("duplicate_document:"):
            doc_id = msg.split(":")[1]
            raise HTTPException(409, {"code": "DUPLICATE", "document_id": int(doc_id)})
        elif msg.startswith("in_trash:"):
            parts = msg.split(":")
            raise HTTPException(409, {
                "code": "IN_TRASH",
                "document_id": int(parts[1]),
                "title": parts[2] if len(parts) > 2 else "tài liệu này"
            })
        elif msg == "empty_file":
            raise HTTPException(400, {"code": "EMPTY_FILE", "message": "Tệp tải lên rỗng"})
        raise

    await db.commit()

    result = await db.execute(
        select(Document)
        .options(selectinload(Document.tags))
        .where(Document.id == document.id)
    )
    document = result.scalar_one_or_none() or document

    background_tasks.add_task(
        _process_document_background,
        document.id,
        document.file_path,
        document.file_type or "",
    )
    background_tasks.add_task(
        _log_activity,
        db,
        document.id,
        current_user.id,
        ActivityAction.UPLOADED,
        "personal",
        None,
        None,
        0,
    )

    return document


@router.post("/upload-batch", response_model=BatchUploadOut, status_code=status.HTTP_201_CREATED)
async def upload_batch_documents(
    background_tasks: BackgroundTasks,
    bundle_title: str = Form(...),
    bundle_description: Optional[str] = Form(None),
    tag_ids: str = Form(""),
    category_id: Optional[int] = Form(None),
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not bundle_title or not bundle_title.strip():
        raise HTTPException(status_code=400, detail="Tên gói tài liệu không được để trống")
    if not files or len(files) < 1 or len(files) > 10:
        raise HTTPException(status_code=400, detail="Số lượng file phải từ 1 đến 10")

    tag_ids_list = []
    if tag_ids:
        try:
            tag_ids_list = [int(x.strip()) for x in tag_ids.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(status_code=400, detail="tag_ids không hợp lệ")

    try:
        tags_list = []
        if tag_ids_list:
            tag_result = await db.execute(
                select(Tag).where(Tag.id.in_(tag_ids_list), Tag.owner_id == current_user.id)
            )
            tags_list = list(tag_result.scalars().all())

        bundle = Document(
            owner_id=current_user.id,
            workspace_id=None,
            category_id=category_id,
            title=bundle_title.strip(),
            description=bundle_description,
            file_path="__bundle__",
            file_type="application/bundle",
            file_size=0,
            checksum="bundle",
            is_bundle=True,
            bundle_parent_id=None,
            is_deleted=False,
            is_public=False,
            tags=tags_list,
        )
        db.add(bundle)
        await db.flush()

        total_size = 0
        skipped = []

        for file in files:
            content = await file.read()
            if not content:
                skipped.append({"filename": file.filename, "reason": "empty_file"})
                continue
            checksum = hashlib.sha256(content).hexdigest()

            # Kiểm tra trùng trong kho cá nhân (active + trash)
            dup_active = (await db.execute(
                select(Document).where(
                    Document.checksum == checksum,
                    Document.owner_id == current_user.id,
                    Document.workspace_id.is_(None),
                    Document.is_public.is_(False),
                    Document.is_deleted == False,
                )
            )).scalar_one_or_none()

            dup_trash = (await db.execute(
                select(Document).where(
                    Document.checksum == checksum,
                    Document.owner_id == current_user.id,
                    Document.workspace_id.is_(None),
                    Document.is_public.is_(False),
                    Document.is_deleted == True,
                    func.trash_deadline(Document.deleted_at) > func.clock_timestamp(),
                )
            )).scalar_one_or_none()

            if dup_active:
                skipped.append({
                    "filename": file.filename,
                    "reason": "duplicate",
                    "existing_id": dup_active.id
                })
                continue

            if dup_trash:
                skipped.append({
                    "filename": file.filename,
                    "reason": "in_trash",
                    "existing_id": dup_trash.id
                })
                continue

            # Single-Instance Storage: Tái sử dụng file nếu checksum đã có trên hệ thống
            query_storage = select(Document).where(
                Document.checksum == checksum,
                Document.file_path != "__bundle__",
                Document.file_path.is_not(None)
            )
            existing_storage = (await db.execute(query_storage.limit(1).with_for_update(read=True, of=Document))).scalars().first()

            if existing_storage:
                file_path = existing_storage.file_path
                thumbnail_path = existing_storage.thumbnail_path
                markdown_path = existing_storage.markdown_path
                text_content = existing_storage.content
            else:
                total_size += len(content)
                await file.seek(0)
                file_path = await save_upload_file(file, current_user.id, db=db)
                thumbnail_path = None
                markdown_path = None
                from app.services.file_processor import get_file_group
                text_content = None
                if get_file_group(file.content_type or "", file.filename or "") == "text":
                    text_content = content.decode("utf-8", errors="replace")
            
            child = Document(
                owner_id=current_user.id,
                workspace_id=None,  
                category_id=category_id,
                title=file.filename or "Untitled",
                file_path=file_path,
                thumbnail_path=thumbnail_path,
                markdown_path=markdown_path,
                file_type=file.content_type or "application/octet-stream",
                file_size=len(content),
                checksum=checksum,
                content=text_content,
                is_bundle=False,
                bundle_parent_id=bundle.id,
                is_deleted=False,
                is_public=False,
                tags=tags_list,
            )
            db.add(child)
            await db.flush()
            background_tasks.add_task(
                _process_document_background,
                child.id,
                child.file_path,
                child.file_type or "",
            )
            background_tasks.add_task(
                _log_activity,
                db,
                child.id,
                current_user.id,
                ActivityAction.UPLOADED,
                "personal",
                None,
                None,
                0,
            )

        bundle.file_size = total_size

        await db.commit()

        result = await db.execute(
            select(Document)
            .options(
                selectinload(Document.tags),
                selectinload(Document.owner),
            )
            .where(Document.id == bundle.id)
        )
        fresh_bundle = result.scalar_one()

        count_result = await db.execute(
            select(func.count(Document.id)).where(
                Document.bundle_parent_id == bundle.id,
                Document.is_deleted == False,
            )
        )
        bundle_out = DocumentOut.model_validate(fresh_bundle)
        bundle_out.bundle_children_count = count_result.scalar() or 0
        return {
            "bundle": bundle_out,
            "skipped": skipped,
        }
    except Exception as e:
        await db.rollback()
        # A lost commit response is ambiguous. Reconciliation handles abandoned uploads.
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Lỗi khi tải lên gói tài liệu: {str(e)}")


@router.get("/{doc_id}/children", response_model=list[DocumentOut])
async def get_bundle_children(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    bundle = await db.get(Document, doc_id)
    if not bundle or bundle.workspace_id is not None or bundle.owner_id != current_user.id or not bundle.is_bundle or bundle.is_deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy gói tài liệu")

    result = await db.execute(
        select(Document)
        .options(
            selectinload(Document.tags),
            selectinload(Document.owner),
        )
        .where(
            Document.bundle_parent_id == doc_id,
            Document.is_deleted == False,
        )
        .order_by(Document.created_at.asc())
    )
    return result.scalars().all()


@router.get("/", response_model=PaginatedDocuments)
async def list_documents(
    workspace_id: Optional[int] = Query(None),
    folder_id: Optional[int] = Query(None),
    q: Optional[str] = Query(None),
    tag_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    file_type: Optional[str] = Query(None),
    uploaded_within: Optional[str] = Query(None),
    accessed_within: Optional[str] = Query(None),
    sort: str = Query("trending", pattern="^(trending|newest|views|title)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if workspace_id is not None:
        await require_member(db, workspace_id, current_user.id)
    if folder_id is not None:
        folder = await db.get(Folder, folder_id)
        if not folder or folder.owner_id != current_user.id:
            raise HTTPException(status_code=404, detail="Không tìm thấy thư mục")

    return await DocumentQueryService.query_documents(
        db,
        current_user.id,
        scope="personal",
        workspace_id=workspace_id,
        folder_id=folder_id,
        q=q,
        tag_id=tag_id,
        category=category,
        file_type=file_type,
        uploaded_within=uploaded_within,
        accessed_within=accessed_within,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/file-types", response_model=list[str])
async def get_document_file_types(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document.file_type)
        .where(
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == False,
            Document.is_public == False,
            Document.file_type.is_not(None),
        )
        .distinct()
        .order_by(Document.file_type)
    )

    return result.scalars().all()


@router.get("/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    include_deleted: bool = Query(False),
    from_search: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = (
        select(Document)
        .options(selectinload(Document.tags))
        .where(
            Document.id == document_id,
        )
    )
    if not include_deleted:
        query = query.where(Document.is_deleted == False)

    result = await db.execute(query)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")

    # Kiểm tra quyền: chủ sở hữu, tài liệu công khai, hoặc thành viên workspace
    if document.workspace_id is not None or (document.owner_id != current_user.id and not document.is_public):
        if document.workspace_id:
            from app.services.group_service import require_member
            await require_member(db, document.workspace_id, current_user.id)
        else:
            raise HTTPException(status_code=403, detail="Không có quyền truy cập tài liệu này")


    doc_out = DocumentOut.model_validate(document)
    if document.is_bundle:
        cnt = await db.scalar(
            select(func.count(Document.id)).where(
                Document.bundle_parent_id == document.id,
                Document.is_deleted == False,
            )
        )
        doc_out.bundle_children_count = cnt or 0

    stats = (await db.execute(select(DocumentStats).where(DocumentStats.document_id == document_id))).scalar_one_or_none()
    doc_out.trending_score = float(stats.trending_score) if stats else 0.0
    doc_out.view_count = int(stats.view_count) if stats else 0
    doc_out.download_count = int(stats.download_count) if stats else 0
    doc_out.share_count = int(stats.share_count) if stats else 0
    p_cnt = (await db.execute(
        select(func.count(DownloadLog.id)).where(
            DownloadLog.document_id == document_id,
            DownloadLog.user_id == current_user.id,
            DownloadLog.action.in_([ActivityAction.VIEWED, "view"]),
        )
    )).scalar() or 0
    doc_out.personal_view_count = int(p_cnt)

    background_tasks.add_task(
        _log_activity, db, document_id, current_user.id,
        ActivityAction.VIEWED,
        "group" if document.workspace_id else "personal",
        document.workspace_id,
        {"source": "search"} if from_search else None,
        0,
    )
    return doc_out


@router.get("/{document_id}/activities", response_model=ActivityListResponse)
async def get_document_activities(
    document_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = (
        await db.execute(select(Document).where(Document.id == document_id))
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")

    # Kiểm tra phân quyền:
    # 1. Owner của document
    # 2. Hoặc nếu tài liệu thuộc workspace, current_user là owner của workspace đó
    # 3. Hoặc có log trong nhóm mà current_user là owner của nhóm đó
    has_permission = False
    if doc.workspace_id:
        await require_member(db, doc.workspace_id, current_user.id)
    if doc.owner_id == current_user.id:
        has_permission = True
    elif doc.workspace_id:
        ws = (
            await db.execute(select(Workspace).where(Workspace.id == doc.workspace_id))
        ).scalar_one_or_none()
        if ws and ws.owner_id == current_user.id:
            has_permission = True

    if not has_permission:
        group_ws_check = (
            await db.execute(
                select(Workspace.id)
                .join(DownloadLog, DownloadLog.workspace_id == Workspace.id)
                .where(
                    DownloadLog.document_id == document_id,
                    DownloadLog.workspace_context == "group",
                    Workspace.owner_id == current_user.id,
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if group_ws_check:
            has_permission = True

    if not has_permission:
        raise HTTPException(status_code=403, detail="Bạn không có quyền xem lịch sử tài liệu này")

    base_query = (
        select(DownloadLog, User.full_name, User.username)
        .outerjoin(User, DownloadLog.user_id == User.id)
        .where(DownloadLog.document_id == document_id)
    )
    count_query = (
        select(func.count(DownloadLog.id))
        .where(DownloadLog.document_id == document_id)
    )

    if action:
        base_query = base_query.where(DownloadLog.action == action)
        count_query = count_query.where(DownloadLog.action == action)

    total = (await db.execute(count_query)).scalar() or 0

    items_query = (
        base_query
        .order_by(DownloadLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await db.execute(items_query)).all()

    items = [
        ActivityLogResponse(
            id=log.id,
            document_id=log.document_id,
            user_id=log.user_id,
            action=log.action,
            workspace_context=log.workspace_context,
            workspace_id=log.workspace_id,
            extra_data=log.extra_data or {},
            created_at=log.created_at,
            actor_name=full_name or username or "Unknown",
            document_title=doc.title,
        )
        for log, full_name, username in rows
    ]

    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return ActivityListResponse(
        items=items,
        total=total,
        page=page,
        total_pages=total_pages,
    )


@router.get("/{document_id}/stats", response_model=DocumentStatsResponse)
async def get_document_stats_endpoint(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = (
        await db.execute(select(Document).where(Document.id == document_id))
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")

    if doc.workspace_id:
        await require_member(db, doc.workspace_id, current_user.id)
    elif not doc.is_public and doc.owner_id != current_user.id:
        raise HTTPException(403, "Bạn không có quyền truy cập")
    stats = (
        await db.execute(select(DocumentStats).where(DocumentStats.document_id == document_id))
    ).scalar_one_or_none()

    if not stats:
        return DocumentStatsResponse(
            document_id=document_id,
            view_count=0,
            download_count=0,
            save_count=0,
            share_count=0,
            unique_viewers=0,
            trending_score=0.0,
            last_activity_at=None,
        )
    return DocumentStatsResponse.model_validate(stats)


def _byte_range(header: str | None, size: int):
    if not header:
        return None
    match = re.fullmatch(r"bytes=(\d{0,19})-(\d{0,19})", header)
    if match and any(match.groups()):
        left, right = match.groups()
        start = int(left) if left else max(0, size - int(right))
        end = min(size - 1, int(right)) if left and right else size - 1
        if 0 <= start <= end < size:
            return start, end
    raise HTTPException(416, "Khoảng byte không hợp lệ", headers={"Content-Range": f"bytes */{size}"})


def _read_range(path: Path, start: int, end: int):
    with path.open("rb") as f:
        f.seek(start)
        remaining = end - start + 1
        while remaining and (chunk := f.read(min(65536, remaining))):
            remaining -= len(chunk)
            yield chunk


@router.get("/{document_id}/content/{scope}/{asset}")
@router.head("/{document_id}/content/{scope}/{asset}", include_in_schema=False)
async def get_document_file(
    document_id: int,
    background_tasks: BackgroundTasks,
    scope: str,
    asset: str,
    request: Request,
    download: bool = False,
    version_id: int | None = None,
    db: AsyncSession = Depends(get_db),
    bearer_user: Optional[User] = Depends(get_optional_user),
):
    doc = await db.get(Document, document_id)
    if not doc or doc.is_deleted or scope != str(doc.workspace_id or "personal"):
        raise HTTPException(404, "Không tìm thấy tài liệu")
    current_user = bearer_user
    if not doc.is_public:
        if not current_user:
            raise HTTPException(401, "Vui lòng đăng nhập")
        if doc.workspace_id:
            await require_member(db, doc.workspace_id, current_user.id)
            if download or asset == "version":
                await check_group_open(db, doc.workspace_id)
        elif doc.owner_id != current_user.id:
            raise HTTPException(403, "Không có quyền truy cập tài liệu này")

    file_path = doc.file_path
    media_type = doc.file_type or "application/octet-stream"
    if asset == "thumbnail":
        file_path, media_type = doc.thumbnail_path, "image/jpeg"
    elif asset == "markdown":
        file_path, media_type = doc.markdown_path, "text/markdown"
    elif asset == "version" and version_id is not None and not doc.is_public:
        version = await db.scalar(select(DocumentVersion).where(
            DocumentVersion.document_id == document_id, DocumentVersion.id == version_id))
        if not version:
            raise HTTPException(404, "Không tìm thấy phiên bản")
        file_path = version.file_path
        media_type = version.file_type or media_type
    elif asset != "file":
        raise HTTPException(404, "Không tìm thấy tệp")
    if not file_path or file_path == "__bundle__":
        raise HTTPException(404, "Tài liệu không có tệp đính kèm")

    filename = doc.title
    ext = Path(file_path).suffix
    if ext and not filename.endswith(ext):
        filename = f"{filename}{ext}"

    disposition = "attachment" if download else "inline"
    encoded_filename = quote(filename)

    if current_user and asset == "file" and request.method == "GET":
        act = ActivityAction.DOWNLOADED if download else ActivityAction.VIEWED
        w_ctx = "group" if doc.workspace_id else "personal"
        dedup = 0 if download else 30
        background_tasks.add_task(
            _log_activity, db, document_id, current_user.id,
            act, w_ctx, doc.workspace_id, None, dedup,
        )

    headers = {
        "Cache-Control": "private, no-store",
        "Content-Security-Policy": "sandbox",
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{encoded_filename}",
        "X-Content-Type-Options": "nosniff",
        "Accept-Ranges": "bytes",
    }
    local = local_storage_path(file_path)
    on_disk = local and local.is_file()
    remote = dict(Bucket=settings.BUCKET_NAME, Key=get_r2_key_from_path(file_path))
    try:
        if on_disk:
            size = local.stat().st_size
        elif s3_client and settings.BUCKET_NAME:
            size = s3_client.head_object(**remote)["ContentLength"]
        else:
            raise HTTPException(404, "Không tìm thấy tệp")
        portion = _byte_range(request.headers.get("range"), size)
        headers["Content-Length"] = str(size)
        if portion:
            start, end = portion
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
            headers["Content-Length"] = str(end - start + 1)
            remote["Range"] = f"bytes={start}-{end}"
        code = 206 if portion else 200
        if request.method == "HEAD":
            return Response(headers=headers, status_code=code, media_type=media_type)
        if on_disk and not portion:
            return FileResponse(path=local, headers=headers, media_type=media_type)
        if on_disk:
            stream = _read_range(local, start, end)
        else:
            body = s3_client.get_object(**remote)["Body"]
            def chunks():
                try:
                    yield from body.iter_chunks(chunk_size=65536)
                finally:
                    body.close()
            stream = chunks()
        return StreamingResponse(stream, status_code=code, media_type=media_type, headers=headers)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "Không đọc được tệp từ kho lưu trữ") from exc


@router.get("/{document_id}/raw")
async def get_document_raw(
    document_id: int,
    group_id: int | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .where(
            Document.id == document_id,
            Document.is_deleted == False,
        )
    )
    document = result.scalar_one_or_none()
    if not document or document.workspace_id != group_id:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
    
    # Kiểm tra quyền truy cập: chủ sở hữu, tài liệu công khai, hoặc thành viên nhóm
    if document.workspace_id is not None or (document.owner_id != current_user.id and not document.is_public):
        if document.workspace_id:
            from app.services.group_service import require_member
            await require_member(db, document.workspace_id, current_user.id)
        else:
            raise HTTPException(status_code=403, detail="Không có quyền truy cập tài liệu này")

    content = document.content
    if not content:
        # Fallback 1: đọc trực tiếp file nếu tồn tại trên ổ đĩa local
        if document.file_path and os.path.exists(document.file_path):
            try:
                with open(document.file_path, "rb") as f:
                    content = f.read().decode('utf-8', errors='replace')
            except Exception as read_err:
                logging.warning(f"Lỗi đọc file local ({document.file_path}): {read_err}")

        # Fallback 2: đọc từ Cloudflare R2
        if not content and document.file_path:
            file_bytes = download_file_from_r2(document.file_path)
            if file_bytes is not None:
                content = file_bytes.decode('utf-8', errors='replace')

    if not content:
        raise HTTPException(status_code=404, detail="Tài liệu không có nội dung text")

    return StreamingResponse(
        io.StringIO(content),
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "private, no-store"}
    )


@router.get("/{document_id}/tags", response_model=list[TagOut])
async def get_document_tags(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.tags))
        .where(
            Document.id == document_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tài liệu",
        )

    return document.tags


@router.patch("/{document_id}", response_model=DocumentOut)
async def update_document(
    document_id: int,
    payload: DocumentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")

    for key, value in payload.model_dump(exclude_unset=True, exclude={"workspace_id", "thumbnail_path"}).items():
        setattr(document, key, value)

    await db.commit()
    await db.refresh(document)
    return document


@router.patch("/{document_id}/tags", response_model=DocumentOut)
async def update_document_tags(
    document_id: int,
    payload: DocumentTagsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )

    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy tài liệu",
        )

    tag_ids = list(set(payload.tag_ids))

    if not tag_ids:
        tags = []
        document.tags = []
    else:
        result = await db.execute(
            select(Tag).where(
                Tag.id.in_(tag_ids)
            )
        )

        tags = list(result.scalars().all())

        found_tag_ids = {tag.id for tag in tags}

        missing_tag_ids = [
            tag_id
            for tag_id in tag_ids
            if tag_id not in found_tag_ids
        ]

        if missing_tag_ids:
            raise HTTPException(
                status_code=404,
                detail=f"Không tìm thấy tag: {missing_tag_ids}",
            )

        document.tags = tags

    if document.is_bundle:
        children_result = await db.execute(
            select(Document)
            .options(selectinload(Document.tags))
            .where(
                Document.bundle_parent_id == document_id,
                Document.is_deleted == False,
            )
        )
        for child in children_result.scalars().all():
            child.tags = tags

    await db.commit()
    await db.refresh(document)

    return document


@router.post("/{bundle_id}/add-files", response_model=list[DocumentOut], status_code=status.HTTP_201_CREATED)
async def add_files_to_bundle(
    bundle_id: int,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.tags))
        .where(
            Document.id == bundle_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_bundle == True,
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    bundle = result.scalar_one_or_none()
    if not bundle:
        raise HTTPException(status_code=404, detail="Không tìm thấy gói tài liệu")

    if not files or len(files) < 1:
        raise HTTPException(status_code=400, detail="Phải chọn ít nhất 1 file")

    bundle_tags = list(bundle.tags)
    new_children = []
    added_size = 0

    pending_uploads = []
    try:
        for file in files:
            content = await file.read()
            await file.seek(0)
            if not content:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "EMPTY_FILE", "message": "Tệp tải lên rỗng"},
                )
            added_size += len(content)
            checksum = checksum_for_file(content)

            file_path = await save_upload_file(file, current_user.id, db=db)
            pending_uploads.append(file_path)

            from app.services.file_processor import get_file_group
            text_content = None
            if get_file_group(file.content_type or "", file.filename or "") == "text":
                text_content = content.decode("utf-8", errors="replace")

            child = Document(
                owner_id=current_user.id,
                workspace_id=None,
                title=file.filename or "Untitled",
                file_path=file_path,
                file_type=file.content_type or "application/octet-stream",
                file_size=len(content),
                checksum=checksum,
                content=text_content,
                is_bundle=False,
                bundle_parent_id=bundle_id,
                is_deleted=False,
                is_public=False,
                tags=bundle_tags,
            )
            db.add(child)
            # BackgroundTasks captures arguments immediately. Flush here so the
            # processor and the durable index trigger both receive the real id.
            await db.flush()
            new_children.append(child)
            background_tasks.add_task(
                _process_document_background,
                child.id,
                child.file_path,
                child.file_type or "",
            )
            background_tasks.add_task(
                _log_activity,
                db,
                child.id,
                current_user.id,
                ActivityAction.UPLOADED,
                "personal",
                None,
                None,
                0,
            )

        pending_uploads.clear()  # After a commit attempt, only reconciliation can decide.
        bundle.file_size = (bundle.file_size or 0) + added_size
        await db.commit()

        result = await db.execute(
            select(Document)
            .options(selectinload(Document.tags), selectinload(Document.owner))
            .where(Document.bundle_parent_id == bundle_id, Document.is_deleted == False)
            .order_by(Document.created_at.desc())
            .limit(len(files))
        )
        return result.scalars().all()

    except Exception as e:
        await db.rollback()
        if pending_uploads:
            from app.services.file_service import safe_remove
            for path in pending_uploads:
                safe_remove(path)
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Lỗi khi thêm file vào gói: {str(e)}")


@router.post("/{bundle_id}/add-from-personal", status_code=status.HTTP_200_OK)
async def add_from_personal_to_bundle(
    bundle_id: int,
    payload: AddFromPersonalPayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.tags))
        .where(
            Document.id == bundle_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_bundle == True,
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    bundle = result.scalar_one_or_none()
    if not bundle:
        raise HTTPException(status_code=404, detail="Không tìm thấy gói tài liệu")

    bundle_tags = list(bundle.tags)
    added_count = 0
    added_size = 0

    for doc_id in payload.document_ids:
        doc_result = await db.execute(
            select(Document)
            .options(selectinload(Document.tags))
            .where(
                Document.id == doc_id,
                Document.owner_id == current_user.id,
                Document.workspace_id.is_(None),
                Document.is_deleted == False,
                Document.is_public == False,
                Document.is_bundle == False,
                Document.bundle_parent_id.is_(None),
            )
        )
        doc = doc_result.scalar_one_or_none()
        if not doc:
            continue

        doc.bundle_parent_id = bundle_id
        doc.tags = bundle_tags
        added_size += doc.file_size or 0
        added_count += 1

    bundle.file_size = (bundle.file_size or 0) + added_size
    await db.commit()
    return {"added_count": added_count}


@router.post("/bulk-delete")
async def bulk_soft_delete_documents(
    payload: dict,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    raw_ids = payload.get("document_ids") or payload.get("ids") or []
    doc_ids = [int(x) for x in dict.fromkeys(raw_ids) if str(x).isdigit()][:50]
    if not doc_ids:
        raise HTTPException(status_code=400, detail="Danh sách tài liệu trống")

    succeeded = await apply_trash(db, background_tasks, current_user.id, None, doc_ids, "trash")
    failed = []
    for doc_id in succeeded:
        background_tasks.add_task(
            _log_activity, db, doc_id, current_user.id,
            ActivityAction.DELETED, "personal", None, None, 0,
        )
    return {
        "deleted_count": len(succeeded),
        "skipped_ids": [f["id"] for f in failed],
        "succeeded": succeeded,
        "failed": failed,
    }


@router.post("/bulk-download")
async def bulk_download_documents_zip(
    payload: dict,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    raw_ids = payload.get("document_ids") or payload.get("ids") or []
    doc_ids = [int(x) for x in dict.fromkeys(raw_ids) if str(x).isdigit()][:50]
    if not doc_ids:
        raise HTTPException(status_code=400, detail="Danh sách tài liệu trống")

    result = await db.execute(
        select(Document).where(
            Document.id.in_(doc_ids),
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_public.is_(False),
            Document.is_deleted == False,
        )
    )
    docs = result.scalars().all()
    if len(docs) != len(doc_ids):
        raise HTTPException(404, "Có tài liệu không còn khả dụng")
    for doc in docs:
        background_tasks.add_task(_log_activity, db, doc.id, current_user.id,
                                  ActivityAction.DOWNLOADED, "personal", None, None, 0)
    return await document_archive(db, docs, "tai_lieu")


@router.get("/{bundle_id}/download-zip")
async def download_bundle_zip(
    bundle_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .where(
            Document.id == bundle_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_bundle == True,
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    bundle = result.scalar_one_or_none()
    if not bundle:
        raise HTTPException(status_code=404, detail="Không tìm thấy gói tài liệu")

    background_tasks.add_task(_log_activity, db, bundle_id, current_user.id,
                              ActivityAction.DOWNLOADED, "personal", None, None, 0)
    return await document_archive(db, [bundle], "goi_tai_lieu")


@router.post("/{doc_id}/remove-from-bundle", status_code=status.HTTP_200_OK)
async def remove_from_bundle(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .where(
            Document.id == doc_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
    if doc.bundle_parent_id is None:
        raise HTTPException(status_code=400, detail="Tài liệu này không thuộc gói nào")

    bundle = await db.get(Document, doc.bundle_parent_id)
    if bundle:
        bundle.file_size = max(0, (bundle.file_size or 0) - (doc.file_size or 0))

    doc.bundle_parent_id = None
    await db.commit()
    return {"success": True}


@router.post("/{document_id}/thumbnail", response_model=DocumentOut)
async def update_document_thumbnail(
    document_id: int,
    page_number: int = Form(1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.tags))
        .where(
            Document.id == document_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")

    if not document.file_type or "pdf" not in document.file_type.lower():
        raise HTTPException(status_code=400, detail="Tính năng này chỉ hỗ trợ PDF")

    loop = asyncio.get_event_loop()
    with local_file_copy(document.file_path, suffix=".pdf") as resolved_path:
        if not resolved_path:
            raise HTTPException(status_code=404, detail="Tệp tin không tồn tại trên hệ thống lưu trữ")
        artifact = uuid.uuid4().hex
        await lock_write(db, f"storage/thumbnails/{artifact}.jpg")
        thumbnail_path = await loop.run_in_executor(
            None, create_thumbnail, str(resolved_path), document.file_type, artifact, page_number
        )
    
    if thumbnail_path:
        thumbnail_local = local_storage_path(thumbnail_path)
        if thumbnail_local and thumbnail_local.exists():
            try:
                with thumbnail_local.open("rb") as f:
                    upload_bytes_to_r2(thumbnail_path, f.read(), "image/jpeg")
            except Exception as up_err:
                logging.warning(f"Lỗi upload thumbnail lên R2: {up_err}")
        document.thumbnail_path = thumbnail_path
        await db.commit()
        await db.refresh(document)
    else:
        raise HTTPException(status_code=500, detail="Không thể tạo ảnh bìa")
        
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def soft_delete_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await apply_trash(db, background_tasks, current_user.id, None, [document_id], "trash")
    background_tasks.add_task(
        _log_activity, db, document_id, current_user.id,
        ActivityAction.DELETED, "personal", None, None, 0,
    )


@router.delete("/{document_id}/tags/{tag_id}", response_model=DocumentOut)
async def remove_document_tag(
    document_id: int,
    tag_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.tags))
        .where(
            Document.id == document_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == False,
            Document.is_public == False,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tài liệu",
        )

    tag_to_remove = next((tag for tag in document.tags if tag.id == tag_id), None)

    if not tag_to_remove:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nhãn dán không tồn tại trong tài liệu này",
        )

    document.tags.remove(tag_to_remove)

    await db.commit()
    await db.refresh(document)

    return document

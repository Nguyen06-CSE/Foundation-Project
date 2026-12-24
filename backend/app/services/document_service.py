from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import Range, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.download_log import DownloadLog
from app.models.tag import Tag
from app.services.file_service import (
    checksum_for_file,
    save_upload_file,
)
from app.core.demo_logger import demo_info

UTC = timezone.utc


async def create_document_from_upload(
    db: AsyncSession, 
    *, 
    upload, 
    owner_id: int, 
    title: str, 
    description: str | None = None, 
    category_id: int | None = None, 
    workspace_id: int | None = None,
    tag_ids: list[int] | None = None,
    content: str | None = None,
    thumbnail_path: str | None = None,
):
    # ============================================================
    # REGION: DEMO LOGGING - DOCUMENT UPLOAD
    # ============================================================
    demo_info(f"📄 Đã nhận tài liệu: {getattr(upload, 'filename', 'tài liệu')}")
    # ============================================================
    # END REGION: DEMO LOGGING - DOCUMENT UPLOAD
    # ============================================================

    # 1. Đọc nội dung file bất đồng bộ từ UploadFile
    file_bytes = await upload.read()
    await upload.seek(0)  # Reset con trỏ file sau khi đọc
    
    file_size = len(file_bytes)
    if file_size == 0:
        raise ValueError("empty_file")
    checksum = checksum_for_file(file_bytes)
    
    # 2. Kiểm tra file trùng lặp (kể cả file trong thùng rác)
    query_active = select(Document).where(
        Document.checksum == checksum,
        Document.is_deleted == False,
    )
    query_trash = select(Document).where(
        Document.checksum == checksum,
        Document.is_deleted == True,
        func.trash_deadline(Document.deleted_at) > func.clock_timestamp(),
    )
    if workspace_id:
        query_active = query_active.where(
            Document.workspace_id == workspace_id
        )
        query_trash = query_trash.where(
            Document.workspace_id == workspace_id
        )
    else:
        query_active = query_active.where(
            Document.owner_id == owner_id,
            Document.is_public.is_(False),
            Document.workspace_id.is_(None)
        )
        query_trash = query_trash.where(
            Document.owner_id == owner_id,
            Document.is_public.is_(False),
            Document.workspace_id.is_(None)
        )

    # Tìm bản active trùng
    existing_active = (
        await db.execute(query_active)
    ).scalars().first()
    if existing_active:
        raise ValueError(
            f"duplicate_document:{existing_active.id}"
        )

    # Tìm bản trong thùng rác trùng — trả lỗi đặc biệt để FE xử lý
    existing_trash = (
        await db.execute(query_trash)
    ).scalars().first()
    if existing_trash:
        raise ValueError(
            f"in_trash:{existing_trash.id}:{existing_trash.title}"
        )

    # 3. Single-Instance Storage: Tái sử dụng file vật lý nếu checksum đã tồn tại trên hệ thống
    query_existing_storage = select(Document).where(
        Document.checksum == checksum,
        Document.file_path != "__bundle__",
        Document.file_path.is_not(None)
    ).limit(1).with_for_update(read=True, of=Document)
    existing_storage_doc = (await db.execute(query_existing_storage)).scalars().first()

    if existing_storage_doc:
        file_path = existing_storage_doc.file_path
        if not thumbnail_path:
            thumbnail_path = existing_storage_doc.thumbnail_path
        markdown_path = existing_storage_doc.markdown_path
        if not content:
            content = existing_storage_doc.content
    else:
        file_path = await save_upload_file(upload, owner_id, db=db)
        markdown_path = None
        
    document = Document(
        owner_id=owner_id,
        category_id=category_id,
        workspace_id=workspace_id,
        title=title,
        description=description,
        file_path=file_path,
        thumbnail_path=thumbnail_path,
        markdown_path=markdown_path,
        file_type=upload.content_type,
        file_size=file_size,
        checksum=checksum,
        content=content,
    )

    # Truy vấn các Tag hợp lệ và gắn vào quan hệ document.tags
    if tag_ids:
        tag_stmt = select(Tag).where(Tag.id.in_(tag_ids))
        tag_result = await db.execute(tag_stmt)
        tags = tag_result.scalars().all()
        document.tags = list(tags)

    db.add(document)
    await db.flush()
    if workspace_id is None:
        await add_document_version(db, document, 1)
    # ============================================================
    # REGION: DEMO LOGGING - DOCUMENT CREATED
    # ============================================================
    demo_info("✅ Tài liệu đã được lưu, đang chờ xử lý nội dung")
    # ============================================================
    # END REGION: DEMO LOGGING - DOCUMENT CREATED
    # ============================================================
    return document


async def add_document_version(db: AsyncSession, document: Document, number: int, note: str | None = None):
    """Snapshot the current file while creating or holding a lock on the document."""
    version = DocumentVersion(
        document_id=document.id,
        version_no=number,
        file_path=document.file_path,
        checksum=document.checksum,
        file_type=document.file_type,
        file_size=document.file_size,
        uploaded_by=document.owner_id,
        note=note,
    )
    db.add(version)
    await db.flush()
    return version


async def log_download(db: AsyncSession, *, document_id: int, user_id: int, action: str):
    """Kept for backward compat — use log_activity instead."""
    log = DownloadLog(document_id=document_id, user_id=user_id, action=action)
    db.add(log)
    await db.flush()
    return log


async def _do_log_activity(
    session: AsyncSession,
    document_id: int,
    user_id: int,
    action: str,
    workspace_context: str,
    workspace_id: Optional[int],
    extra_data: Optional[dict],
    deduplicate_window_minutes: int,
) -> None:
    values = dict(
        document_id=document_id,
        user_id=user_id,
        action=action,
        workspace_context=workspace_context,
        workspace_id=workspace_id,
        extra_data=extra_data or {},
    )
    if deduplicate_window_minutes > 0:
        now = datetime.now(UTC)
        duration = timedelta(minutes=deduplicate_window_minutes)
        # Old rows and unguarded requests have no range but still count as prior visits.
        recent = await session.scalar(
            select(DownloadLog.id).where(
                DownloadLog.document_id == document_id,
                DownloadLog.user_id == user_id,
                DownloadLog.action == action,
                DownloadLog.created_at > now - duration,
            ).limit(1)
        )
        if recent is not None:
            return
        await session.execute(
            insert(DownloadLog)
            .values(**values, created_at=now, dedup_window=Range(now, now + duration))
            .on_conflict_do_nothing(constraint="excl_activity_window")
        )
    else:
        session.add(DownloadLog(**values))
    await session.commit()


async def log_activity(
    db: Optional[AsyncSession] = None,
    document_id: int = 0,
    user_id: int = 0,
    action: str = "",
    workspace_context: str = "personal",
    workspace_id: Optional[int] = None,
    extra_data: Optional[dict] = None,
    deduplicate_window_minutes: int = 0,
) -> None:
    """
    Ghi activity log. Quản lý session riêng an toàn cho BackgroundTasks.
    Nếu deduplicate_window_minutes > 0, bỏ qua nếu đã có log
    cùng (document_id, user_id, action) trong khoảng thời gian đó.
    """
    try:
        async with AsyncSessionLocal() as session:
            await _do_log_activity(
                session=session,
                document_id=document_id,
                user_id=user_id,
                action=action,
                workspace_context=workspace_context,
                workspace_id=workspace_id,
                extra_data=extra_data,
                deduplicate_window_minutes=deduplicate_window_minutes,
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Error logging activity for doc {document_id}: {e}")


async def get_document_file_types(db: AsyncSession, owner_id: int) -> list[str]:
    result = await db.execute(
        select(Document.file_type)
        .where(
            Document.owner_id == owner_id,
            Document.is_deleted == False,
            Document.file_type.is_not(None)
        )
        .distinct()
        .order_by(Document.file_type)
    )
    return result.scalars().all()

# app/routers/trash.py
import os
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.document import Document
from app.models.user import User
from app.services.document_service import (
    log_activity as _log_activity,
    permanently_delete_document,
)
from app.constants.activity_actions import ActivityAction

router = APIRouter(prefix="/trash", tags=["trash"])


@router.get("/")
async def list_trash(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == True
        )
    )
    return result.scalars().all()


@router.delete("/empty")
async def empty_trash(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == True,
        )
    )
    documents = list(result.scalars().all())
    documents.sort(key=lambda document: document.bundle_parent_id is not None)

    from app.core.roles import is_admin
    if any(document.is_public for document in documents) and not (
        is_admin(current_user.role) or current_user.role in ["admin", "superadmin"]
    ):
        raise HTTPException(
            status_code=403,
            detail="Chỉ quản trị viên mới có thể xóa tài liệu trong kho cộng đồng",
        )

    deleted_ids = set()
    for document in documents:
        if document.id not in deleted_ids:
            deleted_ids.update(await permanently_delete_document(db, document))

    await db.commit()
    return {"deleted_count": len(deleted_ids)}


@router.post("/{document_id}/restore")
async def restore_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == True
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu trong thùng rác")

    document.is_deleted = False
    document.deleted_at = None
    await db.commit()
    background_tasks.add_task(
        _log_activity, db, document_id, current_user.id,
        ActivityAction.RESTORED, "personal", None, None, 0,
    )
    return {"detail": "Khôi phục tài liệu thành công"}


@router.delete("/{document_id}/purge", status_code=status.HTTP_204_NO_CONTENT)
async def hard_delete_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == current_user.id,
            Document.workspace_id.is_(None),
            Document.is_deleted == True
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu trong thùng rác")

    from app.core.roles import is_admin
    # Bảo vệ kho tài liệu cộng đồng: chỉ admin/superadmin mới có thể xóa vĩnh viễn
    if document.is_public and not (is_admin(current_user.role) or current_user.role in ["admin", "superadmin"]):
        raise HTTPException(status_code=403, detail="Chỉ quản trị viên mới có thể xóa tài liệu trong kho cộng đồng")

    await permanently_delete_document(db, document)
    await db.commit()
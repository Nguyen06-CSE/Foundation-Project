"""Transaction boundary for trash, dissolution and post-commit collection."""
from fastapi import BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember
from app.models.notification import Notification
from app.schemas.document import DocumentOut
from app.services.storage_cleanup import collect_files


class TrashSelection(BaseModel):
    document_ids: list[int] = Field(min_length=1)


async def check_group_open(db, group_id: int):
    group = await db.get(Workspace, group_id, with_for_update=True, populate_existing=True)
    if not group or group.is_deleted:
        raise HTTPException(404, "Không tìm thấy nhóm")
    if group.is_dissolving:
        raise HTTPException(409, "Nhóm đang chờ giải tán")
    return group


async def check_annotation_access(db, doc_id, actor):
    from app.services.group_service import require_member

    doc = await db.get(Document, doc_id)
    if not doc or doc.is_deleted:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    if doc.workspace_id:
        await check_group_open(db, doc.workspace_id)
        await require_member(db, doc.workspace_id, actor)
    elif not doc.is_public and doc.owner_id != actor:
        raise HTTPException(403, "Bạn không có quyền truy cập tài liệu này")


async def list_items(db, actor: int, group: int | None = None):
    query = select(Document, func.trash_deadline(Document.deleted_at)).where(
        Document.is_deleted.is_(True), Document.is_public.is_(False),
        Document.workspace_id == group,
    )
    if group is None:
        query = query.where(Document.owner_id == actor)
    rows = await db.execute(query.order_by(Document.deleted_at.desc()))
    return [DocumentOut.model_validate(doc).model_copy(update={"purge_at": deadline})
            for doc, deadline in rows.all()]


async def apply_trash(db: AsyncSession, tasks: BackgroundTasks | None, actor: int | None,
                      group: int | None, ids: list[int] | None, action: str):
    try:
        if group is None and action == "purge":
            await db.execute(text("SET LOCAL ROLE foundation_purge_api"))
            data = await db.scalar(text("SELECT public.personal_apply_trash(:actor,:ids)"),
                                   dict(actor=actor, ids=ids))
            await db.execute(text("SET LOCAL ROLE NONE"))
        else:
            data = await db.scalar(text("SELECT apply_trash(:actor,:g,:ids,:action)"),
                                   dict(actor=actor, g=group, ids=ids, action=action))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23503" and action in ("purge", "expire"):
            raise HTTPException(409, "Tài liệu còn tham chiếu được bảo vệ. Không có tài liệu nào bị xóa.") from exc
        raise
    if data["paths"]:
        if tasks is not None:
            tasks.add_task(collect_files, data["paths"])
        else:
            await collect_files(data["paths"])
    return data["ids"]


async def transition(db, group_id: int, actor: int, action: str):
    data = await db.scalar(text("SELECT group_transition(:g,:actor,:action)"),
                           dict(g=group_id, actor=actor, action=action))
    if action == "save":
        # Keep the workspace lock until the personal copy commits.
        return
    if data.pop("changed"):
        members = await db.execute(select(WorkspaceMember.user_id, WorkspaceMember.permission_level)
                                   .where(WorkspaceMember.workspace_id == group_id))
        for uid, permission in members:
            if action == "cancel":
                message = f"Chủ nhóm đã hủy giải tán nhóm {data['name']}."
            else:
                message = f"Nhóm {data['name']} sẽ giải tán sau 24 giờ. "
                message += ("Hãy lưu tài liệu cần giữ về kho cá nhân."
                            if uid == actor or permission == "full" else "Bạn chỉ có thể xem trong thời gian chờ.")
            db.add(Notification(user_id=uid, workspace_id=group_id, message=message[:255],
                                type="group_dissolving" if action == "request" else "group_dissolution_cancelled"))
    await db.commit()
    return data

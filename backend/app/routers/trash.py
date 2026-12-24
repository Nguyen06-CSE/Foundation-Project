from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.activity_actions import ActivityAction
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.document import DocumentOut
from app.services.document_lifecycle import TrashSelection, apply_trash, list_items
from app.services.document_service import log_activity

router = APIRouter(prefix="/trash", tags=["trash"])


@router.get("/", response_model=list[DocumentOut])
async def list_trash(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await list_items(db, current_user.id)


@router.delete("/empty")
async def empty_trash(background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    removed = await apply_trash(db, background_tasks, current_user.id, None, None, "purge")
    return {"deleted_count": len(removed)}


@router.post("/purge")
async def purge_selected(payload: TrashSelection, background_tasks: BackgroundTasks,
                         db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    removed = await apply_trash(db, background_tasks, current_user.id, None, payload.document_ids, "purge")
    return {"deleted_count": len(removed)}


@router.post("/restore")
async def restore_selected(payload: TrashSelection, background_tasks: BackgroundTasks,
                           db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    ids = await apply_trash(db, background_tasks, current_user.id, None, payload.document_ids, "restore")
    for doc_id in ids:
        background_tasks.add_task(log_activity, db, doc_id, current_user.id,
                                  ActivityAction.RESTORED, "personal", None, None, 0)
    return {"restored_count": len(ids)}


@router.post("/{document_id}/restore")
async def restore_document(document_id: int, background_tasks: BackgroundTasks,
                           db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    await apply_trash(db, background_tasks, current_user.id, None, [document_id], "restore")
    background_tasks.add_task(log_activity, db, document_id, current_user.id,
                              ActivityAction.RESTORED, "personal", None, None, 0)
    return {"detail": "Khôi phục tài liệu thành công"}


@router.delete("/{document_id}/purge", status_code=status.HTTP_204_NO_CONTENT)
async def hard_delete_document(document_id: int, background_tasks: BackgroundTasks,
                               db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    await apply_trash(db, background_tasks, current_user.id, None, [document_id], "purge")

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal, engine
from app.models.notification import Notification
from app.models.todo import UserTodo
from app.services.document_lifecycle import apply_trash
from app.services.storage_cleanup import collect_files, reconcile_storage

scheduler = AsyncIOScheduler()
logger = logging.getLogger(__name__)

ADVISORY_LOCK_COMMUNITY_SUBJECT_STATS = 748291038592


async def dissolve_workspace(db: AsyncSession, group_id: int, expected: datetime) -> None:
    result = await db.scalar(text("SELECT finish_dissolution(:g,:deadline)"),
                             dict(g=group_id, deadline=expected))
    await db.commit()
    if result:
        await collect_files(result["paths"])


async def execute_group_dissolution() -> None:
    async with AsyncSessionLocal() as db:
        due = (await db.execute(text("""
            SELECT id, dissolve_at FROM workspaces WHERE type='group' AND is_dissolving
            AND NOT is_deleted AND dissolve_at<=clock_timestamp() ORDER BY dissolve_at
        """))).all()
    for group_id, expected in due:
        async with AsyncSessionLocal() as db:
            try:
                await dissolve_workspace(db, group_id, expected)
            except Exception:
                logger.exception("Lỗi giải tán nhóm %s, sẽ thử lại", group_id)


async def cleanup_deleted_documents() -> None:
    last = 0
    while True:
        async with AsyncSessionLocal() as db:
            rows = (await db.execute(text("""
                SELECT d.id, d.workspace_id FROM documents d
                LEFT JOIN workspaces w ON w.id=d.workspace_id
                WHERE d.id>:last AND d.is_deleted AND NOT d.is_public
                AND trash_deadline(d.deleted_at)<=clock_timestamp()
                AND (d.workspace_id IS NULL OR (w.type='group' AND NOT w.is_dissolving AND NOT w.is_deleted))
                ORDER BY d.id LIMIT 200
            """), {"last": last})).all()
        if not rows:
            return
        last = rows[-1].id
        batches = {}
        for doc_id, group_id in rows:
            batches.setdefault(group_id, []).append(doc_id)
        for group_id, ids in batches.items():
            async with AsyncSessionLocal() as db:
                try:
                    await apply_trash(db, None, None, group_id, ids, "expire")
                except HTTPException as exc:
                    if exc.status_code != 409:
                        raise
                    # One protected document must not hold back the rest of the batch.
                    for doc_id in ids:
                        try:
                            await apply_trash(db, None, None, group_id, [doc_id], "expire")
                        except HTTPException as conflict:
                            if conflict.status_code != 409:
                                raise
                            logger.info("Giữ tài liệu %s do còn tham chiếu", doc_id)
                except Exception:
                    logger.exception("Lỗi dọn thùng rác nhóm %s, lô kết thúc tại %s", group_id, last)


# Alias để tương thích ngược
cleanup_personal_trash = cleanup_deleted_documents


async def refresh_document_stats() -> None:
    """PostgreSQL nhận khóa và tính lại toàn bộ lịch sử cho tài liệu vừa hoạt động."""
    async with engine.begin() as conn:
        count = await conn.scalar(text("SELECT refresh_document_stats()"))
    if count is None:
        logger.info("Bỏ qua thống kê tài liệu vì tiến trình khác đang chạy.")
    else:
        logger.info("Đã cập nhật thống kê cho %s tài liệu.", count)


async def remind_due_todos() -> None:
    now_utc = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(UserTodo).where(
                UserTodo.completed_at.is_(None),
                UserTodo.reminded_at.is_(None),
                UserTodo.due_at.is_not(None),
            )
        )
        todos = res.scalars().all()
        for todo in todos:
            due = todo.due_at
            if due and due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
            remind_mins = todo.remind_before_minutes if todo.remind_before_minutes is not None else 30
            if due and now_utc >= due - timedelta(minutes=remind_mins):
                notif = Notification(
                    user_id=todo.user_id,
                    type="todo_due",
                    document_id=todo.document_id,
                    workspace_id=todo.workspace_id,
                    message=f"Sắp đến hạn việc cần làm: {todo.title}"[:255],
                    link=f"/personal?tab=todo&highlight_todo={todo.id}",
                )
                db.add(notif)
                todo.reminded_at = now_utc
        await db.commit()


async def refresh_community_subject_stats() -> bool:
    """
    Chạy mỗi giờ: refresh materialized view community_subject_stats CONCURRENTLY.
    Dùng transaction-level advisory lock trong cùng transaction với REFRESH để
    an toàn với Neon/PgBouncer transaction pooler; lock tự nhả khi commit/rollback.
    Nếu không lấy được lock thì bỏ qua (skip).
    """
    async with engine.begin() as conn:
        if conn.dialect.name != "postgresql":
            return False

        lock_res = await conn.execute(
            text("SELECT pg_try_advisory_xact_lock(:lock_id)"),
            {"lock_id": ADVISORY_LOCK_COMMUNITY_SUBJECT_STATS},
        )
        if not bool(lock_res.scalar()):
            logger.info("Bỏ qua refresh community_subject_stats: advisory lock đang được giữ bởi process khác.")
            return False

        logger.info("Đã lấy advisory lock, đang refresh MATERIALIZED VIEW CONCURRENTLY community_subject_stats...")
        await conn.execute(
            text("REFRESH MATERIALIZED VIEW CONCURRENTLY community_subject_stats")
        )
        logger.info("Refresh community_subject_stats hoàn tất.")
        return True


def register_jobs() -> None:
    scheduler.add_job(execute_group_dissolution, CronTrigger(minute="*/5"))
    scheduler.add_job(remind_due_todos, CronTrigger(minute="*/5"))
    scheduler.add_job(reconcile_storage, CronTrigger(minute=35), max_instances=1, coalesce=True)
    scheduler.add_job(cleanup_deleted_documents, CronTrigger(hour=0, minute=10))
    scheduler.add_job(
        refresh_document_stats,
        CronTrigger(minute=0),
        id="refresh_document_stats",
        replace_existing=True,
    )
    scheduler.add_job(
        refresh_community_subject_stats,
        CronTrigger(minute=0),
        id="refresh_community_subject_stats",
        replace_existing=True,
    )

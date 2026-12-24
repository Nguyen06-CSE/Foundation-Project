"""Post-commit storage collection. Losing the in-memory hints is safe."""
import asyncio
import logging
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import ROOT_DIR, settings, s3_client

logger = logging.getLogger(__name__)
_MANAGED = re.compile(
    r"storage/(?:[0-9]+/[0-9a-f]{32}(?:\.[\w-]+)?|"
    r"thumbnails/(?:[0-9]+|[0-9a-f]{32})\.jpg|markdowns/(?:[0-9]+|[0-9a-f]{32})\.md)"
)
# Do not leak a session lock into a request pool. Use a direct URL with transaction poolers.
_engine = create_async_engine(settings.DOCUMENT_CLEANUP_DATABASE_URL or settings.DATABASE_URL,
                               poolclass=NullPool, hide_parameters=True)


def managed_key(path: str) -> str | None:
    if not path:
        return None
    if path.startswith(("https://", "http://")):
        if not settings.MINIO_PUBLIC_URL or not path.startswith(settings.MINIO_PUBLIC_URL.rstrip("/") + "/"):
            return None
        path = urlsplit(path).path
    path = path.removeprefix(str(ROOT_DIR) + "/").removeprefix("/")
    return path if _MANAGED.fullmatch(path) else None


async def lock_write(db, *paths: str):
    for key in sorted(set(paths)):
        await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,701))"), {"key": key})


def _local(key):
    path = ROOT_DIR / key
    if path.resolve() != path.absolute():
        raise ValueError("Refusing to follow a storage symlink")
    return path


def _remove(key: str):
    if settings.STORAGE_BACKEND != "local":
        if not s3_client or not settings.BUCKET_NAME:
            raise RuntimeError("Missing storage client")
        s3_client.delete_object(Bucket=settings.BUCKET_NAME, Key=key)
    _local(key).unlink(missing_ok=True)


async def collect_files(paths: list[str]) -> int:
    """Called only after commit or from reconciliation. Check every reference under lock."""
    if not settings.DOCUMENT_CLEANUP_ENABLED or not paths:
        return 0
    removed = 0
    try:
        async with _engine.connect() as conn:
            for key in sorted({k for path in paths if (k := managed_key(path))}):
                params = {"key": key}
                if not await conn.scalar(text("SELECT pg_try_advisory_lock(hashtextextended(:key,701))"), params):
                    await conn.rollback()
                    continue
                try:
                    used = await conn.scalar(text("SELECT document_file_used(:key)"), params)
                    await conn.commit()
                    if used is False:
                        try:
                            await asyncio.to_thread(_remove, key)
                            removed += 1
                        except Exception:
                            logger.exception("Không dọn được %s, sẽ đối soát lại", key)
                finally:
                    await conn.rollback()
                    await conn.execute(text("SELECT pg_advisory_unlock(hashtextextended(:key,701))"), params)
                    await conn.commit()
    except Exception:
        logger.exception("Đã dừng dọn tệp, sẽ thử lại khi đối soát")
    return removed


def _inventory(cutoff):
    if settings.STORAGE_BACKEND != "local":
        if not s3_client:
            raise RuntimeError("Missing storage client")
        pages = s3_client.get_paginator("list_objects_v2").paginate(
            Bucket=settings.BUCKET_NAME, Prefix="storage/"
        )
        for page in pages:
            yield [obj["Key"] for obj in page.get("Contents", ())
                   if obj["LastModified"].timestamp() < cutoff and _MANAGED.fullmatch(obj["Key"])]
    batch = []
    for path in (ROOT_DIR / "storage").glob("*/*"):
        key = path.relative_to(ROOT_DIR).as_posix()
        if not _MANAGED.fullmatch(key) or not path.is_file() or path.is_symlink():
            continue
        if path.stat().st_mtime < cutoff:
            batch.append(key)
        if len(batch) >= 500:
            yield batch
            batch = []
    if batch:
        yield batch


async def reconcile_storage(*, dry_run=False):
    if not settings.DOCUMENT_CLEANUP_ENABLED and not dry_run:
        return
    # Filter whole pages first. A fresh locked DB read is still mandatory for each candidate.
    inventory = _inventory(time.time() - settings.DOCUMENT_CLEANUP_GRACE_SECONDS)
    count = removed = scanned = 0
    async with _engine.connect() as conn:
        while (page := await asyncio.to_thread(next, inventory, None)) is not None:
            if not page:
                continue
            result = await conn.execute(text("""
                SELECT unnest(CAST(:keys AS text[]))
                EXCEPT
                SELECT document_file_key(path) FROM (
                    SELECT unnest(ARRAY[file_path,thumbnail_path,markdown_path]) path FROM documents
                    UNION ALL SELECT file_path FROM document_versions
                ) refs
            """), {"keys": page})
            candidates = result.scalars().all()
            await conn.commit()
            scanned += len(page)
            count += len(candidates)
            if not dry_run:
                removed += await collect_files(candidates)
            else:
                logger.info("Đối soát chỉ đọc, tệp cần kiểm tra %s", candidates)
    logger.info("Đã kiểm tra %d tệp, %d ứng viên, dọn %d", scanned, count, removed)
    return count, removed

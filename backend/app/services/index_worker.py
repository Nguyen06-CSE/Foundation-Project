"""Build citeable document chunks. Run with ``python -m app.services.index_worker``.

The worker never holds a DB transaction across an HTTP call.  Claim, collect,
each embedding batch, publish and status updates are separate short
transactions, all guarded by a lease owner token.
"""

import argparse
import asyncio
import json
import logging
import os
import time
import uuid

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.demo_logger import demo_info, demo_warning
from app.services import embedding_gateway, embedding_service
from app.services.chunking import collect
from app.services.embedding_errors import (
    EmbeddingClientError,
    EmbeddingConfigurationError,
    EmbeddingQuotaWait,
    EmbeddingRateLimited,
    EmbeddingRequestTooLarge,
    EmbeddingResponseError,
    EmbeddingTransientError,
)
from app.services.embedding_rate_limit import estimate_tokens, retry_decision

log = logging.getLogger(__name__)


class LeaseLost(Exception):
    """The run was recovered, superseded or reclaimed by another worker."""


def _format_wait(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return f"{minutes} phút"
    hours, remaining = divmod(minutes, 60)
    return f"{hours} giờ" if not remaining else f"{hours} giờ {remaining} phút"


def _lease_params(owner: str) -> dict:
    return {"owner": owner, "lease": settings.INDEX_LEASE_SECONDS}


async def _lock_owned(db, run_id: int, owner: str, *, required: bool = True) -> bool:
    """Lock the run row and verify the caller still owns a live lease."""
    result = await db.execute(
        text(
            """SELECT id FROM document_index_runs
               WHERE id=:id AND status='processing'
                 AND lease_owner=CAST(:owner AS uuid)
                 AND lease_expires_at > now()
               FOR UPDATE"""
        ),
        {"id": run_id, "owner": owner},
    )
    owned = result.first() is not None
    if not owned and required:
        state = (
            await db.execute(
                text(
                    """SELECT status, lease_owner, lease_expires_at > now() AS lease_live
                       FROM document_index_runs WHERE id=:id"""
                ),
                {"id": run_id},
            )
        ).mappings().first()
        log.warning(
            "event=lease_guard_failed run=%s owner=%s state=%s",
            run_id, owner, dict(state) if state else "row_missing",
        )
        raise LeaseLost()
    return owned


# ---------------------------------------------------------------------------
# Queue scheduling
# ---------------------------------------------------------------------------


async def schedule_model_change(document_id=None):
    """Queue a fresh run without replacing the currently served vector set."""
    model = embedding_service.model_key()
    if not model:
        # ============================================================
        # REGION: DEMO LOGGING - RAG CONFIGURATION
        # ============================================================
        demo_warning("⚠️ RAG/vector chưa chạy: thiếu EMBEDDING_BASE_URL, EMBEDDING_MODEL hoặc EMBEDDING_DIMENSIONS")
        # ============================================================
        # END REGION: DEMO LOGGING - RAG CONFIGURATION
        # ============================================================
        return
    async with AsyncSessionLocal.begin() as db:
        await db.execute(
            text(
                """
                INSERT INTO document_index_runs(document_id,checksum,model)
                SELECT d.id,d.checksum,:model FROM documents d
                JOIN document_index_runs active ON active.document_id=d.id AND active.is_active
                WHERE NOT d.is_deleted AND NOT coalesce(d.is_bundle,false)
                  AND active.model<>:model
                  AND (CAST(:document_id AS integer) IS NULL OR d.id=:document_id)
                  AND NOT EXISTS (SELECT 1 FROM document_index_runs queued
                    WHERE queued.document_id=d.id AND queued.status IN ('pending','retry','processing'))
                ON CONFLICT DO NOTHING
                """
            ),
            {"model": model, "document_id": document_id},
        )


async def recover_stale_leases() -> int:
    """Return expired runs to the queue without counting them as content errors."""
    async with AsyncSessionLocal.begin() as db:
        result = await db.execute(
            text(
                """
                UPDATE document_index_runs
                SET status = CASE
                      WHEN recovery_count + 1 >= :max_recoveries THEN 'failed'
                      ELSE 'retry'
                    END,
                    last_error = CASE
                      WHEN recovery_count + 1 >= :max_recoveries THEN 'LeaseRecoveryExceeded'
                      ELSE last_error
                    END,
                    lease_owner = NULL, lease_expires_at = NULL, heartbeat_at = NULL,
                    recovery_count = recovery_count + 1,
                    next_attempt = now()
                WHERE status='processing' AND lease_expires_at < now()
                RETURNING id, document_id
                """
            ),
            {"max_recoveries": settings.INDEX_MAX_RECOVERIES},
        )
        rows = result.mappings().all()
    for row in rows:
        log.warning("event=lease_recovered run=%s document_id=%s", row["id"], row["document_id"])
    return len(rows)


# ---------------------------------------------------------------------------
# Claim / heartbeat
# ---------------------------------------------------------------------------


async def claim_run(document_id: int | None, owner: str) -> dict | None:
    """Atomically pick the oldest due run and take a short lease on it."""
    async with AsyncSessionLocal.begin() as db:
        row = (
            await db.execute(
                text(
                    """
                    SELECT r.id, r.attempts, r.checksum, r.model,
                           d.id AS document_id, d.file_path, d.content,
                           d.markdown_path, d.file_type
                    FROM document_index_runs r JOIN documents d ON d.id=r.document_id
                    WHERE r.status IN ('pending','retry') AND r.next_attempt<=now()
                      AND d.checksum=r.checksum AND NOT d.is_deleted
                      AND (CAST(:document_id AS integer) IS NULL OR d.id=:document_id)
                    ORDER BY r.next_attempt, r.id LIMIT 1 FOR UPDATE OF r SKIP LOCKED
                    """
                ),
                {"document_id": document_id},
            )
        ).mappings().first()
        if not row:
            return None
        result = await db.execute(
            text(
                """
                UPDATE document_index_runs
                SET status='processing', lease_owner=CAST(:owner AS uuid),
                    lease_expires_at=now()+make_interval(secs=>:lease),
                    heartbeat_at=now()
                WHERE id=:id AND status IN ('pending','retry') AND next_attempt<=now()
                """
            ),
            {"id": row["id"], **_lease_params(owner)},
        )
        if result.rowcount != 1:
            return None
        return dict(row)


async def heartbeat(run_id: int, owner: str) -> None:
    """Keep the lease alive while the main work is running."""
    while True:
        await asyncio.sleep(settings.INDEX_HEARTBEAT_SECONDS)
        async with AsyncSessionLocal.begin() as db:
            result = await db.execute(
                text(
                    """
                    UPDATE document_index_runs
                    SET lease_expires_at=now()+make_interval(secs=>:lease),
                        heartbeat_at=now()
                    WHERE id=:id AND status='processing'
                      AND lease_owner=CAST(:owner AS uuid)
                      AND lease_expires_at > now()
                    """
                ),
                {"id": run_id, **_lease_params(owner)},
            )
            if result.rowcount == 0:
                raise LeaseLost()


# ---------------------------------------------------------------------------
# Work stages
# ---------------------------------------------------------------------------


def _split_batches(batch: list[dict], batch_size: int, max_tokens: int, bucket_capacity: int) -> list[list[dict]]:
    groups: list[list[dict]] = []
    current: list[dict] = []
    for item in batch:
        candidate = current + [item]
        tokens = estimate_tokens([entry["body"] for entry in candidate])
        over_capacity = bucket_capacity and tokens > bucket_capacity
        over_request_limit = max_tokens and tokens > max_tokens
        if current and (len(candidate) > batch_size or over_request_limit or over_capacity):
            groups.append(current)
            current = [item]
        else:
            current = candidate
    if current:
        groups.append(current)
    if max_tokens:
        for group in groups:
            tokens = estimate_tokens([entry["body"] for entry in group])
            if max_tokens and tokens > max_tokens:
                raise EmbeddingRequestTooLarge(f"tokens={tokens} > input_limit={max_tokens}")
            if bucket_capacity and tokens > bucket_capacity:
                raise EmbeddingRequestTooLarge(
                    f"tokens={tokens} > client TPM bucket capacity={bucket_capacity}"
                )
    return groups


async def collect_and_store(row: dict, owner: str) -> None:
    model = embedding_service.model_key()
    if not model:
        raise EmbeddingConfigurationError("Chưa cấu hình API embedding và số chiều")
    # Do not hold the lease row lock while file parsing/chunking runs.
    async with AsyncSessionLocal.begin() as db:
        await _lock_owned(db, row["id"], owner)
        has_chunks = await db.scalar(
            text("SELECT EXISTS(SELECT FROM document_chunks WHERE run_id=:id)"),
            {"id": row["id"]},
        )
    if has_chunks and row["model"] == model:
        return

    chunks, coverage = await asyncio.to_thread(collect, row)
    log.info("run=%s event=collected chunks=%s coverage=%s", row["id"], len(chunks), coverage)
    async with AsyncSessionLocal.begin() as db:
        await _lock_owned(db, row["id"], owner)
        await db.execute(
            text("UPDATE document_index_runs SET model=:model WHERE id=:id"),
            {"id": row["id"], "model": model},
        )
        if row["model"] != model:
            await db.execute(
                text("UPDATE document_chunks SET embedding=NULL WHERE run_id=:id"),
                {"id": row["id"]},
            )
        if chunks:
            await db.execute(
                text(
                    """
                    INSERT INTO document_chunks(run_id,ordinal,body,heading,source,location,search_vector)
                    VALUES(:id,:ordinal,:body,:heading,:source,cast(:location AS jsonb),
                           to_tsvector('simple',unaccent(:body)))
                    ON CONFLICT (run_id,ordinal) DO NOTHING
                    """
                ),
                [
                    {**chunk, "id": row["id"], "ordinal": index,
                     "location": json.dumps(chunk["location"])}
                    for index, chunk in enumerate(chunks)
                ],
            )
        await db.execute(
            text(
                "UPDATE document_index_runs SET coverage=cast(:coverage AS jsonb), progress_at=now() WHERE id=:id"
            ),
            {"id": row["id"], "coverage": json.dumps(coverage)},
        )


async def _fetch_pending_batch(run_id: int, owner: str) -> list[dict]:
    async with AsyncSessionLocal.begin() as db:
        await _lock_owned(db, run_id, owner)
        rows = (
            await db.execute(
                text(
                    """SELECT id,body FROM document_chunks
                       WHERE run_id=:id AND embedding IS NULL ORDER BY ordinal
                       LIMIT :limit"""
                ),
                {"id": run_id, "limit": max(1, settings.EMBEDDING_BATCH_SIZE)},
            )
        ).mappings().all()
        return [dict(item) for item in rows]


async def _store_vectors(run_id: int, owner: str, batch: list[dict], vectors) -> None:
    if len(vectors) != len(batch):
        raise EmbeddingResponseError(
            f"expected {len(batch)} vectors, got {len(vectors)}"
        )
    ids = [item["id"] for item in batch]
    async with AsyncSessionLocal.begin() as db:
        await _lock_owned(db, run_id, owner)
        # asyncpg reports rowcount=-1 for executemany, so verify with a SELECT.
        await db.execute(
            text(
                """UPDATE document_chunks SET embedding=CAST(:embedding AS vector)
                   WHERE id=:chunk_id AND run_id=:id"""
            ),
            [
                {"id": run_id, "chunk_id": item["id"], "embedding": json.dumps(vector)}
                for item, vector in zip(batch, vectors)
            ],
        )
        stored = await db.scalar(
            text(
                """SELECT count(*) FROM document_chunks
                   WHERE run_id=:id AND id = ANY(CAST(:ids AS bigint[]))
                     AND embedding IS NOT NULL"""
            ),
            {"id": run_id, "ids": ids},
        )
        if stored != len(batch):
            raise LeaseLost()
        # Same transaction as the vectors above: a reader never sees progress
        # for a batch that was rolled back.
        await db.execute(
            text("UPDATE document_index_runs SET progress_at=now() WHERE id=:id"),
            {"id": run_id},
        )


async def embed_pending_batches(row: dict, owner: str) -> None:
    batch_no = 0
    while True:
        batch = await _fetch_pending_batch(row["id"], owner)
        if not batch:
            return
        groups = _split_batches(
            batch,
            max(1, settings.EMBEDDING_BATCH_SIZE),
            int(getattr(settings, "EMBEDDING_MAX_TOKENS_PER_REQUEST", 0)),
            int(float(settings.EMBEDDING_TPM_LIMIT) * float(settings.EMBEDDING_QUOTA_SAFETY_FACTOR)),
        )
        for group in groups:
            batch_no += 1
            started = time.monotonic()
            token_count = estimate_tokens([item["body"] for item in group])
            log.info(
                "run=%s event=embedding_start batch=%s chunks=%s est_tokens=%s",
                row["id"], batch_no, len(group), token_count,
            )
            # ============================================================
            # REGION: DEMO LOGGING - EMBEDDING BATCH
            # ============================================================
            demo_info(
                f"🧠 Đang tạo embedding batch {batch_no}: "
                f"{len(group)} đoạn, khoảng {token_count:,} token"
            )
            # ============================================================
            # END REGION: DEMO LOGGING - EMBEDDING BATCH
            # ============================================================
            vectors = await embedding_gateway.embed_for_worker(
                [item["body"] for item in group],
                run_id=row["id"],
                batch_no=batch_no,
            )
            await _store_vectors(row["id"], owner, group, vectors)
            log.info(
                "run=%s event=embedding_done batch=%s elapsed_s=%.3f",
                row["id"], batch_no, time.monotonic() - started,
            )
            # ============================================================
            # REGION: DEMO LOGGING - EMBEDDING STORED
            # ============================================================
            demo_info(f"✅ Đã lưu {len(group)} vector từ batch {batch_no}")
            # ============================================================
            # END REGION: DEMO LOGGING - EMBEDDING STORED
            # ============================================================


async def publish_run(row: dict, owner: str) -> bool:
    """Publish in one transaction, after all batches have been committed."""
    try:
        async with AsyncSessionLocal.begin() as db:
            await _lock_owned(db, row["id"], owner)
            candidate = (
                await db.execute(
                    text(
                        """
                        SELECT r.document_id, r.checksum, r.model
                        FROM document_index_runs r JOIN documents d ON d.id=r.document_id
                        WHERE r.id=:id AND r.status='processing'
                          AND d.checksum=r.checksum AND NOT d.is_deleted
                        """
                    ),
                    {"id": row["id"]},
                )
            ).mappings().first()
            if not candidate:
                await db.execute(
                    text(
                        """UPDATE document_index_runs SET is_active=false,status='obsolete'
                           WHERE id=:id AND status='processing'
                             AND lease_owner=CAST(:owner AS uuid) AND lease_expires_at>now()"""
                    ),
                    {"id": row["id"], "owner": owner},
                )
                return False

            counts = (
                await db.execute(
                    text(
                        """SELECT count(*) FILTER (WHERE embedding IS NULL) AS missing,
                                  count(*) AS total
                           FROM document_chunks WHERE run_id=:id"""
                    ),
                    {"id": row["id"]},
                )
            ).mappings().one()
            if counts["missing"]:
                await db.execute(
                    text(
                        """UPDATE document_index_runs
                           SET status='retry', attempts=attempts+1,
                               next_attempt=now()+make_interval(secs=>:wait),
                               last_error='CoverageIncomplete',
                               lease_owner=NULL, lease_expires_at=NULL, heartbeat_at=NULL
                           WHERE id=:id AND status='processing'
                             AND lease_owner=CAST(:owner AS uuid) AND lease_expires_at>now()"""
                    ),
                    {"id": row["id"], "owner": owner, "wait": settings.EMBEDDING_RETRY_BASE_SECONDS},
                )
                return False

            await db.execute(
                text(
                    """UPDATE document_index_runs SET is_active=false,status='obsolete'
                       WHERE is_active AND document_id=:doc AND id<>:id"""
                ),
                {"doc": candidate["document_id"], "id": row["id"]},
            )
            await db.execute(
                text(
                    """
                    UPDATE document_index_runs
                    SET is_active=true, attempts=0, publish_attempts=0, recovery_count=0,
                        last_error=NULL, lease_owner=NULL, lease_expires_at=NULL,
                        heartbeat_at=NULL,
                        status=CASE WHEN :total=0 THEN 'empty' ELSE 'ready' END
                    WHERE id=:id AND status='processing'
                      AND lease_owner=CAST(:owner AS uuid) AND lease_expires_at>now()
                    """
                ),
                {"id": row["id"], "owner": owner, "total": counts["total"]},
            )
        log.info("run=%s event=published document_id=%s", row["id"], candidate["document_id"])
        return True
    except IntegrityError:
        log.warning("run=%s event=publish_conflict", row["id"])
        await _record_publish_conflict(row["id"], owner)
        return False


async def _record_publish_conflict(run_id: int, owner: str) -> None:
    """A conflicting active run is a scheduling problem, not a content error."""
    async with AsyncSessionLocal.begin() as db:
        if not await _lock_owned(db, run_id, owner, required=False):
            log.warning("event=lease_lost run=%s owner=%s stage=publish_conflict", run_id, owner)
            return
        current = (
            await db.execute(
                text("SELECT publish_attempts FROM document_index_runs WHERE id=:id"),
                {"id": run_id},
            )
        ).scalar_one()
        attempts = int(current) + 1
        exhausted = attempts >= settings.INDEX_MAX_PUBLISH_RETRIES
        await db.execute(
            text(
                """
                UPDATE document_index_runs
                SET status=:status, publish_attempts=:attempts,
                    last_error=:error,
                    next_attempt=now()+make_interval(secs=>:wait),
                    lease_owner=NULL, lease_expires_at=NULL, heartbeat_at=NULL
                WHERE id=:id AND status='processing'
                  AND lease_owner=CAST(:owner AS uuid) AND lease_expires_at>now()
                """
            ),
            {
                "id": run_id,
                "owner": owner,
                "status": "failed" if exhausted else "retry",
                "attempts": attempts,
                "wait": settings.EMBEDDING_RETRY_BASE_SECONDS,
                "error": f"PublishConflict: attempts={attempts}",
            },
        )


# ---------------------------------------------------------------------------
# Status transitions
# ---------------------------------------------------------------------------


async def _mark(
    row: dict,
    owner: str,
    *,
    status: str,
    wait: float,
    error: str,
    increment: bool,
    rate_limited: bool = False,
) -> None:
    error = str(error)[:500]
    async with AsyncSessionLocal.begin() as db:
        await _lock_owned(db, row["id"], owner)
        attempts = int(
            await db.scalar(
                text("SELECT attempts FROM document_index_runs WHERE id=:id"),
                {"id": row["id"]},
            )
            or 0
        )
        final_status = (
            "failed"
            if status == "retry" and increment and attempts + 1 >= settings.INDEX_MAX_RETRIES
            else status
        )
        await db.execute(
            text(
                """
                UPDATE document_index_runs
                SET status=:status,
                    attempts=LEAST(attempts+:increment, :max_retries),
                    next_attempt=now()+make_interval(secs=>:wait),
                    last_error=:error,
                    rate_limit_count=rate_limit_count+:rate_increment,
                    last_rate_limited_at=CASE WHEN :rate_increment > 0 THEN now()
                                              ELSE last_rate_limited_at END,
                    lease_owner=NULL, lease_expires_at=NULL, heartbeat_at=NULL
                WHERE id=:id
                """
            ),
            {
                "id": row["id"],
                "status": final_status,
                "increment": 1 if increment else 0,
                "wait": max(0.0, float(wait)),
                "error": error,
                "rate_increment": 1 if rate_limited else 0,
                "max_retries": settings.INDEX_MAX_RETRIES,
            },
        )


async def mark_rate_limited(row: dict, owner: str, wait: float, error: str) -> None:
    await _mark(row, owner, status="retry", wait=wait, error=error,
                increment=False, rate_limited=True)


async def mark_retry(row: dict, owner: str, wait: float, error: str, increment: bool = True) -> None:
    await _mark(row, owner, status="retry", wait=wait, error=error, increment=increment)


async def mark_failed(row: dict, owner: str, error: str) -> None:
    await _mark(row, owner, status="failed", wait=0, error=error, increment=True)


async def mark_config_required(row: dict, owner: str, error: str) -> None:
    log.error("event=config_required run=%s error=%s", row["id"], error)
    await mark_failed(row, owner, error)


async def _mark_safely(marker, *args, **kwargs) -> None:
    try:
        await marker(*args, **kwargs)
    except LeaseLost:
        log.warning("event=lease_lost run=%s stage=status_update", args[0]["id"] if args else "?")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


async def run_owned_work(row: dict, owner: str) -> bool:
    await collect_and_store(row, owner)
    await embed_pending_batches(row, owner)
    return await publish_run(row, owner)


async def supervised_work(row: dict, owner: str) -> bool:
    main = asyncio.create_task(run_owned_work(row, owner))
    heart = asyncio.create_task(heartbeat(row["id"], owner))
    try:
        done, _ = await asyncio.wait({main, heart}, return_when=asyncio.FIRST_COMPLETED)
        if heart in done:
            await heart
            raise LeaseLost()
        return await main
    finally:
        for task in (main, heart):
            if not task.done():
                task.cancel()
        await asyncio.gather(main, heart, return_exceptions=True)


async def step(document_id=None) -> bool:
    owner = str(uuid.uuid4())
    row = await claim_run(document_id, owner)
    if not row:
        return False
    started = time.monotonic()
    log.info(
        "run=%s document_id=%s attempt=%s event=start owner=%s",
        row["id"], row["document_id"], row["attempts"] + 1, owner,
    )
    # ============================================================
    # REGION: DEMO LOGGING - INDEX WORKER
    # ============================================================
    demo_info(f"🔎 Đang lập chỉ mục và tạo nguồn tìm kiếm cho tài liệu #{row['document_id']}")
    # ============================================================
    # END REGION: DEMO LOGGING - INDEX WORKER
    # ============================================================
    stage = "collect"
    try:
        published = await supervised_work(row, owner)
        # ============================================================
        # REGION: DEMO LOGGING - INDEX READY
        # ============================================================
        if published:
            demo_info("✅ Embedding hoàn tất — tài liệu đã sẵn sàng tìm kiếm và hỏi đáp AI")
        else:
            demo_warning("⚠️ Đã tạo vector nhưng chưa thể công bố index; Worker sẽ thử lại")
        # ============================================================
        # END REGION: DEMO LOGGING - INDEX READY
        # ============================================================
    except EmbeddingQuotaWait as exc:
        stage = "quota_wait"
        # ============================================================
        # REGION: DEMO LOGGING - EMBEDDING QUOTA
        # ============================================================
        demo_warning(f"⏳ Embedding đang chờ quota — thử lại sau khoảng {_format_wait(exc.seconds)}")
        # ============================================================
        # END REGION: DEMO LOGGING - EMBEDDING QUOTA
        # ============================================================
        await _mark_safely(mark_rate_limited, row, owner, exc.seconds, f"QuotaWait: wait={exc.seconds:.1f}s")
    except EmbeddingRateLimited as exc:
        stage = "rate_limited"
        # ============================================================
        # REGION: DEMO LOGGING - EMBEDDING RATE LIMIT
        # ============================================================
        demo_warning(f"⏳ Embedding bị giới hạn quota — thử lại sau khoảng {_format_wait(exc.seconds)}")
        # ============================================================
        # END REGION: DEMO LOGGING - EMBEDDING RATE LIMIT
        # ============================================================
        await _mark_safely(
            mark_rate_limited, row, owner, exc.seconds,
            f"RateLimited: scope={exc.scope} wait={exc.seconds:.1f}s",
        )
    except EmbeddingRequestTooLarge as exc:
        stage = "config"
        demo_warning("❌ Batch embedding vượt giới hạn đầu vào")
        await _mark_safely(mark_config_required, row, owner, f"ConfigRequired: input_limit={exc}")
    except EmbeddingConfigurationError as exc:
        stage = "config"
        demo_warning("❌ Cấu hình embedding chưa hợp lệ")
        await _mark_safely(mark_failed, row, owner, f"ConfigError: {exc}")
    except EmbeddingClientError as exc:
        stage = "client"
        demo_warning("❌ API embedding từ chối yêu cầu")
        await _mark_safely(mark_failed, row, owner, f"ClientError: {exc}")
    except FileNotFoundError as exc:
        stage = "collect"
        await _mark_safely(mark_failed, row, owner, f"SourceMissing: {exc}")
    except OSError as exc:
        stage = "collect"
        await _mark_safely(
            mark_retry, row, owner, settings.EMBEDDING_RETRY_BASE_SECONDS,
            f"OSError: {exc}", True,
        )
    except LeaseLost:
        log.warning("event=lease_lost run=%s owner=%s", row["id"], owner)
    except (EmbeddingTransientError, EmbeddingResponseError) as exc:
        stage = "embedding"
        decision = retry_decision(
            getattr(exc, "response", None),
            attempt=row["attempts"] + 1,
            base=settings.EMBEDDING_RETRY_BASE_SECONDS,
            rate_limit_fallback=settings.EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS,
            cap=settings.EMBEDDING_RETRY_MAX_SECONDS,
            jitter=settings.EMBEDDING_RETRY_JITTER,
        )
        demo_warning(f"⚠️ Embedding gặp lỗi tạm thời — thử lại sau khoảng {_format_wait(decision.seconds)}")
        await _mark_safely(mark_retry, row, owner, decision.seconds, f"{type(exc).__name__}: {exc}")
    except Exception as exc:
        decision = retry_decision(
            getattr(exc, "response", None),
            attempt=row["attempts"] + 1,
            base=settings.EMBEDDING_RETRY_BASE_SECONDS,
            rate_limit_fallback=settings.EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS,
            cap=settings.EMBEDDING_RETRY_MAX_SECONDS,
            jitter=settings.EMBEDDING_RETRY_JITTER,
        )
        log.warning(
            "run=%s document_id=%s stage=%s outcome=retry error=%s wait=%.1f elapsed_s=%.3f",
            row["id"], row["document_id"], stage, type(exc).__name__,
            decision.seconds, time.monotonic() - started,
        )
        await _mark_safely(mark_retry, row, owner, decision.seconds, f"{type(exc).__name__}: {exc}")
    return True


async def run(once, document_id=None):
    await schedule_model_change(document_id)
    recovered = await recover_stale_leases()
    log.info("event=worker_started document_id=%s once=%s recovered=%s", document_id, once, recovered)
    last_recovery = time.monotonic()
    last_idle_log = 0.0
    while True:
        if not await step(document_id):
            if once:
                log.info("event=no_available_work document_id=%s", document_id)
                return
            if time.monotonic() - last_idle_log >= 60:
                log.info("event=worker_idle document_id=%s", document_id)
                last_idle_log = time.monotonic()
            await asyncio.sleep(2)
        if time.monotonic() - last_recovery >= 60:
            await recover_stale_leases()
            last_recovery = time.monotonic()


if __name__ == "__main__":
    demo_mode = os.getenv("DEMO_MODE", "false").lower() in {"1", "true", "yes", "on"}
    logging.basicConfig(
        level=logging.CRITICAL if demo_mode else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Drain currently available work")
    parser.add_argument("--document-id", type=int, help="Only process this document; respects locks and retry delay")
    args = parser.parse_args()
    asyncio.run(run(args.once, args.document_id))

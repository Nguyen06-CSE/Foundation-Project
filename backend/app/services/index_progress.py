"""Public processing state for a document index run.

Every value is derived from durable run/chunk columns. Nothing here invents a
percentage, an ETA or a heartbeat, and provider error text never leaves the
server: only the machine code the worker wrote before ``:`` is mapped.
"""
from sqlalchemy import text

from app.core.config import settings

# The worker stores "<Code>: <detail>" in last_error. The detail can contain
# provider messages, so only the code is translated for clients.
_REASON = {
    "QuotaWait": "local_quota",
    "RateLimited": "provider_quota",
    "SourceMissing": "missing_source",
    "ConfigError": "invalid_config",
    "ConfigRequired": "input_limit",
    "ClientError": "rejected_request",
    "PublishConflict": "publish_conflict",
    "LeaseRecoveryExceeded": "retry_exhausted",
    "CoverageIncomplete": "transient_error",
    "OSError": "transient_error",
    "EmbeddingTransientError": "transient_error",
    "EmbeddingResponseError": "transient_error",
    "EmbeddingLimiterUnavailable": "transient_error",
}

# An open run wins over a terminal one: a reindex must not be hidden behind
# the vector set that is still being served. Among terminal runs the newest
# one wins, so a failed reindex is visible instead of falling back to an old
# active/ready run.
CURRENT_RUN_ORDER = "(r.status IN ('pending','retry','processing')) DESC, r.id DESC"

_CURRENT_RUNS = f"""
    SELECT DISTINCT ON (r.document_id)
           r.document_id, r.id AS run_id, r.status, r.last_error,
           r.next_attempt, r.heartbeat_at, r.progress_at,
           CASE WHEN :uid IS NULL THEN false
                WHEN d.workspace_id IS NULL THEN d.owner_id=:uid
                ELSE (w.owner_id=:uid OR m.permission_level='full') END AS can_write,
           (r.heartbeat_at IS NOT NULL
            AND r.heartbeat_at < now()-make_interval(secs=>:stale)) AS heartbeat_stale,
           now() AS server_time
    FROM document_index_runs r
    JOIN documents d ON d.id=r.document_id AND d.checksum=r.checksum
    LEFT JOIN workspaces w ON w.id=d.workspace_id
    LEFT JOIN workspace_members m ON m.workspace_id=w.id AND m.user_id=:uid
    WHERE r.document_id = ANY(:ids)
    ORDER BY r.document_id,
             {CURRENT_RUN_ORDER}
"""

_COUNTS = """
    SELECT run_id, count(*) AS total, count(embedding) AS stored
    FROM document_chunks WHERE run_id = ANY(:ids) GROUP BY run_id
"""


def reason_code(last_error) -> str | None:
    if not last_error:
        return None
    code = str(last_error).split(":", 1)[0].strip()
    return _REASON.get(code, "unexpected_error")


def public_state(status: str | None) -> str | None:
    """Map a run status to the six states the UI can act on."""
    if status in ("pending", "queued"):
        return "queued"
    if status == "processing":
        return "running"
    if status == "retry":
        return "waiting"
    if status in ("failed", "error"):
        return "failed"
    if status == "ready":
        return "ready"
    if status == "empty":
        return "empty"
    return None


_LEGACY_STATUS = {
    "queued": "pending",
    "running": "pending",
    "waiting": "retry",
    "failed": "failed",
    "ready": "ready",
    "empty": "empty",
}


def legacy_status(state: str | None) -> str | None:
    """The pre-existing ``index_status`` value for clients that only read it."""
    return _LEGACY_STATUS.get(state)


def public_stage(status: str | None, total: int, stored: int) -> str | None:
    if status in (None, "pending", "queued", "ready", "empty"):
        return None
    if total == 0:
        return "collecting"
    return "embedding" if stored < total else "publishing"


def describe(run, total: int = 0, stored: int = 0) -> dict | None:
    """Build the public ``processing`` object, or None when no run describes it."""
    current = public_state(run["status"]) if run else None
    if current is None:
        return None
    total, stored = int(total or 0), int(stored or 0)
    return {
        "run_id": run["run_id"],
        "state": current,
        "stage": public_stage(run["status"], total, stored),
        "chunks_total": total,
        "vectors_stored": stored,
        # Token-budget splitting makes the batch count unknowable before the
        # run ends; a guessed number would be worse than none.
        "batch_current": None,
        "batches_total": None,
        "reason_code": reason_code(run["last_error"])
        if current in ("waiting", "failed")
        else None,
        "retry_at": run["next_attempt"] if current == "waiting" else None,
        "server_time": run["server_time"],
        "heartbeat_at": run["heartbeat_at"],
        "heartbeat_stale": bool(run["heartbeat_stale"]) and current == "running",
        "last_progress_at": run["progress_at"],
        "can_retry": bool(run["can_write"]) and current == "failed",
    }


async def for_documents(db, document_ids, uid=None) -> dict[int, dict]:
    """Processing objects for a page of documents, in two queries."""
    ids = [int(value) for value in document_ids]
    if not ids:
        return {}
    runs = {
        int(row["document_id"]): row
        for row in (
            await db.execute(
                text(_CURRENT_RUNS),
                {"ids": ids, "uid": uid, "stale": settings.INDEX_LEASE_SECONDS * 2},
            )
        ).mappings()
    }
    if not runs:
        return {}
    counts = {
        int(row["run_id"]): row
        for row in (
            await db.execute(text(_COUNTS), {"ids": [int(run["run_id"]) for run in runs.values()]})
        ).mappings()
    }
    result = {}
    for document_id, run in runs.items():
        count = counts.get(int(run["run_id"]))
        info = describe(run, count["total"] if count else 0, count["stored"] if count else 0)
        if info:
            result[document_id] = info
    return result

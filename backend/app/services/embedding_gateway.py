"""Single entry point for every Gemini embedding request.

Both the index worker and search-time retrieval come through here, so the DB
quota limiter and the query cache are shared across processes.  Quota is
reserved before the HTTP call and released only by a provider 429.
"""

import asyncio
import hashlib
import json
import logging
import random
from time import monotonic

from sqlalchemy import text

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.services import embedding_service
from app.services.embedding_errors import (
    EmbeddingError,
    EmbeddingLimiterUnavailable,
    EmbeddingRateLimited,
    EmbeddingQuotaWait,
)
from app.services.embedding_rate_limit import (
    QuotaLimiter,
    estimate_tokens,
    quota_scope,
)

log = logging.getLogger(__name__)

limiter = QuotaLimiter()


def query_hash(model_key: str, exact_provider_input: str) -> str:
    """Hash the exact string sent to the provider."""
    return hashlib.sha256(f"{model_key}\n{exact_provider_input}".encode("utf-8")).hexdigest()


async def get_cached(query_key: str, model_key: str) -> list[float] | None:
    try:
        async with AsyncSessionLocal.begin() as db:
            raw = await db.scalar(
                text(
                    """SELECT embedding FROM embedding_query_cache
                       WHERE query_hash=:key AND model_key=:model
                         AND created_at >= now() - make_interval(secs=>:ttl)"""
                ),
                {"key": query_key, "model": model_key,
                 "ttl": int(getattr(settings, "EMBEDDING_QUERY_CACHE_TTL_SECONDS", 604800))},
            )
        if raw is None:
            return None
        if isinstance(raw, str):
            return json.loads(raw)
        return list(raw)
    except Exception as exc:
        log.warning("event=query_cache_error stage=get error=%s", type(exc).__name__)
        return None


async def put_cached(query_key: str, model_key: str, vector: list[float]) -> None:
    ttl = int(getattr(settings, "EMBEDDING_QUERY_CACHE_TTL_SECONDS", 604800))
    try:
        async with AsyncSessionLocal.begin() as db:
            await db.execute(
                text(
                    """
                    INSERT INTO embedding_query_cache(query_hash,model_key,embedding,created_at)
                    VALUES(:key,:model,CAST(:embedding AS vector),now())
                    ON CONFLICT (query_hash,model_key) DO UPDATE
                    SET embedding=EXCLUDED.embedding, created_at=EXCLUDED.created_at
                    """
                ),
                {
                    "key": query_key,
                    "model": model_key,
                    "embedding": json.dumps(vector),
                },
            )
            if ttl > 0 and random.random() < 0.01:
                await db.execute(
                    text(
                        """DELETE FROM embedding_query_cache
                           WHERE created_at < now() - make_interval(secs=>:ttl)"""
                    ),
                    {"ttl": ttl},
                )
    except Exception as exc:
        log.warning("event=query_cache_error stage=put error=%s", type(exc).__name__)


def _scope() -> str:
    return quota_scope(settings.GEMINI_PROJECT_ID, settings.EMBEDDING_MODEL)


async def _reserve(scope: str, tokens: int, caller: str, deadline: float) -> None:
    """Wait (within a total deadline) until quota has actually been reserved."""
    budget = max(0.0, deadline - monotonic())
    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise EmbeddingQuotaWait(budget)
        try:
            wait = await limiter.acquire(
                scope=scope, tokens=tokens, caller=caller, max_wait=remaining
            )
        except EmbeddingError:
            raise
        except Exception as exc:
            raise EmbeddingLimiterUnavailable(f"{type(exc).__name__}: {exc}") from exc
        if wait == 0:
            return
        await asyncio.sleep(min(wait, remaining))


async def _penalize(scope: str, exc: EmbeddingRateLimited) -> None:
    try:
        await limiter.penalize(scope=scope, seconds=exc.seconds, reason=exc.scope)
    except Exception as db_exc:
        log.warning("event=quota_penalize_error error=%s", type(db_exc).__name__)


async def embed_for_worker(
    texts: list[str], *, run_id: int, batch_no: int
) -> list[list[float]]:
    if not texts:
        return []
    tokens = estimate_tokens(texts)
    scope = _scope()
    deadline = monotonic() + float(settings.EMBEDDING_INLINE_WAIT_SECONDS)
    await _reserve(scope, tokens, "worker", deadline)
    try:
        vectors = await embedding_service.embed(texts)
    except EmbeddingRateLimited as exc:
        await _penalize(scope, exc)
        log.warning(
            "event=embedding_request caller=worker run=%s batch=%s chunks=%s "
            "est_tokens=%s http_status=429 quota_id=%s wait_s=%.1f outcome=rate_limited",
            run_id, batch_no, len(texts), tokens, exc.quota_id, exc.seconds,
        )
        raise
    log.info(
        "event=embedding_request caller=worker run=%s batch=%s chunks=%s "
        "est_tokens=%s http_status=200 outcome=ok",
        run_id, batch_no, len(texts), tokens,
    )
    return vectors


async def embed_for_search(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = embedding_service.model_key()
    use_cache = len(texts) == 1 and bool(model)
    query_key = query_hash(model, texts[0]) if use_cache else ""
    if use_cache:
        cached = await get_cached(query_key, model)
        if cached is not None:
            log.info("event=embedding_request caller=search cache=hit outcome=ok")
            return [cached]

    tokens = estimate_tokens(texts)
    scope = _scope()
    deadline = monotonic() + float(settings.EMBEDDING_SEARCH_MAX_WAIT_SECONDS)
    await _reserve(scope, tokens, "search", deadline)
    try:
        vectors = await embedding_service.embed(texts)
    except EmbeddingRateLimited as exc:
        await _penalize(scope, exc)
        log.warning(
            "event=embedding_request caller=search cache=miss est_tokens=%s "
            "http_status=429 wait_s=%.1f outcome=rate_limited",
            tokens, exc.seconds,
        )
        raise
    log.info(
        "event=embedding_request caller=search cache=%s est_tokens=%s http_status=200 outcome=ok",
        "miss" if use_cache else "none", tokens,
    )
    if use_cache and vectors:
        await put_cached(query_key, model, vectors[0])
    return vectors

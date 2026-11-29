"""OpenAI-compatible embedding transport shared by worker and retrieval.

One HTTP call per ``embed()`` invocation.  Retry policy lives in the worker /
gateway, which need the typed error to decide whether to wait for quota or to
mark a document as permanently failed.
"""

import logging
import math

import httpx

from app.core.config import settings
from app.services.embedding_errors import (
    EmbeddingClientError,
    EmbeddingConfigurationError,
    EmbeddingRateLimited,
    EmbeddingResponseError,
    EmbeddingTransientError,
)
from app.services.embedding_rate_limit import retry_decision

log = logging.getLogger(__name__)


def model_key() -> str:
    if not settings.EMBEDDING_MODEL or not settings.EMBEDDING_BASE_URL or settings.EMBEDDING_DIMENSIONS < 1:
        return ""
    return f"{settings.EMBEDDING_BASE_URL.rstrip('/')}|{settings.EMBEDDING_MODEL}|{settings.EMBEDDING_DIMENSIONS}"


async def embed(texts: list[str], *, api_key: str | None = None) -> list[list[float]]:
    if not texts:
        return []
    if not model_key():
        raise EmbeddingConfigurationError("Chưa cấu hình API embedding và số chiều")
    key = settings.EMBEDDING_API_KEY if api_key is None else api_key
    headers = {}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    timeout = getattr(settings, "EMBEDDING_TIMEOUT_SECONDS", 45)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                settings.EMBEDDING_BASE_URL.rstrip("/") + "/embeddings",
                headers=headers,
                json={"model": settings.EMBEDDING_MODEL, "input": texts},
            )
    except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError, httpx.NetworkError) as exc:
        raise EmbeddingTransientError(message=f"{type(exc).__name__}: {exc}") from exc

    status = response.status_code
    if status >= 400:
        retry_after = response.headers.get("Retry-After")
        log.warning(
            "event=embedding_http_error status=%s retry_after=%s body=%s",
            status,
            retry_after,
            getattr(response, "text", "")[:300],
        )
        if status == 429:
            decision = retry_decision(
                response,
                attempt=0,
                base=getattr(settings, "EMBEDDING_RETRY_BASE_SECONDS", 5),
                rate_limit_fallback=getattr(settings, "EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS", 60),
                cap=getattr(settings, "EMBEDDING_RETRY_MAX_SECONDS", 900),
                jitter=getattr(settings, "EMBEDDING_RETRY_JITTER", 0.2),
            )
            log.info(
                "event=retry_decision http_status=429 source=%s scope=%s quota_id=%s wait_s=%.1f",
                decision.source, decision.scope, decision.quota_id, decision.seconds,
            )
            raise EmbeddingRateLimited(
                seconds=decision.seconds,
                scope=decision.scope,
                quota_id=decision.quota_id,
                raw=decision.raw,
            )
        if status in {500, 502, 503, 504}:
            raise EmbeddingTransientError(status=status, message=getattr(response, "text", "")[:300])
        raise EmbeddingClientError(status=status, body=getattr(response, "text", "")[:300])

    try:
        rows = response.json()["data"]
    except (ValueError, KeyError, TypeError) as exc:
        raise EmbeddingResponseError("API trả response không hợp lệ") from exc
    if rows and all("index" in row for row in rows):
        rows = sorted(rows, key=lambda item: item["index"])
    if len(rows) != len(texts):
        raise EmbeddingResponseError("API trả sai số lượng embedding")
    try:
        vectors = [row["embedding"] for row in rows]
        if any(
            len(v) != settings.EMBEDDING_DIMENSIONS
            or not all(math.isfinite(n) for n in v)
            or not any(v)
            for v in vectors
        ):
            raise EmbeddingResponseError("Vector embedding không hợp lệ")
    except (KeyError, TypeError) as exc:
        raise EmbeddingResponseError("Vector embedding không hợp lệ") from exc
    return vectors

"""Retry-After parsing and shared RPM/TPM/RPD quota limiting.

Nothing in here hardcodes a provider quota.  ``0`` means "no client-side
limit"; a 429 is still parsed and handled by the caller.  RPD resets at
Pacific midnight (Google's rule), which is calculated with ``zoneinfo`` so
PST/PDT is handled correctly.
"""

from __future__ import annotations

import logging
import math
import random
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import text

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.services.embedding_errors import (
    EmbeddingConfigurationError,
    EmbeddingQuotaWait,
    EmbeddingRequestTooLarge,
)

log = logging.getLogger(__name__)

PACIFIC = ZoneInfo("America/Los_Angeles")

_RETRY_DELAY = re.compile(r"^([0-9]+(?:\.[0-9]+)?)s$")
_NUMERIC_RETRY_AFTER = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")


@dataclass(frozen=True)
class RetryDecision:
    seconds: float
    source: str  # header-seconds | header-date | body-retryDelay | fallback | day-reset | exponential
    scope: str  # minute | day | unknown
    quota_id: str | None = None
    raw: str | None = None


def _aware(now: datetime | None) -> datetime:
    value = now or datetime.now(UTC)
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    """Return seconds to wait from a Retry-After header, or None if unusable."""
    if value is None:
        return None
    value = str(value).strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        pass
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if moment is None:
        return None
    return max(0.0, (moment - _aware(now)).total_seconds())


def _details(payload: dict | None) -> list:
    if not isinstance(payload, dict):
        return []
    error = payload.get("error")
    details = error.get("details") if isinstance(error, dict) else None
    if not isinstance(details, list):
        details = payload.get("details")
    return details if isinstance(details, list) else []


def parse_retry_delay_from_body(payload: dict | None) -> float | None:
    """Read Google's ``RetryInfo.retryDelay`` (e.g. ``"37s"``)."""
    for detail in _details(payload):
        if not isinstance(detail, dict):
            continue
        raw = detail.get("retryDelay")
        if isinstance(raw, str):
            match = _RETRY_DELAY.fullmatch(raw.strip())
            if match:
                return float(match.group(1))
    return None


def parse_quota_scope(payload: dict | None) -> tuple[str, str | None]:
    """Return ``(scope, quota_id)`` from a Google ``QuotaFailure`` body."""
    quota_id = None
    for detail in _details(payload):
        if not isinstance(detail, dict):
            continue
        if isinstance(detail.get("quotaId"), str):
            quota_id = detail["quotaId"]
        for violation in detail.get("violations") or []:
            if isinstance(violation, dict) and isinstance(violation.get("quotaId"), str):
                quota_id = violation["quotaId"]
        if quota_id:
            break
    if not quota_id:
        return "unknown", None
    if "PerDay" in quota_id:
        return "day", quota_id
    if "PerMinute" in quota_id:
        return "minute", quota_id
    return "unknown", quota_id


def _safe_json(response: httpx.Response | None) -> dict | None:
    if response is None:
        return None
    try:
        payload = response.json()
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def seconds_until_pacific_midnight(now: datetime | None = None) -> float:
    """Seconds until the next midnight in America/Los_Angeles."""
    local = _aware(now).astimezone(PACIFIC)
    next_midnight = (local + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return max(1.0, (next_midnight.astimezone(UTC) - local.astimezone(UTC)).total_seconds())


def retry_decision(
    response: httpx.Response | None,
    *,
    attempt: int,
    now: datetime | None = None,
    base: float = 5.0,
    rate_limit_fallback: float = 60.0,
    cap: float = 900.0,
    jitter: float = 0.2,
) -> RetryDecision:
    """Pick a wait time: server header/body first, fallback only when absent.

    Server-provided deadlines are never shortened by ``cap``; jitter is only
    added (never subtracted).  ``cap`` applies to the exponential transient
    fallback only.
    """
    current = _aware(now)
    status = getattr(response, "status_code", None) if response is not None else None
    if status != 429:
        seconds = min(cap, base * float(2 ** max(0, min(attempt, 12))))
        seconds += random.uniform(0.0, max(0.0, jitter) * seconds)
        return RetryDecision(max(1.0, seconds), "exponential", "unknown")

    headers = getattr(response, "headers", None) or {}
    raw_header = headers.get("Retry-After") if hasattr(headers, "get") else None
    header_seconds = parse_retry_after(raw_header, now=current)
    payload = _safe_json(response)
    body_seconds = parse_retry_delay_from_body(payload)
    scope, quota_id = parse_quota_scope(payload)

    if scope == "day":
        seconds = seconds_until_pacific_midnight(current)
        source = "day-reset"
        raw = str(raw_header)[:300] if raw_header else None
    elif header_seconds is not None:
        seconds = header_seconds
        source = "header-seconds" if raw_header and _NUMERIC_RETRY_AFTER.fullmatch(str(raw_header).strip()) else "header-date"
        raw = str(raw_header)[:300]
    elif body_seconds is not None:
        seconds = body_seconds
        source = "body-retryDelay"
        raw = str(body_seconds)[:300]
    else:
        seconds = float(rate_limit_fallback)
        source = "fallback"
        raw = None

    seconds = max(1.0, seconds + random.uniform(0.0, max(0.0, jitter)))
    return RetryDecision(seconds, source, scope, quota_id, raw)


def estimate_tokens(texts: list[str]) -> int:
    """Conservative token estimate (Vietnamese text is denser than 4 chars/token)."""
    return sum(max(1, math.ceil(len(text) / 2.5)) for text in texts)


def quota_scope(project_id: str | None, model: str) -> str:
    """Scope the shared limiter by project + model; never by URL or API key.

    With proactive limits enabled, an explicit project ID is required so the
    shared scope cannot silently merge unrelated projects.
    """
    if not model or not model.strip():
        raise EmbeddingConfigurationError("EMBEDDING_MODEL bắt buộc")
    project = (project_id or "").strip()
    if not project:
        limits_enabled = bool(
            settings.EMBEDDING_RPM_LIMIT
            or settings.EMBEDDING_TPM_LIMIT
            or settings.EMBEDDING_RPD_LIMIT
        )
        if limits_enabled:
            raise EmbeddingConfigurationError("GEMINI_PROJECT_ID bắt buộc khi bật quota limiter")
        project = "default"
    return f"{project}|{model}"


class QuotaLimiter:
    """DB-backed token bucket shared by the worker and the API process."""

    def __init__(self, session_factory=None, now_fn=None):
        self._sessions = session_factory or AsyncSessionLocal
        self._now_fn = now_fn or (lambda: datetime.now(UTC))

    def _now(self) -> datetime:
        return _aware(self._now_fn())

    @staticmethod
    def _enabled() -> bool:
        return bool(
            settings.EMBEDDING_RPM_LIMIT
            or settings.EMBEDDING_TPM_LIMIT
            or settings.EMBEDDING_RPD_LIMIT
        )

    async def acquire(
        self,
        *,
        scope: str,
        tokens: int,
        caller: str,
        max_wait: float = 0.0,
    ) -> float:
        """Reserve one request and ``tokens`` input tokens.

        Returns ``0.0`` only after quota has been deducted.  A positive value
        is the time the caller must wait before retrying; if it exceeds
        ``max_wait``, ``EmbeddingQuotaWait`` is raised instead.
        """
        tokens = max(1, int(tokens))
        now = self._now()
        factor = float(settings.EMBEDDING_QUOTA_SAFETY_FACTOR)
        rpm = float(settings.EMBEDDING_RPM_LIMIT) * factor
        tpm = float(settings.EMBEDDING_TPM_LIMIT) * factor
        rpd = int(settings.EMBEDDING_RPD_LIMIT)
        request_capacity = float(settings.EMBEDDING_REQUEST_BURST)
        token_capacity = tpm
        if tpm and tokens > token_capacity:
            raise EmbeddingRequestTooLarge(
                f"tokens={tokens} > client TPM bucket capacity={token_capacity:.0f}"
            )

        today: date = now.astimezone(PACIFIC).date()
        async with self._sessions.begin() as db:
            await db.execute(
                text(
                    """INSERT INTO embedding_quota_windows(scope, request_tokens, token_tokens)
                       VALUES(:scope, :request_tokens, :token_tokens) ON CONFLICT DO NOTHING"""
                ),
                {
                    "scope": scope,
                    "request_tokens": request_capacity if rpm else 0.0,
                    "token_tokens": token_capacity if tpm else 0.0,
                },
            )
            row = (
                await db.execute(
                    text(
                        """SELECT request_tokens, request_refilled_at,
                                  token_tokens, token_refilled_at,
                                  day, day_requests, blocked_until
                           FROM embedding_quota_windows WHERE scope=:scope FOR UPDATE"""
                    ),
                    {"scope": scope},
                )
            ).mappings().one()

            request_tokens = float(row["request_tokens"])
            token_tokens = float(row["token_tokens"])
            if rpm:
                elapsed = max(0.0, (now - row["request_refilled_at"]).total_seconds())
                request_tokens = min(request_capacity, request_tokens + elapsed * rpm / 60.0)
            else:
                request_tokens = request_capacity
            if tpm:
                elapsed = max(0.0, (now - row["token_refilled_at"]).total_seconds())
                token_tokens = min(token_capacity, token_tokens + elapsed * tpm / 60.0)
            else:
                token_tokens = token_capacity

            day = row["day"]
            day_requests = int(row["day_requests"])
            if day != today:
                day, day_requests = today, 0

            wait = 0.0
            blocked_until = row["blocked_until"]
            if blocked_until is not None and blocked_until > now:
                wait = max(wait, (blocked_until - now).total_seconds())
            if rpd and day_requests >= rpd:
                wait = max(wait, seconds_until_pacific_midnight(now))
            if rpm and request_tokens < 1.0:
                wait = max(wait, (1.0 - request_tokens) / (rpm / 60.0))
            if tpm and token_tokens < tokens:
                wait = max(wait, (tokens - token_tokens) / (tpm / 60.0))

            await db.execute(
                text(
                    """UPDATE embedding_quota_windows
                       SET request_tokens=:request_tokens, request_refilled_at=:now,
                           token_tokens=:token_tokens, token_refilled_at=:now,
                           day=:day, day_requests=:day_requests, updated_at=:now
                       WHERE scope=:scope"""
                ),
                {
                    "scope": scope,
                    "request_tokens": request_tokens,
                    "token_tokens": token_tokens,
                    "now": now,
                    "day": day,
                    "day_requests": day_requests,
                },
            )

            if wait > 0:
                if wait > max_wait:
                    raise EmbeddingQuotaWait(wait)
                return wait

            if rpm:
                request_tokens -= 1.0
            if tpm:
                token_tokens -= tokens
            day_requests += 1
            await db.execute(
                text(
                    """UPDATE embedding_quota_windows
                       SET request_tokens=:request_tokens, token_tokens=:token_tokens,
                           day_requests=:day_requests, updated_at=:now
                       WHERE scope=:scope"""
                ),
                {
                    "scope": scope,
                    "request_tokens": request_tokens,
                    "token_tokens": token_tokens,
                    "day_requests": day_requests,
                    "now": now,
                },
            )
        return 0.0

    async def penalize(self, *, scope: str, seconds: float, reason: str) -> None:
        """Block all requests for ``scope`` until the cooldown ends."""
        if seconds <= 0:
            return
        now = self._now()
        until = now + timedelta(seconds=seconds)
        if reason == "day":
            until = max(until, now + timedelta(seconds=seconds_until_pacific_midnight(now)))
        async with self._sessions.begin() as db:
            await db.execute(
                text("INSERT INTO embedding_quota_windows(scope) VALUES(:scope) ON CONFLICT DO NOTHING"),
                {"scope": scope},
            )
            await db.execute(
                text(
                    """UPDATE embedding_quota_windows SET
                         blocked_until = CASE WHEN blocked_until IS NULL OR blocked_until < :until
                                              THEN :until ELSE blocked_until END,
                         updated_at=:now
                       WHERE scope=:scope"""
                ),
                {"scope": scope, "until": until, "now": now},
            )

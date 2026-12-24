"""Tests for Retry-After parsing and the shared DB quota limiter."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from app.services import embedding_rate_limit as rl
from app.services.embedding_errors import EmbeddingQuotaWait, EmbeddingRequestTooLarge


def _response(status=429, headers=None, body=None):
    class Response:
        def __init__(self):
            self.status_code = status
            self.headers = headers or {}
            self.body = body

        def json(self):
            return self.body if self.body is not None else {}

    return Response()


class FakeResult:
    def __init__(self, rows=None):
        self.rows = rows or []

    def mappings(self):
        return self

    def one(self):
        return self.rows[0]

    def first(self):
        return self.rows[0] if self.rows else None


class FakeDB:
    def __init__(self, row):
        self.row = row

    async def execute(self, statement, params=None):
        sql = " ".join(str(statement).split())
        if sql.startswith("INSERT INTO embedding_quota_windows"):
            return FakeResult()
        if sql.startswith("SELECT request_tokens"):
            return FakeResult([dict(self.row)])
        if sql.startswith("SELECT id FROM embedding_quota_windows"):
            return FakeResult([])
        if sql.startswith("UPDATE embedding_quota_windows"):
            for key in ("request_tokens", "token_tokens", "day", "day_requests", "blocked_until"):
                if key in params and params[key] is not None:
                    self.row[key] = params[key]
            if "blocked_until = CASE" in sql:
                self.row["blocked_until"] = params["until"]
            return FakeResult()
        return FakeResult()


class FakeBegin:
    def __init__(self, db):
        self.db = db

    async def __aenter__(self):
        return self.db

    async def __aexit__(self, *exc):
        return False


class FakeSessions:
    def __init__(self, row):
        self.db = FakeDB(row)

    def begin(self):
        return FakeBegin(self.db)


def _row(now, *, request_tokens=0.0, token_tokens=0.0, day=None, day_requests=0):
    return {
        "request_tokens": request_tokens,
        "request_refilled_at": now,
        "token_tokens": token_tokens,
        "token_refilled_at": now,
        "day": day or now.astimezone(rl.PACIFIC).date(),
        "day_requests": day_requests,
        "blocked_until": None,
    }


def _configure(monkeypatch, *, rpm=0, tpm=0, rpd=0, burst=5, factor=0.85):
    for key, value in (
        ("EMBEDDING_RPM_LIMIT", rpm),
        ("EMBEDDING_TPM_LIMIT", tpm),
        ("EMBEDDING_RPD_LIMIT", rpd),
        ("EMBEDDING_REQUEST_BURST", burst),
        ("EMBEDDING_QUOTA_SAFETY_FACTOR", factor),
    ):
        monkeypatch.setattr(rl.settings, key, value, raising=False)


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("value,expected", [("60", 60.0), (" 37.5 ", 37.5), ("0", 0.0)])
def test_parse_retry_after_number(value, expected):
    assert rl.parse_retry_after(value) == expected


def test_parse_retry_after_http_date_future_and_past():
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    assert rl.parse_retry_after("Sun, 29 Nov 2026 10:01:00 GMT", now=now) == 60.0
    assert rl.parse_retry_after("Sun, 29 Nov 2026 09:59:00 GMT", now=now) == 0.0


@pytest.mark.parametrize("value", [None, "", "not-a-date", "abc s"])
def test_parse_retry_after_invalid_returns_none(value):
    assert rl.parse_retry_after(value) is None


def test_parse_google_retry_delay():
    payload = {"error": {"details": [{"retryDelay": "37s"}]}}
    assert rl.parse_retry_delay_from_body(payload) == 37.0
    assert rl.parse_retry_delay_from_body({"error": {"details": [{"retryDelay": "37"}]}}) is None


@pytest.mark.parametrize(
    "quota_id,scope",
    [
        ("x/PerDay", "day"),
        ("x/PerMinutePerProject", "minute"),
        ("x/Unknown", "unknown"),
    ],
)
def test_parse_quota_scope(quota_id, scope):
    payload = {"error": {"details": [{"violations": [{"quotaId": quota_id}]}]}}
    assert rl.parse_quota_scope(payload) == (scope, quota_id)


def test_retry_decision_prefers_header_over_body():
    response = _response(headers={"Retry-After": "60"}, body={"error": {"details": [{"retryDelay": "5s"}]}})
    decision = rl.retry_decision(response, attempt=0, jitter=0)
    assert decision.seconds == 60.0
    assert decision.source == "header-seconds"


def test_retry_decision_uses_body_when_header_missing():
    response = _response(body={"error": {"details": [{"retryDelay": "37s"}]}})
    decision = rl.retry_decision(response, attempt=0, jitter=0)
    assert decision.seconds == 37.0
    assert decision.source == "body-retryDelay"


def test_retry_decision_day_scope_respects_provider_retry_after():
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    response = _response(headers={"Retry-After": "60"}, body={
        "error": {"details": [{"violations": [{"quotaId": "x/PerDay"}]}]}
    })
    decision = rl.retry_decision(response, attempt=0, now=now, jitter=0)
    assert decision.source == "header-seconds"
    assert decision.seconds == 60


def test_retry_decision_day_scope_uses_body_retry_delay():
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    response = _response(body={"error": {"details": [
        {"retryDelay": "37s"},
        {"violations": [{"quotaId": "x/PerDay"}]},
    ]}})
    decision = rl.retry_decision(response, attempt=0, now=now, jitter=0)
    assert decision.source == "body-retryDelay"
    assert decision.seconds == 37


def test_retry_decision_day_scope_falls_back_to_pacific_midnight():
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    response = _response(body={
        "error": {"details": [{"violations": [{"quotaId": "x/PerDay"}]}]}
    })
    decision = rl.retry_decision(response, attempt=0, now=now, jitter=0)
    assert decision.source == "day-reset"
    assert decision.seconds >= rl.seconds_until_pacific_midnight(now)


def test_retry_decision_fallback_has_jitter_and_cap():
    response = _response()
    decision = rl.retry_decision(response, attempt=0, jitter=0.2)
    assert 60.0 <= decision.seconds <= 60.2
    transient = rl.retry_decision(_response(status=503), attempt=12, base=5, cap=900, jitter=0)
    assert transient.seconds == 900.0


def test_seconds_until_pacific_midnight_handles_dst():
    # November 1 2026 is the DST fallback date in America/Los_Angeles.
    before = datetime(2026, 11, 1, 8, 30, tzinfo=UTC)
    after = datetime(2026, 11, 1, 9, 30, tzinfo=UTC)
    first = rl.seconds_until_pacific_midnight(before)
    second = rl.seconds_until_pacific_midnight(after)
    # The UTC duration is 23.5h before midnight before the fallback and 22.5h after it.
    assert first == 84600.0
    assert second == 81000.0
    assert before.astimezone(rl.PACIFIC).tzname() != after.astimezone(rl.PACIFIC).tzname()


def test_seconds_until_pacific_midnight_accepts_naive_now():
    naive = datetime(2026, 11, 29, 10, 0)
    aware = naive.replace(tzinfo=UTC)
    assert rl.seconds_until_pacific_midnight(naive) == rl.seconds_until_pacific_midnight(aware)


def test_estimate_tokens_is_conservative():
    assert rl.estimate_tokens(["12345"]) == 2
    assert rl.estimate_tokens([]) == 0


def test_quota_scope_never_uses_url_or_key(monkeypatch):
    _configure(monkeypatch, rpm=0, tpm=0, rpd=0)
    monkeypatch.setattr(rl.settings, "EMBEDDING_BASE_URL", "https://secret.example/v1/", raising=False)
    assert rl.quota_scope("project-a", "gemini-embedding-001") == "project-a|gemini-embedding-001"
    assert rl.quota_scope("", "gemini-embedding-001") == "default|gemini-embedding-001"


def test_quota_scope_requires_project_when_limits_enabled(monkeypatch):
    _configure(monkeypatch, rpm=1)
    with pytest.raises(rl.EmbeddingConfigurationError):
        rl.quota_scope("", "gemini-embedding-001")


# ---------------------------------------------------------------------------
# QuotaLimiter
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_limiter_disabled_when_limits_zero(monkeypatch):
    _configure(monkeypatch)
    limiter = rl.QuotaLimiter(session_factory=FakeSessions(_row(datetime.now(UTC))), now_fn=lambda: datetime.now(UTC))
    assert await limiter.acquire(scope="s", tokens=10, caller="worker", max_wait=0) == 0.0


@pytest.mark.asyncio
async def test_disabled_proactive_limits_still_persist_provider_cooldown(monkeypatch):
    _configure(monkeypatch)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now, request_tokens=0.0)
    limiter = rl.QuotaLimiter(session_factory=FakeSessions(row), now_fn=lambda: now)
    await limiter.penalize(scope="s", seconds=60, reason="minute")
    with pytest.raises(rl.EmbeddingQuotaWait):
        await limiter.acquire(scope="s", tokens=1, caller="worker", max_wait=0)


@pytest.mark.asyncio
async def test_refill_request_tokens(monkeypatch):
    _configure(monkeypatch, rpm=60, burst=5)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now - timedelta(seconds=10), request_tokens=0.0)
    sessions = FakeSessions(row)
    limiter = rl.QuotaLimiter(session_factory=sessions, now_fn=lambda: now)

    assert await limiter.acquire(scope="s", tokens=1, caller="worker", max_wait=10) == 0.0
    assert row["request_tokens"] == pytest.approx(4.0)


@pytest.mark.asyncio
async def test_wait_when_rpm_exceeded(monkeypatch):
    _configure(monkeypatch, rpm=60, burst=1)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now, request_tokens=0.5)
    limiter = rl.QuotaLimiter(session_factory=FakeSessions(row), now_fn=lambda: now)

    wait = await limiter.acquire(scope="s", tokens=1, caller="worker", max_wait=10)
    assert 0 < wait < 1


@pytest.mark.asyncio
async def test_wait_when_tpm_exceeded(monkeypatch):
    _configure(monkeypatch, tpm=60)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now, token_tokens=5.0)
    limiter = rl.QuotaLimiter(session_factory=FakeSessions(row), now_fn=lambda: now)

    wait = await limiter.acquire(scope="s", tokens=10, caller="worker", max_wait=10)
    assert wait == pytest.approx((10 - 5) / (60 * 0.85 / 60))


@pytest.mark.asyncio
async def test_wait_until_pacific_midnight_when_rpd_exceeded(monkeypatch):
    _configure(monkeypatch, rpd=1)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now, day_requests=1)
    limiter = rl.QuotaLimiter(session_factory=FakeSessions(row), now_fn=lambda: now)

    wait = await limiter.acquire(scope="s", tokens=1, caller="worker", max_wait=100000)
    assert wait >= rl.seconds_until_pacific_midnight(now)


@pytest.mark.asyncio
async def test_penalize_blocks_all_acquires(monkeypatch):
    _configure(monkeypatch, rpm=60, burst=5)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now, request_tokens=5.0)
    sessions = FakeSessions(row)
    limiter = rl.QuotaLimiter(session_factory=sessions, now_fn=lambda: now)

    await limiter.penalize(scope="s", seconds=120, reason="minute")
    wait = await limiter.acquire(scope="s", tokens=1, caller="search", max_wait=200)
    assert wait == pytest.approx(120.0)


@pytest.mark.asyncio
async def test_day_penalty_does_not_extend_provider_wait(monkeypatch):
    _configure(monkeypatch)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now)
    sessions = FakeSessions(row)
    limiter = rl.QuotaLimiter(session_factory=sessions, now_fn=lambda: now)

    await limiter.penalize(scope="s", seconds=60, reason="day")

    assert row["blocked_until"] == now + timedelta(seconds=60)


@pytest.mark.asyncio
async def test_acquire_raises_quota_wait_when_wait_exceeds_max(monkeypatch):
    _configure(monkeypatch, rpm=60, burst=1)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    row = _row(now, request_tokens=0.5)
    limiter = rl.QuotaLimiter(session_factory=FakeSessions(row), now_fn=lambda: now)

    with pytest.raises(EmbeddingQuotaWait):
        await limiter.acquire(scope="s", tokens=1, caller="search", max_wait=0.1)


@pytest.mark.asyncio
async def test_tokens_above_capacity_raise_request_too_large(monkeypatch):
    _configure(monkeypatch, tpm=60)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    limiter = rl.QuotaLimiter(session_factory=FakeSessions(_row(now)), now_fn=lambda: now)

    with pytest.raises(EmbeddingRequestTooLarge):
        await limiter.acquire(scope="s", tokens=100, caller="worker", max_wait=10)

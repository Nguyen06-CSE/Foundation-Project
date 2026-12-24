"""Tests for the shared embedding gateway (cache, quota, degrade)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services import embedding_gateway as gateway
from app.services.embedding_errors import EmbeddingQuotaWait, EmbeddingRateLimited


@pytest.fixture()
def configured(monkeypatch):
    monkeypatch.setattr(gateway.settings, "GEMINI_PROJECT_ID", "project-a", raising=False)
    monkeypatch.setattr(gateway.settings, "EMBEDDING_MODEL", "model-v1", raising=False)
    monkeypatch.setattr(gateway.settings, "EMBEDDING_BASE_URL", "https://provider.example/v1/", raising=False)
    monkeypatch.setattr(gateway.settings, "EMBEDDING_INLINE_WAIT_SECONDS", 90, raising=False)
    monkeypatch.setattr(gateway.settings, "EMBEDDING_SEARCH_MAX_WAIT_SECONDS", 1.5, raising=False)
    monkeypatch.setattr(gateway.embedding_service, "model_key", lambda: "provider|model-v1|2")


@pytest.fixture()
def provider(monkeypatch):
    embed = AsyncMock(return_value=[[0.1, 0.2]])
    monkeypatch.setattr(gateway.embedding_service, "embed", embed)
    return embed


class FakeLimiter:
    def __init__(self, *, wait=0.0, acquire_error=None, penalize_error=None):
        self.wait = wait
        self.acquire_error = acquire_error
        self.penalize_error = penalize_error
        self.acquire_calls = []
        self.penalize_calls = []

    async def acquire(self, **kwargs):
        self.acquire_calls.append(kwargs)
        if self.acquire_error:
            raise self.acquire_error
        return self.wait

    async def penalize(self, **kwargs):
        self.penalize_calls.append(kwargs)
        if self.penalize_error:
            raise self.penalize_error


def _use_limiter(monkeypatch, limiter):
    monkeypatch.setattr(gateway, "limiter", limiter)
    return limiter


@pytest.mark.asyncio
async def test_search_cache_hit_does_not_call_provider(configured, provider, monkeypatch):
    get_cached = AsyncMock(return_value=[0.9, 0.8])
    put_cached = AsyncMock()
    monkeypatch.setattr(gateway, "get_cached", get_cached)
    monkeypatch.setattr(gateway, "put_cached", put_cached)
    limiter = _use_limiter(monkeypatch, FakeLimiter())

    assert await gateway.embed_for_search(["câu hỏi"]) == [[0.9, 0.8]]
    provider.assert_not_awaited()
    put_cached.assert_not_awaited()
    assert limiter.acquire_calls == []


@pytest.mark.asyncio
async def test_search_cache_miss_calls_provider_and_stores(configured, provider, monkeypatch):
    monkeypatch.setattr(gateway, "get_cached", AsyncMock(return_value=None))
    put_cached = AsyncMock()
    monkeypatch.setattr(gateway, "put_cached", put_cached)
    limiter = _use_limiter(monkeypatch, FakeLimiter())

    assert await gateway.embed_for_search(["câu hỏi"]) == [[0.1, 0.2]]
    provider.assert_awaited_once_with(["câu hỏi"])
    args = put_cached.await_args.args
    assert args[1] == "provider|model-v1|2"
    assert args[2] == [0.1, 0.2]
    assert limiter.acquire_calls[0]["scope"] == "project-a|model-v1"
    assert limiter.acquire_calls[0]["caller"] == "search"


@pytest.mark.asyncio
async def test_search_quota_wait_raises_for_fallback(configured, provider, monkeypatch):
    monkeypatch.setattr(gateway, "get_cached", AsyncMock(return_value=None))
    _use_limiter(monkeypatch, FakeLimiter(acquire_error=EmbeddingQuotaWait(1.5)))

    with pytest.raises(EmbeddingQuotaWait):
        await gateway.embed_for_search(["câu hỏi"])
    provider.assert_not_awaited()


@pytest.mark.asyncio
async def test_worker_rate_limited_penalizes_limiter(configured, provider, monkeypatch):
    provider.side_effect = EmbeddingRateLimited(seconds=60, scope="minute")
    limiter = _use_limiter(monkeypatch, FakeLimiter())

    with pytest.raises(EmbeddingRateLimited):
        await gateway.embed_for_worker(["đoạn"], run_id=1, batch_no=2)

    assert limiter.penalize_calls == [{
        "scope": "project-a|model-v1", "seconds": 60, "reason": "minute"
    }]


@pytest.mark.asyncio
async def test_worker_quota_wait_raises(configured, provider, monkeypatch):
    limiter = _use_limiter(monkeypatch, FakeLimiter(acquire_error=EmbeddingQuotaWait(90)))

    with pytest.raises(EmbeddingQuotaWait):
        await gateway.embed_for_worker(["đoạn"], run_id=1, batch_no=1)
    provider.assert_not_awaited()


@pytest.mark.asyncio
async def test_gateway_uses_project_model_quota_scope(configured, provider, monkeypatch):
    limiter = _use_limiter(monkeypatch, FakeLimiter())

    await gateway.embed_for_worker(["đoạn"], run_id=1, batch_no=1)
    assert limiter.acquire_calls[0]["scope"] == "project-a|model-v1"
    assert limiter.acquire_calls[0]["tokens"] > 0


@pytest.mark.asyncio
async def test_query_hash_is_stable_and_uses_exact_input(configured):
    first = gateway.query_hash("provider|model-v1|2", "câu hỏi")
    second = gateway.query_hash("provider|model-v1|2", "câu hỏi")
    other = gateway.query_hash("provider|model-v1|2", "Câu hỏi")
    assert first == second
    assert first != other


@pytest.mark.asyncio
async def test_put_cached_refreshes_expired_conflict(monkeypatch, configured):
    class FakeDB:
        def __init__(self):
            self.sql = []

        async def execute(self, statement, params=None):
            self.sql.append(" ".join(str(statement).split()))

    class Begin:
        def __init__(self, db):
            self.db = db

        async def __aenter__(self):
            return self.db

        async def __aexit__(self, *exc):
            return False

    class Sessions:
        def __init__(self, db):
            self.db = db

        def begin(self):
            return Begin(self.db)

    db = FakeDB()
    monkeypatch.setattr(gateway, "AsyncSessionLocal", Sessions(db))

    await gateway.put_cached("hash", "model-key", [0.1, 0.2])

    assert any(
        "ON CONFLICT (query_hash,model_key) DO UPDATE" in sql
        and "created_at=EXCLUDED.created_at" in sql
        for sql in db.sql
    )

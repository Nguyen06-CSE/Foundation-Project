"""Contract tests for the OpenAI-compatible embedding transport."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest

from app.services import embedding_service
from app.services.embedding_errors import (
    EmbeddingClientError,
    EmbeddingConfigurationError,
    EmbeddingRateLimited,
    EmbeddingResponseError,
    EmbeddingTransientError,
)


def _request() -> httpx.Request:
    return httpx.Request("POST", "https://provider.example/v1/embeddings")


class FakeResponse:
    def __init__(self, status=200, data=None, headers=None, body=None):
        self.status_code = status
        self.data = data or []
        self.headers = headers or {}
        self.text = body if body is not None else "provider error"

    def json(self):
        if self.text and self.text != "provider error":
            return json.loads(self.text)
        return {"data": self.data}


def _response(status=200, data=None, headers=None, body=None) -> FakeResponse:
    return FakeResponse(status, data, headers, body)


class FakeAsyncClient:
    def __init__(self, outcomes, calls):
        self.outcomes = list(outcomes)
        self.calls = calls

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, headers=None, json=None):
        self.calls.append({"url": url, "headers": headers, "json": json})
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.fixture()
def provider(monkeypatch):
    fake = SimpleNamespace(
        EMBEDDING_BASE_URL="https://provider.example/v1/",
        EMBEDDING_MODEL="embed-v1",
        EMBEDDING_DIMENSIONS=2,
        EMBEDDING_API_KEY="secret",
        EMBEDDING_TIMEOUT_SECONDS=45,
        EMBEDDING_RETRY_BASE_SECONDS=5,
        EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS=60,
        EMBEDDING_RETRY_MAX_SECONDS=900,
        EMBEDDING_RETRY_JITTER=0,
    )
    monkeypatch.setattr(embedding_service, "settings", fake)
    return fake


@pytest.fixture()
def http(monkeypatch):
    calls = []

    def install(outcomes):
        monkeypatch.setattr(
            embedding_service.httpx,
            "AsyncClient",
            lambda **kwargs: FakeAsyncClient(outcomes, calls),
        )

    return SimpleNamespace(calls=calls, install=install)


def test_model_key_normalizes_base_url_and_includes_dimensions(provider):
    assert embedding_service.model_key() == "https://provider.example/v1|embed-v1|2"


def test_model_key_is_empty_without_provider(provider):
    provider.EMBEDDING_MODEL = ""
    assert embedding_service.model_key() == ""

    provider.EMBEDDING_MODEL = "embed-v1"
    provider.EMBEDDING_DIMENSIONS = 0
    assert embedding_service.model_key() == ""


@pytest.mark.asyncio
async def test_embed_returns_empty_without_calling_provider(provider, http):
    http.install([])

    assert await embedding_service.embed([]) == []
    assert http.calls == []


@pytest.mark.asyncio
async def test_embed_requires_provider_and_dimensions(provider):
    provider.EMBEDDING_BASE_URL = ""

    with pytest.raises(EmbeddingConfigurationError, match="Chưa cấu hình"):
        await embedding_service.embed(["hello"])


@pytest.mark.asyncio
async def test_embed_sends_bearer_auth_and_sorts_indexed_rows(provider, http):
    http.install([
        _response(data=[
            {"index": 1, "embedding": [0.3, 0.4]},
            {"index": 0, "embedding": [0.1, 0.2]},
        ])
    ])

    vectors = await embedding_service.embed(["first", "second"])

    assert vectors == [[0.1, 0.2], [0.3, 0.4]]
    assert http.calls == [{
        "url": "https://provider.example/v1/embeddings",
        "headers": {"Authorization": "Bearer secret"},
        "json": {"model": "embed-v1", "input": ["first", "second"]},
    }]


@pytest.mark.asyncio
async def test_embed_omits_auth_header_when_key_is_empty(provider, http):
    provider.EMBEDDING_API_KEY = ""
    http.install([_response(data=[{"embedding": [0.1, 0.2]}])])

    await embedding_service.embed(["hello"])

    assert http.calls[0]["headers"] == {}


@pytest.mark.asyncio
async def test_embed_raises_rate_limited_without_retrying(provider, http):
    http.install([
        _response(429, headers={"Retry-After": "60"}),
        _response(data=[{"embedding": [0.1, 0.2]}]),
    ])

    with pytest.raises(EmbeddingRateLimited) as exc:
        await embedding_service.embed(["hello"])

    assert exc.value.seconds == 60.0
    assert exc.value.scope == "unknown"
    assert len(http.calls) == 1


@pytest.mark.asyncio
async def test_embed_parses_retry_delay_and_quota_scope_from_429_body(provider, http):
    body = json.dumps({
        "error": {
            "details": [
                {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"},
                {
                    "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                    "violations": [{"quotaId": "generativelanguage.googleapis.com/PerDay"}],
                },
            ]
        }
    })
    http.install([_response(429, body=body)])

    with pytest.raises(EmbeddingRateLimited) as exc:
        await embedding_service.embed(["hello"])

    assert exc.value.scope == "day"
    assert exc.value.quota_id.endswith("PerDay")
    assert exc.value.seconds > 0


@pytest.mark.asyncio
async def test_embed_raises_transient_on_connect_error(provider, http):
    http.install([httpx.ConnectError("down", request=_request())])

    with pytest.raises(EmbeddingTransientError):
        await embedding_service.embed(["hello"])

    assert len(http.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [500, 502, 503, 504])
async def test_embed_raises_transient_on_server_errors(provider, http, status):
    http.install([_response(status)])

    with pytest.raises(EmbeddingTransientError):
        await embedding_service.embed(["hello"])


@pytest.mark.asyncio
async def test_embed_raises_client_error_on_400(provider, http):
    http.install([_response(400)])

    with pytest.raises(EmbeddingClientError):
        await embedding_service.embed(["hello"])

    assert len(http.calls) == 1


@pytest.mark.asyncio
async def test_embed_rejects_wrong_row_count(provider, http):
    http.install([_response(data=[{"embedding": [0.1, 0.2]}])])

    with pytest.raises(EmbeddingResponseError, match="sai số lượng embedding"):
        await embedding_service.embed(["one", "two"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "vector",
    [
        [0.1],
        [float("nan"), 0.2],
        [float("inf"), 0.2],
        [0, 0],
    ],
)
async def test_embed_rejects_invalid_vectors(provider, http, vector):
    http.install([_response(data=[{"embedding": vector}])])

    with pytest.raises(EmbeddingResponseError, match="Vector embedding không hợp lệ"):
        await embedding_service.embed(["hello"])


@pytest.mark.asyncio
async def test_embed_does_not_sleep(provider, http, monkeypatch):
    monkeypatch.setattr(embedding_service.httpx, "AsyncClient",
                        lambda **kwargs: FakeAsyncClient([_response(400)], http.calls))
    # The transport has no retry loop and therefore no sleep call at all.
    assert not hasattr(embedding_service, "asyncio")
    with pytest.raises(EmbeddingClientError):
        await embedding_service.embed(["hello"])


def test_rate_limited_decision_uses_pacific_midnight():
    from app.services.embedding_rate_limit import retry_decision, seconds_until_pacific_midnight

    now = datetime(2026, 11, 29, 23, 30, tzinfo=UTC)
    body = json.dumps({"error": {"details": [{
        "violations": [{"quotaId": "x/PerDay"}]
    }]}})
    decision = retry_decision(_response(429, body=body), attempt=0, now=now)
    assert decision.scope == "day"
    assert decision.seconds >= seconds_until_pacific_midnight(now)

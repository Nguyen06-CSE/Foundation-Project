"""Typed embedding errors shared by transport, limiter, gateway and worker.

Kept in its own module so ``embedding_rate_limit`` does not have to import the
HTTP transport (and vice versa).  A 429 is *never* a content error; callers
must be able to distinguish it from a 4xx and from a transient failure.
"""


class EmbeddingError(Exception):
    """Base class for every expected embedding failure."""


class EmbeddingConfigurationError(EmbeddingError):
    """Missing/invalid configuration (model, key, dimensions, quota scope)."""


class EmbeddingRateLimited(EmbeddingError):
    """Provider returned 429; ``seconds`` already includes any jitter."""

    def __init__(self, seconds, scope="unknown", quota_id=None, raw=None):
        self.seconds = float(seconds)
        self.scope = scope
        self.quota_id = quota_id
        self.raw = raw
        super().__init__(
            f"RateLimited: scope={scope} wait={self.seconds:.1f}s"
            + (f" quota_id={quota_id}" if quota_id else "")
        )


class EmbeddingQuotaWait(EmbeddingError):
    """Client-side quota deadline expired before quota could be reserved."""

    def __init__(self, seconds):
        self.seconds = float(seconds)
        super().__init__(f"QuotaWait: wait={self.seconds:.1f}s")


class EmbeddingTransientError(EmbeddingError):
    """Retryable provider failure (5xx, timeout, connection reset)."""

    def __init__(self, status=None, message=""):
        self.status = status
        self.message = message
        super().__init__(f"Transient: {status or message or 'unknown'}")


class EmbeddingClientError(EmbeddingError):
    """Non-retryable provider rejection (4xx other than 429)."""

    def __init__(self, status, body=""):
        self.status = status
        self.body = body
        super().__init__(f"Client: {status} {body}")


class EmbeddingResponseError(EmbeddingError):
    """Malformed provider response (wrong count, invalid vector)."""


class EmbeddingRequestTooLarge(EmbeddingError):
    """A single request exceeds the configured input/token capacity."""


class EmbeddingLimiterUnavailable(EmbeddingError):
    """The shared quota store could not be reached; never bypass it."""

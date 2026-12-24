"""Optional local-PostgreSQL Phase 6 integration checks.

Set PHASE6_LOCAL_DATABASE_URL to run; no production/Neon default is used.
"""
import os
import pytest
from fastapi import HTTPException

pytestmark = pytest.mark.skipif(
    not os.environ.get("PHASE6_LOCAL_DATABASE_URL"),
    reason="set PHASE6_LOCAL_DATABASE_URL for disposable local DB integration",
)


def test_local_integration_requires_explicit_disposable_database():
    assert os.environ["PHASE6_LOCAL_DATABASE_URL"].startswith("postgresql")


def test_invalid_stats_days_contract_is_422():
    # Router contract is deliberately checked without touching persistent data.
    from app.routers.stats import get_my_stats
    import asyncio
    with pytest.raises(HTTPException) as exc:
        asyncio.run(get_my_stats("me", 14, None, type("U", (), {"id": 1})()))
    assert exc.value.status_code == 422

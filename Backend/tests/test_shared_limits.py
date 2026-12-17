from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi import HTTPException
from utils.app_config import AppConfig
from utils.rate_limit import RateLimiter


def test_shared_limit(monkeypatch, dal):
    monkeypatch.setattr(AppConfig, "shared_rate_limits", True)
    scope = uuid4().hex
    def attempt(_):
        try:
            RateLimiter(2, scope=scope).check("visitor")
            return True
        except HTTPException as exc:
            assert exc.status_code == 429
            return False

    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(attempt, range(4))) == 2
    other = RateLimiter(1, scope=scope + "-codes")
    other.check("visitor", count=False)
    other.record("visitor")
    with pytest.raises(HTTPException) as exc:
        other.check("visitor", count=False)
    assert exc.value.status_code == 429

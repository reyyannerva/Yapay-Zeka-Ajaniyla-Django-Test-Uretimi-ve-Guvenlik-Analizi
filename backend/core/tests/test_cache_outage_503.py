"""Redis (önbellek/aracı) kesintisinde API 500 yerine 503 service_unavailable döner; istek yine reddedilir.

before: Compose yük testi L5 (49766258801) — Redis durdurulunca POST /api/analysis-runs/ hız sınırı geçmişini
okurken ``redis.exceptions.ConnectionError`` ile 500 internal_error döndü."""
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError
from rest_framework.test import APIRequestFactory

from core.api.errors import api_exception_handler


@pytest.mark.parametrize("exc", [RedisConnectionError("Error -3 connecting to redis:6379"),
                                 RedisTimeoutError("Timeout reading from redis")])
def test_redis_outage_maps_to_503_without_leaking_details(exc):
    request = APIRequestFactory().post("/api/analysis-runs/")
    response = api_exception_handler(exc, {"request": request})
    assert response.status_code == 503
    assert response.data["code"] == "service_unavailable"
    assert "redis" not in str(response.data).lower()


def test_other_unexpected_errors_remain_500():
    request = APIRequestFactory().get("/api/projects/")
    response = api_exception_handler(RuntimeError("boom"), {"request": request})
    assert response.status_code == 500 and response.data["code"] == "internal_error"


@pytest.mark.django_db
def test_throttle_cache_outage_on_create_returns_503(monkeypatch):
    from rest_framework.throttling import SimpleRateThrottle

    from .conftest import make_project
    from .h6_02_helpers import client_for, make_user
    owner = make_user("redis_kesinti")
    api = client_for(owner)
    project = make_project(owner)

    class DownCache:
        def get(self, *_a, **_k):
            raise RedisConnectionError("Error 111 connecting to redis:6379. Connection refused.")
        set = get
    monkeypatch.setattr(SimpleRateThrottle, "cache", DownCache())
    resp = api.post("/api/analysis-runs/", {"project": project.pk, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 503 and resp.json()["code"] == "service_unavailable"

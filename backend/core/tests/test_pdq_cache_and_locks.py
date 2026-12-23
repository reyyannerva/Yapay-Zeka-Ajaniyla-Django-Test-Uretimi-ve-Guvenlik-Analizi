"""Paylaşılan önbellek, rotasyon kilidi ve üretim sistem kontrolü — deploy öncesi kalite çalışması (PDQ-AUTH).

Gerçek Redis gerektiren testler ``TK_TEST_REDIS_URL`` tanımlıysa çalışır (yerelde Docker Redis, CI'da backend işinin
Redis servisi — H9-01 / #64); tanımlı değilse açıkça SKIP edilir (başarılı sayılmaz).
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from django.core.cache import cache
from django.core.checks import run_checks
from django.test import override_settings
from rest_framework.test import APIClient

from core.auth import locks

BACKEND_DIR = Path(__file__).resolve().parents[2]
REDIS_URL = os.environ.get("TK_TEST_REDIS_URL", "")
needs_redis = pytest.mark.skipif(not REDIS_URL, reason="TK_TEST_REDIS_URL tanımlı değil (gerçek Redis testi)")

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "pdq-test"}}


def _redis_caches(url: str) -> dict:
    return {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": url,
                        "KEY_PREFIX": "tk-test", "OPTIONS": {"socket_connect_timeout": 1, "socket_timeout": 1}}}


# ---------------------------------------------------------------- kilit: süreç içi önbellek (geliştirme/test)

def test_lock_is_exclusive_and_only_owner_releases():
    held = locks.acquire("pdq:lock:a", ttl=5)
    assert held is not None
    assert locks.acquire("pdq:lock:a", ttl=5) is None                      # ikinci edinim yok
    impostor = locks.HeldLock(key=held.key, token="baskasinin-belirteci")
    assert locks.release(impostor) is False                                # sahibi olmayan bırakamaz
    assert locks.acquire("pdq:lock:a", ttl=5) is None                      # kilit hâlâ sahibinde
    assert locks.release(held) is True
    again = locks.acquire("pdq:lock:a", ttl=5)
    assert again is not None
    locks.release(again)


def test_lock_expires_and_stale_owner_cannot_release_new_owner():
    old = locks.acquire("pdq:lock:ttl", ttl=1)
    assert old is not None
    time.sleep(1.2)                                                         # sahip "çöktü": TTL doldu
    new = locks.acquire("pdq:lock:ttl", ttl=5)
    assert new is not None
    assert locks.release(old) is False                                      # eski sahip yenisini silemez
    assert locks.acquire("pdq:lock:ttl", ttl=5) is None
    assert locks.release(new) is True


# ---------------------------------------------------------------- kilit: gerçek Redis

@needs_redis
def test_redis_lock_ownership_and_expiry():
    with override_settings(CACHES=_redis_caches(REDIS_URL)):
        cache.clear()
        old = locks.acquire("pdq:lock:r", ttl=1)
        assert old is not None and old._redis_lock is not None
        assert locks.acquire("pdq:lock:r", ttl=5) is None
        time.sleep(1.2)
        new = locks.acquire("pdq:lock:r", ttl=5)
        assert new is not None
        assert locks.release(old) is False                                  # atomik karşılaştır-sil
        assert locks.acquire("pdq:lock:r", ttl=5) is None
        assert locks.release(new) is True
        cache.clear()


@needs_redis
@pytest.mark.django_db(transaction=True)
def test_refresh_grace_works_through_shared_redis_cache(settings):
    """Aynı eski token'la iki istek, farklı süreçlerdeymiş gibi yalnızca Redis üzerinden aynı çifti paylaşır."""
    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 10
    with override_settings(CACHES=_redis_caches(REDIS_URL)):
        cache.clear()
        from django.contrib.auth import get_user_model
        get_user_model().objects.create_user(username="pdq_redis", password="Gizli-Parola-123")
        c = APIClient()
        r1 = c.post("/api/auth/login/", {"username": "pdq_redis", "password": "Gizli-Parola-123"},
                    format="json").json()["refresh"]
        first = c.post("/api/auth/refresh/", {"refresh": r1}, format="json")
        replay = c.post("/api/auth/refresh/", {"refresh": r1}, format="json")
        assert first.status_code == 200 and replay.status_code == 200
        assert replay.json()["refresh"] == first.json()["refresh"]
        cache.clear()


# ---------------------------------------------------------------- Redis kesintisi: güvenli ret

@pytest.mark.django_db
def test_refresh_fails_closed_with_503_when_cache_backend_is_down(settings):
    from django.contrib.auth import get_user_model
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 10
    get_user_model().objects.create_user(username="pdq_down", password="Gizli-Parola-123")
    c = APIClient()
    r1 = c.post("/api/auth/login/", {"username": "pdq_down", "password": "Gizli-Parola-123"},
                format="json").json()["refresh"]
    with override_settings(CACHES=_redis_caches("redis://127.0.0.1:1/0")):  # erişilemez Redis
        resp = c.post("/api/auth/refresh/", {"refresh": r1}, format="json")
    assert resp.status_code == 503
    assert resp.json()["code"] == "service_unavailable"
    assert "yenileme" in resp.json()["detail"]
    assert BlacklistedToken.objects.count() == 0                            # kilitsiz rotasyon YAPILMADI
    resp = c.post("/api/auth/refresh/", {"refresh": r1}, format="json")     # arka uç dönünce oturum sürer
    assert resp.status_code == 200


def test_invalid_refresh_token_still_401_not_503():
    resp = APIClient().post("/api/auth/refresh/", {"refresh": "gecersiz.token.degeri"}, format="json")
    assert resp.status_code == 401


# ---------------------------------------------------------------- üretim sistem kontrolü (core.E001)

def _cache_errors():
    return [m for m in run_checks() if m.id == "core.E001"]


def test_production_without_shared_cache_fails_system_check():
    with override_settings(DEBUG=False, ALLOW_PROCESS_LOCAL_CACHE=False, CACHES=LOCMEM):
        errors = _cache_errors()
    assert len(errors) == 1 and "CACHE_URL" in errors[0].hint


@pytest.mark.parametrize("overrides", [
    {"DEBUG": True, "CACHES": LOCMEM},
    {"DEBUG": False, "ALLOW_PROCESS_LOCAL_CACHE": True, "CACHES": LOCMEM},
    {"DEBUG": False, "ALLOW_PROCESS_LOCAL_CACHE": False, "CACHES": _redis_caches("redis://127.0.0.1:6379/2")},
])
def test_system_check_passes_for_debug_explicit_opt_in_or_redis(overrides):
    with override_settings(**overrides):
        assert _cache_errors() == []


# ---------------------------------------------------------------- CACHE_URL ayrıştırma (ayrı süreçte ayar yükleme)

def _load_settings(extra_env: dict) -> subprocess.CompletedProcess:
    env = {**os.environ, **extra_env}
    code = ("import django, os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup(); "
            "from django.conf import settings; print(settings.CACHES['default']['BACKEND'])")
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND_DIR, env=env, capture_output=True,
                          text=True, timeout=60)


def test_cache_url_selects_redis_backend():
    out = _load_settings({"CACHE_URL": "redis://:parola@redis:6379/2"})
    assert out.returncode == 0, out.stderr[-500:]
    assert out.stdout.strip().endswith("RedisCache")
    assert "parola" not in out.stdout + out.stderr                          # bağlantı parolası yazdırılmaz


def test_cache_url_with_unsupported_scheme_is_rejected():
    out = _load_settings({"CACHE_URL": "memcached://127.0.0.1:11211"})
    assert out.returncode != 0
    assert "CACHE_URL" in out.stderr


# ---------------------------------------------------------------- hazırlık ucu önbelleği de denetler

@pytest.mark.django_db
def test_ready_reports_cache_unavailable_when_shared_cache_is_down(client, monkeypatch):
    from core.api import health
    monkeypatch.setattr(health, "_check_broker", lambda: True)
    with override_settings(CACHES=_redis_caches("redis://127.0.0.1:1/0")):
        r = client.get("/api/health/ready/")
    assert r.status_code == 503
    assert r.json()["checks"] == {"database": "ok", "broker": "ok", "cache": "unavailable"}
    assert "127.0.0.1" not in r.content.decode()                            # adres/hata metni sızmaz

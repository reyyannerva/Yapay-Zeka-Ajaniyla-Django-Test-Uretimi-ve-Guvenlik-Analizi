"""Kimlik uçlarının istek sınırı gerçekten uygulanıyor mu — deploy öncesi kalite çalışması (PDQ-AUTH).

Kök neden: ``LoginRateThrottle`` DRF ``ScopedRateThrottle``'dan türetilmiş ve sınıfa ``scope = "login"`` yazılmıştı;
ancak ``ScopedRateThrottle`` kapsamı GÖRÜNÜMÜN ``throttle_scope`` özniteliğinden okur, öznitelik yoksa isteğe her
zaman izin verir. Bu yüzden giriş, şifre sıfırlama isteği ve onayı (İST-10) hiç sınırlanmıyordu; Compose duman
testinde 25 başarısız girişin hiçbiri 429 almadı.
"""
from __future__ import annotations

import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def login_rate_3(settings):
    from rest_framework.settings import api_settings
    from rest_framework.throttling import SimpleRateThrottle

    rates = {**settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "login": "3/min"}
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": rates}
    original = SimpleRateThrottle.THROTTLE_RATES
    SimpleRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES
    yield
    SimpleRateThrottle.THROTTLE_RATES = original


@pytest.mark.parametrize("path,body", [
    ("/api/auth/login/", {"username": "yok", "password": "x"}),
    ("/api/auth/password-reset/", {"email": "yok@example.com"}),
    ("/api/auth/password-reset/confirm/", {"uid": "x", "token": "y", "new_password": "Yeni-Parola-123"}),
])
def test_anonymous_auth_endpoints_are_rate_limited(login_rate_3, path, body):
    c = APIClient()
    statuses = [c.post(path, {**body, "username": f"yok{i}"} if "username" in body else body, format="json").status_code
                for i in range(5)]
    assert 429 not in statuses[:3], statuses
    assert statuses[3:] == [429, 429], statuses


def test_throttled_response_uses_standard_error_body(login_rate_3):
    c = APIClient()
    for i in range(3):
        c.post("/api/auth/login/", {"username": f"yok{i}", "password": "x"}, format="json")
    resp = c.post("/api/auth/login/", {"username": "yok9", "password": "x"}, format="json")
    assert resp.status_code == 429
    assert resp.json()["code"] == "throttled"
    assert "Retry-After" in resp.headers


def test_rate_limit_is_per_client_ip(login_rate_3):
    a, b = APIClient(REMOTE_ADDR="10.0.0.1"), APIClient(REMOTE_ADDR="10.0.0.2")
    for i in range(3):
        a.post("/api/auth/login/", {"username": f"yok{i}", "password": "x"}, format="json")
    assert a.post("/api/auth/login/", {"username": "yokA", "password": "x"}, format="json").status_code == 429
    assert b.post("/api/auth/login/", {"username": "yokB", "password": "x"}, format="json").status_code == 401

"""İstek sınırında istemci IP'si: X-Forwarded-For yalnızca güvenilen ters vekilden kabul edilir — H8-02 / Issue #59.

Kök neden: DRF ``NUM_PROXIES`` ayarlanmadığında ``get_ident`` X-Forwarded-For başlığının TAMAMINI kimlik olarak
kullanır. İstemci her istekte farklı bir başlık göndererek giriş/şifre sıfırlama sınırını (İST-10) atlatabiliyordu.
H8-02 ile frontend nginx'i ``/api/`` için ters vekil olur; o durumda gerçek istemci IP'si yalnızca vekilin yazdığı
başlıktan öğrenilebilir. Kural: ``REMOTE_ADDR`` ``TRUSTED_PROXY_HOSTS`` içindeki bir vekilin adresiyse başlığın son
girdisi (vekilin eklediği) kullanılır; aksi halde başlık yok sayılır.
"""
from __future__ import annotations

import socket

import pytest
from rest_framework.test import APIClient

from core.auth import client_ip as client_ip_module
from core.auth.client_ip import client_ip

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


@pytest.fixture(autouse=True)
def _fresh_proxy_cache():
    client_ip_module.reset_cache()
    yield
    client_ip_module.reset_cache()


def _login(c: APIClient, i: int, **extra):
    return c.post("/api/auth/login/", {"username": f"yok{i}", "password": "x"}, format="json", **extra).status_code


def test_spoofed_forwarded_for_from_untrusted_client_does_not_bypass_login_limit(login_rate_3, settings):
    settings.TRUSTED_PROXY_HOSTS = []
    c = APIClient(REMOTE_ADDR="10.20.0.1")
    statuses = [_login(c, i, HTTP_X_FORWARDED_FOR=f"203.0.113.{i}") for i in range(5)]
    assert statuses[3:] == [429, 429], statuses


def test_trusted_proxy_forwarded_client_ip_is_used_per_client(login_rate_3, settings):
    settings.TRUSTED_PROXY_HOSTS = ["10.20.0.9"]
    proxy = APIClient(REMOTE_ADDR="10.20.0.9")
    for i in range(3):
        _login(proxy, i, HTTP_X_FORWARDED_FOR="198.51.100.7")
    assert _login(proxy, 9, HTTP_X_FORWARDED_FOR="198.51.100.7") == 429
    # Aynı vekilin arkasındaki başka istemci kendi sayacına sahiptir (vekil IP'si ortak kova değildir).
    assert _login(proxy, 10, HTTP_X_FORWARDED_FOR="198.51.100.8") == 401


def test_trusted_proxy_uses_the_last_forwarded_entry(rf, settings):
    settings.TRUSTED_PROXY_HOSTS = ["10.20.0.9"]
    req = rf.get("/", REMOTE_ADDR="10.20.0.9", HTTP_X_FORWARDED_FOR="1.1.1.1, 198.51.100.7")
    assert client_ip(req) == "198.51.100.7"


@pytest.mark.parametrize("xff", ["", "   ", "kotu-deger", "198.51.100.7, ", "999.1.1.1"])
def test_invalid_forwarded_value_from_trusted_proxy_falls_back_to_remote_addr(rf, settings, xff):
    settings.TRUSTED_PROXY_HOSTS = ["10.20.0.9"]
    req = rf.get("/", REMOTE_ADDR="10.20.0.9", HTTP_X_FORWARDED_FOR=xff)
    assert client_ip(req) == "10.20.0.9"


def test_without_forwarded_header_remote_addr_is_used(rf, settings):
    settings.TRUSTED_PROXY_HOSTS = ["10.20.0.9"]
    assert client_ip(rf.get("/", REMOTE_ADDR="10.20.0.9")) == "10.20.0.9"
    assert client_ip(rf.get("/", REMOTE_ADDR="10.20.0.5", HTTP_X_FORWARDED_FOR="198.51.100.7")) == "10.20.0.5"


def test_trusted_proxy_hostname_is_resolved(rf, settings, monkeypatch):
    calls = []

    def fake_getaddrinfo(host, *args, **kwargs):
        calls.append(host)
        assert host == "frontend"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("172.18.0.5", 0))]

    monkeypatch.setattr(client_ip_module.socket, "getaddrinfo", fake_getaddrinfo)
    settings.TRUSTED_PROXY_HOSTS = ["frontend"]
    req = rf.get("/", REMOTE_ADDR="172.18.0.5", HTTP_X_FORWARDED_FOR="198.51.100.7")
    assert client_ip(req) == "198.51.100.7"
    assert client_ip(req) == "198.51.100.7"
    assert calls == ["frontend"], "çözümleme önbelleğe alınmalı"


def test_unresolvable_trusted_proxy_is_not_trusted(rf, settings, monkeypatch):
    def failing(*args, **kwargs):
        raise socket.gaierror("çözümlenemedi")

    monkeypatch.setattr(client_ip_module.socket, "getaddrinfo", failing)
    settings.TRUSTED_PROXY_HOSTS = ["frontend"]
    req = rf.get("/", REMOTE_ADDR="172.18.0.5", HTTP_X_FORWARDED_FOR="198.51.100.7")
    assert client_ip(req) == "172.18.0.5"


def test_drf_default_identification_ignores_forwarded_for(settings):
    """Diğer DRF sınırlayıcıları da başlığa güvenmez (NUM_PROXIES=0 → REMOTE_ADDR)."""
    assert settings.REST_FRAMEWORK["NUM_PROXIES"] == 0

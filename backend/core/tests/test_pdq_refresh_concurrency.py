"""JWT refresh rotasyonu eşzamanlılık regresyonları — deploy öncesi kalite çalışması (Merve, PDQ-AUTH).

Kök neden (``core/auth/refresh.py``, H7-05 grace önbelleği): SimpleJWT ``validate`` eski refresh token'ı (R1) kara
listeye aldıktan SONRA yeni çift önbelleğe yazılıyordu. İki yarış penceresi vardı:

1. **Pencere yarışı (oturum düşmesi):** A isteği R1'i kara listeye alıp henüz önbelleğe yazmadan B isteği aynı R1 ile
   gelirse, B kara listeye takılır ve önbellekte kayıt yoktur → 401 → kullanıcı oturumdan atılır (CI'daki ara sıra
   düşen ``JWT-RACE`` E2E testi).
2. **Zincir çatallanması (güvenlik):** A ve B kara liste denetimini aynı anda geçerse ikisi de rotasyon yapar → aynı
   R1'den iki ayrı geçerli refresh zinciri doğar.

Testler gerçek iş parçacıkları ve gerçek PostgreSQL test veritabanıyla çalışır; zamanlama olaylarla (Event/Barrier)
belirlenir, uyku tabanlı tahmine dayanmaz.
"""
from __future__ import annotations

import threading

import pytest
from django.db import connection
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db(transaction=True)

PASSWORD = "Gizli-Parola-123"


def _login(username: str) -> dict:
    from django.contrib.auth import get_user_model
    get_user_model().objects.create_user(username=username, password=PASSWORD)
    resp = APIClient().post("/api/auth/login/", {"username": username, "password": PASSWORD}, format="json")
    assert resp.status_code == 200
    return resp.json()


def _refresh_in_thread(raw: str, out: dict, key: str, before=None, after=None) -> threading.Thread:
    def run():
        try:
            if before is not None:
                before()
            resp = APIClient().post("/api/auth/refresh/", {"refresh": raw}, format="json")
            out[key] = (resp.status_code, resp.json())
        finally:
            if after is not None:
                after()
            connection.close()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def test_refresh_arriving_inside_blacklist_window_gets_same_pair(settings, monkeypatch):
    """Pencere yarışı: B, A'nın kara liste yazımı ile önbellek yazımı ARASINDA gelir → aynı çifti almalı (401 değil)."""
    from rest_framework_simplejwt.tokens import RefreshToken

    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 10
    r1 = _login("pdq_race_window")["refresh"]
    blacklisted, b_done = threading.Event(), threading.Event()
    original = RefreshToken.blacklist

    def blacklist_then_pause(self):
        result = original(self)
        if not blacklisted.is_set():
            blacklisted.set()
            b_done.wait(timeout=1.0)  # A burada bekler: B tam pencerenin içinde istek atar
        return result

    monkeypatch.setattr(RefreshToken, "blacklist", blacklist_then_pause)
    out: dict = {}
    tb = _refresh_in_thread(r1, out, "b", before=lambda: blacklisted.wait(timeout=5), after=b_done.set)
    ta = _refresh_in_thread(r1, out, "a")
    ta.join(timeout=15)
    tb.join(timeout=15)

    assert out["a"][0] == 200
    assert out["b"][0] == 200, out["b"]
    assert out["b"][1]["refresh"] == out["a"][1]["refresh"]  # tek oturum zinciri


def test_simultaneous_refresh_does_not_fork_the_token_chain(settings, monkeypatch):
    """Çatallanma: iki istek kara liste denetimini aynı anda geçse bile yalnızca BİR rotasyon yapılmalı."""
    from rest_framework_simplejwt.tokens import RefreshToken

    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 10
    r1 = _login("pdq_race_fork")["refresh"]
    barrier = threading.Barrier(2)
    original = RefreshToken.check_blacklist

    def check_then_rendezvous(self):
        original(self)
        try:
            barrier.wait(timeout=1.0)  # iki istek de denetimi geçtikten sonra birlikte rotasyona girer
        except threading.BrokenBarrierError:
            pass

    monkeypatch.setattr(RefreshToken, "check_blacklist", check_then_rendezvous)
    out: dict = {}
    t1 = _refresh_in_thread(r1, out, "x")
    t2 = _refresh_in_thread(r1, out, "y")
    t1.join(timeout=15)
    t2.join(timeout=15)

    assert out["x"][0] == 200 and out["y"][0] == 200, out
    assert out["x"][1]["refresh"] == out["y"][1]["refresh"]  # iki ayrı geçerli zincir doğmaz


def test_replay_after_grace_expiry_is_rejected(settings):
    """Grace süresi dolunca (önbellek kaydı yok) eski token kesin olarak reddedilir; kilit bunu gevşetmez."""
    from django.core.cache import cache

    from core.auth import refresh as mod

    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 10
    r1 = _login("pdq_grace_expiry")["refresh"]
    c = APIClient()
    assert c.post("/api/auth/refresh/", {"refresh": r1}, format="json").status_code == 200
    cache.delete(mod.grace_key(mod._payload(r1)["jti"]))  # süre dolumunun eşdeğeri
    resp = c.post("/api/auth/refresh/", {"refresh": r1}, format="json")
    assert resp.status_code == 401

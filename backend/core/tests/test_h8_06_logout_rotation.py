"""Çıkış ile refresh rotasyonu etkileşimi — H8-06 / Issue #63 (temiz kurulumda H8-02 FE-15 ile bulundu).

Kök neden: Grace önbelleği (``core/auth/refresh.py``), yanıtı kaybolan bir rotasyondan sonra istemcide eski token (R1)
kalabileceği için vardır. Böyle bir istemci R1 ile çıkış yaptığında ``LogoutView`` yalnızca R1'i kara listeye alıyordu:

* R1 rotasyonla zaten kara listede olduğundan çıkış 400 dönüyor, rotasyonun ürettiği R2 ise 7 gün geçerli kalıyordu.
* Grace süresi içinde R1 ile yenileme, önbellekteki (kara listede olmayan) R2'yi döndürmeye devam ediyordu: çıkıştan
  sonra oturum diriltiliyordu.
* Çıkış, aynı token'ın eşzamanlı rotasyonuyla sıralanmadığı için rotasyon çıkıştan hemen önce biterse R2 canlı kalıyordu.

Beklenen: Çıkış, sunulan token'ın grace süresi içindeki ardıllarını da kapatır ve aynı token'ın rotasyonuyla aynı
kilitle sıralanır; çıkış başarılı döndüğünde o zincirden geçerli refresh token kalmaz.
"""
from __future__ import annotations

import threading

import pytest
from django.db import connection
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db(transaction=True)

PASSWORD = "Gizli-Parola-123"


@pytest.fixture(autouse=True)
def _grace(settings):
    from django.core.cache import cache
    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 10
    cache.clear()
    yield
    cache.clear()


def _login(username: str) -> dict:
    from django.contrib.auth import get_user_model
    get_user_model().objects.create_user(username=username, password=PASSWORD)
    resp = APIClient().post("/api/auth/login/", {"username": username, "password": PASSWORD}, format="json")
    assert resp.status_code == 200
    return resp.json()


def _refresh(raw: str) -> int:
    return APIClient().post("/api/auth/refresh/", {"refresh": raw}, format="json").status_code


def _logout(access: str, raw: str):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return c.post("/api/auth/logout/", {"refresh": raw}, format="json")


def test_logout_with_predecessor_token_closes_rotated_session():
    """Yanıtı kaybolan rotasyondan sonra istemcide kalan R1 ile çıkış: R1 de R2 de geçersiz olmalı."""
    first = _login("h806_logout_pred")
    r1 = first["refresh"]
    rotated = APIClient().post("/api/auth/refresh/", {"refresh": r1}, format="json")
    assert rotated.status_code == 200
    r2 = rotated.json()["refresh"]

    resp = _logout(first["access"], r1)

    assert resp.status_code == 205, resp.content
    assert _refresh(r1) == 401        # grace içinde bile R2 döndürülmez (diriltme yok)
    assert _refresh(r2) == 401        # rotasyonun ürettiği ardıl da kapandı


def test_logout_closes_every_successor_rotated_within_grace():
    """R1 → R2 → R3 zinciri grace süresi içindeyken R1 ile çıkış bütün ardılları kapatır."""
    first = _login("h806_logout_chain")
    r1 = first["refresh"]
    r2 = APIClient().post("/api/auth/refresh/", {"refresh": r1}, format="json").json()["refresh"]
    r3 = APIClient().post("/api/auth/refresh/", {"refresh": r2}, format="json").json()["refresh"]

    assert _logout(first["access"], r1).status_code == 205
    assert [_refresh(t) for t in (r1, r2, r3)] == [401, 401, 401]


def test_logout_racing_refresh_of_same_token_leaves_no_live_chain(monkeypatch):
    """Çıkış, aynı R1'in rotasyonu kara listeye alıp çifti önbelleğe yazmadan önce gelir: çıkış rotasyonu bekler ve
    rotasyonun ürettiği R2'yi de kapatır (önceden çıkış 400 dönüyor, R2 canlı kalıyordu)."""
    from rest_framework_simplejwt.tokens import RefreshToken

    first = _login("h806_logout_race")
    r1 = first["refresh"]
    in_window, logout_started = threading.Event(), threading.Event()
    original = RefreshToken.blacklist

    def blacklist_then_pause(self):
        result = original(self)
        if not in_window.is_set():
            in_window.set()
            logout_started.wait(timeout=1.0)  # rotasyon kara liste ile önbellek yazımı arasında bekler
        return result

    monkeypatch.setattr(RefreshToken, "blacklist", blacklist_then_pause)
    out: dict = {}

    def do_refresh():
        try:
            resp = APIClient().post("/api/auth/refresh/", {"refresh": r1}, format="json")
            out["refresh"] = (resp.status_code, resp.json())
        finally:
            connection.close()

    def do_logout():
        try:
            in_window.wait(timeout=5)
            logout_started.set()
            out["logout"] = _logout(first["access"], r1).status_code
        finally:
            connection.close()

    threads = [threading.Thread(target=do_refresh, daemon=True), threading.Thread(target=do_logout, daemon=True)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15)

    assert out["refresh"][0] == 200
    assert out["logout"] == 205
    monkeypatch.setattr(RefreshToken, "blacklist", original)
    assert _refresh(out["refresh"][1]["refresh"]) == 401
    assert _refresh(r1) == 401


def test_logout_still_rejects_tampered_and_missing_tokens():
    first = _login("h806_logout_bad")
    assert _logout(first["access"], first["refresh"][:-4] + "abcd").status_code == 400
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {first['access']}")
    assert c.post("/api/auth/logout/", {}, format="json").status_code == 400
    assert _refresh(first["refresh"]) == 200   # bozuk token ile çıkış girişimi gerçek oturumu etkilemez

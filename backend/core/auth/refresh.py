"""Refresh token rotasyonu için kısa yeniden kullanım toleransı — H7-05 / Issue #56.

Sorun (H7-01 devir §3.1): Rotasyon + kara liste açıkken tarayıcı refresh isteğini (R1) gönderir; sunucu R1'i kara
listeye alıp R2'yi üretir, ancak yanıt istemciye ulaşmadan sayfa yeniden yüklenirse istemcide yalnızca R1 kalır.
Yeni sayfa R1 ile yenilemeyi dener → kara listede → oturum geçersiz sayılır.

Düzeltme (rotasyon ve kara liste KAPATILMADAN): Başarılı bir rotasyonun ürettiği çift, eski token'ın ``jti``
anahtarıyla kısa süre (``JWT_REFRESH_REUSE_GRACE_SECONDS``, varsayılan 10 sn) önbellekte tutulur. Aynı eski token
bu süre içinde yeniden gelirse YENİ bir çift üretilmez; daha önce verilmiş çift (R2) aynen döndürülür — böylece
tek bir geçerli oturum zinciri korunur. Güvenlik koşulları:

* Eski token'ın imzası ve süresi yine doğrulanır (kurcalanmış/süresi geçmiş token kabul edilmez).
* Döndürülecek R2 kara listedeyse (ör. çıkış yapıldı) istek REDDEDİLİR: kapatılmış oturum diriltilmez.
* Tolerans 0 ise davranış SimpleJWT'nin varsayılanıyla aynıdır.

Eşzamanlılık (deploy öncesi kalite çalışması, PDQ-AUTH): Önceki sürümde eski token kara listeye alındıktan SONRA
çift önbelleğe yazılıyordu; bu pencerede gelen ikinci istek reddediliyor (oturum düşmesi), aynı anda gelen iki istek
ise iki ayrı geçerli zincir üretebiliyordu. Artık rotasyon ``jti`` başına sahiplik belirteçli, süreli bir kilitle
(``core/auth/locks.py``) tekilleştirilir:

* Kilidi alan TEK istek rotasyon yapar ve çifti önbelleğe yazar; kilidi alamayan istek en fazla
  ``JWT_REFRESH_LOCK_WAIT_SECONDS`` boyunca önbellekteki çifti bekler. Süre dolarsa 503 döner (ikinci rotasyon YOK,
  kullanıcı da zorla oturumdan atılmaz; istemci yeniden deneyebilir).
* Kilit ``JWT_REFRESH_LOCK_TTL_SECONDS`` sonra kendiliğinden düşer; yalnızca sahibi serbest bırakır.
* Kilit/önbellek arka ucu (Redis) erişilemezse istek 503 ile reddedilir; kilitsiz rotasyona düşülmez, eski token
  kabul edilmez (fail-closed).
* Çok süreçli dağıtımda önbellek paylaşılmalıdır (Redis); üretimde süreç içi önbellek sistem kontrolüyle engellenir
  (``core/checks.py``).

Çıkış (H8-06 / #63, temiz kurulumda H8-02 FE-15 ile bulundu): İstemcide grace nedeniyle eski token (R1) kalmışsa
çıkış yalnızca R1'i kara listeye alıyordu. R1 rotasyonla zaten kara listede olduğundan çıkış 400 dönüyor, R2 geçerli
kalıyor ve R1 grace süresi içinde R2'yi döndürmeye devam ediyordu. ``revoke_session_chain`` sunulan token'ı ve grace
süresi içinde rotasyonla verilmiş ardıllarını kapatır. Çıkış, aynı token'ın rotasyonuyla aynı kilitle sıralanır; kilit
alınamazsa çıkış reddedilmez, kilitsiz en iyi çabayla yapılır (kara liste veritabanındadır).
"""
from __future__ import annotations

import time

from django.conf import settings
from django.core.cache import cache
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings

from ..api.errors import ApiError
from . import locks

_KEY = "tk:refresh-grace:{}"
_LOCK_KEY = "tk:refresh-lock:{}"
_POLL_SECONDS = 0.025

try:  # redis yalnızca Celery eklentisiyle gelir; yoksa bu hata türü hiç oluşmaz
    from redis.exceptions import RedisError as _RedisError
except ImportError:  # pragma: no cover
    class _RedisError(Exception):
        pass


_UNAVAILABLE_DETAIL = "Oturum yenileme şu anda tamamlanamadı; lütfen kısa süre sonra tekrar deneyin."


def RefreshTemporarilyUnavailable() -> ApiError:
    """Rotasyon güvenli biçimde tekilleştirilemedi (kilit arka ucu erişilemez ya da bekleme süresi doldu): 503
    ``service_unavailable`` (standart hata kataloğu). İstemci oturumu korur ve yeniden dener."""
    return ApiError("service_unavailable", _UNAVAILABLE_DETAIL)


def grace_key(jti: str) -> str:
    return _KEY.format(jti)


def _grace_seconds() -> int:
    return max(0, int(getattr(settings, "JWT_REFRESH_REUSE_GRACE_SECONDS", 10)))


def _payload(raw: str) -> dict | None:
    """İmza ve süre doğrulanmış yük (kara liste denetimi YAPILMAZ); geçersizse ``None``."""
    from rest_framework_simplejwt.tokens import UntypedToken
    try:
        token = UntypedToken(raw)
    except (TokenError, InvalidToken):
        return None
    if token.get(api_settings.TOKEN_TYPE_CLAIM) != "refresh":
        return None
    return dict(token.payload)


def _blacklisted(raw_refresh: str) -> bool:
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
    payload = _payload(raw_refresh)
    if payload is None:
        return True
    return BlacklistedToken.objects.filter(token__jti=payload.get(api_settings.JTI_CLAIM)).exists()


def _lock_ttl() -> float:
    return max(1.0, float(getattr(settings, "JWT_REFRESH_LOCK_TTL_SECONDS", 10)))


def _lock_wait() -> float:
    return max(0.0, float(getattr(settings, "JWT_REFRESH_LOCK_WAIT_SECONDS", 3)))


def _cached_pair(jti: str) -> dict | None:
    """Grace süresi içinde aynı eski token için verilmiş çift; R2 kara listedeyse (çıkış) ``None``."""
    cached = cache.get(grace_key(jti))
    if cached and not _blacklisted(cached["refresh"]):
        return dict(cached)
    return None


class GraceTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        grace = _grace_seconds()
        payload = _payload(attrs["refresh"]) if grace else None
        if payload is None:
            # Tolerans kapalı ya da token geçersiz/süresi dolmuş: SimpleJWT davranışı (uygun 401 hatası) aynen.
            return super().validate(attrs)
        jti = payload.get(api_settings.JTI_CLAIM)
        try:
            return self._rotate_once(attrs, jti, grace)
        except (locks.LockBackendUnavailable, _RedisError) as exc:
            raise RefreshTemporarilyUnavailable() from exc

    def _rotate_once(self, attrs, jti: str, grace: int) -> dict:
        deadline = time.monotonic() + _lock_wait()
        while True:
            cached = _cached_pair(jti)
            if cached:
                return cached
            held = locks.acquire(_LOCK_KEY.format(jti), ttl=_lock_ttl())
            if held is not None:
                try:
                    cached = _cached_pair(jti)  # kilit beklenirken başka istek rotasyonu bitirmiş olabilir
                    if cached:
                        return cached
                    data = super().validate(attrs)  # kara liste denetimi + rotasyon (tek seferlik)
                    if "refresh" in data:
                        cache.set(grace_key(jti), dict(data), timeout=grace)
                    return data
                finally:
                    locks.release(held)
            if time.monotonic() >= deadline:
                raise RefreshTemporarilyUnavailable()
            time.sleep(_POLL_SECONDS)


_MAX_CHAIN = 8


def _successors(raw_refresh: str) -> list[str]:
    """Grace süresi içinde ``raw_refresh``'ten başlayarak rotasyonla verilmiş ardıl refresh token'lar (sırasıyla)."""
    out: list[str] = []
    payload = _payload(raw_refresh)
    while payload is not None and len(out) < _MAX_CHAIN:
        cached = cache.get(grace_key(payload.get(api_settings.JTI_CLAIM)))
        if not cached or cached.get("refresh") in out:
            break
        out.append(cached["refresh"])
        payload = _payload(cached["refresh"])
    return out


def revoke_session_chain(raw_refresh: str) -> bool:
    """Çıkış: ``raw_refresh``'i ve grace süresi içindeki ardıllarını kara listeye alır. İmzası, süresi ya da türü
    geçersiz token için ``False`` (hiçbir şey yapılmaz); aksi halde ``True`` (token zaten kara listede olsa da)."""
    from rest_framework_simplejwt.tokens import RefreshToken

    payload = _payload(raw_refresh)
    if payload is None:
        return False
    held = None
    try:
        deadline = time.monotonic() + _lock_wait()
        while True:
            held = locks.acquire(_LOCK_KEY.format(payload.get(api_settings.JTI_CLAIM)), ttl=_lock_ttl())
            if held is not None or time.monotonic() >= deadline:
                break
            time.sleep(_POLL_SECONDS)
    except (locks.LockBackendUnavailable, _RedisError):
        held = None
    try:
        # İmza, süre ve tür _payload ile doğrulandı; verify=False yalnızca kara liste denetimini atlar (token
        # rotasyonla zaten kara listede olabilir, çıkış yine de tamamlanmalıdır).
        RefreshToken(raw_refresh, verify=False).blacklist()
        try:
            successors = _successors(raw_refresh)
        except _RedisError:
            successors = []
        for raw in successors:
            if _payload(raw) is not None:
                RefreshToken(raw, verify=False).blacklist()
    finally:
        if held is not None:
            locks.release(held)
    return True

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

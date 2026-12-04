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

Not: Önbellek süreç içi (locmem) ise tolerans yalnızca aynı süreçte geçerlidir; çok süreçli dağıtımda paylaşılan
önbellek (Redis) yapılandırılmalıdır.
"""
from __future__ import annotations

from django.conf import settings
from django.core.cache import cache
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings

_KEY = "tk:refresh-grace:{}"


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


class GraceTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        raw = attrs["refresh"]
        grace = _grace_seconds()
        try:
            data = super().validate(attrs)
        except (TokenError, InvalidToken):
            payload = _payload(raw) if grace else None
            cached = cache.get(_KEY.format(payload.get(api_settings.JTI_CLAIM))) if payload else None
            if cached and not _blacklisted(cached["refresh"]):
                return dict(cached)
            raise
        payload = _payload(raw)
        if grace and payload and "refresh" in data:
            cache.set(_KEY.format(payload.get(api_settings.JTI_CLAIM)), dict(data), timeout=grace)
        return data

"""Servis sağlık uçları — H8-01 / Issue #58.

Docker Compose healthcheck'leri ve dağıtım doğrulaması için iki uç:

* ``GET /api/health/live/``  — süreç ayakta mı (bağımlılık denetlemez; yeniden başlatma kararı için).
* ``GET /api/health/ready/`` — istek kabul etmeye hazır mı: PostgreSQL, Redis (Celery broker) ve paylaşılan önbellek
  (hız sınırları + JWT rotasyon kilidi; PDQ-AUTH) erişimi.

Uçlar kimlik doğrulama istemez; bu yüzden yanıtlarda yalnızca bileşen adı ve ``ok``/``unavailable`` durumu
bulunur. Hata metni, adres, sürüm, kullanıcı veya yapılandırma bilgisi **yazılmaz** (bilgi sızıntısı olmaz);
ayrıntı yalnızca sunucu loguna (maskelenerek) gider. Yanıtlar önbelleğe alınmaz.
"""
from __future__ import annotations

import logging

from django.db import connections
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

logger = logging.getLogger(__name__)

#: Broker denetiminin üst süresi (sn). Healthcheck aralığından kısa tutulur; asılı kalan bağlantı olmaz.
BROKER_TIMEOUT_S = 2.0


def _check_database() -> bool:
    try:
        with connections["default"].cursor() as cur:
            cur.execute("SELECT 1")
            return cur.fetchone() == (1,)
    except Exception as exc:  # noqa: BLE001 — her bağlantı hatası "hazır değil" demektir
        logger.warning("Sağlık denetimi: veritabanı erişilemiyor (%s)", type(exc).__name__)
        return False


def _check_broker() -> bool:
    from config.celery import app

    try:
        with app.connection_for_write() as conn:
            conn.ensure_connection(max_retries=1, interval_start=0, interval_step=0, timeout=BROKER_TIMEOUT_S)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Sağlık denetimi: Celery broker erişilemiyor (%s)", type(exc).__name__)
        return False


def _check_cache() -> bool:
    """Paylaşılan önbellek yazılıp okunabiliyor mu (Redis kesintisinde refresh 503 verir; hazır sayılmamalı)."""
    import uuid

    from django.core.cache import cache

    key, token = "tk:health:probe", uuid.uuid4().hex
    try:
        cache.set(key, token, timeout=5)
        return cache.get(key) == token
    except Exception as exc:  # noqa: BLE001
        logger.warning("Sağlık denetimi: önbellek erişilemiyor (%s)", type(exc).__name__)
        return False


@never_cache
@require_safe
def live(request):
    return JsonResponse({"status": "ok"})


@never_cache
@require_safe
def ready(request):
    checks = {"database": _check_database(), "broker": _check_broker(), "cache": _check_cache()}
    body = {"status": "ok", "checks": {name: "ok" if ok else "unavailable" for name, ok in checks.items()}}
    if all(checks.values()):
        return JsonResponse(body)
    # 503 gövdesi H6-02 standart hata biçimiyle uyumludur (code/detail; middleware request_id ekler).
    body.update(status="unavailable", code="service_unavailable", detail="Servis bağımlılıkları hazır değil.")
    return JsonResponse(body, status=503)

"""Uygulama sistem kontrolleri — deploy öncesi kalite çalışması (PDQ-AUTH).

``manage.py`` komutları (Compose'taki ``migrate`` servisi dahil) başlamadan önce çalışır; ``Error`` düzeyi komutu
durdurur. Böylece üretimde paylaşılmayan önbellekle sessizce başlanmaz.
"""
from __future__ import annotations

from django.conf import settings
from django.core.checks import Error, Tags, register


@register(Tags.caches)
def shared_cache_in_production(app_configs, **kwargs):
    if settings.DEBUG or getattr(settings, "ALLOW_PROCESS_LOCAL_CACHE", False):
        return []
    backend = settings.CACHES.get("default", {}).get("BACKEND", "")
    if backend.endswith(("LocMemCache", "DummyCache", "FileBasedCache")):
        return [Error(
            "Üretimde (DEBUG kapalı) süreçler arası paylaşılan önbellek yok.",
            hint=("CACHE_URL=redis://... tanımlayın. Hız sınırları ve JWT refresh rotasyon kilidi çok süreçli "
                  "dağıtımda paylaşılan önbellek gerektirir. Yalnızca tek süreçli kurulumda bilerek "
                  "ALLOW_PROCESS_LOCAL_CACHE=true kullanılabilir."),
            id="core.E001",
        )]
    return []

"""Celery uygulaması — H6-01 / Issue #45.

Asenkron analiz/test üretimi görevleri için Celery. Broker/result backend Redis'tir
(``settings.CELERY_*``). Testlerde ``CELERY_TASK_ALWAYS_EAGER=True`` ile broker olmadan senkron
çalışır. Ayarlar ``CELERY_`` ön ekiyle Django settings'ten okunur.
"""
from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")
# Tüm Celery ayarları Django settings'te CELERY_ ön ekiyle tanımlanır.
app.config_from_object("django.conf:settings", namespace="CELERY")
# Yüklü uygulamalarda tasks.py modüllerini otomatik keşfet (core.tasks).
app.autodiscover_tasks()

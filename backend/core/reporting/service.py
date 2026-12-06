"""Rapor oluşturma, saklama ve silme — PDQ-REPORT (İST-09).

Akış (istek içinde, eşzamanlı ve sınırlı): durum/bölüm doğrulama → sayı sınırı → içerik toplama → JSON veya PDF
üretimi → boyut sınırı → özel depoya yazma → ``Report`` kaydı. Kayıt oluşturulamazsa yazılan dosya silinir;
kayıt silindiğinde (doğrudan ya da analiz/proje silinmesiyle CASCADE) dosya da silinir (``signals``).
"""
from __future__ import annotations

import json
import logging
import os
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.db import transaction
from django.utils.deconstruct import deconstructible

from . import pdf
from .sections import REPORTABLE_STATUSES, ReportRequestError, collect, normalize_sections, scope_for

logger = logging.getLogger(__name__)


@deconstructible(path="core.reporting.service.ReportStorage")
class ReportStorage(FileSystemStorage):
    """URL ile sunulmayan özel rapor deposu (dosya 0600, dizin 0700). Konum her erişimde ayarlardan okunur."""

    def __init__(self):
        super().__init__(file_permissions_mode=0o600, directory_permissions_mode=0o700)

    @property
    def base_location(self):  # type: ignore[override]
        return str(settings.REPORT_STORAGE_ROOT)

    @property
    def location(self):  # type: ignore[override]
        return os.path.abspath(self.base_location)

    @property
    def base_url(self):  # type: ignore[override]
        return None

    def url(self, name):
        raise NotImplementedError("Raporlar herkese açık URL ile sunulmaz; sahiplik denetimli indirme ucu kullanılır.")


def storage() -> ReportStorage:
    return ReportStorage()


CONTENT_TYPES = {"PDF": "application/pdf", "JSON": "application/json"}


def download_name(report) -> str:
    return f"testkalkan-analiz-{report.analysis_run_id}-rapor-{report.pk}.{report.format.lower()}"


def create_report(run, fmt: str, raw_sections) -> "Report":  # noqa: F821
    from ..models import Report

    if fmt not in CONTENT_TYPES:
        raise ReportRequestError("validation_error", "Rapor biçimi PDF veya JSON olmalıdır.")
    if run.status not in REPORTABLE_STATUSES:
        raise ReportRequestError("report_not_ready", "Rapor yalnızca üretimi tamamlanmış ya da sonuçlanmış analiz için "
                                                     "hazırlanabilir.")
    sections = normalize_sections(raw_sections, run)
    limits = settings.REPORT_LIMITS
    if Report.objects.filter(analysis_run=run).count() >= limits["max_reports_per_run"]:
        raise ReportRequestError("report_limit_reached",
                                 f"Bu analiz için en fazla {limits['max_reports_per_run']} rapor saklanabilir; "
                                 "yeni rapor için eskilerden birini silin.")
    doc = collect(run, sections)
    if fmt == "JSON":
        content = (json.dumps(doc, ensure_ascii=False, indent=1, default=str) + "\n").encode("utf-8")
    else:
        label = f"TestKalkan · Analiz #{run.pk} · {pdf.format_timestamp(doc['generated_at'])}"
        content = pdf.render(doc, report_label=label)
    if len(content) > limits["max_file_bytes"]:
        raise ReportRequestError("report_too_large", "Rapor izin verilen dosya boyutunu aşıyor; daha az bölüm seçin.")
    name = storage().save(f"{run.pk}/{uuid.uuid4().hex}.{fmt.lower()}", ContentFile(content))
    try:
        with transaction.atomic():
            report = Report.objects.create(analysis_run=run, format=fmt, scope=scope_for(run), sections=sections,
                                           file_path=name.replace(os.sep, "/"), file_size_bytes=len(content))
    except Exception:
        storage().delete(name)  # yetim dosya bırakılmaz
        raise
    return report


def delete_report_file(file_path: str) -> None:
    """Dosyayı siler; zaten yoksa sessiz geçer, hata yalnızca loglanır (kayıt silmeyi engellemez)."""
    try:
        storage().delete(file_path)
    except OSError as exc:
        logger.warning("Rapor dosyası silinemedi (%s): %s", type(exc).__name__, file_path)

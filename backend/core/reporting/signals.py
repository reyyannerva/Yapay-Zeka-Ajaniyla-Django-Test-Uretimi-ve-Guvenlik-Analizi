"""Rapor kaydı silindiğinde dosyasını da sil (doğrudan silme, analiz veya proje silinmesiyle CASCADE).

Silme işlem başarıyla commit edildikten sonra yapılır: geri alınan bir işlemde dosya kaybolmaz.
"""
from __future__ import annotations

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from ..models import Report


@receiver(post_delete, sender=Report, dispatch_uid="core.reporting.delete_report_file")
def _delete_file(sender, instance: Report, **kwargs) -> None:
    from .service import delete_report_file

    path = instance.file_path
    transaction.on_commit(lambda: delete_report_file(path))

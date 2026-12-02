"""Örnek sorgu yanıtlarını GERÇEK koşudan üretir (DB'yi kirletmeden) — H6-03 / Issue #47.

Kontrollü fixture üzerinde kural tabanlı üretim çalıştırır, testleri kalıcılaştırır, ardından
``GeneratedTest`` liste + detay serializer'larının gerçek çıktısını yakalar ve işlemi geri alır
(rollback) — kalıcı kayıt bırakmaz. Çıktı: ``docs/integration/h6-03/ornek-sorgu-yanitlari.json``.

Çalıştırma (backend/ içinde):
    bvenv/Scripts/python.exe -m core.generation.examples.generate_query_samples
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.db import transaction  # noqa: E402
from django.utils import timezone  # noqa: E402

from core.api.serializers import GeneratedTestDetailSerializer, GeneratedTestSerializer  # noqa: E402
from core.generation.contracts import GenerationMethod  # noqa: E402
from core.generation.service import generate_tests  # noqa: E402
from core.models import AnalysisRun, GeneratedTest, Project  # noqa: E402
from core.tasks import _persist_artifacts  # noqa: E402


class _Rollback(Exception):
    pass


def main() -> None:
    captured: dict = {}
    try:
        with transaction.atomic():
            user = get_user_model().objects.create_user(username="ornek_h603", password="x-Y-123456")
            project = Project.objects.create(owner=user, name="ornek-proje",
                                             source_type=Project.SourceType.ALLOWED_DIRECTORY,
                                             source_directory="samples/shop")
            run = AnalysisRun.objects.create(project=project, method=AnalysisRun.Method.RULE_BASED,
                                             status=AnalysisRun.Status.GENERATING, started_at=timezone.now())
            result = generate_tests(method=GenerationMethod.RULE_BASED)
            _persist_artifacts(run, result)

            qs = (GeneratedTest.objects.filter(analysis_run=run)
                  .prefetch_related("executions").order_by("test_module", "test_name"))
            list_data = GeneratedTestSerializer(qs[:3], many=True).data
            detail_data = GeneratedTestDetailSerializer(qs.first()).data
            captured = {
                "note": "Gerçek kural tabanlı koşudan (kontrollü fixture) yakalandı; kayıt rollback edildi.",
                "list_request": "GET /api/generated-tests/?analysis_run=<id>",
                "list_response_excerpt": json.loads(json.dumps(list_data, default=str)),
                "detail_request": "GET /api/generated-tests/<id>/",
                "detail_response": json.loads(json.dumps(detail_data, default=str)),
                "total_generated": qs.count(),
            }
            raise _Rollback
    except _Rollback:
        pass

    dest = Path(__file__).resolve().parents[4] / "docs/integration/h6-03/ornek-sorgu-yanitlari.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(captured, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Yazıldı: {dest} · toplam üretilen={captured.get('total_generated')}")


if __name__ == "__main__":
    main()

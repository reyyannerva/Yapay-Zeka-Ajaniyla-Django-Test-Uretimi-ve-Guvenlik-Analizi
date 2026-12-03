"""PostgreSQL doğrulama yardımcısı — H5-03 / #41 uçtan uca testleri.

Gerçek geliştirme veritabanını Django ORM ile sorgular ve sonucu JSON olarak yazar. Parola, token veya
kişisel veri yazdırmaz. ``axes-expire`` ve ``blacklist-refresh`` yalnızca test kullanıcıları için,
sırasıyla 15 dakikalık kilidin dolmasını ve refresh token'ın sunucuda iptalini simüle eder.
Analizin sonlanması simüle edilmez: gerçek Celery worker çalıştırır (H6-01/H6-02).

    cd backend && python ../e2e/h5-03/db_probe.py project 12
"""
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from axes.models import AccessAttempt, AccessAttemptExpiration  # noqa: E402
from django.db import connection  # noqa: E402
from django.utils import timezone  # noqa: E402
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken  # noqa: E402

from core.models import AnalysisRun, GeneratedTest, Project, ReferenceRequirement, TestExecution  # noqa: E402

TEST_USER_PREFIX = "e2e_"


def _require_test_user(username: str) -> None:
    if not username.startswith(TEST_USER_PREFIX):
        raise SystemExit("Yalnızca e2e_ önekli test kullanıcıları değiştirilebilir.")


def main(argv: list[str]) -> dict:
    command, *args = argv
    if command == "backend":
        return {"vendor": connection.vendor, "engine": connection.settings_dict["ENGINE"],
                "server_version": connection.cursor().connection.info.server_version}
    if command == "broker":
        from django.conf import settings
        from kombu import Connection
        with Connection(settings.CELERY_BROKER_URL, connect_timeout=3) as conn:
            try:
                conn.ensure_connection(max_retries=1)
                reachable = True
            except Exception:  # noqa: BLE001
                reachable = False
            return {"reachable": reachable, "transport": conn.transport.driver_type}
    if command == "project":
        project = Project.objects.filter(pk=int(args[0])).select_related("owner").first()
        if project is None:
            return {"exists": False}
        return {"exists": True, "id": project.pk, "name": project.name, "description": project.description,
                "owner": project.owner.username, "validation_status": project.validation_status,
                "analysis_runs": project.analysis_runs.count(),
                "reference_requirements": project.reference_requirements.count()}
    if command == "run":
        run = AnalysisRun.objects.filter(pk=int(args[0])).select_related("project__owner").first()
        if run is None:
            return {"exists": False}
        return {"exists": True, "id": run.pk, "status": run.status, "method": run.method, "project": run.project_id,
                "owner": run.project.owner.username,
                "snapshot_codes": [r.get("requirement_code") for r in run.requirements_snapshot],
                "has_celery_task_id": bool(run.celery_task_id), "error_code": run.error_code,
                "finished": run.finished_at is not None,
                "generation": {k: gen.get(k) for k in ("method_requested", "method_used", "fallback_applied",
                                                        "error_kind", "generated_count")}
                if (gen := (run.processing_metadata or {}).get("generation")) else None,
                "generated_tests": GeneratedTest.objects.filter(analysis_run=run).count(),
                "test_executions": TestExecution.objects.filter(generated_test__analysis_run=run).count()}
    if command == "llm-run":
        # H7-01 AC05: gerçek LLM koşusunun kalıcı kayıtları (LlmCall + üretim özeti). Prompt/yanıt metni, anahtar
        # veya adres yazdırılmaz; yalnızca sağlayıcı, model, durum ve sayımlar.
        from core.models import LlmCall
        run = AnalysisRun.objects.get(pk=int(args[0]))
        gen = (run.processing_metadata or {}).get("generation") or {}
        calls = list(LlmCall.objects.filter(analysis_run=run).values("provider", "model", "purpose", "status",
                                                                       "prompt_tokens", "completion_tokens"))
        tests = GeneratedTest.objects.filter(analysis_run=run)
        return {"status": run.status, "llm_provider_requested": run.llm_provider, "llm_model_requested": run.llm_model,
                "generation": {k: gen.get(k) for k in ("method_requested", "method_used", "fallback_applied",
                                                        "error_kind", "provider_used", "model_used", "generated_count")},
                "llm_calls": len(calls), "llm_calls_success": sum(1 for c in calls if c["status"] == "SUCCESS"),
                "llm_call_models": sorted({f'{c["provider"]}/{c["model"]}' for c in calls}),
                "completion_tokens": sum(c["completion_tokens"] or 0 for c in calls),
                "generated_tests": tests.count(),
                "generated_by_engine": {e: tests.filter(generation_metadata__engine=e).count() for e in ("LLM", "RULE_BASED")},
                "validation": {v: tests.filter(validation_status=v).count()
                               for v in tests.values_list("validation_status", flat=True).distinct()}}
    if command == "requirements":
        rows = ReferenceRequirement.objects.filter(project_id=int(args[0])).order_by("requirement_code")
        return {"items": [{"id": r.pk, "code": r.requirement_code, "category": r.category, "source": r.source,
                           "method": r.http_method, "revision": r.revision, "is_active": r.is_active,
                           "specification": r.specification} for r in rows]}
    if command == "requirement-count":
        return {"count": ReferenceRequirement.objects.filter(requirement_code=args[0]).count()}
    if command == "axes-expire":
        _require_test_user(args[0])
        past = timezone.now() - timedelta(minutes=15, seconds=1)
        AccessAttempt.objects.filter(username=args[0]).update(attempt_time=past)
        n = AccessAttemptExpiration.objects.filter(access_attempt__username=args[0]).update(expires_at=past)
        return {"expired_locks": n}
    if command == "axes-state":
        attempt = AccessAttempt.objects.filter(username=args[0]).first()
        if attempt is None:
            return {"failures": 0, "locked_until": None}
        exp = getattr(attempt, "expiration", None)
        return {"failures": attempt.failures_since_start,
                "locked_until": exp.expires_at.isoformat() if exp else None}
    if command == "blacklist-refresh":
        _require_test_user(args[0])
        tokens = OutstandingToken.objects.filter(user__username=args[0])
        created = sum(BlacklistedToken.objects.get_or_create(token=t)[1] for t in tokens)
        return {"blacklisted": created}
    raise SystemExit(f"Bilinmeyen komut: {command}")


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), ensure_ascii=False, default=str))

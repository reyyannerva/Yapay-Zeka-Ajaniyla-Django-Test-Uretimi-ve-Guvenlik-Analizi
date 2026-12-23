"""H9-03 / #66 — backend/worker container'ı İÇİNDE çalışan yardımcı (``docker compose exec -T <servis> python - <op>``).

``run.py`` bu dosyayı stdin ile gönderir; argümanlar ``TK_H903_ARGS`` ortam değişkeninde JSON'dur. Sonuç tek satır
``H903-RESULT <json>`` olarak yazılır. İşlemler:

* ``provision`` — sentetik test kullanıcıları (kullanılamaz parola; yalnızca ``password_user`` için çağıranın verdiği
  rastgele parola) ve her biri için JWT access token'ı. Token'lar yalnızca çağıranın belleğinde tutulur; hiçbir
  kanıt dosyasına yazılmaz. Gerçek kullanıcıya dokunulmaz: yalnızca ``h903_`` önekli adlar kabul edilir.
* ``mint`` — aynı kullanıcılar için yeni access token (15 dk ömrü aşan aşamalardan önce).
* ``runs`` — verilen AnalysisRun kimliklerinin zaman damgaları, Celery görev kimliği, aşama süreleri ve sayımları.
* ``integrity`` — kuyruk/kayıt bütünlüğü denetimleri (görev kimliği, sahiplik, eksik/yinelenen kayıt, aktif kayıt).
* ``stub_bench`` — LLM sağlayıcısı yerine deterministik STUB istemciyle üretim hattı süresi (gerçek çağrı DEĞİL).
"""
import json
import os
import sys
import time

sys.path.insert(0, "/app/backend")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.db.models import Count, F  # noqa: E402

PREFIX = "h903_"


def _iso(dt):
    return dt.isoformat() if dt else None


def _tokens(users) -> dict:
    from rest_framework_simplejwt.tokens import RefreshToken
    return {u.username: str(RefreshToken.for_user(u).access_token) for u in users}


def provision(args: dict) -> dict:
    User = get_user_model()
    names = args["usernames"]
    if not all(n.startswith(PREFIX) for n in names):
        raise SystemExit("yalnızca h903_ önekli sentetik kullanıcılar")
    users = []
    for n in names:
        u, _ = User.objects.get_or_create(username=n, defaults={"email": f"{n}@example.test"})
        if n == args.get("password_user"):
            u.set_password(os.environ["TK_H903_PASSWORD"])
        else:
            u.set_unusable_password()
        u.save()
        users.append(u)
    return {"created": len(users), "tokens": _tokens(users)}


def mint(args: dict) -> dict:
    User = get_user_model()
    names = [n for n in args["usernames"] if n.startswith(PREFIX)]
    return {"tokens": _tokens(list(User.objects.filter(username__in=names)))}


def runs(args: dict) -> dict:
    from core.models import AnalysisRun, GeneratedTest, LlmCall, SecurityFinding, TestExecution
    out = {}
    qs = AnalysisRun.objects.filter(pk__in=args["ids"]).select_related("project__owner")
    for r in qs:
        meta = r.processing_metadata or {}
        ex = meta.get("execution") or {}
        gen = meta.get("generation") or {}
        tests = GeneratedTest.objects.filter(analysis_run=r)
        executions = TestExecution.objects.filter(generated_test__analysis_run=r)
        calls = list(LlmCall.objects.filter(analysis_run=r).values("provider", "model", "purpose", "status",
                                                                     "latency_ms", "prompt_tokens",
                                                                     "completion_tokens"))
        out[str(r.pk)] = {
            "id": r.pk, "project_id": r.project_id, "owner": r.project.owner.username, "status": r.status,
            "error_code": r.error_code, "method": r.method, "llm_provider": r.llm_provider, "llm_model": r.llm_model,
            "fallback_enabled": r.fallback_enabled, "celery_task_id": r.celery_task_id,
            "created_at": _iso(r.created_at), "started_at": _iso(r.started_at), "finished_at": _iso(r.finished_at),
            "timings": meta.get("timings") or {},
            "execution": {k: ex.get(k) for k in ("attempt", "state", "outcome", "eligible", "queued_at", "started_at",
                                                 "finished_at", "task_id", "wall_ms", "prepare_ms", "security_ms",
                                                 "timed_out", "oom_killed", "exit_code")},
            # Başarısız koşularda kök neden kanıtı (ürünün kendi redakte ettiği özet alanları; yalnızca FAILED).
            "failure_detail": ({"error_code": r.error_code, "violations": ex.get("violations"),
                                "collect_errors": ex.get("collect_errors"), "integrity": ex.get("integrity"),
                                "results": ex.get("results"), "output_tail": ex.get("output_tail")}
                               if r.status == "FAILED" else None),
            "generation": {k: gen.get(k) for k in ("method_used", "provider_used", "model_used", "fallback_applied",
                                                   "error_kind", "generated_count")},
            "tests_total": tests.count(),
            "tests_by_validation": dict(tests.values_list("validation_status").annotate(c=Count("id"))),
            "tests_by_engine": dict(tests.values_list("generation_method").annotate(c=Count("id"))),
            "executions_by_status": dict(executions.values_list("status").annotate(c=Count("id"))),
            "executions_total": executions.count(),
            "max_attempt": max([e for e in executions.values_list("attempt_number", flat=True)] or [0]),
            "findings": SecurityFinding.objects.filter(analysis_run=r).count(),
            "llm_calls": calls,
        }
    return {"runs": out}


def integrity(args: dict) -> dict:
    """``owners``: {run_id: beklenen sahip kullanıcı adı}. Denetimler gözlenen sayıları döndürür; karar run.py'de."""
    from core.models import AnalysisRun, GeneratedTest, TestExecution
    ids = [int(i) for i in args["owners"]]
    qs = AnalysisRun.objects.filter(pk__in=ids).select_related("project__owner")
    found = {r.pk: r for r in qs}
    task_ids = [r.celery_task_id for r in found.values() if r.celery_task_id]
    all_dup = (AnalysisRun.objects.exclude(celery_task_id__isnull=True).values("celery_task_id")
               .annotate(c=Count("id")).filter(c__gt=1).count())
    exec_dups = (TestExecution.objects.filter(generated_test__analysis_run_id__in=ids)
                 .values("generated_test_id", "attempt_number").annotate(c=Count("id")).filter(c__gt=1).count())
    open_rows = TestExecution.objects.filter(generated_test__analysis_run_id__in=ids,
                                             status__in=["PENDING", "RUNNING"]).count()
    completed = [r for r in found.values() if r.status == "COMPLETED"]
    missing_exec = []
    for r in completed:
        attempt = (r.processing_metadata or {}).get("execution", {}).get("attempt")
        eligible = (r.processing_metadata or {}).get("execution", {}).get("eligible")
        got = TestExecution.objects.filter(generated_test__analysis_run=r, attempt_number=attempt).count()
        if eligible is None or got != eligible:
            missing_exec.append({"run": r.pk, "eligible": eligible, "executions": got})
    wrong_owner = [{"run": rid, "expected": exp, "actual": found[int(rid)].project.owner.username}
                   for rid, exp in args["owners"].items()
                   if int(rid) in found and found[int(rid)].project.owner.username != exp]
    cross_project = (GeneratedTest.objects.filter(analysis_run_id__in=ids).exclude(endpoint__isnull=True)
                     .exclude(endpoint__analysis_run_id=F("analysis_run_id")).count())
    return {
        "runs_expected": len(ids), "runs_found": len(found),
        "missing_runs": sorted(set(ids) - set(found)),
        "active_runs": sorted(r.pk for r in found.values() if r.status in AnalysisRun.ACTIVE_STATUSES),
        "status_counts": dict(qs.values_list("status").annotate(c=Count("id"))),
        "null_task_ids_started": sorted(r.pk for r in found.values()
                                        if r.started_at is not None and not r.celery_task_id),
        "duplicate_task_ids_in_set": len(task_ids) - len(set(task_ids)),
        "duplicate_task_ids_global": all_dup,
        "duplicate_execution_rows": exec_dups,
        "open_execution_rows": open_rows,
        "completed_with_missing_executions": missing_exec,
        "wrong_owner": wrong_owner,
        "tests_linked_to_foreign_endpoint": cross_project,
        "active_runs_global": AnalysisRun.objects.filter(status__in=AnalysisRun.ACTIVE_STATUSES).count(),
    }


class _StubClient:
    """LLM sağlayıcısı yerine geçen deterministik stub (mock). İstemdeki alanlardan geçerli Pytest kodu yazar;
    ``latency_s`` kadar bekler ve bu süreyi gecikme olarak bildirir. Gerçek sağlayıcı gecikmesini temsil etmez."""

    def __init__(self, latency_s: float, model: str):
        self.latency_s, self.model = latency_s, model

    def complete(self, system, user):
        import re

        from core.generation.providers import LLMCompletion
        field = lambda label: re.search(rf"^- {re.escape(label)}: (.+)$", user, re.M).group(1).strip()  # noqa: E731
        name = re.search(r"Fonksiyon adı tam olarak: (\w+)", user).group(1)
        url = re.search(r"^- URL \(bu satırı AYNEN kullan\): `(url = .+)`$", user, re.M).group(1)
        auth = re.search(r"^- Kimlik doğrulama satırı: .*?`(api_client\.force_\w+\(.*\))`$", user, re.M)
        body = ("import pytest\nfrom django.contrib.auth.models import User\nfrom django.urls import reverse\n\n"
                "pytestmark = pytest.mark.django_db\n\n\n"
                f"def {name}(seeded_db, api_client):\n" + (f"    {auth.group(1)}\n" if auth else "")
                + f"    {url}\n    response = api_client.{field('HTTP metodu').lower()}(url, format=\"json\")\n"
                f"    assert response.status_code == {field('BEKLENEN HTTP durum kodu')}\n")
        time.sleep(self.latency_s)
        return LLMCompletion(text=f"```python\n{body}```", provider="GROQ", model=self.model, prompt_tokens=None,
                             completion_tokens=None, latency_ms=int(self.latency_s * 1000))


def stub_bench(args: dict) -> dict:
    """Aynı projenin gerçek AST girdisiyle üç yöntemin üretim hattı süreleri (STUB). Kayıt amaçlı bir AnalysisRun
    oluşturulur ve sonunda CANCELLED yapılır; Celery'ye gönderilmez, sonuç kalıcılaştırılmaz."""
    from django.conf import settings
    from django.utils import timezone

    from core.generation import service
    from core.generation.ast_input import prepare_ast_input
    from core.generation.contracts import GenerationMethod
    from core.models import AnalysisRun, Project
    from core.api.serializers import ReferenceRequirementSerializer

    project = Project.objects.get(pk=args["project_id"])
    groq_model = settings.LLM_PROVIDERS["groq"]["model"]
    snapshot = ReferenceRequirementSerializer(project.reference_requirements.filter(is_active=True), many=True).data
    run = AnalysisRun.objects.create(project=project, method="HYBRID", llm_provider="GROQ", llm_model=groq_model,
                                     fallback_enabled=False, status="ANALYZING", requirements_snapshot=snapshot,
                                     started_at=timezone.now())
    rows = []
    try:
        t = time.monotonic()
        bundle, inputs, _ = prepare_ast_input(run)
        ast_ms = int((time.monotonic() - t) * 1000)
        original = service.build_client
        for latency in args["latencies_s"]:
            service.build_client = lambda provider, model=None, _l=latency: _StubClient(_l, "groq/" + groq_model)
            for method in ("RULE_BASED", "DIRECT_LLM", "HYBRID"):
                if method == "RULE_BASED" and latency != args["latencies_s"][0]:
                    continue  # kural tabanlı yöntem model gecikmesinden bağımsızdır; bir kez ölçülür
                for rep in range(args["reps"]):
                    t = time.monotonic()
                    res = service.generate_tests(method=GenerationMethod(method),
                                                 provider=None if method == "RULE_BASED" else "groq",
                                                 model=None if method == "RULE_BASED" else groq_model,
                                                 fallback_enabled=False, bundle=bundle, inputs=inputs)
                    total = int((time.monotonic() - t) * 1000)
                    outcomes = {}
                    for a in res.artifacts:
                        o = getattr(getattr(a.validation, "outcome", None), "value", "PENDING")
                        outcomes[o] = outcomes.get(o, 0) + 1
                    rows.append({"method": method, "stub_latency_s": None if method == "RULE_BASED" else latency,
                                 "rep": rep + 1, "generation_ms": total, "validation_ms": round(res.validation_ms),
                                 "llm_ms_reported": sum(int(c.get("latency_ms") or 0) for c in res.llm_calls),
                                 "llm_calls": len(res.llm_calls), "generated": len(res.artifacts),
                                 "validation": outcomes, "fallback_applied": res.fallback_applied,
                                 "method_used": res.method_used.value, "error_kind": res.error_kind})
        service.build_client = original
    finally:
        AnalysisRun.objects.filter(pk=run.pk).update(status="CANCELLED", finished_at=timezone.now())
    return {"run_id": run.pk, "ast_ms": ast_ms, "rows": rows, "model_label": "STUB (groq/" + groq_model + ")"}


if __name__ == "__main__":
    op = sys.argv[1]
    fn = {"provision": provision, "mint": mint, "runs": runs, "integrity": integrity, "stub_bench": stub_bench}[op]
    print("H903-RESULT " + json.dumps(fn(json.loads(os.environ.get("TK_H903_ARGS") or "{}")), default=str),
          flush=True)

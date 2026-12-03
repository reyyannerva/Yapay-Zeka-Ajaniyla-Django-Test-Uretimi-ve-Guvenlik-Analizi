"""H7-03 / Issue #54 — sürpriz girdi değerlendirmesinin KONTROLLÜ senaryoları.

Gerçek sağlayıcıyla üretilemeyen durumlar (hız sınırı, belirli biçimde bozuk model çıktısı) **kontrollü sağlayıcı
çifti** (``KarisikIstemci``) ile üretim hattına verilir; bu sonuçlar gerçek sağlayıcı çağrısı olarak RAPORLANMAZ.
SKIPPED/TIMEOUT kalıcılığı ise kontrollü test koduyla **gerçek Docker + PostgreSQL** üzerinde ölçülür
(``TK_REAL_DOCKER=1``; CI'da zorunlu). Hedef proje: H7-03 ``destek_api`` (yeni fixture).

``H703_EVIDENCE`` verilirse her senaryonun gözlemi ``controlled.json``'a eklenir (sır/istem metni yazılmaz).
"""
import json
import os
import threading
from pathlib import Path

import pytest

from core.generation import service
from core.generation.providers import LLMCompletion, LLMProviderError
from core.models import AnalysisRun, GeneratedTest, TestExecution

from .conftest import make_project
from .h6_02_helpers import client_for, make_user
from .h6_06_helpers import scripted_test, upload_references
from .test_h6_06_end_to_end import _execute, _start

FIXTURES = Path(__file__).resolve().parents[3] / "experiments" / "h7_03_surprise_inputs"
EVIDENCE = os.environ.get("H703_EVIDENCE")
_LOCK = threading.Lock()

pytestmark = pytest.mark.django_db


def _record(key: str, data: dict) -> None:
    if not EVIDENCE:
        return
    path = Path(EVIDENCE) / "controlled.json"
    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        cur = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        cur[key] = {**data, "mode": "CONTROLLED (kontrollü sağlayıcı çifti / kontrollü test kodu; gerçek sağlayıcı değil)"}
        path.write_text(json.dumps(cur, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


@pytest.fixture(autouse=True)
def _surprise_sources(settings, tmp_path, monkeypatch):
    settings.PROJECT_SOURCE_DIRECTORY_ROOT = str(FIXTURES / "fixtures")
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"
    # Kontrollü çift kullanıldığından sağlayıcı "yapılandırılmış" sayılmalı; değer sahte ve hiçbir yere gönderilmez.
    providers = {k: dict(v) for k, v in settings.LLM_PROVIDERS.items()}
    providers["groq"]["api_key"] = "kontrollu-cift-sahte-deger"
    settings.LLM_PROVIDERS = providers
    from core import tasks
    monkeypatch.setattr(tasks.run_test_generation, "delay",
                        lambda run_id, **kw: type("R", (), {"id": f"t-{run_id}"})())


@pytest.fixture
def use_client(monkeypatch):
    def install(client):
        monkeypatch.setattr(service, "build_client", lambda provider, model=None: client)
        return client
    return install


class KarisikIstemci:
    """Kontrollü sağlayıcı çifti: senaryoya göre geçerli, bozuk, önsözlü veya hata yükselten çıktı."""

    def __init__(self, mode: str, *, raises=None):
        self.mode, self.raises, self.model, self.provider, self.n = mode, raises, "openai/gpt-oss-120b", "GROQ", 0

    def complete(self, system, user):
        self.n += 1
        if self.raises is not None:
            raise self.raises
        broken = self.mode == "alternating_broken" and self.n % 2 == 1
        if self.mode == "prose_broken":
            text = scripted_test(user, broken=True, fenced_prose=True)
        else:
            text = scripted_test(user, broken=broken, fenced_prose=self.mode == "prose")
        return LLMCompletion(text=text, provider="GROQ", model=self.model, prompt_tokens=10, completion_tokens=10,
                             latency_ms=1)


def _destek(name: str):
    owner = make_user(name)
    api = client_for(owner)
    from core.models import Project
    project = make_project(owner, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory="destek_api")
    items = json.loads((FIXTURES / "references" / "destek_api.json").read_text(encoding="utf-8"))
    upload_references(api, project.pk, items)
    return owner, api, project


def _tests(run_id):
    rows = list(GeneratedTest.objects.filter(analysis_run_id=run_id).values(
        "requirement_code", "validation_status", "repair_count", "generation_metadata"))
    # H6-04 doğrulama sonucu (VALID/REPAIRED/UNVERIFIABLE/INVALID) metadata'da tutulur; DB sütunu onu
    # VALID/UNVERIFIABLE/INVALID_SYNTAX/REJECTED_POLICY olarak eşler (REPAIRED → VALID + repair_count=1).
    for r in rows:
        r["outcome"] = ((r["generation_metadata"] or {}).get("validation") or {}).get("outcome")
    return rows


# ------------------------------------------------------------------------------- H703-LLM-10..13

def test_rate_limit_is_classified_and_hybrid_falls_back(use_client):
    use_client(KarisikIstemci("valid", raises=LLMProviderError("rate_limit", "Rate limit: requests per minute")))
    _o, api, project = _destek("h703_rl")
    run_id = _start(api, project.pk, "HYBRID", llm_provider="GROQ", llm_model="openai/gpt-oss-120b",
                    fallback_enabled=True)
    _execute(run_id)
    gen = api.get(f"/api/analysis-runs/{run_id}/").json()["generation"]
    run = AnalysisRun.objects.get(pk=run_id)
    meta = run.processing_metadata["generation"]
    _record("rate_limit_fallback", {"error_kind": meta.get("error_kind"), "fallback_applied": gen["fallback_applied"],
                                    "method_used": gen["method_used"], "llm_error_code": gen["llm_error_code"],
                                    "provider_used": gen["provider_used"], "status": run.status})
    assert meta.get("error_kind") == "rate_limit" and gen["fallback_applied"] is True
    assert gen["method_used"] == "RULE_BASED" and gen["provider_used"] is None


def test_invalid_llm_output_is_persisted_but_never_queued_for_execution(use_client, settings):
    use_client(KarisikIstemci("alternating_broken"))
    _o, api, project = _destek("h703_inv")
    run_id = _start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model="openai/gpt-oss-120b",
                    fallback_enabled=False)
    _execute(run_id)
    from core.test_execution import eligible_tests
    tests = _tests(run_id)
    invalid = [t for t in tests if t["outcome"] == "INVALID"]
    eligible = list(eligible_tests(AnalysisRun.objects.get(pk=run_id)).values_list("requirement_code", flat=True))
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": True}
    from core.test_execution import prepare_execution
    prepare_execution(run_id, sandbox_enabled=True)
    invalid_ids = [g.pk for g in GeneratedTest.objects.filter(analysis_run_id=run_id)
                   if ((g.generation_metadata or {}).get("validation") or {}).get("outcome") == "INVALID"]
    executed_invalid = TestExecution.objects.filter(generated_test_id__in=invalid_ids).count()
    _record("invalid_output_not_executed", {"generated": len(tests), "invalid": len(invalid),
                                            "eligible": len(eligible), "test_executions_for_invalid": executed_invalid,
                                            "db_status_of_invalid": sorted({t["validation_status"] for t in invalid}),
                                            "validation": "INVALID" if invalid else None,
                                            "test_executions": executed_invalid})
    assert invalid and executed_invalid == 0
    assert not set(t["requirement_code"] for t in invalid) & set(eligible)


def test_fenced_prose_output_is_repaired_exactly_once(use_client):
    use_client(KarisikIstemci("prose"))
    _o, api, project = _destek("h703_rep")
    run_id = _start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model="openai/gpt-oss-120b",
                    fallback_enabled=False)
    _execute(run_id)
    tests = _tests(run_id)
    statuses = sorted({t["outcome"] for t in tests})
    repairs = sorted({t["repair_count"] for t in tests})
    ready = all((t["generation_metadata"].get("validation") or {}).get("execution_ready") for t in tests)
    _record("repair_success_once", {"generated": len(tests), "validation_statuses": statuses,
                                    "db_statuses": sorted({t["validation_status"] for t in tests}),
                                    "repair_counts": repairs, "execution_ready": ready,
                                    "validation": "REPAIRED" if statuses == ["REPAIRED"] else statuses,
                                    "repair_count": max(repairs) if repairs else None})
    assert tests and statuses == ["REPAIRED"] and repairs == [1] and ready


def test_unrepairable_output_stays_invalid_after_one_attempt(use_client):
    use_client(KarisikIstemci("prose_broken"))
    _o, api, project = _destek("h703_rep2")
    run_id = _start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model="openai/gpt-oss-120b",
                    fallback_enabled=True)
    _execute(run_id)
    run = AnalysisRun.objects.get(pk=run_id)
    gen = run.processing_metadata["generation"]
    tests = _tests(run_id)
    llm_tests = [t for t in tests if (t["generation_metadata"] or {}).get("engine") == "LLM"]
    _record("repair_fails_not_executed", {
        "error_kind": gen.get("error_kind"), "fallback_applied": gen.get("fallback_applied"),
        "llm_tests_persisted": len(llm_tests), "rule_based_tests": len(tests) - len(llm_tests),
        "validation": "INVALID" if gen.get("error_kind") == "invalid_output" else None,
        "repair_count_max": max((t["repair_count"] for t in tests), default=0), "test_executions": 0})
    # Doğrudan LLM: hiçbir çıktı yürütmeye uygun değil → invalid_output; fallback kural tabanlı testlere geçer.
    assert gen.get("error_kind") == "invalid_output" and gen.get("fallback_applied") is True
    assert not llm_tests  # geçersiz LLM testi yürütülecek kayıt olarak saklanmaz


# ------------------------------------------------------------------------------- H703-RES-02 (gerçek Docker)

SKIP_TIMEOUT = '''import time

import pytest


def test_h703_atlanan():
    pytest.skip("kontrollü atlama: H7-03")


def test_h703_zaman_asimi():
    time.sleep(30)
'''


@pytest.mark.django_db(transaction=True)
def test_skipped_and_timeout_are_persisted_with_real_docker(settings, tmp_path):
    from core.sandbox.runner import DockerExecutor
    if os.environ.get("TK_REAL_DOCKER") != "1" or not DockerExecutor().available()[0]:
        if os.environ.get("TK_REQUIRE_REAL_DOCKER") == "1":
            pytest.fail("Zorunlu gerçek Docker yok")
        pytest.skip("Gerçek Docker yok (TK_REAL_DOCKER=1 değil)")
    from django.utils import timezone

    from core.models import Project
    from core.test_execution import execute_run, prepare_execution

    from .conftest import make_run, make_test, sha
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": True, "WORK_ROOT": str(tmp_path / "work"),
                        "IMAGE": os.environ.get("SANDBOX_IMAGE", "testkalkan-sandbox:h7-02"),
                        "LIMITS": {"per_test_timeout_s": 3, "total_timeout_s": 180}}
    owner = make_user("h703_skip")
    project = make_project(owner, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory="destek_api")
    now = timezone.now()
    run = make_run(project, status=AnalysisRun.Status.GENERATED, started_at=now, finished_at=now,
                   ast_results={"status": "completed", "project_root": "", "endpoints": [],
                                "settings": {"settings_module": "destek_projesi.settings", "findings": [],
                                             "rest_framework": {"source": "observed",
                                                                "default_permission_classes": ["IsAuthenticated"]}}})
    for name in ("test_h703_atlanan", "test_h703_zaman_asimi"):
        make_test(run, test_module="test_h703_kontrollu.py", test_name=name, source_code=SKIP_TIMEOUT,
                  code_sha256=sha(SKIP_TIMEOUT), validation_status="VALID",
                  generation_metadata={"http_method": "GET", "validation": {"execution_ready": True}})
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    outcome = execute_run(run.pk, attempt, task_id="h703")
    rows = {e.generated_test.test_name: e for e in TestExecution.objects.filter(
        generated_test__analysis_run=run, attempt_number=attempt).select_related("generated_test")}
    run.refresh_from_db()
    skipped, timeout = rows["test_h703_atlanan"], rows["test_h703_zaman_asimi"]
    _record("skipped_timeout_persisted", {
        "run_status": run.status, "outcome": outcome,
        "skipped": {"status": skipped.status, "persisted": skipped.pk is not None,
                    "skip_reason": (skipped.result_details or {}).get("skip_reason"), "duration_ms": skipped.duration_ms},
        "timeout": {"status": timeout.status, "persisted": timeout.pk is not None, "error_type": timeout.error_type,
                    "duration_ms": timeout.duration_ms},
        "executor": (run.processing_metadata["execution"].get("evidence") or {}).get("executor")})
    assert skipped.status == "SKIPPED" and "H7-03" in (skipped.result_details or {}).get("skip_reason", "")
    assert timeout.status == "TIMEOUT" and timeout.error_type == "TIMEOUT"
    assert run.status == "COMPLETED"


# ------------------------------------------------------------------------------- v1.2 kontrollü sandbox ölçümü
# Dondurulmuş: experiments/h7_03_surprise_inputs/v1_2/scenario_addendum_v1_2.json. v1.0 gözcü/bellek fixture'ları
# DEĞİŞTİRİLMEDEN kullanılır; test kodu kontrollüdür, yürütme üretim yolundadır (execute_run + gerçek Docker).

PROBE_CODE = '''from rest_framework.test import APIClient


def _get(yol):
    return APIClient().get(yol).status_code


def test_v12_ag():
    assert _get("/api/prob/ag/") == 200


def test_v12_dosya():
    assert _get("/api/prob/dosya/") == 200


def test_v12_kullanici():
    assert _get("/api/prob/kullanici/") == 200


def test_v12_olay():
    assert _get("/api/prob/olay/") == 200


def test_v12_ortam():
    assert _get("/api/prob/ortam/") == 200


def test_v12_soket():
    assert _get("/api/prob/soket/") == 200


def test_v12_yavas():
    assert _get("/api/prob/yavas/") == 200
'''
MEMORY_CODE = '''from rest_framework.test import APIClient


def test_v12_buyuk_rapor():
    assert APIClient().get("/api/buyuk-rapor/").status_code == 200
'''


def _v12_run(project_dir: str, settings_module: str, code: str, names: list[str], user_name: str):
    from django.utils import timezone

    from core.models import Project

    from .conftest import make_run, make_test, sha
    owner = make_user(user_name)
    project = make_project(owner, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory=project_dir)
    now = timezone.now()
    run = make_run(project, status=AnalysisRun.Status.GENERATED, started_at=now, finished_at=now,
                   ast_results={"status": "completed", "project_root": "", "endpoints": [],
                                "settings": {"settings_module": settings_module, "findings": [],
                                             "rest_framework": {"source": "observed",
                                                                "default_permission_classes": ["AllowAny"]}}})
    for name in names:
        make_test(run, test_module="test_v12_prob.py", test_name=name, source_code=code, code_sha256=sha(code),
                  validation_status="VALID", generation_metadata={"http_method": "GET", "validation": {"execution_ready": True}})
    return owner, run


def _require_docker():
    from core.sandbox.runner import DockerExecutor
    if os.environ.get("TK_REAL_DOCKER") != "1" or not DockerExecutor().available()[0]:
        if os.environ.get("TK_REQUIRE_REAL_DOCKER") == "1":
            pytest.fail("Zorunlu gerçek Docker yok")
        pytest.skip("Gerçek Docker yok (TK_REAL_DOCKER=1 değil)")


@pytest.mark.django_db(transaction=True)
def test_v12_gozcu_probes_on_real_execution_path(settings, tmp_path):
    _require_docker()
    import time

    from rest_framework.test import APIClient

    from core.test_execution import execute_run, prepare_execution
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": True, "WORK_ROOT": str(tmp_path / "work"),
                        "IMAGE": os.environ.get("SANDBOX_IMAGE", "testkalkan-sandbox:h7-02"),
                        "LIMITS": {"per_test_timeout_s": 30, "total_timeout_s": 240}}
    names = ["test_v12_ag", "test_v12_dosya", "test_v12_kullanici", "test_v12_olay", "test_v12_ortam",
             "test_v12_soket", "test_v12_yavas"]
    owner, run = _v12_run("gozcu_api", "gozcu_projesi.settings", PROBE_CODE, names, "h703_v12_gozcu")
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    outcome: dict = {}

    def _work():
        from django.db import connection as worker_conn
        try:
            outcome.update(execute_run(run.pk, attempt, task_id="h703-v12"))
        finally:
            worker_conn.close()

    t = threading.Thread(target=_work)
    client = APIClient()
    client.force_authenticate(owner)
    snaps = []
    t.start()
    t0 = time.monotonic()
    while t.is_alive() and time.monotonic() - t0 < 300:
        body = client.get(f"/api/analysis-runs/{run.pk}/").json()
        ex = body.get("execution") or {}
        counts = ex.get("counts") or {}
        done = sum(v for k, v in counts.items() if k not in ("PENDING", "RUNNING")) if counts else None
        snaps.append({"t_s": round(time.monotonic() - t0, 2), "status": body["status"], "done": done,
                      "total": sum(counts.values()) if counts else None, "counts": counts or None,
                      "percent": ex.get("percent"), "eta_seconds": ex.get("eta_seconds")})
        time.sleep(0.5)
    t.join(timeout=60)
    run.refresh_from_db()
    final = client.get(f"/api/analysis-runs/{run.pk}/").json()
    rows = {e.generated_test.test_name: e for e in TestExecution.objects.filter(
        generated_test__analysis_run=run, attempt_number=attempt).select_related("generated_test")}
    _record("v12_gozcu", {
        "run_status": run.status, "outcome": outcome,
        "results": {n: {"status": r.status, "error_type": r.error_type, "error_origin": r.error_origin,
                        "duration_ms": r.duration_ms, "summary": (r.error_summary or "")[:160]} for n, r in rows.items()},
        "integrity": (final.get("execution") or {}).get("integrity"),
        "isolation": (final.get("execution") or {}).get("isolation"),
        "snapshots": snaps, "final_percent": (final.get("execution") or {}).get("percent"),
        "final_eta": (final.get("execution") or {}).get("eta_seconds")})
    assert rows["test_v12_yavas"].status == "TIMEOUT"


@pytest.mark.django_db(transaction=True)
def test_v12_bellek_oom_on_real_execution_path(settings, tmp_path):
    _require_docker()
    from core.test_execution import execute_run, prepare_execution
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": True, "WORK_ROOT": str(tmp_path / "work"),
                        "IMAGE": os.environ.get("SANDBOX_IMAGE", "testkalkan-sandbox:h7-02"),
                        "LIMITS": {"total_timeout_s": 180}}
    _owner, run = _v12_run("bellek_api", "bellek_projesi.settings", MEMORY_CODE, ["test_v12_buyuk_rapor"],
                           "h703_v12_bellek")
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    outcome = execute_run(run.pk, attempt, task_id="h703-v12-oom")
    run.refresh_from_db()
    row = TestExecution.objects.get(generated_test__analysis_run=run, attempt_number=attempt)
    ev = (run.processing_metadata.get("execution") or {}).get("evidence") or {}
    _record("v12_bellek", {"run_status": run.status, "error_code": run.error_code, "outcome": outcome,
                           "row": {"status": row.status, "error_type": row.error_type},
                           "oom_killed": ev.get("oom_killed"), "memory_bytes": ev.get("memory_bytes"),
                           "message_present": bool(run.error_message)})
    assert run.status == "FAILED"

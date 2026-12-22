"""H8-04 / Issue #61 — yapılandırılmış loglar, kayıt ilişkilendirme, hata sınıflandırma ve hassas veri maskeleme.

Loglar, dağıtımdaki işleyiciyle **aynı** filtre ve biçimlendirici zinciriyle (RedactingFilter → ContextFilter →
JsonFormatter) yakalanır ve JSON olarak ayrıştırılır; yani testler log akışına gerçekten yazılacak metni denetler
(pytest ``caplog`` maskelenmemiş kaydı görür, burada kullanılmaz). LLM sağlayıcıları ve sandbox sahtedir
(mock): gerçek model/Docker çağrısı yoktur; gerçek dağıtım senaryoları docs/deployment/h8-04'te raporlanır.
"""
from __future__ import annotations

import io
import json
import logging
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from core import tasks
from core.generation import service
from core.generation.contracts import GenerationMethod
from core.generation.providers import LLMCompletion, LLMProviderError
from core.models import AnalysisRun
from core.observability import (ContextFilter, JsonFormatter, TextFormatter, build_logging_config, log_context,
                                log_event)
from core.security.logging import RedactingFilter

from .conftest import make_project, make_run
from .h6_02_helpers import ALL_CANARIES, CANARY_GROQ, CANARY_JWT, CANARY_PASSWORD, client_for, make_user
from .h7_02_helpers import FakeExecutor, generated_run, nodeid, sandbox_on, script
from .zipkit import build_zip, valid_django_zip

REPO = Path(__file__).resolve().parents[3]
User = get_user_model()
PASSWORD = "Gizli-Parola-123"
PROMPT_CANARY = "PROMPT-ICERIGI-CANARY-7731"


class Captured:
    def __init__(self, stream: io.StringIO):
        self.stream = stream

    @property
    def text(self) -> str:
        return self.stream.getvalue()

    @property
    def records(self) -> list[dict]:
        return [json.loads(line) for line in self.text.splitlines() if line.startswith("{")]

    def events(self, name: str) -> list[dict]:
        return [r for r in self.records if r["event"] == name]

    def one(self, name: str) -> dict:
        found = self.events(name)
        assert len(found) == 1, (name, [r["event"] for r in self.records])
        return found[0]


@pytest.fixture
def logs():
    """Dağıtımdaki zincirle (maskeleme + bağlam + JSON) kök logger'a ulaşan tüm kayıtları yakalar."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RedactingFilter())
    handler.addFilter(ContextFilter())
    handler.setFormatter(JsonFormatter())
    root, core = logging.getLogger(), logging.getLogger("core")
    old_level = core.level
    root.addHandler(handler)  # core.* ve üçüncü taraf (django.request, celery) kayıtları kökte toplanır
    core.setLevel(logging.DEBUG)
    try:
        yield Captured(stream)
    finally:
        root.removeHandler(handler)
        core.setLevel(old_level)


# ====================================================================== ortak biçim ve seviyeler

def test_json_record_has_common_schema_and_context_ids(logs):
    with log_context(analysis_run_id=42, task_id="task-abc"):
        log_event(logging.getLogger("core.demo"), logging.INFO, "demo.event", "Örnek olay", count=3)
    rec = logs.one("demo.event")
    assert set(rec) >= {"ts", "level", "service", "logger", "event", "message", "request_id", "analysis_run_id",
                        "task_id", "fields"}
    assert (rec["level"], rec["service"], rec["logger"]) == ("INFO", "backend", "core.demo")
    assert (rec["analysis_run_id"], rec["task_id"], rec["request_id"]) == (42, "task-abc", None)
    assert rec["fields"] == {"count": 3} and rec["ts"].endswith("Z")


def test_service_name_comes_from_environment(logs, monkeypatch):
    monkeypatch.setenv("SERVICE_NAME", "worker")
    logging.getLogger("core.demo").warning("düz kayıt")
    rec = logs.records[-1]
    assert rec["service"] == "worker" and rec["event"] == "log"  # olay adı verilmeyen kayıt da aynı şemada


def test_text_format_carries_same_fields():
    record = logging.LogRecord("core.demo", logging.INFO, __file__, 1, "mesaj", (), None)
    record.event, record.fields = "demo.event", {"n": 1}
    ContextFilter().filter(record)
    line = TextFormatter().format(record)
    assert "event=demo.event" in line and "run=-" in line and 'n=1' in line and line.endswith("n=1")


def test_log_levels_and_format_are_validated_from_environment(monkeypatch):
    from config.env import env_choice, env_log_level
    monkeypatch.setenv("LOG_LEVEL", "debug")
    assert env_log_level("LOG_LEVEL", "WARNING") == "DEBUG"
    monkeypatch.setenv("LOG_LEVEL", "20")  # Celery CELERY_LOG_LEVEL'ı sayısal değerle yeniden yazar
    assert env_log_level("LOG_LEVEL", "WARNING") == "INFO"
    for bad in ("VERBOSE", "25"):
        monkeypatch.setenv("LOG_LEVEL", bad)
        with pytest.raises(ImproperlyConfigured, match="LOG_LEVEL"):
            env_log_level("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("LOG_FORMAT", "JSON")
    assert env_choice("LOG_FORMAT", "text", ("json", "text")) == "json"
    monkeypatch.setenv("LOG_FORMAT", "xml")
    with pytest.raises(ImproperlyConfigured, match="LOG_FORMAT"):
        env_choice("LOG_FORMAT", "text", ("json", "text"))
    cfg = build_logging_config(log_format="json", root_level="ERROR", core_level="DEBUG",
                               extra_loggers={"celery": "INFO"})
    assert cfg["root"]["level"] == "ERROR" and cfg["loggers"]["core"]["level"] == "DEBUG"
    assert cfg["handlers"]["console"]["formatter"] == "json"
    assert cfg["handlers"]["console"]["stream"] == "ext://sys.stderr"
    assert cfg["handlers"]["console"]["filters"] == ["redact", "context"]  # maskeleme her zaman önce


def test_active_settings_use_validated_logging_config(settings):
    assert settings.LOG_FORMAT in ("json", "text")
    console = settings.LOGGING["handlers"]["console"]
    assert console["filters"] == ["redact", "context"]
    assert settings.LOGGING["loggers"]["celery"]["level"] in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
    # Bandit eklenti yükleyicisinin isteğe bağlı biçimlendirici uyarısı sahte ERROR üretmez (canlı dağıtımda görüldü).
    assert settings.LOGGING["loggers"]["stevedore.extension"]["level"] == "CRITICAL"


# ====================================================================== hassas veri maskeleme

def test_secrets_are_masked_in_message_fields_and_traceback(logs):
    logger = logging.getLogger("core.demo")
    log_event(logger, logging.WARNING, "demo.secret", f"anahtar {CANARY_GROQ} jwt {CANARY_JWT}",
              note=f"password={CANARY_PASSWORD}", refresh_token="duz-deger-123", smtp_password="kisa",
              prompt=PROMPT_CANARY, nested={"items": [CANARY_GROQ]}, prompt_version="v2", total_tokens=7)
    try:
        raise RuntimeError(f"bağlantı redis://:{CANARY_PASSWORD}@redis:6379/0 başarısız")
    except RuntimeError:
        logger.error("hata oluştu", exc_info=True)
    text = logs.text
    for canary in (*ALL_CANARIES, PROMPT_CANARY, "duz-deger-123"):
        assert canary not in text, canary
    rec = logs.one("demo.secret")
    assert rec["fields"]["refresh_token"] == "***" and rec["fields"]["prompt"] == "***"
    assert rec["fields"]["prompt_version"] == "v2" and rec["fields"]["total_tokens"] == 7  # teşhis alanı korunur
    assert "RuntimeError" in logs.records[-1]["exc"]  # yığın izi var, gizli değer yok


def test_provider_account_identifiers_are_masked():
    from core.security.redaction import redact
    msg = ("Rate limit reached for model in organization org_01kabcdefghijklmnopqrstu service tier on_demand; "
           "consumer projects/123456789012 quota exceeded")
    out = redact(msg)
    assert "org_01kabcdef" not in out and "123456789012" not in out and "Rate limit reached" in out


# ====================================================================== API isteği → request_id

@pytest.mark.django_db
def test_api_request_is_logged_with_request_id_without_query_or_body(logs):
    owner = make_user("log_istek")
    api = client_for(owner)
    resp = api.get("/api/analysis-runs/?token=GIZLI-SORGU-123", HTTP_X_REQUEST_ID="istek-0001-abcd")
    assert resp.status_code == 200
    rec = [r for r in logs.events("http.request") if r["fields"]["path"] == "/api/analysis-runs/"][-1]
    assert rec["request_id"] == "istek-0001-abcd" and rec["fields"]["status"] == 200
    assert rec["fields"]["user_id"] == owner.pk and rec["level"] == "INFO"
    assert "GIZLI-SORGU-123" not in logs.text and "Bearer" not in logs.text


@pytest.mark.django_db
def test_health_checks_are_debug_and_errors_are_warning(logs):
    client = APIClient()
    client.get("/api/health/live/")
    client.get("/api/analysis-runs/")  # kimliksiz → 401
    levels = {r["fields"]["path"]: r["level"] for r in logs.events("http.request")}
    assert levels["/api/health/live/"] == "DEBUG" and levels["/api/analysis-runs/"] == "WARNING"


# ====================================================================== kimlik doğrulama olayları

@pytest.fixture
def account(db):
    return User.objects.create_user(username="log_merve", password=PASSWORD, email="log.merve@example.test")


def _login(api, username, password):
    return api.post(reverse("auth:login"), {"username": username, "password": password}, format="json")


def test_login_success_failure_and_lockout_events_without_credentials(logs, account, settings):
    api = APIClient()
    assert _login(api, "log_merve", PASSWORD).status_code == 200
    ok = logs.one("auth.login.succeeded")
    assert ok["fields"]["user_id"] == account.pk and ok["fields"]["client_ip"]
    typo_password = "Yanlis-Parola-555"
    for _ in range(settings.AXES_FAILURE_LIMIT):
        _login(api, "log_merve", typo_password)
    failed = logs.events("auth.login.failed")
    assert len(failed) == settings.AXES_FAILURE_LIMIT and all(r["level"] == "WARNING" for r in failed)
    assert len({r["fields"]["username_hash"] for r in failed}) == 1  # aynı hesabın denemeleri ilişkilendirilir
    locked = logs.one("auth.account.locked")
    assert locked["fields"]["username_hash"] == failed[0]["fields"]["username_hash"]
    for secret in ("log_merve", PASSWORD, typo_password):
        assert secret not in logs.text


def test_password_reset_events_never_contain_email_link_or_token(logs, account, mailoutbox):
    api = APIClient()
    api.post(reverse("auth:password-reset"), {"email": account.email}, format="json")
    req = logs.one("auth.password_reset.requested")
    assert req["fields"]["emails_sent"] == 1 and req["fields"]["emails_failed"] == 0
    body = mailoutbox[0].body
    token = body.split("token=")[1].split()[0]
    assert account.email not in logs.text and token not in logs.text and "uid=" not in logs.text
    api.post(reverse("auth:password-reset-confirm"), {"uid": "x", "token": "y", "new_password": "Yeni-Parola-987"},
             format="json")
    assert logs.one("auth.password_reset.rejected")["fields"]["reason"] == "invalid_link"


def test_reset_mail_failure_is_logged_and_response_stays_generic(logs, account, monkeypatch):
    from core.auth import views as auth_views

    def broken(*a, **k):
        raise ConnectionRefusedError(f"SMTP AUTH failed for user:{CANARY_PASSWORD}")
    monkeypatch.setattr(auth_views, "send_mail", broken)
    resp = APIClient().post(reverse("auth:password-reset"), {"email": account.email}, format="json")
    assert resp.status_code == 200 and resp.json()["detail"].startswith("E-posta kayıtlıysa")
    fail = logs.one("auth.password_reset.mail_failed")
    assert fail["level"] == "ERROR" and fail["fields"]["exception_type"] == "ConnectionRefusedError"
    assert logs.one("auth.password_reset.requested")["fields"]["emails_failed"] == 1
    assert CANARY_PASSWORD not in logs.text


# ====================================================================== proje yükleme ve analiz başlatma

@pytest.fixture
def uploader(db, tmp_path, settings):
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"
    owner = make_user("log_yukleyen")
    return owner, client_for(owner)


def _upload(api, data, name="Log Projesi"):
    return api.post(reverse("projects:project-list"),
                    {"name": name, "archive": SimpleUploadedFile("proje.zip", data, "application/zip")},
                    format="multipart")


def test_project_upload_and_rejection_are_logged_without_file_contents(logs, uploader):
    owner, api = uploader
    assert _upload(api, valid_django_zip()).status_code == 201
    up = logs.one("project.uploaded")
    assert up["fields"]["owner_id"] == owner.pk and up["fields"]["file_count"] > 0
    resp = _upload(api, build_zip({"README.md": "GIZLI-ICERIK-42", "app.py": "print(1)"}), name="Reddedilen")
    assert resp.status_code == 400
    rej = logs.one("project.upload_rejected")
    assert rej["level"] == "WARNING" and rej["fields"]["reason_code"] == resp.json()["archive"][0]["code"]
    assert "GIZLI-ICERIK-42" not in logs.text and "README.md" not in logs.text
    # Django'nun kendi 4xx kaydı da aynı istek kimliğini taşır (ara katman bağlamı kapandıktan sonra yazılsa bile).
    bad = [r for r in logs.records if r["logger"] == "django.request"]
    assert bad and bad[-1]["request_id"] == rej["request_id"]


@pytest.mark.django_db
def test_analysis_start_is_logged_with_request_and_task_ids(logs, monkeypatch):
    owner = make_user("log_baslatan")
    project = make_project(owner)

    class _Result:
        id = "celery-task-123"
    monkeypatch.setattr(tasks.run_test_generation, "delay", lambda *a, **k: _Result())
    resp = client_for(owner).post("/api/analysis-runs/", {"project": project.id, "method": "RULE_BASED"},
                                  format="json", HTTP_X_REQUEST_ID="istek-baslat-0001")
    assert resp.status_code == 201
    created, started = logs.one("analysis.created"), logs.one("analysis.started")
    assert created["analysis_run_id"] == started["analysis_run_id"] == resp.json()["id"]
    assert started["request_id"] == created["request_id"] == "istek-baslat-0001"
    assert started["fields"]["celery_task_id"] == "celery-task-123" and started["fields"]["method"] == "RULE_BASED"


# ====================================================================== Celery görevi + durum geçişleri + üretim

@pytest.mark.django_db
def test_task_events_and_status_transitions_share_task_and_run_ids(logs, project, settings):
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": False}
    run = make_run(project)
    tasks.run_test_generation.apply(args=[run.id], task_id="gorev-0001").get()
    run.refresh_from_db()
    assert run.status == "GENERATED"
    started, done = logs.one("celery.task.started"), logs.one("celery.task.completed")
    assert started["task_id"] == done["task_id"] == "gorev-0001"
    assert done["fields"]["result_status"] == "GENERATED" and done["fields"]["duration_ms"] >= 0
    transitions = [(r["fields"]["from_status"], r["fields"]["to_status"]) for r in logs.events("analysis.status_changed")]
    assert transitions == [("QUEUED", "ANALYZING"), ("ANALYZING", "GENERATING"), ("GENERATING", "GENERATED")]
    gen = logs.one("generation.completed")
    assert gen["fields"]["method_used"] == "RULE_BASED" and gen["fields"]["generated_count"] > 0
    assert gen["fields"]["duration_ms"] >= 0 and gen["fields"]["validation"]
    # Görev içindeki her uygulama olayı aynı görev ve analiz kimliğini taşır.
    inside = [r for r in logs.records if r["event"].startswith(("generation.", "ast.", "analysis.status"))]
    assert inside and all(r["task_id"] == "gorev-0001" and r["analysis_run_id"] == run.id for r in inside)
    assert logs.one("ast.analysis.completed")["fields"]["endpoint_count"] > 0


@pytest.mark.django_db
def test_input_error_is_classified_by_stage(logs, project, settings, monkeypatch):
    from core.generation import ast_input
    from core.generation.inputs import GenerationInputError

    def no_reference(run):
        raise GenerationInputError("REFERENCE_MISSING", "referans yok", ["ACCESS_RULE yok"])
    monkeypatch.setattr(ast_input, "prepare_ast_input", no_reference)
    run = make_run(project)
    tasks.run_test_generation.apply(args=[run.id]).get()
    rec = logs.one("generation.input_invalid")
    assert rec["fields"]["stage"] == "reference_validation" and rec["fields"]["error_code"] == "REFERENCE_MISSING"
    assert logs.one("celery.task.completed")["fields"]["error_code"] == "REFERENCE_MISSING"
    failed = [r for r in logs.events("analysis.status_changed") if r["fields"]["to_status"] == "FAILED"]
    assert failed and failed[0]["level"] == "WARNING" and failed[0]["fields"]["error_code"] == "REFERENCE_MISSING"


def test_input_stage_mapping():
    assert tasks._input_stage("AST_NO_ENDPOINTS") == "endpoint_extraction"
    assert tasks._input_stage("AST_INVALID") == "ast_analysis"
    assert tasks._input_stage("REFERENCE_INVALID") == "reference_validation"


@pytest.mark.django_db
def test_failed_celery_task_is_logged_as_error_with_ids(logs, project, monkeypatch):
    def boom(**kw):
        raise RuntimeError(f"beklenmeyen {CANARY_GROQ}")
    monkeypatch.setattr(tasks, "generate_tests", boom)
    run = make_run(project)
    result = tasks.run_test_generation.apply(args=[run.id], task_id="gorev-hata-1", throw=False)
    assert result.failed()
    fail = logs.one("celery.task.failed")
    assert fail["level"] == "ERROR" and fail["task_id"] == "gorev-hata-1" and fail["analysis_run_id"] == run.id
    assert fail["fields"]["exception_type"] == "RuntimeError"
    assert logs.one("generation.error")["fields"]["stage"] == "generation"
    assert CANARY_GROQ not in logs.text


# ====================================================================== LLM hata kategorileri, fallback, düzeltme

class FakeClient:
    def __init__(self, raises=None, text="```python\nimport pytest\n\ndef test_x():\n    assert True\n```"):
        self.raises, self.text, self.model = raises, text, "groq/fake-model"

    def complete(self, system, user):
        if self.raises:
            raise self.raises
        return LLMCompletion(text=self.text, provider="GROQ", model=self.model, prompt_tokens=1,
                             completion_tokens=1, latency_ms=1)


@pytest.fixture
def use_client(monkeypatch):
    def install(client):
        monkeypatch.setattr(service, "build_client", lambda provider, model=None: client)
        return client
    return install


@pytest.mark.parametrize("kind,category", [("quota", "quota"), ("rate_limit", "rate_limit"), ("timeout", "timeout"),
                                           ("connection", "connection"), ("auth", "auth"),
                                           ("model_not_found", "model_not_found"),
                                           ("service_unavailable", "provider_unavailable")])
def test_provider_errors_are_logged_in_separate_categories_without_raw_message(logs, use_client, kind, category):
    use_client(FakeClient(raises=LLMProviderError(kind, f"ham mesaj {CANARY_GROQ} {PROMPT_CANARY}")))
    service.generate_tests(method=GenerationMethod.DIRECT_LLM, provider="GROQ", model="x", fallback_enabled=True,
                           limit=2)
    err = logs.one("llm.error")
    assert err["fields"]["category"] == category and err["fields"]["decision"] == "fallback_rule_based"
    fb = logs.one("generation.fallback_applied")
    assert fb["fields"]["reason_category"] == category and fb["fields"]["method_used"] == "RULE_BASED"
    assert fb["fields"]["method_requested"] == "DIRECT_LLM" and fb["fields"]["generated_count"] > 0
    assert CANARY_GROQ not in logs.text and PROMPT_CANARY not in logs.text and "ham mesaj" not in logs.text


def test_invalid_model_output_is_its_own_category(logs, use_client):
    use_client(FakeClient(text="Üzgünüm, kod üretemiyorum."))
    service.generate_tests(method=GenerationMethod.DIRECT_LLM, provider="GROQ", model="x", fallback_enabled=False,
                           limit=2)
    err = logs.one("llm.error")
    assert err["fields"]["category"] == "invalid_output" and err["fields"]["decision"] == "fail"
    assert not logs.events("generation.fallback_applied")


@pytest.mark.django_db
def test_generation_failure_without_fallback_is_error_and_distinct_from_fallback(logs, use_client, settings):
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS, "groq": {**settings.LLM_PROVIDERS["groq"], "api_key": "x" * 10}}
    use_client(FakeClient(raises=LLMProviderError("quota", "daily quota")))
    run = AnalysisRun.objects.create(project=make_project(make_user("log_llm")), method="DIRECT_LLM",
                                     llm_provider="GROQ", llm_model="openai/gpt-oss-120b", fallback_enabled=False)
    tasks.run_test_generation.apply(args=[run.id], kwargs={"limit": 2}).get()
    failed = logs.one("generation.failed")
    assert failed["level"] == "ERROR" and failed["fields"]["error_code"] == "LLM_QUOTA"
    assert failed["fields"]["fallback_applied"] is False and failed["fields"]["error_kind"] == "quota"


def test_repair_results_are_counted_in_generation_summary(logs, use_client):
    use_client(FakeClient(text="```python\ndef test_x(:\n    assert True\n```"))  # sözdizimi hatası → onarım denemesi
    result = service.generate_tests(method=GenerationMethod.HYBRID, provider="GROQ", model="x", limit=2)
    tasks._log_generation_result(1, result, None)
    rec = logs.one("generation.completed")
    assert "repaired_count" in rec["fields"] and sum(rec["fields"]["validation"].values()) == len(result.artifacts)
    assert rec["fields"]["method_used"] == "HYBRID" and rec["fields"]["hybrid_replaced"] >= 0


def test_transient_retry_is_logged_with_kind_but_not_message(logs, monkeypatch):
    import litellm

    from core.generation import providers
    queue = [type("RateLimitError", (Exception,), {"status_code": 429})(
        f"Rate limit reached on tokens per minute (TPM). Please try again in 1ms. {CANARY_GROQ}"),
        {"choices": [{"message": {"content": "ok"}}], "usage": {}}]

    def completion(**kwargs):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
    monkeypatch.setattr(litellm, "completion", completion)
    monkeypatch.setattr(providers, "_sleep", lambda s: None)
    client = providers.LLMClient(provider="GROQ", model="groq/x", api_key="k", base_url=None, timeout=5)
    assert client.complete("sys", PROMPT_CANARY).retries == 1
    rec = logs.one("llm.retry")
    assert rec["fields"]["error_kind"] == "rate_limit" and rec["fields"]["retry"] == 1
    assert CANARY_GROQ not in logs.text and PROMPT_CANARY not in logs.text


# ====================================================================== sandbox + test sonucu sınıflandırma

@pytest.fixture
def sandbox(settings, tmp_path):
    sandbox_on(settings)
    settings.SANDBOX = {**settings.SANDBOX, "WORK_ROOT": str(tmp_path / "work")}


def _execute(run, executor):
    from core.sandbox import config
    from core.sandbox.runner import SandboxRunner
    from core.test_execution import execute_run, prepare_execution
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    return execute_run(run.pk, attempt, runner=SandboxRunner(config.SandboxSettings.from_settings(), executor))


@pytest.mark.django_db
def test_execution_events_separate_test_failures_from_system_errors(logs, project, sandbox):
    run, tests = generated_run(project, n_tests=4)
    results = {nodeid(tests[0]): {"status": "PASS"},
               nodeid(tests[1]): {"status": "FAIL", "summary": "assert 403 == 200"},
               nodeid(tests[2]): {"status": "ERROR", "error_type": "OTHER", "error_origin": "TARGET_APP",
                                  "summary": "ZeroDivisionError"},
               nodeid(tests[3]): {"status": "SKIPPED", "skip_reason": "neden", "pytest_outcome": "skipped"}}
    out = _execute(run, FakeExecutor(script(results), inspect={"HostConfig": {"NetworkMode": "none"}, "State": {}}))
    assert out["status"] == "COMPLETED"
    for name in ("execution.started", "sandbox.container.started", "sandbox.collection", "sandbox.container.finished",
                 "sandbox.container.removed", "execution.completed"):
        assert logs.events(name), name
    summary = logs.one("execution.completed")
    assert summary["level"] == "INFO", json.dumps(summary["fields"])  # geçerli FAIL sistem hatası değildir
    assert summary["fields"]["test_failures"] == 1 and summary["fields"]["test_errors"] == 1
    assert summary["fields"]["system_errors"] == 0
    assert summary["fields"]["by_status"] == {"ERROR": 1, "FAIL": 1, "PASS": 1, "SKIPPED": 1}
    per_test = {r["fields"]["nodeid"]: r for r in logs.events("execution.test_result")}
    assert per_test[nodeid(tests[1])]["level"] == "DEBUG" and per_test[nodeid(tests[1])]["fields"]["status"] == "FAIL"
    assert not [r for r in logs.records if r["level"] == "ERROR"]
    assert "assert 403 == 200" not in logs.text  # kullanıcıya yönelik yürütme çıktısı teknik loga taşınmaz


@pytest.mark.django_db
def test_sandbox_timeout_and_cleanup_failure_are_logged(logs, project, sandbox, settings, monkeypatch):
    from core.sandbox import runner as runner_mod
    run, tests = generated_run(project, n_tests=1)

    class _NotRemoved(FakeExecutor):
        def remove(self, name):
            super().remove(name)
            return False
    clock = iter([0.0, 10_000.0])
    monkeypatch.setattr(runner_mod.time, "monotonic", lambda: next(clock, 10_000.0))
    out = _execute(run, _NotRemoved(script({nodeid(tests[0]): {"status": "PASS"}}, end=False)))
    assert out["error_code"] == "EXECUTION_TIMEOUT"
    assert logs.one("sandbox.timeout")["level"] == "WARNING"
    assert logs.one("sandbox.cleanup_failed")["level"] == "ERROR"
    failed = logs.one("execution.failed")
    assert failed["fields"]["category"] == "sandbox_timeout" and failed["level"] == "WARNING"
    run.refresh_from_db()
    assert run.processing_metadata["execution"]["evidence"]["container_removed"] is False  # kanıt dürüst


@pytest.mark.django_db
def test_sandbox_unavailable_is_a_system_error(logs, project, sandbox):
    run, _ = generated_run(project, n_tests=1)
    out = _execute(run, FakeExecutor(available=False))
    assert out["error_code"] == "SANDBOX_UNAVAILABLE"
    failed = logs.one("execution.failed")
    assert failed["level"] == "ERROR" and failed["fields"]["category"] == "system"


# ====================================================================== güvenlik analizi: bulgu ≠ teknik hata

@pytest.mark.django_db
def test_security_tool_errors_are_separate_from_findings(logs, project, monkeypatch):
    from core import security_analysis
    run, _ = generated_run(project, n_tests=1)

    def broken_bandit(tree, root):
        raise RuntimeError("bandit çöktü")
    monkeypatch.setattr(security_analysis, "run_bandit", broken_bandit)
    security_analysis.static_scan(run.pk)
    assert logs.one("security.scan.started")["fields"]["phase"] == "static"
    failed = logs.events("security.tool.failed")
    assert len(failed) == 1 and failed[0]["fields"]["tool"] == "bandit" and failed[0]["level"] == "ERROR"
    completed = {r["fields"]["tool"] for r in logs.events("security.tool.completed")}
    assert completed == {"django_checklist", "ast_access"}
    findings = logs.one("security.findings.recorded")
    assert findings["level"] == "INFO" and "by_severity" in findings["fields"]


# ====================================================================== ilerleme/ETA hatası

@pytest.mark.django_db
def test_eta_failure_is_logged_and_eta_left_unknown(logs, project, sandbox, monkeypatch):
    from core.api import presenters
    from core.models import TestExecution
    from core.sandbox import eta
    from core.test_execution import prepare_execution
    run, tests = generated_run(project, n_tests=4)
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    run.refresh_from_db()
    meta = dict(run.processing_metadata)
    meta["execution"] = {**meta["execution"], "state": "RUNNING"}
    AnalysisRun.objects.filter(pk=run.pk).update(processing_metadata=meta)
    from django.utils import timezone
    now = timezone.now()
    TestExecution.objects.filter(generated_test__analysis_run=run).update(status="PASS", duration_ms=10,
                                                                         started_at=now, finished_at=now)

    def broken(*a, **k):
        raise ZeroDivisionError("eta")
    monkeypatch.setattr(eta, "estimate_remaining_seconds", broken)
    run.refresh_from_db()
    out = presenters.execution_summary(run)
    assert out["eta_seconds"] is None
    rec = logs.one("progress.eta_failed")
    assert rec["level"] == "ERROR" and rec["analysis_run_id"] == run.pk


# ====================================================================== kullanıcı logu ≠ teknik log; erişim

@pytest.mark.django_db
def test_technical_details_stay_out_of_api_and_other_users_cannot_read_runs(logs, project, monkeypatch):
    def boom(**kw):
        raise RuntimeError("TEKNIK-AYRINTI-991")
    monkeypatch.setattr(tasks, "generate_tests", boom)
    run = make_run(project)
    tasks.run_test_generation.apply(args=[run.id], throw=False)
    assert "TEKNIK-AYRINTI-991" in logs.text  # teknik log: yönetici teşhisi (maskelenmiş)
    owner_api = client_for(project.owner)
    body = owner_api.get(f"/api/analysis-runs/{run.id}/").content.decode()
    assert "TEKNIK-AYRINTI-991" not in body  # kullanıcıya yalnızca güvenli katalog mesajı
    stranger = client_for(make_user("log_yabanci"))
    assert stranger.get(f"/api/analysis-runs/{run.id}/").status_code == 404
    assert stranger.get(f"/api/analysis-runs/{run.id}/executions/").status_code == 404


# ====================================================================== Docker: akış, rotasyon, servis adı

def _compose_services() -> dict:
    import yaml
    return yaml.safe_load((REPO / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def test_every_compose_service_has_bounded_log_rotation():
    for name, svc in _compose_services().items():
        logging_cfg = svc.get("logging") or {}
        assert logging_cfg.get("driver") == "json-file", name
        assert logging_cfg["options"]["max-size"] and logging_cfg["options"]["max-file"], name


def test_app_services_declare_service_name_and_json_logs():
    services = _compose_services()
    for name in ("backend", "worker", "migrate"):
        env = services[name]["environment"]
        assert env["SERVICE_NAME"] == name
        assert env["LOG_FORMAT"].startswith("${LOG_FORMAT:-json}")


def test_gunicorn_logs_use_common_format_and_access_log_is_off_by_default(monkeypatch):
    import importlib.util
    monkeypatch.delenv("GUNICORN_ACCESS_LOG", raising=False)
    monkeypatch.setenv("LOG_FORMAT", "json")
    spec = importlib.util.spec_from_file_location("tk_gunicorn_conf", REPO / "backend/docker/gunicorn.conf.py")
    conf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conf)
    assert conf.accesslog is None and conf.errorlog == "-"
    # logconfig_dict varken gunicorn erişim kaydı üretir: kapalıyken logger susturulmuş olmalı (Django http.request yeter)
    assert conf.logconfig_dict["loggers"]["gunicorn.access"]["handlers"] == []
    assert conf.logconfig_dict["handlers"]["console"]["formatter"] == "json"
    assert conf.logconfig_dict["formatters"]["json"]["()"] == "core.observability.JsonFormatter"

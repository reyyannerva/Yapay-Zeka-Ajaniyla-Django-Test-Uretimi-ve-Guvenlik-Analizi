"""H6-02 / Issue #46 — bağımsız kod incelemesinde bulunan hataların regresyon testleri.

Her test, düzeltmeden önce gerçekten başarısız olan bir senaryoyu doğrular (inceleme raporu, 2026-12-02).
"""
import logging

import pytest
from celery.exceptions import SoftTimeLimitExceeded
from django.utils import timezone

from core import tasks
from core.generation import providers, service
from core.generation.contracts import GenerationMethod
from core.generation.providers import classify_exception
from core.models import AnalysisRun, ReferenceRequirement
from core.security.redaction import redact

from .conftest import make_project, make_requirement, make_run
from .h6_02_helpers import LIST, REQS, access_rule, client_for, delay_spy, make_user, run_count  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner():
    return make_user("inceleme_sahibi")


@pytest.fixture
def api(owner):
    return client_for(owner)


@pytest.mark.parametrize("blank", [{"llm_model": ""}, {"llm_provider": ""}, {"llm_model": "", "llm_provider": ""}])
def test_rule_based_with_blank_llm_fields_is_accepted_not_409(api, owner, delay_spy, blank):
    # Önce: "" alanlar doğrulamayı geçip DB CHECK ihlali verdi ve her IntegrityError 409'a çevrildi.
    resp = api.post(LIST, {"project": make_project(owner).id, "method": "RULE_BASED", **blank}, format="json")
    assert resp.status_code == 201, resp.content[:300]
    run = AnalysisRun.objects.get(pk=resp.json()["id"])
    assert run.llm_provider is None and run.llm_model is None and len(delay_spy.calls) == 1


def test_non_active_run_integrity_errors_are_not_reported_as_conflict(api, owner, monkeypatch, delay_spy):
    from django.db import IntegrityError

    from core.api import serializers as api_serializers

    def broken_create(self, validated_data):
        raise IntegrityError('new row violates check constraint "ck_analysis_runs_llm_settings"')
    monkeypatch.setattr(api_serializers.AnalysisRunCreateSerializer, "create", broken_create)
    resp = api.post(LIST, {"project": make_project(owner).id, "method": "RULE_BASED"}, format="json")
    # Tek-aktif-analiz dışı kısıt ihlali yanlışlıkla "aktif analiz var" (409) olarak raporlanmaz.
    assert resp.status_code == 500 and resp.json()["code"] == "internal_error"
    assert "ck_analysis_runs" not in resp.content.decode() and delay_spy.calls == []


def test_conflict_filter_matches_codes_exactly_not_as_substrings(api, owner):
    project = make_project(owner)
    make_requirement(project, requirement_code="AR-10", specification={
        "schema_version": 1, "endpoint": "/api/orders/", "method": "GET", "expected_status_by_role": {"user": 200}})
    make_requirement(project, requirement_code="AR-11", specification={
        "schema_version": 1, "endpoint": "/api/orders/", "method": "GET", "expected_status_by_role": {"user": 403}})
    resp = api.post(REQS, access_rule(project.id, "AR-1", endpoint="/api/other/"), format="json")
    assert resp.status_code == 201, resp.content[:300]
    assert set(ReferenceRequirement.objects.filter(project=project).values_list("requirement_code", flat=True)) \
        == {"AR-1", "AR-10", "AR-11"}
    # Gerçek çelişki ise (aynı uç nokta+metot+rol, farklı durum) hâlâ yakalanır: tam eşleşme, kapsam kaybı yok.
    clash = api.post(REQS, access_rule(project.id, "AR-12", statuses={"user": 200}), format="json")
    assert clash.status_code == 400 and clash.json()["code"] == "validation_error"
    assert not ReferenceRequirement.objects.filter(project=project, requirement_code="AR-12").exists()  # AR-1, AR-10/AR-11 çelişkisine karışmıyor


def test_legacy_reference_can_still_be_deactivated(api, owner):
    project = make_project(owner)
    legacy = make_requirement(project, requirement_code="ESKI-1", specification={
        "schema_version": 1, "endpoint": "api/orders/", "method": "GET",
        "expected_status_by_role": {"user": 200}, "not": "H6-02 öncesi ek alan"})
    resp = api.patch(f"{REQS}{legacy.id}/", {"is_active": False}, format="json")
    assert resp.status_code == 200, resp.content[:300]
    legacy.refresh_from_db()
    assert legacy.is_active is False


def test_legacy_reference_spec_change_uses_new_rules(api, owner):
    project = make_project(owner)
    legacy = make_requirement(project, requirement_code="ESKI-2")
    spec = {"schema_version": 1, "endpoint": "api/no-slash/", "method": "GET", "expected_status_by_role": {"u": 200}}
    before = dict(legacy.specification)
    resp = api.patch(f"{REQS}{legacy.id}/", {"specification": spec}, format="json")
    assert resp.status_code == 400 and "endpoint" in resp.json()["errors"]["specification"]
    legacy.refresh_from_db()
    assert legacy.specification == before  # reddedilen güncelleme kayda yazılmadı


def test_soft_time_limit_inside_llm_call_is_not_misclassified(monkeypatch):
    import litellm

    def slow(**kw):
        raise SoftTimeLimitExceeded()
    monkeypatch.setattr(litellm, "completion", slow)
    client = providers.LLMClient(provider="GROQ", model="groq/x", api_key="k" * 10, base_url=None, timeout=5)
    with pytest.raises(SoftTimeLimitExceeded):
        client.complete("s", "u")


def test_soft_time_limit_during_llm_generation_records_task_timeout(owner, monkeypatch, settings):
    import litellm
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS, "groq": {**settings.LLM_PROVIDERS["groq"], "api_key": "k" * 10}}

    def slow(**kw):
        raise SoftTimeLimitExceeded()
    monkeypatch.setattr(litellm, "completion", slow)
    run = AnalysisRun.objects.create(project=make_project(owner), method="DIRECT_LLM", llm_provider="GROQ",
                                     llm_model="openai/gpt-oss-120b", fallback_enabled=True)
    out = tasks.run_test_generation.apply(args=[run.id], kwargs={"limit": 1}).get()
    run.refresh_from_db()
    assert out["error_code"] == "TASK_TIMEOUT" and run.error_code == "TASK_TIMEOUT"  # fallback'e devam edilmez


def test_stale_active_run_is_expired_so_project_is_not_locked_forever(api, owner, delay_spy, settings):
    project = make_project(owner)
    stuck = make_run(project, status="ANALYZING", started_at=timezone.now())
    old = timezone.now() - timezone.timedelta(seconds=settings.ANALYSIS_STALE_AFTER_SECONDS + 60)
    AnalysisRun.objects.filter(pk=stuck.pk).update(updated_at=old)
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 201
    stuck.refresh_from_db()
    assert stuck.status == "FAILED" and stuck.error_code == "TASK_LOST"


def test_recent_active_run_still_blocks_with_409(api, owner, delay_spy):
    project = make_project(owner)
    active = make_run(project, status="ANALYZING", started_at=timezone.now())
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 409 and run_count() == 1
    assert resp.json()["code"] == "active_run_exists" and delay_spy.calls == []
    active.refresh_from_db()
    assert active.status == "ANALYZING" and active.error_code == ""  # taze kayıt TASK_LOST yapılmadı


@pytest.mark.parametrize("message,kind", [
    ("Rate limit reached for model `openai/gpt-oss-120b` on tokens per day (TPD): Limit 200000. "
     "Please try again in 7m.", "quota"),
    ("Rate limit reached for model on tokens per minute (TPM): Limit 8000. Please try again in 2s.", "rate_limit"),
    ("You exceeded your current quota, please check your plan and billing details.", "quota"),
])
def test_daily_quota_is_not_reported_as_rate_limit(message, kind):
    exc = type("RateLimitError", (Exception,), {})(message)
    assert classify_exception(exc).kind == kind


@pytest.mark.parametrize("text,leak", [
    ("GROQ_API_KEY=abcdef123456", "abcdef123456"),
    ("EMAIL_HOST_PASSWORD=hunter2xyz", "hunter2xyz"),
    ("DB_PASSWORD: s3cr3tpass", "s3cr3tpass"),
    ("password: correct horse battery", "horse battery"),
    ("redis://:p@ss/w0rd@cache:6379/0 bağlanılamadı", "w0rd"),
])
def test_env_style_and_complex_secrets_are_masked(text, leak):
    assert leak not in redact(text)


def test_short_configured_secret_does_not_mask_normal_text(settings):
    settings.EMAIL_HOST_PASSWORD = "postgr"  # 8 karakterden kısa yapılandırılmış değer
    assert redact("postgres bağlantısı") == "postgres bağlantısı"
    settings.EMAIL_HOST_PASSWORD = "uzun-smtp-parolasi"
    assert "uzun-smtp-parolasi" not in redact("smtp hatası: uzun-smtp-parolasi")


def test_celery_worker_does_not_drop_redacting_log_filter():
    from config.celery import app
    from core.security.logging import RedactingFilter
    assert app.conf.worker_hijack_root_logger is False
    app.log.setup(loglevel=logging.INFO)  # worker başlangıcındaki log kurulumu
    root_filters = [f for h in logging.getLogger().handlers for f in h.filters]
    assert any(isinstance(f, RedactingFilter) for f in root_filters)


def test_repair_limit_is_at_most_one_with_real_validation_results(monkeypatch):
    from .test_h6_02_llm_errors import FakeClient
    monkeypatch.setattr(service, "build_client", lambda provider, model=None: FakeClient(
        text="```python\nimport pytest\n\ndef test_x(:\n    assert True\n```"))
    result = service.generate_tests(method=GenerationMethod.HYBRID, provider="GROQ", model="x", limit=3)
    assert result.artifacts
    for a in result.artifacts:
        assert a.validation is not None and hasattr(a.validation, "repair_count")
        assert a.validation.repair_count <= 1


def test_default_groq_allowlist_contains_only_available_configured_model(settings):
    from core.generation.policy import allowed_models
    assert allowed_models("GROQ") == [settings.LLM_PROVIDERS["groq"]["model"]]
    assert "llama-3.3-70b-versatile" not in allowed_models("GROQ")

"""H6-02 / Issue #46 — üretim yöntemi ve Groq/Gemini/Ollama sağlayıcı/model doğrulaması.

Sağlayıcı kaydı H6-01'deki ``settings.LLM_PROVIDERS``'tır; izin listesi ``settings.LLM_ALLOWED_MODELS``.
Gerçek sağlayıcı çağrısı YAPILMAZ (sağlayıcı katmanı sahte istemciyle değiştirilir; canlı testler H6-01'de
ve ``docs/integration/h6-02`` gerçek entegrasyon kaydında ayrıca raporlanır).
"""
import pytest
from django.conf import settings

from core.generation import policy
from core.generation.contracts import GenerationMethod
from core.models import AnalysisRun

from .conftest import make_project
from .h6_02_helpers import ALLOWED_GROQ, LIST, client_for, delay_spy, make_user, run_count  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner():
    return make_user("model_sahibi")


@pytest.fixture
def api(owner):
    return client_for(owner)


@pytest.fixture
def pid(owner):
    return make_project(owner).id


def _post(api, pid, **kw):
    return api.post(LIST, {"project": pid, **kw}, format="json")


@pytest.mark.parametrize("method,provider,model,stored_model", [
    ("DIRECT_LLM", "GROQ", ALLOWED_GROQ, ALLOWED_GROQ),
    ("HYBRID", "GROQ", ALLOWED_GROQ, ALLOWED_GROQ),
    ("DIRECT_LLM", "GROQ", "groq/" + ALLOWED_GROQ, ALLOWED_GROQ),       # LiteLLM öneki kabul edilir, normalize edilir
    ("DIRECT_LLM", "GROQ", "llama-3.3-70b-versatile", "llama-3.3-70b-versatile"),  # isterlerdeki model izinli
    ("HYBRID", "GEMINI", settings.LLM_PROVIDERS["gemini"]["model"], settings.LLM_PROVIDERS["gemini"]["model"]),
    ("DIRECT_LLM", "OLLAMA", settings.LLM_PROVIDERS["ollama"]["model"], settings.LLM_PROVIDERS["ollama"]["model"]),
])
def test_allowed_provider_model_combinations_are_accepted(api, pid, delay_spy, method, provider, model, stored_model):
    resp = _post(api, pid, method=method, llm_provider=provider, llm_model=model)
    assert resp.status_code == 201, resp.content[:300]
    run = AnalysisRun.objects.get(pk=resp.json()["id"])
    assert (run.method, run.llm_provider, run.llm_model) == (method, provider, stored_model)
    assert delay_spy.calls == [run.id]


@pytest.mark.parametrize("provider,model,code_hint", [
    ("GROQ", "gizli-model", "izinli değil"),
    ("GROQ", "gemini/" + settings.LLM_PROVIDERS["gemini"]["model"], "sağlayıcısına ait"),   # sağlayıcı-model uyumsuzluğu
    ("GEMINI", ALLOWED_GROQ, "izinli değil"),                                               # başka sağlayıcının modeli
    ("OLLAMA", "groq/" + ALLOWED_GROQ, "sağlayıcısına ait"),
    ("GROQ", "", None),                                                                     # boş model
])
def test_disallowed_or_mismatched_models_are_rejected(api, pid, delay_spy, provider, model, code_hint):
    before = run_count()
    resp = _post(api, pid, method="DIRECT_LLM", llm_provider=provider, llm_model=model)
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == "validation_error" and "llm_model" in body["errors"]
    if code_hint:
        assert code_hint in body["errors"]["llm_model"][0]
    assert run_count() == before and delay_spy.calls == []


def test_unknown_model_error_lists_allowed_models_without_secrets(api, pid, delay_spy):
    resp = _post(api, pid, method="HYBRID", llm_provider="GROQ", llm_model="yok-boyle-model")
    msg = resp.json()["errors"]["llm_model"][0]
    for allowed in policy.allowed_models("GROQ"):
        assert allowed in msg
    assert "api_key" not in resp.content.decode().lower()


@pytest.mark.parametrize("payload,field", [
    ({"method": "RULE_BASED", "llm_model": ALLOWED_GROQ}, "llm_provider"),      # kural tabanlıda model verilmez
    ({"method": "RULE_BASED", "llm_provider": "GROQ"}, "llm_provider"),
    ({"method": "HYBRID", "llm_provider": "GROQ"}, "llm_model"),                # hibritte model zorunlu
    ({"method": "DIRECT_LLM", "llm_model": ALLOWED_GROQ}, "llm_model"),         # LLM'de sağlayıcı zorunlu
])
def test_method_provider_consistency(api, pid, delay_spy, payload, field):
    before = run_count()
    resp = _post(api, pid, **payload)
    assert resp.status_code == 400 and field in resp.json()["errors"]
    assert run_count() == before and delay_spy.calls == []


def test_unconfigured_provider_without_fallback_is_503_and_creates_nothing(api, pid, delay_spy, settings):
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS, "gemini": {"requires": "api_key", "api_key": "",
                                                                   "model": settings.LLM_PROVIDERS["gemini"]["model"]}}
    before = run_count()
    resp = _post(api, pid, method="DIRECT_LLM", llm_provider="GEMINI",
                 llm_model=settings.LLM_PROVIDERS["gemini"]["model"], fallback_enabled=False)
    assert resp.status_code == 503
    body = resp.json()
    assert body["code"] == "llm_provider_unavailable" and "request_id" in body
    assert "GEMINI_API_KEY" not in body["detail"]  # yapılandırma ayrıntısı istemciye dönmez
    assert run_count() == before and delay_spy.calls == []


def test_unconfigured_provider_with_fallback_is_accepted(api, pid, delay_spy, settings):
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS, "gemini": {"requires": "api_key", "api_key": "",
                                                                   "model": settings.LLM_PROVIDERS["gemini"]["model"]}}
    resp = _post(api, pid, method="HYBRID", llm_provider="GEMINI",
                 llm_model=settings.LLM_PROVIDERS["gemini"]["model"], fallback_enabled=True)
    assert resp.status_code == 201  # görevde kontrollü kural tabanlı fallback uygulanır ve kaydedilir
    assert len(delay_spy.calls) == 1


def test_allowlist_is_server_configurable(api, pid, delay_spy, settings):
    settings.LLM_ALLOWED_MODELS = {**settings.LLM_ALLOWED_MODELS, "groq": ["sadece-bu-model"]}
    assert _post(api, pid, method="DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ).status_code == 400
    assert _post(api, pid, method="DIRECT_LLM", llm_provider="GROQ", llm_model="sadece-bu-model").status_code == 201


def test_policy_model_problem_unit():
    assert policy.model_problem("GROQ", ALLOWED_GROQ) is None
    assert policy.model_problem("GROQ", "groq/" + ALLOWED_GROQ) is None
    assert policy.model_problem("GROQ", "x://y").code == "invalid_model_format"
    assert policy.model_problem("GEMINI", "groq/" + ALLOWED_GROQ).code == "provider_model_mismatch"
    assert policy.model_problem("GROQ", "bilinmeyen").code == "model_not_allowed"
    assert policy.strip_prefix("OLLAMA", "ollama/llama3") == "llama3"


def test_rule_based_generation_never_builds_an_llm_client(monkeypatch):
    from core.generation import service

    def forbidden(*a, **k):
        raise AssertionError("kural tabanlı üretimde LLM istemcisi kurulmamalı")
    monkeypatch.setattr(service, "build_client", forbidden)
    result = service.generate_tests(method=GenerationMethod.RULE_BASED)
    assert result.method_used is GenerationMethod.RULE_BASED and result.artifacts
    assert result.llm_calls == [] and result.error_kind == ""

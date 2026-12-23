"""H6-02 / Issue #46 — LLM hata sınıflandırması ve H6-01 kontrollü fallback uyumu.

Bu dosyadaki testler **sahte (mock) sağlayıcı** kullanır; gerçek Groq/Gemini/Ollama çağrısı yapılmaz.
Gerçek sağlayıcı entegrasyonu ayrı raporlanır (docs/integration/h6-02).
"""
import pytest

from core import tasks
from core.generation import service
from core.generation.contracts import GenerationMethod
from core.generation.failures import FAILURE_MESSAGES, LLM_KIND_CODES
from core.generation.providers import LLMCompletion, LLMProviderError, classify_exception
from core.models import AnalysisRun, GeneratedTest

from .conftest import make_project
from .h6_02_helpers import CANARY_GROQ, assert_no_canary, make_user


def _exc(name, msg="", status=None):
    cls = type(name, (Exception,), {})
    e = cls(msg)
    if status is not None:
        e.status_code = status
    return e


@pytest.mark.parametrize("exc,kind", [
    (_exc("NotFoundError", "model llama-3.3 does not exist"), "model_not_found"),
    (_exc("RateLimitError", "Rate limit reached for model on tokens per minute (TPM)"), "rate_limit"),
    (_exc("RateLimitError", "You exceeded your current quota"), "quota"),
    (_exc("BudgetExceededError", "budget"), "quota"),
    (_exc("ServiceUnavailableError", "overloaded"), "service_unavailable"),
    (_exc("InternalServerError", "boom"), "service_unavailable"),
    (_exc("BadRequestError", "invalid request"), "bad_request"),
    (_exc("ContextWindowExceededError", "too long"), "bad_request"),
    (_exc("PermissionDeniedError", "denied"), "auth"),
    (_exc("APIError", "x", status=401), "auth"),
    (_exc("APIError", "x", status=404), "model_not_found"),
    (_exc("APIError", "x", status=429), "quota"),
    (_exc("APIError", "x", status=408), "timeout"),
    (_exc("APIError", "x", status=503), "service_unavailable"),
    (_exc("Timeout", "read timed out"), "timeout"),
    (_exc("APIConnectionError", "conn refused"), "connection"),
])
def test_provider_exceptions_are_classified(exc, kind):
    err = classify_exception(exc)
    assert err.kind == kind
    assert LLM_KIND_CODES[kind] in FAILURE_MESSAGES  # her sınıfın güvenli kullanıcı mesajı var


def test_classified_message_is_redacted():
    err = classify_exception(_exc("AuthenticationError", f"Invalid API Key {CANARY_GROQ} Bearer {CANARY_GROQ}"))
    assert err.kind == "auth"
    assert_no_canary(err.message)


class FakeClient:
    """``LLMClient`` yerine geçen sahte istemci: hata fırlatır veya sabit metin döner."""

    def __init__(self, raises=None, text="```python\nimport pytest\n\ndef test_x():\n    assert True\n```"):
        self.raises, self.text, self.model, self.calls = raises, text, "groq/fake-model", 0

    def complete(self, system, user):
        self.calls += 1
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


@pytest.mark.parametrize("kind", ["quota", "rate_limit", "timeout", "connection", "service_unavailable",
                                  "model_not_found", "auth"])
def test_llm_error_with_fallback_switches_to_rule_based_and_records_reason(use_client, kind):
    use_client(FakeClient(raises=LLMProviderError(kind, f"sağlayıcı hatası {CANARY_GROQ}")))
    result = service.generate_tests(method=GenerationMethod.DIRECT_LLM, provider="GROQ", model="x",
                                     fallback_enabled=True, limit=2)
    assert result.fallback_applied is True and result.error_kind == kind
    assert result.method_requested is GenerationMethod.DIRECT_LLM and result.method_used is GenerationMethod.RULE_BASED
    assert result.artifacts and all(a.engine.value == "RULE_BASED" for a in result.artifacts)
    assert result.fallback_reason.startswith(kind) and CANARY_GROQ not in result.fallback_reason
    assert result.failed is False


def test_llm_error_without_fallback_is_a_failure_not_empty_success(use_client):
    use_client(FakeClient(raises=LLMProviderError("timeout", "slow")))
    result = service.generate_tests(method=GenerationMethod.HYBRID, provider="GROQ", model="x",
                                    fallback_enabled=False, limit=2)
    assert result.failed is True and result.artifacts == [] and result.error_kind == "timeout"


def test_all_invalid_llm_output_is_invalid_output_and_falls_back(use_client):
    use_client(FakeClient(text="Üzgünüm, kod üretemiyorum."))  # kod bloğu yok
    result = service.generate_tests(method=GenerationMethod.DIRECT_LLM, provider="GROQ", model="x",
                                    fallback_enabled=True, limit=3)
    assert result.error_kind == "invalid_output" and result.fallback_applied
    assert result.method_used is GenerationMethod.RULE_BASED


def test_partially_valid_hybrid_output_is_kept_and_substituted_per_scenario(use_client):
    client = use_client(FakeClient(text="geçersiz"))
    result = service.generate_tests(method=GenerationMethod.HYBRID, provider="GROQ", model="x", limit=3)
    # Hibrit politika (H6-01): geçersiz LLM testi aynı senaryonun kural tabanlı testiyle değiştirilir; fallback değil.
    assert result.method_used is GenerationMethod.HYBRID and result.fallback_applied is False
    assert client.calls == 3 and any("Hibrit" in d for d in result.diagnostics)


def test_validation_repair_limit_is_at_most_one(use_client):
    use_client(FakeClient(text="```python\ndef test_x(:\n    assert True\n```"))  # sözdizimi hatası
    result = service.generate_tests(method=GenerationMethod.HYBRID, provider="GROQ", model="x", limit=2)
    assert all(getattr(a.validation, "repair_count", 0) <= 1 for a in result.artifacts)


# ---------------------------------------------------------------- görev düzeyi (AnalysisRun kaydı)

@pytest.fixture
def llm_run(db, settings):
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS, "groq": {**settings.LLM_PROVIDERS["groq"], "api_key": "x" * 10}}
    project = make_project(make_user("llm_hata_sahibi"))
    return lambda **kw: AnalysisRun.objects.create(project=project, method="DIRECT_LLM", llm_provider="GROQ",
                                                   llm_model="openai/gpt-oss-120b", **kw)


@pytest.mark.parametrize("kind,code", [("quota", "LLM_QUOTA"), ("rate_limit", "LLM_RATE_LIMIT"),
                                       ("timeout", "LLM_TIMEOUT"), ("connection", "LLM_CONNECTION"),
                                       ("model_not_found", "LLM_MODEL_NOT_FOUND")])
def test_task_records_classified_failure_without_fallback(use_client, llm_run, kind, code):
    use_client(FakeClient(raises=LLMProviderError(kind, f"ham sağlayıcı metni {CANARY_GROQ}")))
    run = llm_run(fallback_enabled=False)
    out = tasks.run_test_generation.apply(args=[run.id], kwargs={"limit": 2}).get()
    run.refresh_from_db()
    assert out == {"status": "FAILED", "error_code": code}
    assert run.status == "FAILED" and run.error_code == code
    assert run.error_message == FAILURE_MESSAGES[code]  # güvenli katalog mesajı, ham metin değil
    assert_no_canary(run.error_message + str(run.processing_metadata))
    assert run.processing_metadata["generation"]["method_requested"] == "DIRECT_LLM"
    assert GeneratedTest.objects.filter(analysis_run=run).count() == 0
    assert run.started_at is not None and run.finished_at is not None


def test_task_with_fallback_is_generated_and_traceable(use_client, llm_run):
    use_client(FakeClient(raises=LLMProviderError("quota", "kota")))
    run = llm_run(fallback_enabled=True)
    tasks.run_test_generation.apply(args=[run.id], kwargs={"limit": 2}).get()
    run.refresh_from_db()
    gen = run.processing_metadata["generation"]
    assert run.status == "GENERATED" and run.error_code == ""
    assert (gen["method_requested"], gen["method_used"], gen["fallback_applied"], gen["error_kind"]) == \
        ("DIRECT_LLM", "RULE_BASED", True, "quota")
    assert GeneratedTest.objects.filter(analysis_run=run, generation_method="RULE_BASED").exists()
    # H9-01 / #64: tam yedeğe geçişte hiçbir test LLM/hibrit üretimi olarak kaydedilmez.
    assert not GeneratedTest.objects.filter(analysis_run=run).exclude(generation_method="RULE_BASED").exists()
    assert run.status not in ("EXECUTING", "COMPLETED")  # üretim ≠ yürütme


def test_task_invalid_output_without_fallback_fails_with_invalid_output(use_client, llm_run):
    use_client(FakeClient(text="kod yok"))
    run = llm_run(fallback_enabled=False)
    tasks.run_test_generation.apply(args=[run.id], kwargs={"limit": 2}).get()
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "LLM_INVALID_OUTPUT"

"""H8-03 / #60: dağıtımda geçici sağlayıcı hatalarının sınırlı yeniden denenmesi ve hız sınırı / kota ayrımı.

Dağıtım doğrulamasında (2026-12-22, docs/deployment/h8-03/) gözlenen gerçek hatalar:

* Groq ücretsiz katmanı, 17 çağrılık bir analizde dakikalık token sınırına (TPM 8000) takıldı ve "Please try again
  in 292.5ms" dedi. Yeniden deneme olmadığı için analizin bütün LLM üretimi kayboldu (fallback kapalıyken FAILED).
* Aynı mesaj, sonundaki "…/settings/billing" yükseltme bağlantısı yüzünden "quota" (kullanım hakkı bitti) olarak
  sınıflanıyordu; mesaj açıkça dakikalık sınır diyordu.
* Gemini ara sıra tek bir isteğe 120 sn yanıt vermedi; aynı istem hemen ardından ~7 sn'de yanıtlandı.

Kural: yalnızca geçici türler (hız sınırı, sağlayıcı 5xx, bağlantı, zaman aşımı) sınırlı sayıda yeniden denenir;
kimlik doğrulama, günlük kota, model bulunamadı ve istek hataları hiç denenmez. Bekleme sağlayıcının önerdiği
süreye uyar; öneri üst sınırı aşarsa beklemek yerine hata hemen döner (fallback politikası uygulanır).
"""
import pytest
from django.conf import settings

from core.generation import providers
from core.generation.providers import LLMClient, LLMProviderError, classify_exception

GROQ_TPM = ("litellm.RateLimitError: RateLimitError: GroqException - Rate limit reached for model `openai/gpt-oss-120b` "
            "in organization `org_x` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Used 7006, "
            "Requested 1033. Please try again in 292.5ms. Need more tokens? Upgrade to Dev Tier today at "
            "https://console.groq.com/settings/billing")
GROQ_TPD = ("litellm.RateLimitError: GroqException - Rate limit reached for model `openai/gpt-oss-120b` on tokens per "
            "day (TPD): Limit 200000, Used 199500, Requested 1033. Please try again in 7m12.5s. Need more tokens? "
            "Upgrade to Dev Tier today at https://console.groq.com/settings/billing")


def _exc(name: str, message: str = "", status: int | None = None) -> Exception:
    return type(name, (Exception,), {"status_code": status})(message)


def _ok_response(text: str = "def test_x():\n    assert True\n"):
    return {"choices": [{"message": {"content": text}}], "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


@pytest.fixture
def sleeps(monkeypatch):
    calls: list[float] = []
    monkeypatch.setattr(providers, "_sleep", calls.append)
    return calls


@pytest.fixture
def fake_litellm(monkeypatch):
    """litellm.completion'ı sıradaki sonuçları (istisna veya yanıt) dönen sahte ile değiştirir."""
    import litellm

    state = {"queue": [], "calls": 0}

    def completion(**kwargs):
        state["calls"] += 1
        item = state["queue"].pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(litellm, "completion", completion)
    return state


def _client(**kw) -> LLMClient:
    return LLMClient(provider="GROQ", model="groq/openai/gpt-oss-120b", api_key="k", base_url=None, timeout=5, **kw)


# ------------------------------------------------------------------ sınıflandırma
@pytest.mark.parametrize("message,kind", [
    (GROQ_TPM, "rate_limit"),          # dakikalık sınır; yükseltme bağlantısındaki "billing" kotaya çevirmez
    (GROQ_TPD, "quota"),               # günlük sınır: dakikalar içinde açılmaz
    ("You exceeded your current quota, please check your plan and billing details.", "quota"),
    ("Resource has been exhausted (e.g. check quota).", "quota"),
    ("429 Too Many Requests: requests per minute exceeded, try again in 2s", "rate_limit"),
])
def test_rate_limit_and_quota_are_distinguished(message, kind):
    assert classify_exception(_exc("RateLimitError", message, 429)).kind == kind


@pytest.mark.parametrize("message,seconds", [
    ("Please try again in 292.5ms.", 0.2925),
    ("Please try again in 4.0575s.", 4.0575),
    ("Please try again in 7m12.5s.", 432.5),
    ("Please retry in 18.3s", 18.3),
    ("no hint here", None),
])
def test_retry_after_hint_is_parsed(message, seconds):
    assert providers.retry_after_seconds(message) == (pytest.approx(seconds) if seconds is not None else None)


# ------------------------------------------------------------------ yeniden deneme
def test_rate_limit_is_retried_after_provider_hint(fake_litellm, sleeps):
    fake_litellm["queue"] = [_exc("RateLimitError", GROQ_TPM, 429), _ok_response()]
    result = _client().complete("s", "u")
    assert fake_litellm["calls"] == 2
    assert result.retries == 1
    assert len(sleeps) == 1 and 0.29 <= sleeps[0] <= 1.5  # sağlayıcı önerisi + küçük güvenlik payı


@pytest.mark.parametrize("name,message,status", [
    ("AuthenticationError", "Invalid API Key", 401),
    ("RateLimitError", GROQ_TPD, 429),            # günlük kota
    ("NotFoundError", "model not found", 404),
    ("BadRequestError", "invalid parameter", 400),
])
def test_non_transient_errors_are_not_retried(fake_litellm, sleeps, name, message, status):
    fake_litellm["queue"] = [_exc(name, message, status), _ok_response()]
    with pytest.raises(LLMProviderError):
        _client().complete("s", "u")
    assert fake_litellm["calls"] == 1 and sleeps == []


def test_retries_are_bounded_and_last_error_is_raised(fake_litellm, sleeps):
    fake_litellm["queue"] = [_exc("ServiceUnavailableError", "high demand", 503)] * 10
    with pytest.raises(LLMProviderError) as info:
        _client(max_retries=2).complete("s", "u")
    assert info.value.kind == "service_unavailable"
    assert fake_litellm["calls"] == 3 and len(sleeps) == 2


def test_hint_longer_than_max_wait_is_not_waited(fake_litellm, sleeps):
    fake_litellm["queue"] = [_exc("RateLimitError", "requests per minute, please try again in 45s", 429), _ok_response()]
    with pytest.raises(LLMProviderError) as info:
        _client(max_wait_s=20).complete("s", "u")
    assert info.value.kind == "rate_limit"
    assert fake_litellm["calls"] == 1 and sleeps == []


def test_timeout_is_retried_at_most_once(fake_litellm, sleeps):
    fake_litellm["queue"] = [_exc("Timeout", "Read timed out", None)] * 5
    with pytest.raises(LLMProviderError) as info:
        _client(max_retries=3).complete("s", "u")
    assert info.value.kind == "timeout"
    assert fake_litellm["calls"] == 2


def test_timeout_then_success(fake_litellm, sleeps):
    fake_litellm["queue"] = [_exc("Timeout", "Read timed out", None), _ok_response()]
    assert _client().complete("s", "u").retries == 1


def test_retry_disabled_with_zero(fake_litellm, sleeps):
    fake_litellm["queue"] = [_exc("RateLimitError", GROQ_TPM, 429), _ok_response()]
    with pytest.raises(LLMProviderError):
        _client(max_retries=0).complete("s", "u")
    assert fake_litellm["calls"] == 1


def test_build_client_reads_retry_settings(monkeypatch):
    monkeypatch.setattr(settings, "LLM_TRANSIENT_RETRIES", 4)
    monkeypatch.setattr(settings, "LLM_RETRY_MAX_WAIT_S", 9)
    providers_cfg = {**settings.LLM_PROVIDERS,
                     "ollama": {"requires": "base_url", "base_url": "http://127.0.0.1:11434", "model": "m"}}
    monkeypatch.setattr(settings, "LLM_PROVIDERS", providers_cfg)
    client = providers.build_client("ollama")
    assert (client.max_retries, client.max_wait_s) == (4, 9)


def test_retry_count_is_recorded_in_llm_call_summary(fake_litellm, sleeps):
    """Yeniden deneme, çağrı kaydında izlenebilir olmalı (gizli değer/istem saklanmadan)."""
    from core.generation.engines import run_llm
    from core.generation.fixtures import load_controlled_bundle

    bundle = load_controlled_bundle()
    fake_litellm["queue"] = [_exc("RateLimitError", GROQ_TPM, 429), _ok_response()]
    _, calls = run_llm(bundle, _client(), limit=1)
    assert calls[0]["retries"] == 1


GEMINI_RPM = ("litellm.RateLimitError: geminiException - You exceeded your current quota, please check your plan and "
              "billing details. * Quota exceeded for metric: generativelanguage.googleapis.com/"
              "generate_content_free_tier_requests, limit: 15, model: gemini-3.1-flash-lite, description: Generate "
              "content requests per minute limit exceeded on Free Tier.\nPlease retry in 59.203694212s. "
              "quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier")


def test_gemini_per_minute_limit_is_rate_limit_not_quota():
    """Gemini dakikalık sınırı da "quota" kelimesini içerir; pencere işareti onu hız sınırı yapar."""
    assert classify_exception(_exc("RateLimitError", GEMINI_RPM, 429)).kind == "rate_limit"


def test_default_wait_covers_a_full_per_minute_window(fake_litellm, sleeps, monkeypatch):
    """Dağıtım koşusu (GEN-07): Gemini ücretsiz katmanı 15 istek/dk; sağlayıcı ~59 sn beklemeyi önerdi. Varsayılan
    üst sınır bir dakikalık pencereyi kapsamalı; yoksa ardışık ikinci analiz tümüyle düşer."""
    monkeypatch.delattr(settings, "LLM_RETRY_MAX_WAIT_S", raising=False)
    providers_cfg = {**settings.LLM_PROVIDERS, "gemini": {"requires": "api_key", "api_key": "k", "model": "m"}}
    monkeypatch.setattr(settings, "LLM_PROVIDERS", providers_cfg)
    fake_litellm["queue"] = [_exc("RateLimitError", GEMINI_RPM, 429), _ok_response()]
    assert providers.build_client("gemini").complete("s", "u").retries == 1
    assert 59 <= sleeps[0] <= 61
    assert LLMClient(provider="GEMINI", model="gemini/m", api_key="k", base_url=None, timeout=5).max_wait_s >= 60


# ------------------------------------------------------------------ başarısız çağrıda deneme sayısının izlenmesi
def test_exhausted_retries_report_attempt_count(fake_litellm, sleeps):
    """Dağıtım koşusunda bağlantı/zaman aşımı hatalarında yapılan denemeler kayda geçmiyordu."""
    fake_litellm["queue"] = [_exc("APIConnectionError", "connection refused", None)] * 5
    with pytest.raises(LLMProviderError) as info:
        _client(max_retries=2).complete("s", "u")
    assert info.value.attempts == 3


def test_non_retried_error_reports_single_attempt(fake_litellm, sleeps):
    fake_litellm["queue"] = [_exc("AuthenticationError", "Invalid API Key", 401)]
    with pytest.raises(LLMProviderError) as info:
        _client().complete("s", "u")
    assert info.value.attempts == 1


@pytest.mark.parametrize("fallback", [True, False])
def test_attempt_count_is_traceable_in_generation_diagnostics(monkeypatch, fallback):
    from core.generation import service
    from core.generation.contracts import GenerationMethod
    from core.generation.fixtures import load_controlled_bundle

    class Failing:
        provider, model, temperature, max_tokens = "OLLAMA", "ollama/m", 0.0, 10

        def complete(self, system, user):
            err = LLMProviderError("connection", "connection refused")
            err.attempts = 3
            raise err

    monkeypatch.setattr(service, "build_client", lambda provider, model=None: Failing())
    result = service.generate_tests(method=GenerationMethod.DIRECT_LLM, provider="ollama", model="m",
                                    fallback_enabled=fallback, bundle=load_controlled_bundle())
    assert result.error_kind == "connection"
    assert any("3 deneme" in d for d in result.diagnostics), result.diagnostics
    assert result.summary_metadata()["llm_error_attempts"] == 3

"""LiteLLM sağlayıcı katmanı testleri — H6-01 / Issue #45."""
import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from core.generation.providers import (
    LLMProviderError,
    build_client,
    classify_exception,
    litellm_model_string,
)


def test_model_string_adds_provider_prefix():
    assert litellm_model_string("groq", "openai/gpt-oss-120b") == "groq/openai/gpt-oss-120b"
    assert litellm_model_string("gemini", "gemini-1.5-flash") == "gemini/gemini-1.5-flash"
    assert litellm_model_string("ollama", "llama3") == "ollama/llama3"


def test_model_string_keeps_existing_prefix():
    assert litellm_model_string("groq", "groq/llama3") == "groq/llama3"


@pytest.mark.parametrize("exc,kind", [
    (type("AuthenticationError", (Exception,), {})(), "auth"),
    (type("RateLimitError", (Exception,), {})(), "quota"),
    (type("Timeout", (Exception,), {})(), "timeout"),
    (type("APIConnectionError", (Exception,), {})(), "connection"),
    (ValueError("beklenmeyen"), "other"),
])
def test_classify_exception(exc, kind):
    err = classify_exception(exc)
    assert isinstance(err, LLMProviderError)
    assert err.kind == kind


def test_classify_sanitizes_key_in_message():
    err = classify_exception(Exception("bad key gsk_SECRET123 denied"))
    assert "gsk_SECRET123" not in err.message
    assert "***" in err.message


def test_build_client_missing_key_raises(monkeypatch):
    # Zorunlu alanı boş bir sağlayıcı -> anlaşılır hata (değer sızdırmadan).
    providers = {**settings.LLM_PROVIDERS, "gemini": {"requires": "api_key", "api_key": "", "model": "x"}}
    monkeypatch.setattr(settings, "LLM_PROVIDERS", providers)
    with pytest.raises(ImproperlyConfigured):
        build_client("gemini")


def test_build_client_ollama_uses_base_url(monkeypatch):
    providers = {**settings.LLM_PROVIDERS,
                 "ollama": {"requires": "base_url", "base_url": "http://127.0.0.1:11434", "model": "llama3"}}
    monkeypatch.setattr(settings, "LLM_PROVIDERS", providers)
    client = build_client("ollama")
    assert client.provider == "OLLAMA"
    assert client.model == "ollama/llama3"
    assert client.base_url == "http://127.0.0.1:11434"


# --- Opt-in gerçek Groq çağrısı (yalnızca anahtar yapılandırılmışsa; ağ gerektirir) ---
_groq_key = settings.LLM_PROVIDERS.get("groq", {}).get("api_key")


@pytest.mark.skipif(not _groq_key, reason="GROQ_API_KEY yapılandırılmamış; canlı çağrı atlanır.")
def test_real_groq_completion():
    client = build_client("groq", max_tokens=16)
    result = client.complete("You are a test.", "Reply with exactly one word: PONG")
    assert result.provider == "GROQ"
    assert result.prompt_tokens and result.prompt_tokens > 0
    assert result.latency_ms >= 0


def test_native_model_name_strips_only_the_litellm_routing_prefix():
    """H7-01 AC05: kayıt/arayüzde "kullanılan model" istenen ve izin listesindeki adla aynı biçimde olmalı.
    Gerçek Ollama koşusunda LlmCall.model önekli ("ollama/…") kaydediliyordu."""
    from core.generation.providers import native_model_name
    assert native_model_name("GROQ", "groq/openai/gpt-oss-120b") == "openai/gpt-oss-120b"
    assert native_model_name("OLLAMA", "ollama/qwen2.5-coder:1.5b") == "qwen2.5-coder:1.5b"
    assert native_model_name("GEMINI", "gemini/gemini-1.5-flash") == "gemini-1.5-flash"
    assert native_model_name("GROQ", "openai/gpt-oss-120b") == "openai/gpt-oss-120b"   # öneksiz: aynen
    assert native_model_name("OLLAMA", "groq/llama3") == "groq/llama3"                  # başka sağlayıcının öneki silinmez
    assert native_model_name("", "x/y") == "x/y"

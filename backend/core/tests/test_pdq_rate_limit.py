"""PDQ-AI: dakikalık hız sınırının (429) doğru sınıflandırılması ve sınırlı yeniden deneme.

Kök neden (gerçek koşu, 2026-12-06): Groq ücretsiz katmanın TPM mesajı sonundaki
"Upgrade to Dev Tier today at https://console.groq.com/settings/billing" bağlantısı nedeniyle "kota bitti" sayılıyor
ve analiz yeniden denemeden LLM_QUOTA ile düşüyordu. Bu testler sahte ``litellm`` modülü kullanır; ağ çağrısı yoktur.
"""
from __future__ import annotations

import sys
import types

import pytest

from core.generation import providers
from core.generation.providers import LLMClient, LLMProviderError, classify_exception, retry_after_seconds

GROQ_TPM = ("litellm.RateLimitError: RateLimitError: GroqException - Rate limit reached for model `openai/gpt-oss-20b` "
            "in organization `org_x` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Used 7421, "
            "Requested 695. Please try again in 870ms. Need more tokens? Upgrade to Dev Tier today at "
            "https://console.groq.com/settings/billing")
GROQ_TPD = ("Rate limit reached for model `openai/gpt-oss-120b` on tokens per day (TPD): Limit 200000, Used 199000. "
            "Please try again in 7m12.5s. Upgrade at https://console.groq.com/settings/billing")


def _rate_error(message):
    return type("RateLimitError", (Exception,), {"status_code": 429})(message)


@pytest.mark.parametrize("message,kind,after", [
    (GROQ_TPM, "rate_limit", 0.87),
    (GROQ_TPD, "quota", None),
    ("You exceeded your current quota, please check your plan and billing details.", "quota", None),
    ("Rate limit reached: requests per minute (RPM). Please try again in 3.69s.", "rate_limit", 3.69),
])
def test_minute_limit_with_billing_link_is_rate_limit_not_quota(message, kind, after):
    err = classify_exception(_rate_error(message))
    assert err.kind == kind
    assert err.retry_after == pytest.approx(after) if after is not None else err.retry_after is None


@pytest.mark.parametrize("text,seconds", [
    ("Please try again in 870ms.", 0.87), ("try again in 3.69s", 3.69), ("try again in 1m2.5s", 62.5),
    ("try again in 7m", 420.0), ("try again in 1h", 3600.0), ("no hint here", None),
])
def test_retry_after_parsing(text, seconds):
    assert retry_after_seconds(text) == (pytest.approx(seconds) if seconds is not None else None)


class _FakeLitellm:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0
        self.suppress_debug_info = False

    def completion(self, **kwargs):
        self.calls += 1
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return {"choices": [{"message": {"content": out}}], "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


@pytest.fixture
def fake(monkeypatch, settings):
    settings.LLM_RATE_LIMIT_RETRIES = 3
    settings.LLM_RATE_LIMIT_MAX_WAIT_SECONDS = 30
    sleeps: list[float] = []
    monkeypatch.setattr(providers, "_sleep", sleeps.append)

    def install(outcomes):
        lib = _FakeLitellm(outcomes)
        monkeypatch.setitem(sys.modules, "litellm", types.SimpleNamespace(
            completion=lib.completion, suppress_debug_info=False))
        return lib, sleeps
    return install


def _client():
    return LLMClient(provider="GROQ", model="groq/openai/gpt-oss-20b", api_key="k", base_url=None, timeout=5)


def test_minute_rate_limit_is_retried_after_provider_hint(fake):
    lib, sleeps = fake([_rate_error(GROQ_TPM), _rate_error(GROQ_TPM), "def test_x():\n    assert True\n"])
    comp = _client().complete("s", "u")
    assert lib.calls == 3 and comp.text.startswith("def test_x")
    assert sleeps == [pytest.approx(0.87 + 0.25)] * 2


def test_daily_quota_is_not_retried(fake):
    lib, sleeps = fake([_rate_error(GROQ_TPD), "kullanılmamalı"])
    with pytest.raises(LLMProviderError) as exc:
        _client().complete("s", "u")
    assert exc.value.kind == "quota" and lib.calls == 1 and sleeps == []


def test_retries_are_bounded_by_count(fake):
    lib, sleeps = fake([_rate_error(GROQ_TPM)] * 10)
    with pytest.raises(LLMProviderError) as exc:
        _client().complete("s", "u")
    assert exc.value.kind == "rate_limit" and lib.calls == 4 and len(sleeps) == 3


def test_wait_beyond_budget_is_not_attempted(fake, settings):
    settings.LLM_RATE_LIMIT_MAX_WAIT_SECONDS = 10
    lib, sleeps = fake([_rate_error("tokens per minute (TPM). Please try again in 45s."), "kullanılmamalı"])
    with pytest.raises(LLMProviderError):
        _client().complete("s", "u")
    assert lib.calls == 1 and sleeps == []


def test_retry_can_be_disabled(fake, settings):
    settings.LLM_RATE_LIMIT_RETRIES = 0
    lib, sleeps = fake([_rate_error(GROQ_TPM), "kullanılmamalı"])
    with pytest.raises(LLMProviderError):
        _client().complete("s", "u")
    assert lib.calls == 1 and sleeps == []


def test_non_rate_limit_errors_are_not_retried(fake):
    auth = type("AuthenticationError", (Exception,), {"status_code": 401})("invalid api key")
    lib, sleeps = fake([auth, "kullanılmamalı"])
    with pytest.raises(LLMProviderError) as exc:
        _client().complete("s", "u")
    assert exc.value.kind == "auth" and lib.calls == 1 and sleeps == []

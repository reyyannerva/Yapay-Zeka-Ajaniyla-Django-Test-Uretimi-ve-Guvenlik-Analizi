"""H9-03 / #66 regresyon testi: LLM çağrısı sırasında gelen Celery yumuşak süre sınırı, LiteLLM tarafından
sarmalansa da "connection" hatası olarak yeniden denenmez.

Kanıt (e2e/h9-03 tur-3, LLM-pair): iki eşzamanlı HYBRID analizde 540 sn'de ``SoftTimeLimitExceeded`` HTTP okuması
sırasında geldi; LiteLLM onu ``APIConnectionError`` içine sardı, istemci ``llm.retry error_kind=connection`` ile
yeniden denedi, 600 sn'de görev sert sınırla öldürüldü ve AnalysisRun ANALYZING durumunda (aktif) kaldı.
"""
from __future__ import annotations

import pytest
from celery.exceptions import SoftTimeLimitExceeded

from core.generation import providers


class APIConnectionError(Exception):  # LiteLLM'in sardığı istisna türünün adı (sınıflandırıcı adla eşler)
    pass


def _client():
    return providers.LLMClient(provider="OLLAMA", model="ollama/x", api_key=None, base_url="http://ollama:11434",
                               timeout=5)


@pytest.mark.parametrize("wrap", ["context", "cause", "original_exception"])
def test_wrapped_soft_time_limit_is_reraised_without_retry(monkeypatch, wrap):
    import litellm
    calls = []
    sleeps = []

    def completion(**kw):
        calls.append(1)
        try:
            raise SoftTimeLimitExceeded()
        except SoftTimeLimitExceeded as inner:
            if wrap == "context":
                raise APIConnectionError("litellm.APIConnectionError: OllamaException - SoftTimeLimitExceeded()")
            if wrap == "cause":
                raise APIConnectionError("connection") from inner
            err = APIConnectionError("connection")
            err.original_exception = inner
            raise err from None
    monkeypatch.setattr(litellm, "completion", completion)
    monkeypatch.setattr(providers, "_sleep", lambda s: sleeps.append(s))
    with pytest.raises(SoftTimeLimitExceeded):
        _client().complete("s", "u")
    assert calls == [1] and sleeps == []  # yeniden deneme yok


def test_plain_connection_error_is_still_retried(monkeypatch):
    import litellm
    calls = []

    def completion(**kw):
        calls.append(1)
        raise APIConnectionError("connection refused")
    monkeypatch.setattr(litellm, "completion", completion)
    monkeypatch.setattr(providers, "_sleep", lambda s: None)
    with pytest.raises(providers.LLMProviderError) as exc:
        _client().complete("s", "u")
    assert exc.value.kind == "connection" and len(calls) == 3  # 1 + 2 yeniden deneme (davranış değişmedi)

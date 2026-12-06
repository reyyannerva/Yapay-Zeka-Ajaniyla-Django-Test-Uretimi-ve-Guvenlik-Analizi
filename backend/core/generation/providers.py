"""LiteLLM çok-sağlayıcı model çağrı katmanı — H6-01 / Issue #45.

Groq / Gemini / Ollama sağlayıcılarını LiteLLM üzerinden tek arayüzde çağırır. API anahtarları/servis
adresleri ``settings.LLM_PROVIDERS``'tan okunur; koda/log/çıktıya ASLA yazılmaz. Hata türleri
(auth/quota/rate_limit/timeout/connection/service_unavailable/model_not_found/bad_request/
invalid_output/other) sınıflandırılır ve mesajlardan olası gizli değerler temizlenir (H6-02 / #46). ``litellm`` yalnızca gerçekten çağrı yapılırken (lazy) import edilir; tiktoken
önbellek dizini settings tarafından import'tan önce ayarlanır.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings

from ..providers import require_llm_provider
from ..security.redaction import redact

# Sağlayıcı adı (LlmProvider.value, BÜYÜK) -> LiteLLM sağlayıcı öneki.
_LITELLM_PREFIX = {"GROQ": "groq", "GEMINI": "gemini", "OLLAMA": "ollama"}
_TRANSIENT_KINDS = frozenset({"quota", "rate_limit", "timeout", "connection", "service_unavailable"})
# Rate limit (dakikalık/saatlik hız sınırı) ile kota (kullanım hakkı bitti) ayrımı mesajdan yapılır;
# işaret yoksa H6-01 davranışı korunur (quota).
_RATE_LIMIT_HINTS = ("rate limit", "rate_limit", "per minute", "tokens per", "requests per", "tpm", "rpm",
                     "try again in")
# Günlük/hesap kotası işaretleri hız sınırından önce değerlendirilir (ör. Groq "tokens per day (TPD)").
_QUOTA_HINTS = ("quota", "per day", "daily", "tpd", "rpd", "insufficient", "billing", "exceeded your current")
# Kesin günlük işaretler: varsa mesajda dakikalık ifade bulunsa da kota sayılır.
_DAILY_HINTS = ("per day", "daily", "tpd", "rpd")
# Sağlayıcının önerdiği bekleme ("Please try again in 870ms / 3.69s / 1m2.5s / 7m").
_RETRY_HINT = re.compile(r"try again in\s+((?:\d+(?:\.\d+)?(?:ms|h|m|s))+)", re.IGNORECASE)
_RETRY_PART = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s)")
_UNIT_SECONDS = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0}
_sleep = time.sleep  # testlerde gerçek bekleme yapılmaması için değiştirilebilir


def retry_after_seconds(message: str) -> float | None:
    """Hata mesajındaki "try again in …" süresini saniyeye çevirir; yoksa None."""
    m = _RETRY_HINT.search(message or "")
    if not m:
        return None
    return sum(float(n) * _UNIT_SECONDS[u] for n, u in _RETRY_PART.findall(m.group(1)))


def _sanitize(msg: str) -> str:
    """Geriye dönük uyumlu ad: H6-02 merkezi maskelemesine (``core.security.redaction``) devreder."""
    return redact(msg or "")


class LLMProviderError(Exception):
    """Sınıflandırılmış sağlayıcı hatası.

    kind: auth | quota | rate_limit | timeout | connection | service_unavailable | model_not_found |
    bad_request | invalid_output | other. Mesaj maskelenmiştir; yine de kullanıcıya doğrudan gösterilmez
    (bkz. ``core.generation.failures``)."""

    def __init__(self, kind: str, message: str, retry_after: float | None = None):
        super().__init__(f"[{kind}] {message}")
        self.kind = kind
        self.message = message
        self.retry_after = retry_after  # yalnızca rate_limit için: sağlayıcının önerdiği bekleme (sn)

    @property
    def transient(self) -> bool:
        return self.kind in _TRANSIENT_KINDS


@dataclass
class LLMCompletion:
    text: str
    provider: str
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_ms: int


def native_model_name(provider: str, model: str) -> str:
    """LiteLLM yönlendirme önekini kaldırır: kayıt ve arayüzde sağlayıcının kendi model adı gösterilir.

    ``groq/openai/gpt-oss-120b`` → ``openai/gpt-oss-120b``; ``ollama/qwen2.5-coder:1.5b`` → ``qwen2.5-coder:1.5b``.
    Böylece "kullanılan model", istenen ve izin listesindeki adla aynı biçimde karşılaştırılabilir (H7-01 AC05)."""
    prefix = _LITELLM_PREFIX.get((provider or "").upper())
    if prefix and model and model.startswith(prefix + "/"):
        return model[len(prefix) + 1:]
    return model


def litellm_model_string(provider: str, model: str) -> str:
    """LiteLLM model dizesi: '<önek>/<model>'. Model zaten öneği içeriyorsa aynen bırakılır."""
    prefix = _LITELLM_PREFIX[provider.upper()]
    if model.startswith(prefix + "/"):
        return model
    return f"{prefix}/{model}"


def classify_exception(exc: Exception) -> LLMProviderError:
    """LiteLLM/sağlayıcı istisnasını sınıflandırır. Önce istisna türü, sonra HTTP durum kodu, en son mesaj
    kullanılır; mesaj maskelenir."""
    name = type(exc).__name__.lower()
    msg = _sanitize(str(exc))
    low = msg.lower()
    status = getattr(exc, "status_code", None)
    if not isinstance(status, int):
        status = None

    def is_rate_limit() -> bool:
        # Günlük/hesap kotası kesin işaretleri önce; dakikalık hız sınırı işareti varsa mesajdaki genel
        # "billing"/"quota" sözcükleri (ör. Groq'un "Upgrade ... /settings/billing" bağlantısı) kotaya çevirmez.
        if any(h in low for h in _DAILY_HINTS):
            return False
        if any(h in low for h in _RATE_LIMIT_HINTS):
            return True
        return False

    def limited() -> LLMProviderError:
        if is_rate_limit():
            return LLMProviderError("rate_limit", msg, retry_after_seconds(msg))
        return LLMProviderError("quota", msg)

    if "authentication" in name or "permissiondenied" in name or status in (401, 403):
        return LLMProviderError("auth", msg)
    if "notfound" in name or status == 404:
        return LLMProviderError("model_not_found", msg)
    if "ratelimit" in name or "quota" in name or "budget" in name or status == 429:
        return limited()
    if "timeout" in name or status in (408, 504):
        return LLMProviderError("timeout", msg)
    if "connection" in name:
        return LLMProviderError("connection", msg)
    if "serviceunavailable" in name or "internalserver" in name or status in (500, 502, 503):
        return LLMProviderError("service_unavailable", msg)
    if "badrequest" in name or "contextwindow" in name or "contentpolicy" in name or "unprocessable" in name \
            or status in (400, 422):
        return LLMProviderError("bad_request", msg)
    # Durum kodu içermeyen eski mesaj biçimleri (H6-01 davranışı korunur).
    if "401" in msg or "403" in msg:
        return LLMProviderError("auth", msg)
    if "429" in msg:
        return limited()
    return LLMProviderError("other", f"{type(exc).__name__}: {msg}")


@dataclass
class LLMClient:
    """Tek sağlayıcı/model için LiteLLM sarmalayıcısı."""

    provider: str                 # BÜYÜK: GROQ|GEMINI|OLLAMA
    model: str                    # LiteLLM model dizesi (önekli)
    api_key: str | None
    base_url: str | None
    timeout: int
    temperature: float = 0.0
    max_tokens: int = 1500

    def complete(self, system: str, user: str) -> LLMCompletion:
        try:
            import litellm  # lazy: tiktoken önbelleği settings'te ayarlandıktan sonra
        except ImportError as exc:  # pragma: no cover
            raise LLMProviderError("other", "litellm kurulu değil (pip install litellm).") from exc
        litellm.suppress_debug_info = True
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        kwargs: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout": self.timeout,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.base_url:
            kwargs["api_base"] = self.base_url
        retries = max(0, int(getattr(settings, "LLM_RATE_LIMIT_RETRIES", 3)))
        budget = max(0.0, float(getattr(settings, "LLM_RATE_LIMIT_MAX_WAIT_SECONDS", 30)))
        waited = 0.0
        attempt = 0
        while True:
            start = time.perf_counter()
            try:
                resp = litellm.completion(**kwargs)
                break
            except SoftTimeLimitExceeded:
                raise  # Celery görev zaman sınırı sağlayıcı hatası değildir (H6-02 / #46: TASK_TIMEOUT)
            except Exception as exc:  # LiteLLM çeşitli istisna türleri atar
                err = classify_exception(exc)
            # PDQ: dakikalık hız sınırında (ör. Groq ücretsiz katman TPM) sağlayıcının önerdiği süre kadar beklenip
            # sınırlı sayıda yeniden denenir. Günlük kota, kimlik vb. hatalar ve bütçeyi aşan bekleme denenmez.
            wait = err.retry_after if err.retry_after is not None else 2.0 ** attempt
            wait += 0.25  # sınırın tam sıfırlanması için küçük pay
            if err.kind != "rate_limit" or attempt >= retries or waited + wait > budget:
                raise err from None
            _sleep(wait)
            waited += wait
            attempt += 1
        latency_ms = int((time.perf_counter() - start) * 1000)
        text = _extract_text(resp)
        pt, ct = _extract_usage(resp)
        return LLMCompletion(text=text, provider=self.provider, model=self.model,
                             prompt_tokens=pt, completion_tokens=ct, latency_ms=latency_ms)


def build_client(provider: str, *, model: str | None = None, timeout: int | None = None,
                 temperature: float = 0.0, max_tokens: int = 1500) -> LLMClient:
    """settings.LLM_PROVIDERS'tan sağlayıcı yapılandırmasını okuyup istemci kurar.

    Zorunlu alan (api_key/base_url) eksikse ``require_llm_provider`` anlaşılır hata verir (değer sızdırmaz).
    """
    name = provider.lower()
    cfg = require_llm_provider(name)  # eksik anahtar -> ImproperlyConfigured
    model_name = model or cfg.get("model")
    return LLMClient(
        provider=provider.upper(),
        model=litellm_model_string(provider, model_name),
        api_key=cfg.get("api_key") or None,
        base_url=cfg.get("base_url") or None,
        timeout=timeout or getattr(settings, "LLM_REQUEST_TIMEOUT", 60),
        temperature=temperature,
        max_tokens=max_tokens,
    )


def _extract_text(resp) -> str:
    try:
        return resp["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        try:
            return getattr(getattr(resp.choices[0], "message", None), "content", "") or ""
        except (AttributeError, IndexError):
            return ""


def _extract_usage(resp):
    usage = resp.get("usage") if isinstance(resp, dict) else getattr(resp, "usage", None)
    def get(k):
        if usage is None:
            return None
        return usage.get(k) if isinstance(usage, dict) else getattr(usage, k, None)
    return get("prompt_tokens"), get("completion_tokens")

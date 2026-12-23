"""LiteLLM çok-sağlayıcı model çağrı katmanı — H6-01 / Issue #45.

Groq / Gemini / Ollama sağlayıcılarını LiteLLM üzerinden tek arayüzde çağırır. API anahtarları/servis
adresleri ``settings.LLM_PROVIDERS``'tan okunur; koda/log/çıktıya ASLA yazılmaz. Hata türleri
(auth/quota/rate_limit/timeout/connection/service_unavailable/model_not_found/bad_request/
invalid_output/other) sınıflandırılır ve mesajlardan olası gizli değerler temizlenir (H6-02 / #46). ``litellm`` yalnızca gerçekten çağrı yapılırken (lazy) import edilir; tiktoken
önbellek dizini settings tarafından import'tan önce ayarlanır.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass

from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings

from ..providers import require_llm_provider
from ..security.redaction import redact

# Sağlayıcı adı (LlmProvider.value, BÜYÜK) -> LiteLLM sağlayıcı öneki.
_LITELLM_PREFIX = {"GROQ": "groq", "GEMINI": "gemini", "OLLAMA": "ollama"}
logger = logging.getLogger(__name__)

_TRANSIENT_KINDS = frozenset({"quota", "rate_limit", "timeout", "connection", "service_unavailable"})
# H8-03 / #60: yalnızca kısa sürede düzelebilen türler yeniden denenir. Günlük/hesap kotası ("quota"), kimlik
# doğrulama, model bulunamadı ve istek hataları denenmez (tekrar etmek sonucu değiştirmez, kotayı tüketir).
_RETRYABLE_KINDS = frozenset({"rate_limit", "service_unavailable", "connection", "timeout"})
# Rate limit (dakikalık hız sınırı) ile kota (kullanım hakkı bitti) ayrımı mesajdan, şu sırayla yapılır:
#   1) günlük pencere işareti → quota (ör. Groq "tokens per day (TPD)": dakikalar içinde açılmaz)
#   2) dakikalık pencere / "tekrar dene" işareti → rate_limit
#   3) aksi hâlde (genel kota/fatura kelimeleri veya işaret yok) → quota (H6-01 varsayılanı)
# H8-03: Groq dakikalık sınır mesajının sonunda "…/settings/billing" yükseltme bağlantısı vardır; eski sıralama
# "billing" yüzünden onu kota sayıyordu. Dakikalık işaret artık genel kota işaretinden önce gelir.
_DAILY_RE = re.compile(r"per day|daily|perday|\btpd\b|\brpd\b", re.I)
_PER_MINUTE_RE = re.compile(r"per minute|perminute|\btpm\b|\brpm\b|try again in|retry in|rate[ _]limit|"
                            r"too many requests", re.I)
# "try again in 292.5ms" / "4.0575s" / "7m12.5s" / "retry in 18.3s" (Groq, Gemini, OpenAI biçimleri).
_RETRY_AFTER_RE = re.compile(r"(?:try again|retry) in\s+((?:\d+(?:\.\d+)?(?:ms|h|m|s))+)", re.I)
_DURATION_PART_RE = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s)")
_DURATION_UNIT_S = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0}
# Sağlayıcı önerisine eklenen güvenlik payı (sınır penceresi saniye sınırında yuvarlanabilir).
_RETRY_MARGIN_S = 0.5
# Testlerde beklemeyi gözlemlemek için değiştirilebilir.
_sleep = time.sleep


def retry_after_seconds(message: str) -> float | None:
    """Sağlayıcı mesajındaki "tekrar dene" süresini saniye olarak döndürür; yoksa ``None``."""
    m = _RETRY_AFTER_RE.search(message or "")
    if not m:
        return None
    return sum(float(v) * _DURATION_UNIT_S[u] for v, u in _DURATION_PART_RE.findall(m.group(1)))


def _sanitize(msg: str) -> str:
    """Geriye dönük uyumlu ad: H6-02 merkezi maskelemesine (``core.security.redaction``) devreder."""
    return redact(msg or "")


class LLMProviderError(Exception):
    """Sınıflandırılmış sağlayıcı hatası.

    kind: auth | quota | rate_limit | timeout | connection | service_unavailable | model_not_found |
    bad_request | invalid_output | other. Mesaj maskelenmiştir; yine de kullanıcıya doğrudan gösterilmez
    (bkz. ``core.generation.failures``)."""

    def __init__(self, kind: str, message: str):
        super().__init__(f"[{kind}] {message}")
        self.kind = kind
        self.message = message
        # H8-03: hata dönmeden önce sağlayıcıya yapılan toplam deneme (1 = yeniden denenmedi).
        self.attempts = 1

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
    # H8-03: başarılı yanıttan önce yapılan geçici-hata yeniden denemesi sayısı.
    retries: int = 0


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


def _task_time_limit(exc: BaseException) -> SoftTimeLimitExceeded | None:
    """İstisna zincirinde (``__cause__``/``__context__``/``original_exception``) Celery yumuşak süre sınırı varsa
    onu döndürür."""
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen and len(seen) < 20:
        if isinstance(cur, SoftTimeLimitExceeded):
            return cur
        seen.add(id(cur))
        orig = getattr(cur, "original_exception", None)
        if isinstance(orig, SoftTimeLimitExceeded):
            return orig
        cur = cur.__cause__ or cur.__context__
    return None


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
        if _DAILY_RE.search(low):
            return False
        if _PER_MINUTE_RE.search(low):
            return True
        return False

    if "authentication" in name or "permissiondenied" in name or status in (401, 403):
        return LLMProviderError("auth", msg)
    if "notfound" in name or status == 404:
        return LLMProviderError("model_not_found", msg)
    if "ratelimit" in name or "quota" in name or "budget" in name or status == 429:
        return LLMProviderError("rate_limit" if is_rate_limit() else "quota", msg)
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
        return LLMProviderError("rate_limit" if is_rate_limit() else "quota", msg)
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
    # H8-03 / #60: geçici hatalarda en fazla bu kadar yeniden deneme; sağlayıcı önerisi max_wait_s'yi aşarsa beklenmez.
    max_retries: int = 2
    # 60 sn: dakikalık pencerede sağlayıcı önerisi en fazla bir dakikadır (Gemini ücretsiz katmanı ~59 sn önerdi).
    max_wait_s: float = 60.0

    def _retry_wait(self, err: LLMProviderError, retries: int, timeouts: int) -> float | None:
        """Bu hata için beklenecek süre; yeniden denenmeyecekse ``None``."""
        if err.kind not in _RETRYABLE_KINDS or retries >= self.max_retries:
            return None
        if err.kind == "timeout" and timeouts > 1:
            return None  # zaman aşımı en fazla bir kez denenir (her deneme tam istek süresi kadar sürebilir)
        hint = retry_after_seconds(err.message)
        if hint is not None:
            return None if hint > self.max_wait_s else min(hint + _RETRY_MARGIN_S, self.max_wait_s)
        return min(float(2 ** retries), self.max_wait_s)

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
        retries = timeouts = 0
        while True:
            start = time.perf_counter()
            try:
                resp = litellm.completion(**kwargs)
                break
            except SoftTimeLimitExceeded:
                raise  # Celery görev zaman sınırı sağlayıcı hatası değildir (H6-02 / #46: TASK_TIMEOUT)
            except Exception as exc:  # LiteLLM çeşitli istisna türleri atar
                limit = _task_time_limit(exc)
                if limit is not None:
                    # H9-03 / #66: sinyal HTTP okuması sırasında gelirse LiteLLM onu APIConnectionError içine sarar;
                    # "connection" diye yeniden denenirse görev sert sınırla öldürülür ve kayıt aktif kalır.
                    raise limit from None
                err = classify_exception(exc)
            timeouts += err.kind == "timeout"
            wait = self._retry_wait(err, retries, timeouts)
            if wait is None:
                err.attempts = retries + 1
                raise err from None
            retries += 1
            # Mesaj maskelenmiş olsa da loga yazılmaz; tür ve bekleme yeterli.
            from ..observability import log_event
            log_event(logger, logging.WARNING, "llm.retry", "Geçici LLM hatası; yeniden deneniyor.",
                      provider=self.provider, model=self.model, error_kind=err.kind,
                      wait_s=round(wait, 2), retry=retries, max_retries=self.max_retries)
            _sleep(wait)
        latency_ms = int((time.perf_counter() - start) * 1000)
        text = _extract_text(resp)
        pt, ct = _extract_usage(resp)
        return LLMCompletion(text=text, provider=self.provider, model=self.model,
                             prompt_tokens=pt, completion_tokens=ct, latency_ms=latency_ms, retries=retries)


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
        max_retries=int(getattr(settings, "LLM_TRANSIENT_RETRIES", 2)),
        max_wait_s=float(getattr(settings, "LLM_RETRY_MAX_WAIT_S", 60)),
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

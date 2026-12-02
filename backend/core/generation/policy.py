"""Üretim yöntemi ve LLM sağlayıcı/model doğrulama politikası — H6-02 / Issue #46.

İstek düzeyinde (API) uygulanır ve H6-01 sağlayıcı katmanını (``settings.LLM_PROVIDERS``,
``core.providers``) yeniden kullanır; yeni bir sağlayıcı kaydı tanımlamaz.

Kurallar:
* Yöntem yalnızca ``RULE_BASED`` / ``DIRECT_LLM`` / ``HYBRID``; başka bir değere dönüştürülmez.
* ``RULE_BASED``'de sağlayıcı/model verilmez (gereksiz LLM çağrısı yapılmaz); LLM yöntemlerinde ikisi zorunlu.
* Model, sağlayıcının **sunucu tarafı izin listesinde** olmalıdır (``settings.LLM_ALLOWED_MODELS``).
  LiteLLM öneki (``groq/…``) isteğe bağlıdır; yanlış sağlayıcı öneki reddedilir.
* Model dizesi yalnızca güvenli karakterler içerir; URL, yol veya boşluk içeremez (istemci sağlayıcı
  adresini/anahtarını değiştiremez).
* Sağlayıcı sunucuda yapılandırılmamışsa (API anahtarı/adres yok): fallback açıksa istek kabul edilir
  (görevde kural tabanlıya düşülür ve kaydedilir); fallback kapalıysa 503 ``llm_provider_unavailable``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from django.conf import settings

from ..providers import is_llm_provider_ready

METHODS = ("RULE_BASED", "DIRECT_LLM", "HYBRID")
PROVIDERS = ("GROQ", "GEMINI", "OLLAMA")
_LITELLM_PREFIX = {"GROQ": "groq", "GEMINI": "gemini", "OLLAMA": "ollama"}
MODEL_MAX_LENGTH = 100
_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:\-/]*$")


@dataclass(frozen=True)
class FieldProblem:
    field: str
    code: str
    message: str


def allowed_models(provider: str) -> list[str]:
    """Sağlayıcının izinli modelleri (öneksiz, tekrarsız, yapılandırma sırasıyla)."""
    raw = (getattr(settings, "LLM_ALLOWED_MODELS", {}) or {}).get(provider.lower(), [])
    seen: list[str] = []
    for m in raw:
        m = strip_prefix(provider, (m or "").strip())
        if m and m not in seen:
            seen.append(m)
    return seen


def strip_prefix(provider: str, model: str) -> str:
    prefix = _LITELLM_PREFIX.get(provider.upper(), "") + "/"
    return model[len(prefix):] if prefix != "/" and model.startswith(prefix) else model


def model_problem(provider: str, model: str) -> FieldProblem | None:
    """Model değeri için ilk sorunu döndürür (yoksa ``None``)."""
    if len(model) > MODEL_MAX_LENGTH:
        return FieldProblem("llm_model", "max_length", f"Model adı en fazla {MODEL_MAX_LENGTH} karakter olabilir.")
    if "://" in model or "\\" in model or ".." in model or not _MODEL_RE.match(model):
        return FieldProblem("llm_model", "invalid_model_format",
                            "Model adı yalnızca harf, rakam ve . _ : - / karakterlerini içerebilir; adres veya yol "
                            "olamaz.")
    other = [p for p, pre in _LITELLM_PREFIX.items() if p != provider and model.startswith(pre + "/")]
    if other:
        return FieldProblem("llm_model", "provider_model_mismatch",
                            f"Model '{other[0]}' sağlayıcısına ait; seçilen sağlayıcı {provider}.")
    allowed = allowed_models(provider)
    if strip_prefix(provider, model) not in allowed:
        listing = ", ".join(allowed) if allowed else "(tanımlı model yok)"
        return FieldProblem("llm_model", "model_not_allowed",
                            f"'{model}' modeli {provider} için izinli değil. İzinli modeller: {listing}.")
    return None


def provider_ready(provider: str) -> bool:
    return is_llm_provider_ready(provider.lower())

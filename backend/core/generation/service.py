"""Ortak üretim servisi (orkestrasyon) — H6-01 / Issue #45.

Seçilen yöntemi (kural/LLM/hibrit) uygular, LLM hatası/erişilemezlik durumunda kontrollü kural tabanlı
fallback yapar, her üretilen testi #48 doğrulama/düzeltme modülünden geçirir ve tek bir sonuç sözleşmesi
döndürür. DB erişimi yoktur (kalıcılık `core.tasks`'ta). Üretim girdileri kontrollü fixture'dan gelir
(gerçek AST entegrasyonu #76'ya bağlı — bu serviste adaptör sınırı ``fixtures`` ile tanımlıdır).
"""
from __future__ import annotations

from django.core.exceptions import ImproperlyConfigured

from . import _agentpath  # noqa: F401
from .contracts import GeneratedArtifact, GenerationMethod, GenerationServiceResult, GenerationEngine
from .engines import run_llm, run_rule_based
from .fixtures import ControlledBundle, load_controlled_bundle
from .providers import LLMProviderError, build_client


def _reference_for(a: GeneratedArtifact) -> dict | None:
    """Artefakttan #48 referans uyumu için ACCESS_RULE referansı kurar (varsa)."""
    if a.expected_status is None or not a.role or not a.endpoint_path:
        return None
    return {
        "requirement_code": a.requirement_code,
        "category": "ACCESS_RULE",
        "specification": {
            "endpoint": a.endpoint_path,
            "method": a.http_method,
            "expected_status_by_role": {a.role: a.expected_status},
        },
    }


def _validate(a: GeneratedArtifact) -> GeneratedArtifact:
    from agent.test_generation.validation.service import validate_generated_test
    a.validation = validate_generated_test(a.source_code, _reference_for(a), module_name=a.test_module)
    return a


def generate_tests(
    *,
    method: GenerationMethod,
    provider: str | None = None,
    model: str | None = None,
    fallback_enabled: bool = True,
    limit: int | None = None,
    bundle: ControlledBundle | None = None,
) -> GenerationServiceResult:
    """Kontrollü fixture üzerinde test üretir, doğrular ve sonucu döndürür."""
    bundle = bundle or load_controlled_bundle()
    result = GenerationServiceResult(method_requested=method, method_used=method)

    if method is GenerationMethod.RULE_BASED:
        result.artifacts = [_validate(a) for a in run_rule_based(bundle)]
        result.method_used = GenerationMethod.RULE_BASED
        return result

    # LLM veya HYBRID: LLM yolu dene, hata/erişilemezlikte kural tabanlı fallback.
    try:
        client = build_client(provider, model=model)
    except ImproperlyConfigured as exc:
        return _fallback_or_fail(result, bundle, fallback_enabled, "auth", str(exc))

    result.provider_used = (provider or "").upper()
    result.model_used = client.model
    try:
        llm_artifacts, llm_calls = run_llm(bundle, client, limit=limit)
    except LLMProviderError as exc:
        return _fallback_or_fail(result, bundle, fallback_enabled, exc.kind, exc.message)

    result.llm_calls = llm_calls
    validated = [_validate(a) for a in llm_artifacts]

    if method is GenerationMethod.HYBRID:
        validated = _apply_hybrid_policy(validated, bundle, result)
        result.method_used = GenerationMethod.HYBRID
    else:
        result.method_used = GenerationMethod.DIRECT_LLM
    result.artifacts = validated
    return result


def _fallback_or_fail(result, bundle, fallback_enabled, kind, message) -> GenerationServiceResult:
    """LLM kullanılamadığında kural tabanlı fallback uygular veya hatayı sonuca yazar."""
    if not fallback_enabled:
        result.diagnostics.append(f"LLM kullanılamadı ({kind}) ve fallback kapalı: {message}")
        result.method_used = result.method_requested
        result.artifacts = []
        result.fallback_reason = f"{kind}: {message}"
        return result
    result.fallback_applied = True
    result.fallback_reason = f"{kind}: {message}"
    result.method_used = GenerationMethod.RULE_BASED
    result.artifacts = [_validate(a) for a in run_rule_based(bundle)]
    return result


def _apply_hybrid_policy(llm_artifacts, bundle, result) -> list[GeneratedArtifact]:
    """Hibrit politika: geçersiz LLM testini, aynı senaryonun kural tabanlı testiyle değiştir.

    (H5-05 hibrit yaklaşımıyla uyumlu: LLM önce, başarısız üretimde kural tabanlı güvence.)"""
    rb_by_req: dict[str, GeneratedArtifact] = {}
    for a in run_rule_based(bundle):
        rb_by_req.setdefault(a.requirement_code, a)
    final: list[GeneratedArtifact] = []
    substituted = 0
    for a in llm_artifacts:
        ok = getattr(a.validation, "execution_ready", False)
        if not ok and a.requirement_code in rb_by_req:
            final.append(_validate(rb_by_req[a.requirement_code]))
            substituted += 1
        else:
            final.append(a)
    if substituted:
        result.diagnostics.append(f"Hibrit: {substituted} geçersiz LLM testi kural tabanlıyla değiştirildi.")
    return final

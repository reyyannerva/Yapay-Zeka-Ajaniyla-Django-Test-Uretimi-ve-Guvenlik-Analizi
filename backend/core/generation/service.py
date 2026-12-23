"""Ortak üretim servisi (orkestrasyon) — H6-01 / Issue #45.

Seçilen yöntemi (kural/LLM/hibrit) uygular, LLM hatası/erişilemezlik durumunda kontrollü kural tabanlı
fallback yapar, her üretilen testi #48 doğrulama/düzeltme modülünden geçirir ve tek bir sonuç sözleşmesi
döndürür. DB erişimi yoktur (kalıcılık `core.tasks`'ta). Üretim girdileri kontrollü fixture'dan gelir
veya — H6-07 / #76 sonrası varsayılan görev yolunda — gerçek AST analizinden (``ast_input``) gelir.
"""
from __future__ import annotations

import logging
import time

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from . import _agentpath  # noqa: F401
from .contracts import GeneratedArtifact, GenerationMethod, GenerationServiceResult, GenerationEngine
from .engines import run_llm, run_rule_based
from .fixtures import PATHS, ControlledBundle, load_controlled_bundle
from .inputs import GenerationInputError, validate_endpoint_summary
from .providers import LLMProviderError, build_client, native_model_name
from ..observability import log_event
from ..security.redaction import redact

logger = logging.getLogger(__name__)

#: H8-04 / #61: sağlayıcı hata türü → log kategorisi (kota, hız sınırı, zaman aşımı, bağlantı, geçersiz çıktı…).
LLM_ERROR_CATEGORIES = {
    "quota": "quota", "rate_limit": "rate_limit", "timeout": "timeout", "connection": "connection",
    "service_unavailable": "provider_unavailable", "invalid_output": "invalid_output", "auth": "auth",
    "model_not_found": "model_not_found", "bad_request": "bad_request", "other": "other",
}


def llm_error_category(kind: str | None) -> str:
    return LLM_ERROR_CATEGORIES.get(kind or "", "unknown")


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


def _validate(a: GeneratedArtifact, reference_filtering: bool = True) -> GeneratedArtifact:
    from agent.test_generation.validation.service import validate_generated_test
    # Aktör kontrolü varsayılan kapalı (yalnızca kaydedilir); engelleyici olması ekip onayına bağlıdır.
    actor_blocking = bool(getattr(settings, "GENERATION_ACTOR_CHECK_BLOCKING", False))
    a.validation = validate_generated_test(a.source_code, _reference_for(a), module_name=a.test_module,
                                           test_name=a.test_name, reference_filtering=reference_filtering,
                                           actor_check_blocking=actor_blocking)
    return a


def _validate_all(result: GenerationServiceResult, artifacts, *validate_args) -> list:
    """Adayları doğrular ve süreyi ``result.validation_ms``'e ekler (H9-03 aşama süresi ölçümü). ``_validate``
    önceki çağrı biçimiyle (ek argüman yalnızca verildiğinde) çağrılır; süre ``perf_counter`` ile ölçülür."""
    started = time.perf_counter()
    try:
        return [_validate(a, *validate_args) for a in artifacts]
    finally:
        elapsed = (time.perf_counter() - started) * 1000
        result.validation_ms = getattr(result, "validation_ms", 0.0) + elapsed


def generation_protocol(method: GenerationMethod) -> dict:
    """Bilimsel yöntem tanımının çalışma kaydı (F-005). Üründe doğrudan LLM de referansla doğrulanır; deney
    protokolünde (``GENERATION_DIRECT_LLM_REFERENCE_FILTER=false``) öneri formundaki "referans doğrulaması olmayan
    doğrudan LLM" uygulanır: referans uyumu kaydedilir ama aday elemek için kullanılmaz. Sözdizimi, yapı, güvenlik
    politikası ve izole yürütme her durumda zorunludur."""
    from agent.test_generation.llm import PROMPT_VERSION, SCAFFOLD_ASSISTED
    from agent.test_generation.validation.policy import POLICY_VERSION
    version = getattr(settings, "LLM_PROMPT_VERSION", "") or PROMPT_VERSION
    direct_filter = bool(getattr(settings, "GENERATION_DIRECT_LLM_REFERENCE_FILTER", True))
    llm = method is not GenerationMethod.RULE_BASED
    return {
        "protocol_version": "generation_protocol_v1",
        "prompt_version": version if llm else None,
        "llm_attribution": (None if not llm else "scaffold_assisted_llm" if version in SCAFFOLD_ASSISTED
                            else "unstructured_llm" if version == "pytest_v1" else "structured_context_llm"),
        "reference_filtering": direct_filter if method is GenerationMethod.DIRECT_LLM else True,
        "security_policy": POLICY_VERSION,
    }


def generate_tests(
    *,
    method: GenerationMethod,
    provider: str | None = None,
    model: str | None = None,
    fallback_enabled: bool = True,
    limit: int | None = None,
    bundle: ControlledBundle | None = None,
    inputs: dict | None = None,
) -> GenerationServiceResult:
    """Verilen paket üzerinde test üretir, doğrular ve sonucu döndürür.

    H6-07 / #76: Celery görevi paketi gerçek AST analizinden kurar (``core.generation.ast_input``) ve
    ``bundle``/``inputs`` ile verir. ``bundle`` verilmezse açıkça ayrılmış **kontrollü fixture** yolu
    (H3-04 elle hazırlanmış özet) kullanılır; bu yol yalnızca servis birim testleri ve deney araçları içindir
    ve sonuçta ``source_kind = manual_fixture_metadata`` olarak raporlanır."""
    result = GenerationServiceResult(method_requested=method, method_used=method)
    result.protocol = generation_protocol(method)
    if bundle is None:
        bundle, result.inputs = _load_validated_bundle()
    elif inputs is not None:
        result.inputs = inputs

    if method is GenerationMethod.RULE_BASED:
        result.artifacts = _validate_all(result, _rule_based_traced(bundle, result))
        result.method_used = GenerationMethod.RULE_BASED
        return result

    # LLM veya HYBRID: LLM yolu dene, hata/erişilemezlikte kural tabanlı fallback.
    try:
        client = build_client(provider, model=model)
    except ImproperlyConfigured as exc:
        # Sağlayıcı sunucuda yapılandırılmamış (anahtar/adres yok): "kimlik doğrulama/yapılandırma" sınıfı.
        return _fallback_or_fail(result, bundle, fallback_enabled, "auth", str(exc), attempts=0)

    result.provider_used = (provider or "").upper()
    # LiteLLM öneki ("groq/", "ollama/") yalnızca çağrı yönlendirmesidir; kayıtta sağlayıcının model adı tutulur.
    result.model_used = native_model_name(provider, client.model)
    try:
        llm_artifacts, llm_calls = run_llm(bundle, client, limit=limit,
                                           prompt_version=result.protocol.get("prompt_version"))
    except LLMProviderError as exc:
        return _fallback_or_fail(result, bundle, fallback_enabled, exc.kind, exc.message,
                                 attempts=getattr(exc, "attempts", 1))

    result.llm_calls = llm_calls
    filtering = result.protocol["reference_filtering"] if method is GenerationMethod.DIRECT_LLM else True
    validated = _validate_all(result, llm_artifacts, filtering)
    if method is GenerationMethod.DIRECT_LLM and not any(
            getattr(a.validation, "execution_ready", False) for a in validated):
        # H6-02 / #46: modelin hiçbir çıktısı yürütmeye uygun değil -> "geçersiz model çıktısı" sınıfı;
        # H6-01 fallback politikası uygulanır (kapalıysa üretim başarısızdır, yanıltıcı başarı yok).
        return _fallback_or_fail(result, bundle, fallback_enabled, "invalid_output",
                                 f"{len(validated)} LLM çıktısının hiçbiri geçerli Pytest kodu değil.", attempts=0)

    if method is GenerationMethod.HYBRID:
        validated = _apply_hybrid_policy(validated, bundle, result)
        result.method_used = GenerationMethod.HYBRID
    else:
        result.method_used = GenerationMethod.DIRECT_LLM
    result.artifacts = validated
    return result


def _load_validated_bundle() -> tuple[ControlledBundle, dict]:
    """H6-02 / #46: endpoint/AST özeti ve bağımsız referans girdilerini doğrulayıp paketi yükler.

    Gerçek AST (#76) hazır olana kadar özet kontrollü fixture'dan gelir; kaynağı (``source_kind``)
    sonuçta taşınır, elle hazırlanmış özet gerçek AST çıktısı gibi raporlanmaz."""
    from agent.test_generation.rule_based.loaders import InputError, read_json

    try:
        raw = read_json(PATHS["endpoints"])
    except InputError:
        raw = None
    report = validate_endpoint_summary(raw)
    if not report.ok:
        raise GenerationInputError(report.status, "Endpoint/AST özeti kullanılamaz.", report.issues)
    try:
        bundle = load_controlled_bundle()
    except InputError as exc:
        issues = [str(getattr(d, "message", d)) for d in exc.diagnostics][:20]
        raise GenerationInputError("REFERENCE_INVALID", "Bağımsız referans/senaryo verisi geçersiz.",
                                   issues) from None
    if not bundle.rb_cases and not bundle.llm_cases:
        raise GenerationInputError("REFERENCE_INVALID", "Referans gereksinim/senaryo kümesi boş.")
    return bundle, {"endpoint_summary": report.as_metadata(), "scenario_count": len(bundle.rb_cases)}


def _fallback_or_fail(result, bundle, fallback_enabled, kind, message, *, attempts: int = 1) -> GenerationServiceResult:
    """LLM kullanılamadığında kural tabanlı fallback uygular veya hatayı sonuca yazar.

    ``attempts``: sağlayıcı çağrı hatasından önce yapılan deneme sayısı (H8-03 yeniden deneme). 0 = sağlayıcı çağrı
    hatası yok (sağlayıcı yapılandırılmamış veya çağrılar başarılı ama çıktı geçersiz)."""
    message = redact(message)
    result.error_kind = kind
    result.llm_error_attempts = attempts
    # Ham sağlayıcı mesajı loga yazılmaz (maskelenmiş hâli yalnızca kayıtta, API'de değil); kategori ve karar yeterli.
    log_event(logger, logging.WARNING, "llm.error", "LLM yolu kullanılamadı.",
              provider=result.provider_used or None, model=result.model_used or None,
              category=llm_error_category(kind), error_kind=kind, attempts=attempts,
              decision="fallback_rule_based" if fallback_enabled else "fail")
    if attempts > 1:
        result.diagnostics.append(f"LLM çağrısı {attempts} denemeden sonra başarısız oldu ({kind}).")
    if not fallback_enabled:
        result.diagnostics.append(f"LLM kullanılamadı ({kind}) ve fallback kapalı: {message}")
        result.method_used = result.method_requested
        result.artifacts = []
        result.fallback_reason = f"{kind}: {message}"
        return result
    result.fallback_applied = True
    result.fallback_reason = f"{kind}: {message}"
    result.method_used = GenerationMethod.RULE_BASED
    result.artifacts = _validate_all(result, _rule_based_traced(bundle, result))
    log_event(logger, logging.WARNING, "generation.fallback_applied", "Kontrollü fallback: kural tabanlı üretim.",
              method_requested=result.method_requested.value, method_used=result.method_used.value,
              reason_category=llm_error_category(kind), error_kind=kind, generated_count=len(result.artifacts))
    return result


def _rule_based_traced(bundle, result) -> list[GeneratedArtifact]:
    """Kural tabanlı üretim + üretilmeyen planlı vakaların tanısı (F-029: planlanan vaka sessizce düşmesin)."""
    missing: list[dict] = []
    artifacts = run_rule_based(bundle, missing)
    for m in missing:
        result.diagnostics.append(f"Kural tabanlı: {m['scenario_id']} üretilmedi ({', '.join(m['codes']) or m['status']})"
                                  + (f": {m['detail']}" if m["detail"] else ""))
    return artifacts


#: Yürütmeye alınan doğrulama sonuçları (DB'de VALID; ``core.test_execution.eligible_tests`` ile aynı küme).
_EXECUTABLE_OUTCOMES = {"VALID", "REPAIRED"}


def _outcome(a) -> str | None:
    out = getattr(a.validation, "outcome", None)
    return getattr(out, "value", out)


def _apply_hybrid_policy(llm_artifacts, bundle, result) -> list[GeneratedArtifact]:
    """Hibrit politika: YÜRÜTMEYE UYGUN OLMAYAN LLM testini aynı senaryonun kural tabanlı testiyle değiştir.

    H7-05 (H703-D08): önceki ölçüt ``execution_ready`` idi. UNVERIFIABLE sonuç ``execution_ready=True`` taşıdığı
    halde yürütmeye alınmaz (yalnızca VALID/REPAIRED alınır), bu yüzden hibrit kapsam sessizce düşüyordu. Şimdi
    ölçüt yürütme uygunluğudur: INVALID ve UNVERIFIABLE LLM adayı, eşdeğer kural tabanlı test varsa onunla
    değiştirilir. Özgün adayın doğrulama sonucu ve kod özeti ``hybrid_replaced`` ile saklanır; aday yürütülmez,
    geçerli sayılmaz ve ek onarım denemesi yapılmaz. Eşdeğer yoksa aday (yürütülmeyecek biçimde) korunur."""
    import hashlib
    rb_by_req: dict[str, GeneratedArtifact] = {}
    for a in run_rule_based(bundle):
        rb_by_req.setdefault(a.requirement_code, a)
    final: list[GeneratedArtifact] = []
    substituted = 0
    for a in llm_artifacts:
        ok = _outcome(a) in _EXECUTABLE_OUTCOMES
        if not ok and a.requirement_code in rb_by_req:
            rb = _validate_all(result, [rb_by_req[a.requirement_code]])[0]
            rb.hybrid_replaced = {"engine": "LLM", "validation_outcome": _outcome(a),
                                  "code_sha256": hashlib.sha256((a.source_code or "").encode("utf-8")).hexdigest(),
                                  "reason": "LLM adayı yürütmeye uygun değildi (VALID/REPAIRED değil)"}
            final.append(rb)
            substituted += 1
        else:
            final.append(a)
    if substituted:
        result.diagnostics.append(f"Hibrit: {substituted} geçersiz LLM testi kural tabanlıyla değiştirildi.")
    return final

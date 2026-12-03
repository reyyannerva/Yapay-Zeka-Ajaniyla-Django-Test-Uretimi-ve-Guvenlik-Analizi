"""Analiz sonuçlarının arayüze güvenli sunumu — H7-01 / Issue #52.

Bu modül yeni bir analiz yapmaz; H6-07 AST motorunun ve H6-01 üretim servisinin **zaten kaydettiği**
çıktıları (``AnalysisRun.ast_results``, ``Endpoint`` satırları, ``processing_metadata["generation"]``)
frontend'in kullanabileceği sabit, sır içermeyen bir yapıya dönüştürür.

İlkeler:

* Bilinmeyen değer bilinmeyen kalır: AST'de ``permission_classes`` veya ``authentication.classes`` ``None``
  ise ``None`` döner (boş liste = "izin sınıfı yok" ile karıştırılmaz; ``Endpoint`` satırındaki ``[]``
  kullanılmaz).
* Ham sağlayıcı hata metni (``fallback_reason``) dönmez; yalnızca sınıflandırılmış kod ve
  ``core.generation.failures`` kataloğundaki güvenli mesaj döner.
* AST ayar gözlemleri doğrulanmış güvenlik açığı değildir; ``verified_vulnerability`` olduğu gibi aktarılır.
"""
from __future__ import annotations

from django.conf import settings

from ..generation import policy
from ..generation.failures import FAILURE_MESSAGES, llm_error_code

_PROVIDER_LABELS = {"GROQ": "Groq", "GEMINI": "Gemini", "OLLAMA": "Ollama"}
_AUTH_KEYS = ("classes", "classes_source", "evidence", "required_safe", "required_unsafe")
_AUTHZ_KEYS = ("permission_classes", "source", "evidence", "object_level", "staff_only", "django_permissions")
_VIEW_KEYS = ("name", "module", "type", "kind", "file", "line")


def _pick(src: dict | None, keys) -> dict:
    src = src if isinstance(src, dict) else {}
    return {k: src.get(k) for k in keys}


def _provider(value) -> str | None:
    value = (value or "").upper()
    return value if value in _PROVIDER_LABELS else None


# ------------------------------------------------------------------------------------------ üretim özeti
def generation_summary(run) -> dict | None:
    """``processing_metadata["generation"]`` → güvenli özet; görev henüz üretim aşamasına gelmediyse ``None``."""
    gen = (run.processing_metadata or {}).get("generation")
    if not isinstance(gen, dict):
        return None
    kind = gen.get("error_kind") or ""
    code = llm_error_code(kind) if kind else ""
    inputs = gen.get("inputs") if isinstance(gen.get("inputs"), dict) else {}
    reference = inputs.get("reference") if isinstance(inputs.get("reference"), dict) else {}
    skipped = [{"scenario_id": e.get("scenario_id"), "code": e.get("code")}
               for e in reference.get("entries", []) if isinstance(e, dict) and e.get("status") == "SKIPPED"]
    ast = inputs.get("ast") if isinstance(inputs.get("ast"), dict) else {}
    method_used = gen.get("method_used") or None
    # Servis sağlayıcıyı çağrıdan ÖNCE kaydeder; "kullanılan" yalnızca LLM yolu hatasız tamamlandıysa gösterilir
    # (fallback veya başarısız çağrı, başarılı LLM üretimi gibi sunulmaz).
    llm_succeeded = method_used in ("DIRECT_LLM", "HYBRID") and not kind and not gen.get("fallback_applied")
    return {
        "method_requested": gen.get("method_requested") or run.method,
        "method_used": method_used,
        "provider_requested": run.llm_provider,
        "model_requested": run.llm_model,
        "provider_used": _provider(gen.get("provider_used")) if llm_succeeded else None,
        "model_used": (gen.get("model_used") or None) if llm_succeeded else None,
        "fallback_applied": bool(gen.get("fallback_applied")),
        # LLM yolunun hata sınıfı (fallback uygulanmış veya uygulanmamış olabilir); boşsa LLM hatasız/kullanılmadı.
        "llm_error_code": code,
        "llm_error_message": FAILURE_MESSAGES.get(code, "") if code else "",
        "generated_count": int(gen.get("generated_count") or 0),
        "scenario_count": inputs.get("scenario_count"),
        "input_source": inputs.get("input_source") or None,
        "skipped_scenarios": skipped,
        "ast": {k: ast.get(k) for k in ("status", "endpoints", "operations", "unresolved", "excluded")} if ast
        else None,
    }


# ------------------------------------------------------------------------------------------ AST sunumu
def ast_view(run) -> dict:
    """Kaydedilmiş AST raporunun arayüz görünümü. Analiz henüz çalışmadıysa ``available=False``."""
    report = run.ast_results if isinstance(run.ast_results, dict) else {}
    if not report:
        return {"available": False, "status": None, "analyzer": None, "root_urlconf": None, "stats": None,
                "error_code": None, "operations": [], "settings_findings": [], "unresolved": [],
                "excluded_count": 0}
    rows = {(e.path, e.http_method): e for e in run.endpoints.all()}
    operations = []
    for ep in report.get("endpoints") or []:
        if not isinstance(ep, dict):
            continue
        for method, op in (ep.get("operations") or {}).items():
            op = op if isinstance(op, dict) else {}
            row = rows.get((str(ep.get("path", ""))[:500], method))
            operations.append({
                "endpoint": row.pk if row else None,
                "endpoint_id": ep.get("endpoint_id"),
                "path": ep.get("path"),
                "http_method": method,
                "url_name": ep.get("url_name"),
                "view": _pick(ep.get("view"), _VIEW_KEYS),
                "route_source": _pick(ep.get("route_source"), ("file", "line")),
                "action": op.get("action"),
                "authentication": _pick(op.get("authentication"), _AUTH_KEYS),
                "authorization": _pick(op.get("authorization"), _AUTHZ_KEYS),
                "csrf_exempt": op.get("csrf_exempt"),
                "uncertainties": sorted({*(ep.get("uncertainties") or []), *(op.get("uncertainties") or [])}),
                "is_supported": row.is_supported if row else None,
                "unsupported_reason": row.unsupported_reason if row else None,
            })
    settings_findings = [{
        "rule": f.get("rule"), "setting": f.get("setting"), "observed": f.get("observed"),
        "context": f.get("context"),
        "file": (f.get("evidence") or {}).get("file"), "line": (f.get("evidence") or {}).get("line"),
        # AST gözlemi doğrulanmış açık değildir (H6-07); değer olduğu gibi aktarılır.
        "verified_vulnerability": bool(f.get("verified_vulnerability")),
    } for f in ((report.get("settings") or {}).get("findings") or []) if isinstance(f, dict)]
    unresolved = [_pick(u, ("kind", "reason", "file", "line")) for u in report.get("unresolved") or []
                  if isinstance(u, dict)]
    error = report.get("error") if isinstance(report.get("error"), dict) else {}
    return {
        "available": True,
        "status": report.get("status"),
        "analyzer": _pick(report.get("analyzer"), ("name", "version", "mode")),
        "root_urlconf": report.get("root_urlconf"),
        "stats": report.get("stats") if isinstance(report.get("stats"), dict) else None,
        "error_code": error.get("code"),
        "operations": operations,
        "settings_findings": settings_findings,
        "unresolved": unresolved,
        "excluded_count": len(report.get("summary_excluded") or []),
    }


# ------------------------------------------------------------------------------------------ seçenekler
def generation_options() -> dict:
    """Arayüzün yöntem/sağlayıcı/model seçimi için sunucu izin listesi. Anahtar veya adres dönmez.

    ``configured`` yalnızca sunucuda yapılandırma bulunduğunu söyler; sağlayıcının gerçekten erişilebilir
    olduğunu garanti etmez (erişim ancak görev sırasında anlaşılır, gerekirse fallback uygulanır)."""
    providers = []
    for name in policy.PROVIDERS:
        cfg = (getattr(settings, "LLM_PROVIDERS", {}) or {}).get(name.lower(), {})
        models = policy.allowed_models(name)
        default = policy.strip_prefix(name, (cfg.get("model") or "").strip())
        providers.append({"provider": name, "label": _PROVIDER_LABELS[name], "models": models,
                          "default_model": default if default in models else (models[0] if models else None),
                          "configured": policy.provider_ready(name)})
    default_provider = _provider(getattr(settings, "LLM_DEFAULT_PROVIDER", "")) or "GROQ"
    return {"methods": list(policy.METHODS), "default_method": "RULE_BASED",
            "default_provider": default_provider, "providers": providers}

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
    protocol = gen.get("protocol") if isinstance(gen.get("protocol"), dict) else {}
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
        "reference_coverage": _reference_coverage(reference.get("coverage")),
        "ast": {k: ast.get(k) for k in ("status", "endpoints", "operations", "unresolved", "excluded")} if ast
        else None,
        # H8-06 / #63 (H7-04 G-05, İST-13): tekrar deney için yöntem protokolü (istem sürümü, güvenlik politikası)
        # ve LLM çağrılarında gerçekten kullanılan ayarlar (farklı değer kümeleri; kural tabanlıda boş).
        "protocol": {k: protocol.get(k) for k in _PROTOCOL_KEYS} if protocol else None,
        "llm_settings": _distinct_llm_settings(gen.get("llm_calls")),
        # H10-03 / G-18 (İST-13): analizi üreten uygulama sürümü; bu alandan önceki kayıtlarda null.
        "app_version": _app_version(gen.get("app")),
    }


def _reference_coverage(raw) -> dict | None:
    """H10-07: referansta kuralı olmayan AST işlemleri; bu alandan önceki kayıtlarda ``None``."""
    if not isinstance(raw, dict) or not isinstance(raw.get("operations"), int):
        return None
    uncovered = [{k: str(u.get(k) or "") for k in ("endpoint_id", "path", "method", "action")}
                 for u in raw.get("uncovered", []) if isinstance(u, dict)]
    return {"operations": raw["operations"], "covered": int(raw.get("covered") or 0), "uncovered": uncovered,
            "unmatched_rules": int(raw.get("unmatched_rules") or 0)}


def _app_version(raw) -> dict | None:
    if not isinstance(raw, dict) or not raw.get("version"):
        return None
    return {"version": str(raw["version"]), "commit": str(raw["commit"]) if raw.get("commit") else None}


_PROTOCOL_KEYS = ("protocol_version", "prompt_version", "llm_attribution", "reference_filtering", "security_policy")
_LLM_SETTING_KEYS = ("prompt_version", "temperature", "max_tokens")


def _distinct_llm_settings(calls) -> list[dict]:
    seen: list[dict] = []
    for call in calls if isinstance(calls, list) else []:
        raw = call.get("settings") if isinstance(call, dict) else None
        if isinstance(raw, dict):
            item = {k: raw.get(k) for k in _LLM_SETTING_KEYS}
            if item not in seen:
                seen.append(item)
    return seen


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


# ------------------------------------------------------------------------------------------ H7-02 / #53
_EXEC_SAFE_KEYS = ("attempt", "state", "phase", "eligible", "collected", "outcome", "queued_at", "started_at",
                   "finished_at", "reason", "timed_out", "oom_killed", "output_truncated", "wall_ms", "results",
                   "integrity")
_EVIDENCE_KEYS = ("executor", "user", "network_mode", "privileged", "readonly_rootfs", "cap_drop", "cap_add",
                  "security_opt", "pid_mode", "ipc_mode", "pids_limit", "memory_bytes", "memory_swap_bytes",
                  "nano_cpus", "tmpfs", "mounts", "docker_socket_mounted", "container_removed", "available")


def execution_summary(run) -> dict | None:
    """Canlı yürütme durumu + gerçek sürelerden ETA (belirsizse ``None``). Yürütme hiç istenmediyse ``None``."""
    from django.utils import timezone

    from ..models import TestExecution
    from ..sandbox.eta import estimate_remaining_seconds

    meta = (run.processing_metadata or {}).get("execution")
    if not isinstance(meta, dict) or not meta:
        return None
    out = {k: meta.get(k) for k in _EXEC_SAFE_KEYS}
    attempt = meta.get("attempt")
    out["counts"] = None
    out["eta_seconds"] = None
    out["percent"] = None
    if attempt:
        rows = list(TestExecution.objects.filter(generated_test__analysis_run=run, attempt_number=attempt)
                    .values("status", "duration_ms", "started_at"))
        counts: dict[str, int] = {}
        for r in rows:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        out["counts"] = dict(sorted(counts.items()))
        total = len(rows)
        done = sum(v for k, v in counts.items() if k in TestExecution.TERMINAL_STATUSES)
        out["percent"] = round(100 * done / total, 2) if total else None
        if run.status == "EXECUTING" and meta.get("state") == "RUNNING":
            durations = [r["duration_ms"] for r in rows if r["status"] in ("PASS", "FAIL", "ERROR", "SKIPPED", "TIMEOUT")
                         and r["duration_ms"] is not None]
            running = [r["started_at"] for r in rows if r["status"] == "RUNNING" and r["started_at"]]
            elapsed = int((timezone.now() - running[0]).total_seconds() * 1000) if running else 0
            try:
                out["eta_seconds"] = estimate_remaining_seconds(durations, total - done, running_elapsed_ms=elapsed)
            except Exception as exc:  # noqa: BLE001 — H8-04 / #61: ETA hatası detayı bozmaz, izlenir
                import logging

                from ..observability import log_event
                log_event(logging.getLogger("core.progress"), logging.ERROR, "progress.eta_failed",
                          "Kalan süre tahmini hesaplanamadı; ETA belirsiz gösteriliyor.", analysis_run_id=run.pk,
                          exception_type=type(exc).__name__, exc_info=exc)
                out["eta_seconds"] = None
        elif run.status != "EXECUTING":
            out["eta_seconds"] = None
    if out.get("outcome") and out["outcome"] not in ("COMPLETED",):
        from ..test_execution import EXECUTION_FAILURE_MESSAGES
        out["message"] = EXECUTION_FAILURE_MESSAGES.get(out["outcome"])
    if meta.get("state") == "UNAVAILABLE":
        from ..test_execution import EXECUTION_FAILURE_MESSAGES
        out["message"] = EXECUTION_FAILURE_MESSAGES["SANDBOX_UNAVAILABLE"]
    ev = meta.get("evidence")
    out["isolation"] = {k: ev.get(k) for k in _EVIDENCE_KEYS} if isinstance(ev, dict) else None
    return out


def security_summary(run) -> dict | None:
    """Araç durumları + bulgu sayıları. Araç hatası "bulgu yok" olarak gösterilmez (``tools[*].status``)."""
    from django.db.models import Count

    from ..models import SecurityFinding

    sec = (run.processing_metadata or {}).get("security")
    qs = SecurityFinding.objects.filter(analysis_run=run)
    total = qs.count()
    if not isinstance(sec, dict) and not total:
        return None
    tools = {}
    for name, info in ((sec or {}).get("tools") or {}).items():
        if isinstance(info, dict):
            tools[name] = {k: info.get(k) for k in ("status", "findings", "files_scanned", "version", "exit_code",
                                                      "parse_errors", "reason") if k in info}
    by = lambda field: dict(sorted((r[field], r["n"]) for r in qs.values(field).annotate(n=Count("id"))))  # noqa: E731
    return {"tools": tools, "total": total, "by_classification": by("classification"), "by_severity": by("severity"),
            "by_source": by("source")}

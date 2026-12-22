"""H8-03 / #60 — konteyner içi salt okunur yoklamalar.

Bu dosya dağıtım ortamındaki worker/backend container'ında ``python manage.py shell`` girdisi olarak çalıştırılır
(``run.py`` stdin ile gönderir). Veritabanına YAZMAZ. Gizli değerleri (API anahtarı, parola) asla yazdırmaz:
yalnızca "yapılandırılmış mı" bilgisini ve sağlayıcının herkese açık model adlarını döndürür.

Ortam değişkeni ``H803_PROBE`` hangi yoklamanın çalışacağını seçer:

* ``env``            — sürümler, sağlayıcı yapılandırma durumu, izin listeleri, Celery işçi yanıtı
* ``provider_models`` — anahtarı olan sağlayıcının model listesinde yapılandırılmış model var mı (gerçek API çağrısı)
* ``run``            — ``H803_RUN_ID`` kaydının üretim metadata'sı, testleri, yürütmeleri ve LLM çağrıları
* ``secret_scan``    — anahtar ve kanarya değerleri veritabanı metin alanlarında var mı (yalnızca evet/hayır)

Çıktı tek satır: ``@@H803@@`` + JSON (Django 5.2 shell'in otomatik içe aktarma satırlarından ayırmak için).
"""
import json
import os
import platform


def _emit(payload):
    print("@@H803@@" + json.dumps(payload, ensure_ascii=False, default=str))


def probe_env():
    import django
    from django.conf import settings

    try:
        import litellm  # noqa: F401
        from importlib.metadata import version
        litellm_version = version("litellm")
    except Exception as exc:  # pragma: no cover - kanıt için
        litellm_version = f"YOK: {type(exc).__name__}"

    providers = {}
    for name, cfg in settings.LLM_PROVIDERS.items():
        need = cfg.get("requires")
        providers[name] = {
            "requires": need,
            "configured": bool(cfg.get(need)),
            "model": cfg.get("model"),
            "allowed_models": list(settings.LLM_ALLOWED_MODELS.get(name, [])),
        }
        if name == "ollama":
            providers[name]["base_url"] = cfg.get("base_url")  # servis adresi gizli değildir

    from config.celery import app

    try:
        replies = app.control.ping(timeout=5) or []
        workers = sorted(k for r in replies for k in r)
    except Exception as exc:
        workers = [f"HATA: {type(exc).__name__}"]

    _emit({
        "python": platform.python_version(),
        "django": django.get_version(),
        "litellm": litellm_version,
        "llm_default_provider": settings.LLM_DEFAULT_PROVIDER,
        "llm_request_timeout_s": settings.LLM_REQUEST_TIMEOUT,
        "prompt_version": settings.LLM_PROMPT_VERSION or "(ürün varsayılanı)",
        "providers": providers,
        "celery_broker_scheme": (settings.CELERY_BROKER_URL or "").split(":", 1)[0],
        "celery_workers": workers,
        "sandbox_enabled": bool(settings.SANDBOX.get("ENABLED")),
    })


def probe_provider_models():
    """Anahtarı tanımlı sağlayıcıların model listesini gerçek API'den okur; anahtar yalnızca başlıkta gider."""
    import urllib.error
    import urllib.request

    from django.conf import settings

    endpoints = {
        "groq": ("https://api.groq.com/openai/v1/models", "Authorization", "Bearer {key}", "data", "id"),
        "gemini": ("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000", "x-goog-api-key",
                   "{key}", "models", "name"),
    }
    out = {}
    for name, (url, header, tmpl, list_key, id_key) in endpoints.items():
        cfg = settings.LLM_PROVIDERS[name]
        key = cfg.get("api_key") or ""
        model = cfg.get("model")
        if not key:
            out[name] = {"configured": False, "model": model, "checked": False}
            continue
        # Groq Cloudflare arkasındadır; varsayılan "Python-urllib" istemci adı 403 (1010) ile engellenir.
        req = urllib.request.Request(url, headers={header: tmpl.format(key=key), "Accept": "application/json",
                                                   "User-Agent": "testkalkan-h8-03-probe/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                body = json.load(r)
            ids = sorted(str(m.get(id_key, "")).removeprefix("models/") for m in body.get(list_key, []))
            out[name] = {"configured": True, "model": model, "checked": True, "http_status": 200,
                         "model_available": model in ids, "available_count": len(ids),
                         "available_sample": [i for i in ids if any(t in i for t in ("flash", "gpt-oss", "llama"))][:25]}
        except urllib.error.HTTPError as exc:
            # Yanıt gövdesinden yalnızca sağlayıcının hata türü/kodu alınır (anahtar yankılanmaz).
            try:
                err = json.loads(exc.read() or b"{}").get("error") or {}
            except ValueError:
                err = {}
            err = err if isinstance(err, dict) else {}
            out[name] = {"configured": True, "model": model, "checked": True, "http_status": exc.code,
                         "model_available": None, "error_type": err.get("type") or err.get("status"),
                         "error_code": err.get("code")}
        except Exception as exc:
            out[name] = {"configured": True, "model": model, "checked": True, "error": type(exc).__name__}
    _emit(out)


def probe_run():
    from core.models import AnalysisRun, GeneratedTest, LlmCall, TestExecution

    run = AnalysisRun.objects.get(pk=int(os.environ["H803_RUN_ID"]))
    gen = (run.processing_metadata or {}).get("generation") or {}
    inputs = gen.get("inputs") if isinstance(gen.get("inputs"), dict) else {}
    ast = inputs.get("ast") if isinstance(inputs.get("ast"), dict) else {}
    tests = []
    for t in GeneratedTest.objects.filter(analysis_run=run).order_by("id"):
        meta = t.generation_metadata or {}
        val = meta.get("validation") or {}
        replaced = meta.get("hybrid_replaced") or None
        execs = list(TestExecution.objects.filter(generated_test=t).order_by("attempt_number")
                     .values_list("status", flat=True))
        tests.append({
            "id": t.pk,
            "engine": t.generation_method,
            "requirement_code": t.requirement_code,
            "http_method": meta.get("http_method"),
            "validation_status": t.validation_status,
            "first_pass_outcome": val.get("first_pass_outcome"),
            "outcome": val.get("outcome"),
            "repair_applied": bool(val.get("repair_applied")),
            "repair_count": t.repair_count,
            "has_original_source": bool(t.original_source_code),
            "hybrid_replaced": ({"engine": replaced.get("engine"), "validation_outcome": replaced.get("validation_outcome"),
                                 "reason": replaced.get("reason")} if replaced else None),
            "issue_types": sorted({str(i.get("type")) for i in (t.validation_errors or []) if isinstance(i, dict)}),
            "executions": execs,
        })
    calls = [{
        "provider": c.provider, "model": c.model, "purpose": c.purpose, "status": c.status,
        "prompt_tokens": c.prompt_tokens, "completion_tokens": c.completion_tokens, "latency_ms": c.latency_ms,
        "error_message": c.error_message or "", "generated_test": c.generated_test_id,
    } for c in LlmCall.objects.filter(analysis_run=run).order_by("id")]
    _emit({
        "run": {"id": run.pk, "status": run.status, "method": run.method, "llm_provider": run.llm_provider,
                "llm_model": run.llm_model, "fallback_enabled": run.fallback_enabled,
                "celery_task_id": run.celery_task_id, "error_code": run.error_code},
        "generation": {
            "method_requested": gen.get("method_requested"), "method_used": gen.get("method_used"),
            "provider_used": gen.get("provider_used"), "model_used": gen.get("model_used"),
            "fallback_applied": bool(gen.get("fallback_applied")), "fallback_reason": gen.get("fallback_reason"),
            "error_kind": gen.get("error_kind"), "generated_count": gen.get("generated_count"),
            "protocol": gen.get("protocol"), "input_source": inputs.get("input_source"),
            "ast": {k: ast.get(k) for k in ("status", "endpoints", "operations", "methods")} if ast else None,
            "diagnostics": (gen.get("diagnostics") or [])[:20],
            "llm_error_attempts": gen.get("llm_error_attempts"),
            "llm_call_retries": sum(int(x.get("retries") or 0) for x in (gen.get("llm_calls") or [])
                                    if isinstance(x, dict)),
        },
        "failure": (run.processing_metadata or {}).get("failure"),
        "tests": tests,
        "llm_calls": calls,
    })


def probe_secret_scan():
    """Sağlayıcı anahtarlarını (settings'ten) ve kanarya değerini veritabanının metin alanlarında arar.

    Yalnızca hangi değerin hangi tabloda BULUNDUĞUNU döndürür; değerin kendisi yazdırılmaz."""
    from django.conf import settings

    from core.models import AnalysisRun, GeneratedTest, LlmCall

    needles = {f"{name.upper()}_API_KEY": cfg.get("api_key") for name, cfg in settings.LLM_PROVIDERS.items()
               if cfg.get("api_key")}
    if os.environ.get("H803_CANARY"):
        needles["H803_CANARY"] = os.environ["H803_CANARY"]
    sources = {
        "analysis_runs": AnalysisRun.objects.values_list("processing_metadata", "error_message", "ast_results"),
        "llm_calls": LlmCall.objects.values_list("error_message", "model"),
        "generated_tests": GeneratedTest.objects.values_list("source_code", "original_source_code",
                                                             "validation_errors", "generation_metadata"),
    }
    found = {}
    for table, rows in sources.items():
        hits = set()
        for row in rows.iterator():
            text = json.dumps(row, ensure_ascii=False, default=str)
            hits.update(k for k, v in needles.items() if v and v in text)
        found[table] = sorted(hits)
    _emit(found)


{"env": probe_env, "provider_models": probe_provider_models, "run": probe_run,
 "secret_scan": probe_secret_scan}[os.environ["H803_PROBE"]]()

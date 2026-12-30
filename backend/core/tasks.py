"""AI test üretimi Celery görevi + kalıcılık — H6-01 / Issue #45.

Akış: QUEUED → ANALYZING → GENERATING → GENERATED (hata: → FAILED). Üretim ``core.generation.service``
ile yapılır; üretilen testler ``GeneratedTest`` satırlarına yazılır. Görev idempotenttir: terminal
durumdaki çalıştırma atlanır, kayıtlar doğal anahtarla (run, modül, ad) güncellenir/çoğaltılmaz.
Gerçek test YÜRÜTMESİ bu kapsamda yoktur: üretim bitince durum ``GENERATED``'dir, asla ``COMPLETED``
veya ``EXECUTING`` değildir. Hata sınıflandırması ve güvenli hata kayıtları H6-02 / #46 kapsamındadır.
"""
from __future__ import annotations

import hashlib
import logging
import time

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.db import transaction
from django.utils import timezone

from django.conf import settings

from .generation.contracts import GenerationEngine, GenerationMethod
from .api.errors import current_request_id
from .generation.failures import failure_message, llm_error_code
from .generation.inputs import GenerationInputError
from .generation.service import generate_tests
from .models import AnalysisRun, GeneratedTest, LlmCall
from .models.analysis import LlmProvider
from .observability import log_event
from .security.redaction import redact, redact_data

logger = logging.getLogger(__name__)


def app_version() -> dict:
    """H10-03 / G-18 (İST-13): analizi üreten uygulama sürümü ve commit'i (imaj derleme argümanlarından).

    Commit verilmemişse ``None`` yazılır; değer tahmin edilmez (ör. çalışma anında ``git`` çağrılmaz)."""
    version = str(getattr(settings, "APP_VERSION", "") or "").strip() or "dev"
    commit = str(getattr(settings, "APP_COMMIT", "") or "").strip() or None
    return {"version": version[:64], "commit": commit[:64] if commit else None}


def _map_validation(vr):
    """#48 ValidationResult -> (validation_status, errors, repair_count, repaired_code|None)."""
    if vr is None:
        return GeneratedTest.ValidationStatus.PENDING, [], 0, None
    from agent.test_generation.validation.contracts import IssueType, ValidationOutcome

    if vr.outcome in (ValidationOutcome.VALID, ValidationOutcome.REPAIRED):
        status = GeneratedTest.ValidationStatus.VALID
    elif vr.outcome == ValidationOutcome.UNVERIFIABLE:
        # H6-03 / #47: statik olarak kesinleşemedi -> "geçerli" sayılMAZ (ayrı durum).
        status = GeneratedTest.ValidationStatus.UNVERIFIABLE
    elif any(i.type in (IssueType.REFERENCE_MISMATCH, IssueType.SECURITY_POLICY) for i in vr.issues):
        status = GeneratedTest.ValidationStatus.REJECTED_POLICY
    else:
        status = GeneratedTest.ValidationStatus.INVALID_SYNTAX
    errors = [i.as_dict() for i in vr.issues]
    repaired = vr.repaired_code if vr.repair_applied else None
    return status, errors, vr.repair_count, repaired


def _persist_artifacts(run: AnalysisRun, result, endpoint_ids: dict | None = None,
                       endpoint_paths: dict | None = None) -> None:
    """Üretilen testleri (ve LLM çağrı kayıtlarını) kalıcılaştırır (H6-01 + H6-03).

    Düzeltme uygulandığında ilk üretim kodu ``original_source_code``'ta saklanır (ilk ↔ düzeltilmiş
    ayrımı). Doğal anahtar ``(run, modül, ad)`` ile idempotenttir. LLM çağrıları ``LlmCall`` satırlarına
    yazılır (sır/istem saklanmaz)."""
    tests_by_req: dict[str, GeneratedTest] = {}
    for a in result.artifacts:
        status, errors, repair_count, repaired = _map_validation(a.validation)
        source = repaired or a.source_code
        original = a.source_code if repaired else ""  # düzeltme varsa ilk üretim ayrı saklanır
        sha = hashlib.sha256(source.encode("utf-8")).hexdigest()
        engine_method = (GeneratedTest.GenerationMethod.LLM if a.engine is GenerationEngine.LLM
                         else GeneratedTest.GenerationMethod.RULE_BASED)
        endpoint_pk = (endpoint_ids or {}).get(((endpoint_paths or {}).get(a.endpoint_id), a.http_method))
        gt, _ = GeneratedTest.objects.update_or_create(
            analysis_run=run, test_module=a.test_module, test_name=a.test_name,
            defaults=dict(
                endpoint_id=endpoint_pk,
                generation_method=engine_method,
                requirement_code=a.requirement_code or "",
                role=a.role or "",
                expected_status=a.expected_status,
                is_security_test=a.is_security_test,
                source_code=source,
                original_source_code=original,
                code_sha256=sha,
                validation_status=status,
                validation_errors=errors,
                repair_count=repair_count,
                generation_metadata={
                    "http_method": a.http_method,
                    "engine": a.engine.value,
                    "endpoint_id": a.endpoint_id,
                    "validation": a.validation.to_metadata() if a.validation is not None else None,
                    **({"hybrid_replaced": a.hybrid_replaced} if getattr(a, "hybrid_replaced", None) else {}),
                    **({"scaffold_rendered": True} if getattr(a, "scaffold_rendered", False) else {}),
                    **({"actor_relation": a.actor_relation} if getattr(a, "actor_relation", None) else {}),
                },
            ),
        )
        if a.requirement_code:
            tests_by_req.setdefault(a.requirement_code, gt)
    _persist_llm_calls(run, result, tests_by_req)


_LLM_ERROR_STATUS = {"quota": "QUOTA_EXCEEDED", "rate_limit": "QUOTA_EXCEEDED", "timeout": "TIMEOUT"}


def _llm_error_status(kind: str) -> str:
    """LLMProviderError.kind -> LlmCall.Status (quota/rate_limit→QUOTA_EXCEEDED, timeout→TIMEOUT, else ERROR)."""
    return _LLM_ERROR_STATUS.get(kind, "ERROR")


def record_failed_llm_call(run: AnalysisRun, result) -> None:
    """LLM yolu hata verdiyse (fallback olsun olmasın) tek bir HATA ``LlmCall`` yazar.

    Çağrı durumu ve hata sınıfı saklanır; token/süre sağlayıcı dönmediğinden boş bırakılır (uydurulmaz)."""
    kind = getattr(result, "error_kind", "")
    provider = run.llm_provider
    if not kind or provider not in LlmProvider.values:
        return
    LlmCall.objects.create(
        analysis_run=run, generated_test=None, provider=provider,
        model=(run.llm_model or getattr(result, "model_used", None) or "bilinmiyor")[:100],
        purpose=LlmCall.Purpose.GENERATE, status=_llm_error_status(kind),
        error_message=(redact(getattr(result, "fallback_reason", "") or "")[:2000] or None),
    )


def _persist_llm_calls(run: AnalysisRun, result, tests_by_req: dict[str, GeneratedTest]) -> None:
    """LLM çağrılarını ``LlmCall`` satırlarına yazar (idempotent; token/gecikme; sır/istem yok).

    Başarılı üretim çağrıları SUCCESS olarak; LLM yolu hata verip fallback uygulandıysa ek bir HATA
    çağrısı (durum + hata sınıfı) olarak kaydedilir."""
    provider = run.llm_provider
    if provider not in LlmProvider.values:
        return
    LlmCall.objects.filter(analysis_run=run).delete()  # yeniden kalıcılaştırmada çoğaltma yok
    rows = []
    for call in getattr(result, "llm_calls", None) or []:
        pt, ct = call.get("prompt_tokens"), call.get("completion_tokens")
        if pt is None or ct is None:
            continue  # SUCCESS kaydı token gerektirir; eksikse metadata'da kalır (uydurma yapılmaz)
        rows.append(LlmCall(
            analysis_run=run,
            generated_test=tests_by_req.get(call.get("scenario_id")),
            provider=provider,
            model=(call.get("model") or "")[:100] or "bilinmiyor",
            purpose=LlmCall.Purpose.GENERATE,
            prompt_tokens=pt,
            completion_tokens=ct,
            latency_ms=call.get("latency_ms"),
            status=LlmCall.Status.SUCCESS,
        ))
    if rows:
        LlmCall.objects.bulk_create(rows)
    record_failed_llm_call(run, result)  # fallback uygulandıysa başarısız çağrıyı da kaydet


def mark_run_failed(run_id: int, error_code: str, message: str | None = None, *,
                    technical: str | None = None, metadata: dict | None = None) -> None:
    """Çalıştırmayı FAILED'e çeker (terminal durumdaysa dokunmaz).

    ``error_message`` API'de görünür: ``message`` verilmezse ``core.generation.failures`` kataloğundaki
    güvenli mesaj kullanılır; her durumda maskelenir. Ham teknik ayrıntı (``technical``) yalnızca API'de
    gösterilmeyen ``processing_metadata["failure"]`` alanına maskelenmiş ve kısaltılmış olarak yazılır."""
    with transaction.atomic():
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        if run.status in AnalysisRun.TERMINAL_STATUSES:
            return
        if run.status in (AnalysisRun.Status.EXECUTING, AnalysisRun.Status.SCANNING):
            # H7-02 / #53: bayat/yarım yürütmede açık (PENDING/RUNNING) test satırı bırakılmaz.
            from .test_execution import close_open_executions_for_failed_run
            close_open_executions_for_failed_run(run, error_code)
        run.status = AnalysisRun.Status.FAILED
        run.error_code = error_code
        run.error_message = redact(message or failure_message(error_code))[:2000]
        meta = dict(run.processing_metadata or {})
        failure = {"error_code": error_code, "request_id": current_request_id()}
        if technical:
            failure["technical"] = redact(technical)[:1000]
        meta["failure"] = failure
        if metadata:
            meta.update(redact_data(metadata))
        run.processing_metadata = meta
        # started_at'e dokunulmaz: NULL kalması çalıştırmanın işçi tarafından hiç işlenmediğini gösterir
        # (ör. QUEUE_ERROR). ANALYZING'den sonra hata olursa started_at zaten doludur.
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error_code", "error_message", "processing_metadata",
                                "finished_at", "updated_at"])


def _input_stage(code: str) -> str:
    """Girdi hatasının aşaması: endpoint çıkarımı, AST analizi veya bağımsız referans JSON doğrulaması."""
    if code == "AST_NO_ENDPOINTS":
        return "endpoint_extraction"
    if code.startswith("REFERENCE") or code == "FIXTURE_DATA_MISSING":
        return "reference_validation"
    return "ast_analysis"


def _ms_since(started: float) -> int:
    # H9-03: aşama süreleri ``perf_counter`` ile ölçülür; ``time.monotonic``'i sahteleyen testlerin saat
    # dizisini tüketmez (ürün zaman aşımı mantığı monotonic kullanmaya devam eder).
    return int((time.perf_counter() - started) * 1000)


def _generation_timings(result, generation_started: float, base: dict) -> dict:
    """H9-03 / #66: aşama süreleri (ms, monotonik saat). ``llm_ms`` başarılı çağrıların sağlayıcı gecikmeleri
    toplamıdır (yeniden deneme beklemeleri dahil değil); ``validation_ms`` statik doğrulama + teknik düzeltme."""
    return {**base, "generation_ms": _ms_since(generation_started),
            "llm_ms": sum(int(c.get("latency_ms") or 0) for c in (result.llm_calls or [])),
            "validation_ms": round(getattr(result, "validation_ms", 0) or 0)}


def _log_generation_result(run_id: int, result, started: float | None) -> None:
    """H8-04 / #61: üretim sonucu — istenen/kullanılan yöntem, sağlayıcı/model, süre, fallback nedeni (kategori),
    LLM çağrı/yeniden deneme sayıları ve doğrulama/teknik düzeltme sonuçları. İstem, kod ve ham sağlayıcı mesajı
    yazılmaz; ``fallback_reason`` metni yerine yalnızca hata kategorisi (``error_kind``) loglanır."""
    calls = list(result.llm_calls or [])
    outcomes: dict[str, int] = {}
    repaired = 0
    for a in result.artifacts:
        vr = getattr(a, "validation", None)
        out = getattr(getattr(vr, "outcome", None), "value", None) or "PENDING"
        outcomes[out] = outcomes.get(out, 0) + 1
        repaired += 1 if getattr(vr, "repair_applied", False) else 0
    fields = dict(
        method_requested=result.method_requested.value, method_used=result.method_used.value,
        provider=result.provider_used or None, model=result.model_used or None,
        duration_ms=int((time.monotonic() - started) * 1000) if started else None,
        validation_ms=round(getattr(result, "validation_ms", 0) or 0),
        generated_count=len(result.artifacts), validation=dict(sorted(outcomes.items())), repaired_count=repaired,
        llm_calls=len(calls), llm_retries=sum(int(c.get("retries") or 0) for c in calls),
        fallback_applied=result.fallback_applied, error_kind=result.error_kind,
        llm_error_attempts=result.llm_error_attempts or None,
        hybrid_replaced=sum(1 for a in result.artifacts if getattr(a, "hybrid_replaced", None)),
    )
    if result.failed:
        log_event(logger, logging.ERROR, "generation.failed",
                  "LLM yolu başarısız ve fallback kapalı; üretim başarısız.", analysis_run_id=run_id,
                  error_code=llm_error_code(result.error_kind), **fields)
    elif not result.artifacts:
        log_event(logger, logging.WARNING, "generation.empty", "Üretim test çıkarmadı.", analysis_run_id=run_id,
                  **fields)
    else:
        log_event(logger, logging.INFO, "generation.completed", "Test üretimi tamamlandı.", analysis_run_id=run_id,
                  **fields)


# H6-02 / #46: sonuç PostgreSQL'deki AnalysisRun kaydında tutulur; Celery sonuç backend'i kullanılmaz.
# ignore_result=True, yayınlama sırasında sonuç kanalına abonelik denemesini kaldırır: Redis kapalıyken
# API yanıtı ~19 sn yerine <1 sn'de 503 olur (gerçek Redis ile ölçüldü, bkz. docs/integration/h6-02).
@shared_task(bind=True, ignore_result=True)
def run_test_generation(self, analysis_run_id: int, *, limit: int | None = None) -> dict:
    """Bir AnalysisRun için test üretimini çalıştırır ve kalıcılaştırır.

    Hata yönetimi (H6-02 / #46): girdi hatası (AST/referans), LLM yolunun fallback olmadan başarısız
    olması, boş üretim ve zaman aşımı **sınıflandırılmış** ``error_code`` ile ``FAILED`` olarak kaydedilir;
    hiçbiri ``GENERATED`` (yanıltıcı başarı) olarak işaretlenmez. Beklenmeyen hatalar da ``TASK_ERROR``
    ile kaydedilip Celery'ye yeniden yükseltilir (görev başarısız görünür)."""
    task_id = getattr(getattr(self, "request", None), "id", None)

    # 1) Terminal koruması + ANALYZING'e geçiş (idempotentlik).
    with transaction.atomic():
        try:
            run = AnalysisRun.objects.select_for_update().get(pk=analysis_run_id)
        except AnalysisRun.DoesNotExist:
            log_event(logger, logging.WARNING, "generation.run_missing", "AnalysisRun bulunamadı (silinmiş olabilir).",
                      analysis_run_id=analysis_run_id)
            return {"skipped": True, "status": None}
        if run.status in AnalysisRun.TERMINAL_STATUSES:
            log_event(logger, logging.INFO, "generation.skipped", "Terminal durumdaki analiz yeniden işlenmedi.",
                      analysis_run_id=analysis_run_id, status=run.status)
            return {"skipped": True, "status": run.status}
        if task_id and not run.celery_task_id:
            run.celery_task_id = task_id
        run.status = AnalysisRun.Status.ANALYZING
        if run.started_at is None:
            run.started_at = timezone.now()
        run.save(update_fields=["status", "started_at", "celery_task_id", "updated_at"])

    endpoint_ids: dict = {}
    endpoint_paths: dict = {}
    started = time.monotonic()
    ast_started = time.perf_counter()
    generation_started = None
    timings: dict[str, int] = {}
    try:
        method = GenerationMethod(run.method)
        bundle = inputs = None
        if getattr(settings, "GENERATION_INPUT_SOURCE", "ast") == "ast":
            # H6-07 / #76: ANALYZING aşamasında gerçek statik AST analizi (hedef kod import/çalıştırılmaz).
            from .generation.ast_input import prepare_ast_input
            try:
                bundle, inputs, endpoint_ids = prepare_ast_input(run)
            finally:
                timings["ast_ms"] = _ms_since(ast_started)
                scan_started = time.perf_counter()
                _static_security_scan(analysis_run_id)  # H7-02: üretim sonucundan bağımsız
                timings["static_scan_ms"] = _ms_since(scan_started)
            endpoint_paths = {ep.endpoint_id: ep.path for ep in bundle.summary.endpoints}
            log_event(logger, logging.INFO, "ast.analysis.completed", "Statik AST analizi ve referans doğrulaması tamam.",
                      analysis_run_id=analysis_run_id, endpoint_count=len(endpoint_paths),
                      scenario_count=len(getattr(bundle, "rb_cases", []) or []),
                      duration_ms=int((time.monotonic() - started) * 1000))
        generation_started = time.perf_counter()
        log_event(logger, logging.INFO, "generation.started", "Test üretimi başladı.", analysis_run_id=analysis_run_id,
                  method=run.method, llm_provider=run.llm_provider or None, llm_model=run.llm_model or None,
                  fallback_enabled=run.fallback_enabled)
        result = generate_tests(
            method=method,
            provider=run.llm_provider or None,
            model=run.llm_model or None,
            fallback_enabled=run.fallback_enabled,
            limit=limit,
            bundle=bundle,
            inputs=inputs,
        )
    except GenerationInputError as exc:
        # AST analizi / bağımsız referans JSON doğrulaması / endpoint çıkarımı hatası (kaynak kod yazılmaz).
        log_event(logger, logging.WARNING, "generation.input_invalid", "Üretim girdisi kullanılamaz.",
                  analysis_run_id=analysis_run_id, error_code=exc.code, issue_count=len(exc.issues or []),
                  stage=_input_stage(exc.code))
        mark_run_failed(analysis_run_id, exc.code, technical="; ".join(exc.issues) or exc.message)
        return {"status": AnalysisRun.Status.FAILED, "error_code": exc.code}
    except SoftTimeLimitExceeded:
        log_event(logger, logging.ERROR, "generation.timeout", "Üretim görevi zaman sınırını aştı.",
                  analysis_run_id=analysis_run_id, soft_time_limit_s=getattr(settings, "CELERY_TASK_SOFT_TIME_LIMIT", None),
                  duration_ms=int((time.monotonic() - started) * 1000))
        mark_run_failed(analysis_run_id, "TASK_TIMEOUT")
        return {"status": AnalysisRun.Status.FAILED, "error_code": "TASK_TIMEOUT"}
    except Exception as exc:  # noqa: BLE001 — her hata kontrollü FAILED'e yazılır
        log_event(logger, logging.ERROR, "generation.error", "Beklenmeyen üretim hatası.",
                  analysis_run_id=analysis_run_id, exception_type=type(exc).__name__,
                  stage="ast_reference" if generation_started is None else "generation", exc_info=exc)
        mark_run_failed(analysis_run_id, "TASK_ERROR", technical=f"{type(exc).__name__}: {exc}")
        raise

    summary = result.summary_metadata()
    summary["app"] = app_version()
    timings = _generation_timings(result, generation_started, timings)
    _log_generation_result(analysis_run_id, result, generation_started)
    if result.failed:
        code = llm_error_code(result.error_kind)
        try:  # başarısız LLM çağrısını (durum + hata sınıfı) kaydet; kayıt hatası FAILED akışını bozmasın
            with transaction.atomic():
                run = AnalysisRun.objects.select_for_update().get(pk=analysis_run_id)
                if run.status not in AnalysisRun.TERMINAL_STATUSES:
                    record_failed_llm_call(run, result)
        except Exception:  # noqa: BLE001
            log_event(logger, logging.ERROR, "generation.llm_call_record_failed",
                      "Başarısız LLM çağrısı kaydedilemedi.", analysis_run_id=analysis_run_id, exc_info=True)
        mark_run_failed(analysis_run_id, code, technical=result.fallback_reason,
                        metadata={"generation": summary, "timings": timings})
        return {"status": AnalysisRun.Status.FAILED, "error_code": code}
    if not result.artifacts:
        mark_run_failed(analysis_run_id, "GENERATION_EMPTY", metadata={"generation": summary, "timings": timings})
        return {"status": AnalysisRun.Status.FAILED, "error_code": "GENERATION_EMPTY"}

    try:
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=analysis_run_id)
            if run.status in AnalysisRun.TERMINAL_STATUSES:  # ör. bu arada iptal edildi
                return {"skipped": True, "status": run.status}
            run.status = AnalysisRun.Status.GENERATING
            run.save(update_fields=["status", "updated_at"])
            persist_started = time.perf_counter()
            _persist_artifacts(run, result, endpoint_ids, endpoint_paths)
            timings["persist_ms"] = _ms_since(persist_started)
            meta = dict(run.processing_metadata or {})
            meta["generation"] = redact_data(summary)
            meta["timings"] = timings
            run.processing_metadata = meta
            run.status = AnalysisRun.Status.GENERATED
            run.finished_at = timezone.now()
            run.save(update_fields=["status", "finished_at", "processing_metadata", "updated_at"])
    except Exception as exc:  # noqa: BLE001 — kalıcılık hatası: kayıt izlenebilir FAILED kalır
        log_event(logger, logging.ERROR, "generation.persist_failed", "Üretim sonuçları kaydedilemedi.",
                  analysis_run_id=analysis_run_id, exception_type=type(exc).__name__, exc_info=exc)
        mark_run_failed(analysis_run_id, "TASK_ERROR", technical=f"{type(exc).__name__}: {exc}")
        raise
    try:
        auto = maybe_start_execution(analysis_run_id)
    except Exception as exc:  # noqa: BLE001 — yürütme başlatılamaması üretim sonucunu bozmaz
        log_event(logger, logging.ERROR, "execution.start_failed", "Yürütme başlatılamadı.",
                  analysis_run_id=analysis_run_id, exception_type=type(exc).__name__, exc_info=exc)
        auto = "not_started:error"
    return {
        "status": AnalysisRun.Status.GENERATED,
        "execution": auto,
        "generated": len(result.artifacts),
        "method_used": result.method_used.value,
        "fallback_applied": result.fallback_applied,
    }


# ---------------------------------------------------------------------------------------------- H7-02 / #53

def _static_security_scan(run_id: int) -> None:
    """Bandit + Django checklist + AST erişim kanıtı. Hata üretim akışını etkilemez; araç durumu kaydedilir."""
    if not getattr(settings, "SECURITY_STATIC_SCAN", True):
        return
    from .security_analysis import static_scan
    try:
        static_scan(run_id)
    except Exception as exc:  # noqa: BLE001
        log_event(logger, logging.ERROR, "security.static_scan.error", "Statik güvenlik taraması teknik hatası.",
                  analysis_run_id=run_id, exception_type=type(exc).__name__, exc_info=exc)
        try:
            from .security_analysis import _store_security_meta
            _store_security_meta(run_id, tools={"static_scan": {"status": "TOOL_ERROR", "detail": type(exc).__name__}})
        except Exception:  # noqa: BLE001
            log_event(logger, logging.ERROR, "security.tool_status_record_failed", "Araç durumu kaydedilemedi.",
                      analysis_run_id=run_id, exc_info=True)


def maybe_start_execution(run_id: int) -> str:
    """Üretim bitince, sandbox etkinse ve ``SANDBOX.AUTO_EXECUTE`` açıksa yürütmeyi otomatik başlatır.

    Sandbox kapalıysa kayıt GENERATED kalır ve nedeni ``processing_metadata["execution"]``'a yazılır (sahte
    yürütme yok). Dönüş: ``"queued"``, ``"disabled"`` veya ``"not_started:<kod>"``."""
    from .test_execution import ExecutionNotAllowed, prepare_execution, revert_unqueued
    conf = getattr(settings, "SANDBOX", {}) or {}
    if not conf.get("ENABLED", False):
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=run_id)
            meta = dict(run.processing_metadata or {})
            meta["execution"] = {"state": "UNAVAILABLE", "reason": "SANDBOX_DISABLED"}
            run.processing_metadata = meta
            run.save(update_fields=["processing_metadata", "updated_at"])
        return "disabled"
    if not conf.get("AUTO_EXECUTE", True):
        return "manual"
    try:
        _, attempt = prepare_execution(run_id, sandbox_enabled=True)
    except ExecutionNotAllowed as exc:
        return f"not_started:{exc.code}"
    try:
        run_test_execution.delay(run_id, attempt)
    except Exception as exc:  # noqa: BLE001
        log_event(logger, logging.ERROR, "execution.enqueue_failed", "Yürütme görevi kuyruğa alınamadı.",
                  analysis_run_id=run_id, attempt=attempt, exception_type=type(exc).__name__)
        revert_unqueued(run_id, attempt)
        return "not_started:queue_unavailable"
    return "queued"


@shared_task(bind=True, ignore_result=True, acks_late=True)
def run_test_execution(self, analysis_run_id: int, attempt: int) -> dict:
    """Üretilmiş testleri Docker sandbox'ında yürütür (``core.test_execution.execute_run``).

    Görev idempotenttir: yalnızca ``EXECUTING`` + aynı deneme + ``QUEUED`` durumunda işi üstlenir."""
    from .test_execution import execute_run
    task_id = getattr(getattr(self, "request", None), "id", None)
    try:
        return execute_run(analysis_run_id, attempt, task_id=task_id)
    except SoftTimeLimitExceeded:
        from .test_execution import _fail
        return _fail(analysis_run_id, attempt, "EXECUTION_TIMEOUT")

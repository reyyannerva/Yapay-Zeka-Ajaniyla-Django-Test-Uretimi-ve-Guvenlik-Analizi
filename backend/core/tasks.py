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
from .security.redaction import redact, redact_data

logger = logging.getLogger(__name__)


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
    elif any(i.type == IssueType.REFERENCE_MISMATCH for i in vr.issues):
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
            logger.warning("Görev %s: AnalysisRun %s bulunamadı (silinmiş olabilir).", task_id, analysis_run_id)
            return {"skipped": True, "status": None}
        if run.status in AnalysisRun.TERMINAL_STATUSES:
            return {"skipped": True, "status": run.status}
        if task_id and not run.celery_task_id:
            run.celery_task_id = task_id
        run.status = AnalysisRun.Status.ANALYZING
        if run.started_at is None:
            run.started_at = timezone.now()
        run.save(update_fields=["status", "started_at", "celery_task_id", "updated_at"])

    endpoint_ids: dict = {}
    endpoint_paths: dict = {}
    try:
        method = GenerationMethod(run.method)
        bundle = inputs = None
        if getattr(settings, "GENERATION_INPUT_SOURCE", "ast") == "ast":
            # H6-07 / #76: ANALYZING aşamasında gerçek statik AST analizi (hedef kod import/çalıştırılmaz).
            from .generation.ast_input import prepare_ast_input
            bundle, inputs, endpoint_ids = prepare_ast_input(run)
            endpoint_paths = {ep.endpoint_id: ep.path for ep in bundle.summary.endpoints}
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
        logger.warning("AnalysisRun %s: üretim girdisi kullanılamaz (%s).", analysis_run_id, exc.code)
        mark_run_failed(analysis_run_id, exc.code, technical="; ".join(exc.issues) or exc.message)
        return {"status": AnalysisRun.Status.FAILED, "error_code": exc.code}
    except SoftTimeLimitExceeded:
        logger.warning("AnalysisRun %s: görev zaman sınırını aştı.", analysis_run_id)
        mark_run_failed(analysis_run_id, "TASK_TIMEOUT")
        return {"status": AnalysisRun.Status.FAILED, "error_code": "TASK_TIMEOUT"}
    except Exception as exc:  # noqa: BLE001 — her hata kontrollü FAILED'e yazılır
        logger.error("AnalysisRun %s: beklenmeyen üretim hatası (%s).", analysis_run_id, type(exc).__name__,
                     exc_info=exc)
        mark_run_failed(analysis_run_id, "TASK_ERROR", technical=f"{type(exc).__name__}: {exc}")
        raise

    summary = result.summary_metadata()
    if result.failed:
        code = llm_error_code(result.error_kind)
        logger.warning("AnalysisRun %s: LLM yolu başarısız (%s), fallback kapalı.", analysis_run_id, code)
        try:  # başarısız LLM çağrısını (durum + hata sınıfı) kaydet; kayıt hatası FAILED akışını bozmasın
            with transaction.atomic():
                run = AnalysisRun.objects.select_for_update().get(pk=analysis_run_id)
                if run.status not in AnalysisRun.TERMINAL_STATUSES:
                    record_failed_llm_call(run, result)
        except Exception:  # noqa: BLE001
            logger.exception("AnalysisRun %s: başarısız LLM çağrısı kaydedilemedi.", analysis_run_id)
        mark_run_failed(analysis_run_id, code, technical=result.fallback_reason, metadata={"generation": summary})
        return {"status": AnalysisRun.Status.FAILED, "error_code": code}
    if not result.artifacts:
        mark_run_failed(analysis_run_id, "GENERATION_EMPTY", metadata={"generation": summary})
        return {"status": AnalysisRun.Status.FAILED, "error_code": "GENERATION_EMPTY"}

    try:
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=analysis_run_id)
            if run.status in AnalysisRun.TERMINAL_STATUSES:  # ör. bu arada iptal edildi
                return {"skipped": True, "status": run.status}
            run.status = AnalysisRun.Status.GENERATING
            run.save(update_fields=["status", "updated_at"])
            _persist_artifacts(run, result, endpoint_ids, endpoint_paths)
            meta = dict(run.processing_metadata or {})
            meta["generation"] = redact_data(summary)
            run.processing_metadata = meta
            run.status = AnalysisRun.Status.GENERATED
            run.finished_at = timezone.now()
            run.save(update_fields=["status", "finished_at", "processing_metadata", "updated_at"])
    except Exception as exc:  # noqa: BLE001 — kalıcılık hatası: kayıt izlenebilir FAILED kalır
        logger.error("AnalysisRun %s: sonuçlar kaydedilemedi (%s).", analysis_run_id, type(exc).__name__,
                     exc_info=exc)
        mark_run_failed(analysis_run_id, "TASK_ERROR", technical=f"{type(exc).__name__}: {exc}")
        raise
    return {
        "status": AnalysisRun.Status.GENERATED,
        "generated": len(result.artifacts),
        "method_used": result.method_used.value,
        "fallback_applied": result.fallback_applied,
    }

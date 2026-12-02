"""AI test üretimi Celery görevi + kalıcılık — H6-01 / Issue #45.

Akış: QUEUED → ANALYZING → GENERATING → GENERATED (hata: → FAILED). Üretim ``core.generation.service``
ile yapılır; üretilen testler ``GeneratedTest`` satırlarına yazılır. Görev idempotenttir: terminal
durumdaki çalıştırma atlanır, kayıtlar doğal anahtarla (run, modül, ad) güncellenir/çoğaltılmaz.
Gerçek test YÜRÜTMESİ bu kapsamda yoktur: üretim bitince durum ``GENERATED``'dir, asla ``COMPLETED``
veya ``EXECUTING`` değildir.
"""
from __future__ import annotations

import hashlib

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from .generation.contracts import GenerationEngine, GenerationMethod
from .generation.providers import _sanitize
from .generation.service import generate_tests
from .models import AnalysisRun, GeneratedTest


def _map_validation(vr):
    """#48 ValidationResult -> (validation_status, errors, repair_count, repaired_code|None)."""
    if vr is None:
        return GeneratedTest.ValidationStatus.PENDING, [], 0, None
    from agent.test_generation.validation.contracts import IssueType, ValidationOutcome

    if vr.outcome in (ValidationOutcome.VALID, ValidationOutcome.REPAIRED, ValidationOutcome.UNVERIFIABLE):
        status = GeneratedTest.ValidationStatus.VALID
    elif any(i.type == IssueType.REFERENCE_MISMATCH for i in vr.issues):
        status = GeneratedTest.ValidationStatus.REJECTED_POLICY
    else:
        status = GeneratedTest.ValidationStatus.INVALID_SYNTAX
    errors = [i.as_dict() for i in vr.issues]
    repaired = vr.repaired_code if vr.repair_applied else None
    return status, errors, vr.repair_count, repaired


def _persist_artifacts(run: AnalysisRun, result) -> None:
    for a in result.artifacts:
        status, errors, repair_count, repaired = _map_validation(a.validation)
        source = repaired or a.source_code
        sha = hashlib.sha256(source.encode("utf-8")).hexdigest()
        engine_method = (GeneratedTest.GenerationMethod.LLM if a.engine is GenerationEngine.LLM
                         else GeneratedTest.GenerationMethod.RULE_BASED)
        GeneratedTest.objects.update_or_create(
            analysis_run=run, test_module=a.test_module, test_name=a.test_name,
            defaults=dict(
                generation_method=engine_method,
                requirement_code=a.requirement_code or "",
                role=a.role or "",
                expected_status=a.expected_status,
                is_security_test=a.is_security_test,
                source_code=source,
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


def mark_run_failed(run_id: int, error_code: str, message: str) -> None:
    with transaction.atomic():
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        if run.status in AnalysisRun.TERMINAL_STATUSES:
            return
        run.status = AnalysisRun.Status.FAILED
        run.error_code = error_code
        run.error_message = _sanitize(message)[:2000]
        # started_at'e dokunulmaz: NULL kalması çalıştırmanın işçi tarafından hiç işlenmediğini gösterir
        # (ör. QUEUE_ERROR). ANALYZING'den sonra hata olursa started_at zaten doludur.
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error_code", "error_message", "finished_at", "updated_at"])


@shared_task(bind=True)
def run_test_generation(self, analysis_run_id: int, *, limit: int | None = None) -> dict:
    """Bir AnalysisRun için test üretimini çalıştırır ve kalıcılaştırır."""
    task_id = getattr(getattr(self, "request", None), "id", None)

    # 1) Terminal koruması + ANALYZING'e geçiş (idempotentlik).
    with transaction.atomic():
        run = AnalysisRun.objects.select_for_update().get(pk=analysis_run_id)
        if run.status in AnalysisRun.TERMINAL_STATUSES:
            return {"skipped": True, "status": run.status}
        if task_id and not run.celery_task_id:
            run.celery_task_id = task_id
        run.status = AnalysisRun.Status.ANALYZING
        if run.started_at is None:
            run.started_at = timezone.now()
        run.save(update_fields=["status", "started_at", "celery_task_id", "updated_at"])

    try:
        method = GenerationMethod(run.method)
        result = generate_tests(
            method=method,
            provider=run.llm_provider or None,
            model=run.llm_model or None,
            fallback_enabled=run.fallback_enabled,
            limit=limit,
        )
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=analysis_run_id)
            run.status = AnalysisRun.Status.GENERATING
            run.save(update_fields=["status", "updated_at"])
            _persist_artifacts(run, result)
            meta = dict(run.processing_metadata or {})
            meta["generation"] = result.summary_metadata()
            run.processing_metadata = meta
            run.status = AnalysisRun.Status.GENERATED
            run.finished_at = timezone.now()
            run.save(update_fields=["status", "finished_at", "processing_metadata", "updated_at"])
        return {
            "status": AnalysisRun.Status.GENERATED,
            "generated": len(result.artifacts),
            "method_used": result.method_used.value,
            "fallback_applied": result.fallback_applied,
        }
    except Exception as exc:  # noqa: BLE001 — her hata kontrollü FAILED'e yazılır
        mark_run_failed(analysis_run_id, "TASK_ERROR", str(exc))
        raise

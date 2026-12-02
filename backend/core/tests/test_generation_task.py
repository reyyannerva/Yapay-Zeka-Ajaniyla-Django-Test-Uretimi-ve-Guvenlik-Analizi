"""Celery üretim görevi + kalıcılık testleri — H6-01 / Issue #45.

Görev ``.apply()`` ile eager (senkron) çalıştırılır; kural tabanlı yol gerçek generatör + kontrollü
fixture kullanır (ağ gerektirmez). Test DB'si PostgreSQL'dir (conftest).
"""
import pytest

from core.models import AnalysisRun, GeneratedTest
from core.tests.conftest import make_run


@pytest.fixture
def queued_run(project):
    return make_run(project, method=AnalysisRun.Method.RULE_BASED, status=AnalysisRun.Status.QUEUED)


def _apply(run_id):
    from core.tasks import run_test_generation
    return run_test_generation.apply(args=[run_id])


def test_task_generates_and_persists(queued_run):
    res = _apply(queued_run.id)
    assert res.successful(), res.traceback
    queued_run.refresh_from_db()
    assert queued_run.status == AnalysisRun.Status.GENERATED
    assert queued_run.started_at is not None and queued_run.finished_at is not None
    assert queued_run.celery_task_id  # görev kimliği ilişkilendirildi
    tests = GeneratedTest.objects.filter(analysis_run=queued_run)
    assert tests.count() > 0
    assert tests.filter(validation_status=GeneratedTest.ValidationStatus.VALID).exists()
    assert queued_run.processing_metadata.get("generation", {}).get("method_used") == "RULE_BASED"


def test_task_does_not_mark_completed_or_executing(queued_run):
    _apply(queued_run.id)
    queued_run.refresh_from_db()
    # Üretim tamamlandı -> GENERATED; gerçek yürütme yapılmadığından COMPLETED/EXECUTING OLMAMALI.
    assert queued_run.status == AnalysisRun.Status.GENERATED
    assert queued_run.status not in (AnalysisRun.Status.COMPLETED, AnalysisRun.Status.EXECUTING)


def test_task_is_idempotent(queued_run):
    _apply(queued_run.id)
    count1 = GeneratedTest.objects.filter(analysis_run=queued_run).count()
    _apply(queued_run.id)  # tekrar; terminal olduğundan atlanmalı
    queued_run.refresh_from_db()
    count2 = GeneratedTest.objects.filter(analysis_run=queued_run).count()
    assert queued_run.status == AnalysisRun.Status.GENERATED
    assert count1 == count2


def test_task_failure_sets_failed(queued_run, monkeypatch):
    def boom(**kwargs):
        raise RuntimeError("üretim patladı gsk_SECRET")
    monkeypatch.setattr("core.tasks.generate_tests", boom)
    # CELERY_TASK_EAGER_PROPAGATES=True olduğundan hata yükseltilir; görev yine de FAILED yazar.
    with pytest.raises(RuntimeError):
        _apply(queued_run.id)
    queued_run.refresh_from_db()
    assert queued_run.status == AnalysisRun.Status.FAILED
    assert queued_run.error_code == "TASK_ERROR"
    assert queued_run.finished_at is not None
    assert "gsk_SECRET" not in queued_run.error_message  # sır sızmamalı

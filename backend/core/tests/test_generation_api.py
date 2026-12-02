"""AI test üretimi endpoint tetikleme testleri — H6-01 / Issue #45.

`create`, QUEUED kaydı oluşturur ve test üretimini Celery görevine gönderir. Kuyruğa alınamazsa
yanıltıcı başarı dönmez (503 + FAILED). Eager modda uçtan uca üretim senkron çalışır ve GENERATED olur.
"""
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from core.models import AnalysisRun, GeneratedTest

pytestmark = pytest.mark.django_db
LIST = reverse("analysis-run-list")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def test_create_enqueues_generation_task(api, project, monkeypatch):
    calls = []
    from core import tasks
    monkeypatch.setattr(tasks.run_test_generation, "delay", lambda run_id, **k: calls.append(run_id))
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 201
    assert resp.data["status"] == "QUEUED"
    run_id = resp.data["id"]
    assert calls == [run_id]  # görev tam da bu çalıştırma için kuyruğa alındı


def test_create_queue_error_returns_503_and_marks_failed(api, project, monkeypatch):
    from core import tasks

    def boom(*a, **k):
        raise ConnectionError("broker erişilemedi")
    monkeypatch.setattr(tasks.run_test_generation, "delay", boom)
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 503
    assert resp.data["error_code"] == "QUEUE_ERROR"
    run = AnalysisRun.objects.get(project=project)
    assert run.status == AnalysisRun.Status.FAILED
    assert run.error_code == "QUEUE_ERROR"
    assert run.started_at is None  # işçi hiç işlemedi


@pytest.mark.real_enqueue
def test_create_runs_generation_end_to_end_eager(api, project):
    # Eager modda görev senkron çalışır: endpoint -> görev -> üretim -> GENERATED.
    from config.celery import app
    prev_eager, prev_prop = app.conf.task_always_eager, app.conf.task_eager_propagates
    app.conf.task_always_eager = True
    app.conf.task_eager_propagates = True
    try:
        resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    finally:
        app.conf.task_always_eager, app.conf.task_eager_propagates = prev_eager, prev_prop
    assert resp.status_code == 201
    assert resp.data["status"] == AnalysisRun.Status.GENERATED
    run = AnalysisRun.objects.get(id=resp.data["id"])
    assert run.finished_at is not None
    assert GeneratedTest.objects.filter(analysis_run=run).count() > 0
    assert resp.data["generated_test_count"] > 0

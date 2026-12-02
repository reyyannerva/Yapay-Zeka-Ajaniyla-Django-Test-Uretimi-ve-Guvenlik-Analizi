"""H6-02 / Issue #46 — Celery kuyruğa alma hataları, tekrar eden/eş zamanlı istekler ve AnalysisRun tutarlılığı.

Not: Buradaki Celery testleri ``.delay`` yerine casus/hata fırlatan çağrı veya ``.apply()`` (eager) kullanır;
**gerçek Redis + worker** entegrasyonu ayrı bir betikle yapılır ve docs/integration/h6-02'de raporlanır.
Eş zamanlılık testi ise gerçek PostgreSQL üzerinde, iki ayrı veritabanı bağlantısı (thread) ile yapılır.
"""
import logging
import threading

import pytest
from celery.exceptions import SoftTimeLimitExceeded
from django.db import connection, connections
from kombu.exceptions import OperationalError as KombuOperationalError

from core import tasks
from core.models import AnalysisRun, GeneratedTest

from .conftest import make_project, make_run, make_test
from .h6_02_helpers import (CANARY_DB_URL, CANARY_PASSWORD, LIST, DelaySpy, assert_no_canary, client_for,
                            delay_spy, make_user, run_count)  # noqa: F401


@pytest.fixture
def owner(db):
    return make_user("kuyruk_sahibi")


@pytest.fixture
def api(owner):
    return client_for(owner)


@pytest.fixture
def project(owner):
    return make_project(owner)


def _install_delay(monkeypatch, spy):
    monkeypatch.setattr(tasks.run_test_generation, "delay", spy)
    return spy


@pytest.mark.django_db
@pytest.mark.parametrize("error", [
    KombuOperationalError(f"Error 111 connecting to redis://:{CANARY_PASSWORD}@127.0.0.1:6379/0"),
    ConnectionRefusedError("[Errno 111] Connection refused"),
    TimeoutError("publish timed out"),
])
def test_broker_failure_returns_503_and_never_misleading_success(api, project, monkeypatch, caplog, error):
    spy = _install_delay(monkeypatch, DelaySpy(raises=error))
    with caplog.at_level(logging.ERROR, logger="core"):
        resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 503
    body = resp.json()
    assert body["code"] == "queue_unavailable" and body["error_code"] == "QUEUE_ERROR"  # H6-01 alanı korunur
    assert body["analysis_run"]["status"] == "FAILED" and "request_id" in body
    run = AnalysisRun.objects.get(project=project)
    assert (run.status, run.error_code, run.started_at) == ("FAILED", "QUEUE_ERROR", None)
    assert run.error_message == "Test üretimi görevi kuyruğa alınamadı; lütfen daha sonra tekrar deneyin."
    assert_no_canary(resp.content.decode() + run.error_message + str(run.processing_metadata))
    assert_no_canary("\n".join(caplog.messages) + "".join(r.exc_text or "" for r in caplog.records))
    assert spy.calls == [run.id]


@pytest.mark.django_db
def test_after_queue_failure_a_new_request_can_be_accepted(api, project, monkeypatch):
    _install_delay(monkeypatch, DelaySpy(raises=ConnectionError("down")))
    assert api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json").status_code == 503
    spy = _install_delay(monkeypatch, DelaySpy())
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 201 and spy.calls == [resp.json()["id"]]
    assert AnalysisRun.objects.filter(project=project).count() == 2  # FAILED kayıt izlenebilir kalır


@pytest.mark.django_db
def test_eager_task_failure_is_not_reported_as_queue_error(api, project, monkeypatch):
    # Eager modda görev isteğin içinde çalışıp kendi hatasını kaydederse bu bir arka plan hatasıdır (201).
    def eager_fail(run_id, **kw):
        tasks.mark_run_failed(run_id, "AST_INVALID")
        raise RuntimeError("eager görev hatası")
    _install_delay(monkeypatch, eager_fail)
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 201
    assert resp.json()["status"] == "FAILED" and resp.json()["error_code"] == "AST_INVALID"


@pytest.mark.django_db
def test_duplicate_request_while_active_is_409_and_enqueues_once(api, project, delay_spy):
    first = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    second = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert first.status_code == 201 and second.status_code == 409
    assert second.json() == {"code": "active_run_exists",
                             "detail": "Bu proje için zaten aktif (sonlanmamış) bir analiz var."}
    assert AnalysisRun.objects.filter(project=project).count() == 1
    assert delay_spy.calls == [first.json()["id"]]


@pytest.mark.django_db
@pytest.mark.parametrize("status", ["GENERATED", "FAILED", "CANCELLED", "COMPLETED"])
def test_new_request_allowed_after_terminal_run_and_old_results_kept(api, project, delay_spy, status):
    extra = {"error_code": "TASK_ERROR"} if status == "FAILED" else {}  # DB kısıtı: FAILED kaydın kodu olmalı
    old = make_run(project, status=status, started_at=project.created_at, finished_at=project.created_at, **extra)
    make_test(old)
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 201
    assert GeneratedTest.objects.filter(analysis_run=old).count() == 1  # önceki sonuçlar silinmedi
    old.refresh_from_db()
    assert old.status == status


@pytest.mark.django_db(transaction=True)
def test_concurrent_requests_create_exactly_one_run(monkeypatch):
    """İki thread = iki ayrı PostgreSQL bağlantısı; istekler bariyerle aynı anda gönderilir."""
    owner = make_user("eszamanli_sahip")
    project = make_project(owner)
    spy = _install_delay(monkeypatch, DelaySpy())
    barrier = threading.Barrier(2)
    results = []

    def worker():
        try:
            client = client_for(owner)
            barrier.wait()
            results.append(client.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json"))
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    codes = sorted(r.status_code for r in results)
    assert codes == [201, 409], [r.content for r in results]
    assert AnalysisRun.objects.filter(project=project).count() == 1
    assert len(spy.calls) == 1
    conflict = next(r for r in results if r.status_code == 409)
    assert conflict.json()["code"] == "active_run_exists"


@pytest.mark.django_db(transaction=True)
def test_task_is_published_only_after_the_run_is_committed(monkeypatch):
    """Görev yayınlandığı anda kayıt başka bir bağlantıdan (işçi gibi) okunabilir olmalıdır."""
    owner = make_user("commit_sahibi")
    project = make_project(owner)
    seen = {}

    def check_visibility(run_id, **kw):
        seen["in_atomic"] = connection.in_atomic_block

        def other_connection():
            try:
                seen["visible"] = AnalysisRun.objects.filter(pk=run_id, status="QUEUED").exists()
            finally:
                connections.close_all()
        t = threading.Thread(target=other_connection)
        t.start()
        t.join(10)
        return type("R", (), {"id": f"t-{run_id}"})()
    _install_delay(monkeypatch, check_visibility)
    resp = client_for(owner).post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 201
    assert seen == {"in_atomic": False, "visible": True}


def test_atomic_requests_disabled_so_publish_happens_after_commit(settings):
    # View, görevi kayıt bloğundan sonra yayınlar; ATOMIC_REQUESTS açılırsa bu varsayım bozulur.
    assert not settings.DATABASES["default"].get("ATOMIC_REQUESTS", False)


@pytest.mark.django_db
def test_task_skips_terminal_and_missing_runs(project):
    done = make_run(project, status="GENERATED", started_at=project.created_at, finished_at=project.created_at)
    assert tasks.run_test_generation.apply(args=[done.id]).get() == {"skipped": True, "status": "GENERATED"}
    assert tasks.run_test_generation.apply(args=[999999]).get() == {"skipped": True, "status": None}


@pytest.mark.django_db
def test_task_soft_time_limit_is_recorded_as_task_timeout(project, monkeypatch):
    from core.generation import service

    def slow(**kw):
        raise SoftTimeLimitExceeded()
    monkeypatch.setattr(tasks, "generate_tests", slow)
    run = make_run(project)
    out = tasks.run_test_generation.apply(args=[run.id]).get()
    run.refresh_from_db()
    assert out["error_code"] == "TASK_TIMEOUT" and run.status == "FAILED" and run.error_code == "TASK_TIMEOUT"
    assert service  # servis modülü değişmeden kalır


@pytest.mark.django_db
def test_unexpected_task_error_is_safe_and_traceable(project, monkeypatch, caplog):
    def boom(**kw):
        raise RuntimeError(f"veritabanı bağlantısı {CANARY_DB_URL} başarısız")
    monkeypatch.setattr(tasks, "generate_tests", boom)
    run = make_run(project)
    with caplog.at_level(logging.ERROR, logger="core"):
        result = tasks.run_test_generation.apply(args=[run.id], throw=False)
    assert result.failed()  # Celery görevi başarısız görünür
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "TASK_ERROR"
    assert run.error_message == "Test üretimi beklenmeyen bir hata nedeniyle tamamlanamadı."
    assert "RuntimeError" in run.processing_metadata["failure"]["technical"]  # teşhis bilgisi (API'de görünmez)
    assert_no_canary(run.error_message + str(run.processing_metadata))
    assert "CanaryDbSecret42" not in "".join(caplog.messages)


@pytest.mark.django_db
def test_empty_generation_is_failure_not_success(project, monkeypatch):
    from core.generation.contracts import GenerationMethod, GenerationServiceResult
    monkeypatch.setattr(tasks, "generate_tests", lambda **kw: GenerationServiceResult(
        method_requested=GenerationMethod.RULE_BASED, method_used=GenerationMethod.RULE_BASED))
    run = make_run(project)
    tasks.run_test_generation.apply(args=[run.id]).get()
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "GENERATION_EMPTY"


@pytest.mark.django_db
def test_successful_task_never_marks_execution_states(project):
    run = make_run(project)
    out = tasks.run_test_generation.apply(args=[run.id]).get()
    run.refresh_from_db()
    assert out["status"] == "GENERATED" and run.status == "GENERATED"
    assert run.error_code == "" and run.error_message == ""
    assert GeneratedTest.objects.filter(analysis_run=run).count() == out["generated"] > 0
    # aynı görev tekrar teslim edilirse (acks_late/worker kesintisi) terminal kayıt yeniden işlenmez
    again = tasks.run_test_generation.apply(args=[run.id]).get()
    assert again == {"skipped": True, "status": "GENERATED"}
    assert GeneratedTest.objects.filter(analysis_run=run).count() == out["generated"]


@pytest.mark.django_db
def test_redelivered_task_for_in_progress_run_does_not_duplicate_tests(project):
    run = make_run(project)
    tasks.run_test_generation.apply(args=[run.id]).get()
    count = GeneratedTest.objects.filter(analysis_run=run).count()
    assert count > 0  # boş kümeyle karşılaştırma testi anlamsızlaştırmasın
    AnalysisRun.objects.filter(pk=run.pk).update(status="ANALYZING", finished_at=None)  # worker kesintisi simülasyonu
    tasks.run_test_generation.apply(args=[run.id]).get()
    assert GeneratedTest.objects.filter(analysis_run=run).count() == count
    run.refresh_from_db()
    assert run.status == "GENERATED" and run.error_code == "" and run.finished_at is not None  # doğal anahtarla güncellenir


@pytest.mark.django_db
def test_mark_run_failed_does_not_override_terminal_state(project):
    run = make_run(project, status="GENERATED", started_at=project.created_at, finished_at=project.created_at)
    tasks.mark_run_failed(run.id, "QUEUE_ERROR")
    run.refresh_from_db()
    assert run.status == "GENERATED" and run.error_code == ""


def test_task_does_not_use_result_backend_so_broker_outage_fails_fast():
    # Sonuç PostgreSQL'de; sonuç backend'ine abonelik yayınlamayı ~19 sn geciktiriyordu (gerçek Redis ölçümü).
    assert tasks.run_test_generation.ignore_result is True


def test_publish_retry_policy_is_bounded(settings):
    from config.celery import app
    policy = app.conf.task_publish_retry_policy
    assert app.conf.task_publish_retry is True and policy["max_retries"] <= 3
    assert app.conf.broker_connection_timeout <= 5


def test_redis_client_is_compatible_with_installed_kombu():
    # H6-01 requirements `redis<6` sınırı kombu 5.7 (redis>=6.4) ile çakışıp gerçek broker'ı devre dışı bırakıyordu.
    import importlib.metadata as md

    from packaging.requirements import Requirement
    from packaging.version import Version
    redis_version = Version(md.version("redis"))
    reqs = [Requirement(r) for r in (md.requires("kombu") or []) if r.startswith("redis")]
    assert reqs, "kombu redis gereksinimi bulunamadı"
    assert all(redis_version in r.specifier for r in reqs), (redis_version, [str(r) for r in reqs])

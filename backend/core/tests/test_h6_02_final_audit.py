"""H6-02 / Issue #46 — nihai kalite denetiminde bulunan kapsam boşlukları.

Eş zamanlılık testleri gerçek PostgreSQL üzerinde, iki ayrı veritabanı bağlantısıyla (thread) çalışır.
Celery görevi ``.apply()`` ile, yani worker içindeki kodla aynı yoldan çalıştırılır. Gerçek broker ve
worker ile koşu ayrıca ``docs/integration/h6-02/scripts/real_integration.py`` ve H5-03 E2E'de yapılır.
"""
import threading

import pytest
from django.db import connections

from core import tasks
from core.generation.failures import FAILURE_MESSAGES
from core.models import AnalysisRun, GeneratedTest, TestExecution

from .conftest import make_project, make_run
from .h6_02_helpers import (CANARY_GROQ, CANARY_PASSWORD, LIST, DelaySpy, assert_no_canary, client_for, make_user,
                            run_count)


def _run_concurrently(fn, n=2):
    """``fn``'i n thread'de aynı anda çalıştırır; her thread kendi PostgreSQL bağlantısını kullanır."""
    barrier = threading.Barrier(n)
    results, errors = [], []

    def worker(i):
        try:
            barrier.wait()
            results.append(fn(i))
        except Exception as exc:  # noqa: BLE001 — testte raporlanır
            errors.append(exc)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    return results, errors


@pytest.mark.django_db(transaction=True)
def test_concurrent_duplicate_deliveries_of_same_task_do_not_duplicate_results():
    """Aynı görevin iki worker'a aynı anda teslimi (acks_late + yeniden teslim): sonuç kümesi tektir."""
    project = make_project(make_user("cift_teslim"))
    run = make_run(project)

    results, errors = _run_concurrently(
        lambda i: tasks.run_test_generation.apply(args=[run.id], kwargs={"limit": 5}, task_id=f"dup-{i}").get())
    assert errors == [], errors
    run.refresh_from_db()
    rows = list(GeneratedTest.objects.filter(analysis_run=run).values_list("test_module", "test_name"))
    assert run.status == "GENERATED" and run.error_code == "" and run.finished_at is not None
    assert len(rows) > 0 and len(rows) == len(set(rows))  # tekrar eden satır yok
    assert run.processing_metadata["generation"]["generated_count"] == len(rows)
    # İkinci teslim ya sonuçları aynı anahtarlarla günceller ya da terminal kaydı görüp atlar; FAILED olmaz.
    assert all(r.get("status") == "GENERATED" or r.get("skipped") for r in results), results


@pytest.mark.django_db(transaction=True)
def test_project_lock_is_per_project_concurrent_requests_on_different_projects_both_succeed(monkeypatch):
    """409 kilidi proje satırına özgüdür: farklı projelere eş zamanlı istekler birbirini engellemez."""
    owner = make_user("iki_proje")
    projects = [make_project(owner), make_project(owner)]
    spy = DelaySpy()
    monkeypatch.setattr(tasks.run_test_generation, "delay", spy)

    results, errors = _run_concurrently(lambda i: client_for(owner).post(
        LIST, {"project": projects[i].id, "method": "RULE_BASED"}, format="json"))
    assert errors == [], errors
    assert sorted(r.status_code for r in results) == [201, 201], [r.content for r in results]
    assert {p.id for p in projects} == set(AnalysisRun.objects.values_list("project_id", flat=True))
    assert len(spy.calls) == 2


@pytest.mark.django_db
def test_generated_run_is_not_presented_as_executed():
    """Üretim tamamlandı (GENERATED) ≠ testler çalıştırıldı: yürütme kaydı ve sahte ilerleme yoktur."""
    owner = make_user("uretim_yurutme")
    run = make_run(make_project(owner))
    tasks.run_test_generation.apply(args=[run.id], kwargs={"limit": 3}).get()
    body = client_for(owner).get(f"{LIST}{run.id}/").json()
    assert body["status"] == "GENERATED" and body["generated_test_count"] > 0
    assert body["coverage_percent"] is None
    assert body["progress"]["percent"] is None and body["progress"]["total"] == 0
    assert TestExecution.objects.filter(generated_test__analysis_run_id=run.id).count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize("code", ["QUEUE_ERROR", "TASK_LOST", "TASK_TIMEOUT"])
def test_task_failure_codes_are_consistent_safe_and_release_the_project(code, monkeypatch):
    owner = make_user(f"kod_{code.lower()}")
    project = make_project(owner)
    run = make_run(project)
    tasks.mark_run_failed(run.id, code, technical=f"broker redis://u:{CANARY_PASSWORD}@h key={CANARY_GROQ}")
    run.refresh_from_db()
    assert (run.status, run.error_code, run.error_message) == ("FAILED", code, FAILURE_MESSAGES[code])
    assert run.finished_at is not None and run.processing_metadata["failure"]["error_code"] == code
    assert_no_canary(str(run.processing_metadata))  # teknik ayrıntı maskeli saklanır
    api = client_for(owner)
    detail = api.get(f"{LIST}{run.id}/")
    assert detail.json()["error_code"] == code
    assert_no_canary(detail.content.decode())
    assert "technical" not in detail.content.decode()  # teknik ayrıntı API'ye çıkmaz
    # Başarısız kayıt projeyi kilitlemez: yeni istek kabul edilir.
    monkeypatch.setattr(tasks.run_test_generation, "delay", DelaySpy())
    assert api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json").status_code == 201
    assert run_count() == 2


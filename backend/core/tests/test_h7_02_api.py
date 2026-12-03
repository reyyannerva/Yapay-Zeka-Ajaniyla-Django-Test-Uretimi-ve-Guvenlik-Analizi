"""H7-02 / #53: yürütme/bulgu API'si — sahiplik (iki kullanıcı), H6-02 hata sözleşmesi, sır sızıntısı yok."""
import json

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from core.models import AnalysisRun, SecurityFinding, TestExecution
from core.security_analysis import Candidate, persist_findings

from .h7_02_helpers import generated_run, sandbox_on


def url(name, pk):
    return reverse(f"analysis-run-{name}", args=[pk])


@pytest.fixture
def api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def other_api(db):
    u = get_user_model().objects.create_user(username="baskasi", password="Gizli-Parola-456")
    c = APIClient()
    c.force_authenticate(u)
    return c


@pytest.fixture
def stub_delay(monkeypatch):
    from core import tasks
    calls = []
    monkeypatch.setattr(tasks.run_test_execution, "delay", lambda *a, **k: calls.append(a))
    return calls


def assert_error(resp, status, code):
    assert resp.status_code == status, resp.content
    assert resp.data["code"] == code and isinstance(resp.data["detail"], str)


def test_execute_returns_503_when_sandbox_disabled_and_changes_nothing(api, project, stub_delay):
    run, _ = generated_run(project)
    resp = api.post(url("execute", run.pk))
    assert_error(resp, 503, "sandbox_unavailable")
    run.refresh_from_db()
    assert run.status == "GENERATED" and not stub_delay
    assert not TestExecution.objects.filter(generated_test__analysis_run=run).exists()


def test_execute_accepts_and_enqueues_with_sandbox_enabled(api, project, settings, stub_delay):
    sandbox_on(settings)
    run, tests = generated_run(project)
    resp = api.post(url("execute", run.pk))
    assert resp.status_code == 202
    assert resp.data["status"] == "EXECUTING" and resp.data["execution"]["state"] == "QUEUED"
    assert resp.data["execution"]["counts"] == {"PENDING": 3} and resp.data["execution"]["eta_seconds"] is None
    assert stub_delay == [(run.pk, 1)]
    assert_error(api.post(url("execute", run.pk)), 409, "execution_not_allowed")


def test_execute_rejects_body_parameters(api, project, settings, stub_delay):
    sandbox_on(settings)
    run, _ = generated_run(project)
    for body in ({"image": "alpine"}, {"command": ["sh", "-c", "id"]}, {"mounts": ["/var/run/docker.sock"]}):
        resp = api.post(url("execute", run.pk), body, format="json")
        assert_error(resp, 400, "validation_error")
    run.refresh_from_db()
    assert run.status == "GENERATED" and not stub_delay


def test_execute_queue_failure_returns_503_and_reverts(api, project, settings, monkeypatch):
    sandbox_on(settings)
    from core import tasks

    def boom(*a, **k):
        raise ConnectionError("redis://:canary-redis-pass@broker:6379")
    monkeypatch.setattr(tasks.run_test_execution, "delay", boom)
    run, _ = generated_run(project)
    resp = api.post(url("execute", run.pk))
    assert_error(resp, 503, "queue_unavailable")
    assert "canary" not in resp.content.decode()
    run.refresh_from_db()
    assert run.status == "GENERATED"


def test_execute_requires_eligible_tests_and_auth(api, project, settings, stub_delay):
    sandbox_on(settings)
    run, tests = generated_run(project)
    for t in tests:
        t.generation_metadata = {}
        t.save()
    assert_error(api.post(url("execute", run.pk)), 409, "no_executable_tests")
    assert APIClient().post(url("execute", run.pk)).status_code == 401


def test_other_users_cannot_see_or_execute(api, other_api, project, settings, stub_delay):
    sandbox_on(settings)
    run, _ = generated_run(project)
    persist_findings(run.pk, [Candidate(source="BANDIT", rule_id="B602", severity="HIGH", classification="POSSIBLE",
                                        title="x", key=("k",))])
    for name, method in (("execute", "post"), ("executions", "get"), ("findings", "get"), ("detail", "get")):
        resp = getattr(other_api, method)(url(name, run.pk))
        assert_error(resp, 404, "not_found")
    run.refresh_from_db()
    assert run.status == "GENERATED"


def test_executions_list_filters_and_fields(api, project):
    run, tests = generated_run(project)
    from core.test_execution import prepare_execution
    prepare_execution(run.pk, sandbox_enabled=True)
    TestExecution.objects.filter(generated_test=tests[0]).update(status="NOT_RUN", error_type="COLLECTION",
                                                                 result_details={"reason": "NOT_COLLECTED"})
    data = api.get(url("executions", run.pk)).data
    assert len(data) == 3 and set(data[0]) >= {"generated_test", "test_module", "test_name", "status", "error_type",
                                               "error_origin", "duration_ms", "skip_reason", "pytest_outcome"}
    assert [r["status"] for r in api.get(url("executions", run.pk), {"status": "NOT_RUN"}).data] == ["NOT_RUN"]
    assert_error(api.get(url("executions", run.pk), {"status": "PWNED"}), 400, "validation_error")
    assert_error(api.get(url("executions", run.pk), {"attempt": "-1"}), 400, "validation_error")
    assert api.get(url("executions", run.pk), {"attempt": "7"}).data == []


def test_findings_list_shape_order_filters_and_no_secrets(api, project):
    run, _ = generated_run(project)
    persist_findings(run.pk, [
        Candidate(source="BANDIT", rule_id="B105", severity="LOW", classification="POSSIBLE", title="pw",
                  evidence="api_key = 'gsk_" + "Z" * 40 + "'", owasp="API8:2023", recommendation_key="BANDIT_HARDCODED_PASSWORD",
                  confidence="HIGH", key=("a",)),
        Candidate(source="AUTH_TEST", rule_id="AUTHZ_OBJECT_ACCESS", severity="HIGH", classification="VERIFIED",
                  title="bola", owasp="API1:2023", recommendation_key="AUTHZ_OBJECT_ACCESS", key=("b",)),
        Candidate(source="BANDIT", rule_id="B602", severity="HIGH", classification="UNCERTAIN", title="sh",
                  owasp=None, key=("c",)),
    ])
    resp = api.get(url("findings", run.pk))
    body = resp.content.decode()
    assert [f["rule_id"] for f in resp.data] == ["AUTHZ_OBJECT_ACCESS", "B105", "B602"]
    first = resp.data[0]
    assert first["classification"] == "VERIFIED" and first["owasp_category"] == "API1:2023"
    assert first["recommendation"] and first["sources"] == ["AUTH_TEST"]
    assert resp.data[2]["owasp_category"] is None
    assert "gsk_" + "Z" * 40 not in body and "/home/" not in body
    assert [f["rule_id"] for f in api.get(url("findings", run.pk), {"classification": "VERIFIED"}).data] == \
        ["AUTHZ_OBJECT_ACCESS"]
    assert_error(api.get(url("findings", run.pk), {"severity": "CRITICAL"}), 400, "validation_error")


def test_detail_exposes_execution_and_security_summaries(api, project):
    run, _ = generated_run(project)
    meta = dict(run.processing_metadata or {})
    meta["security"] = {"tools": {"bandit": {"status": "TOOL_ERROR", "detail": "/srv/secret/path"}}}
    meta["execution"] = {"state": "UNAVAILABLE", "reason": "SANDBOX_DISABLED"}
    AnalysisRun.objects.filter(pk=run.pk).update(processing_metadata=meta)
    data = api.get(url("detail", run.pk)).data
    assert data["security"]["tools"]["bandit"] == {"status": "TOOL_ERROR"}  # ham ayrıntı/yol dönmez
    assert data["security"]["total"] == 0
    assert data["execution"]["state"] == "UNAVAILABLE" and "Docker" in data["execution"]["message"]


@pytest.mark.real_enqueue
def test_generation_end_to_end_without_sandbox_stays_generated_with_static_findings(api, project, settings):
    from config.celery import app
    prev = app.conf.task_always_eager, app.conf.task_eager_propagates
    app.conf.task_always_eager = app.conf.task_eager_propagates = True
    try:
        resp = api.post(reverse("analysis-run-list"), {"project": project.id, "method": "RULE_BASED"}, format="json")
    finally:
        app.conf.task_always_eager, app.conf.task_eager_propagates = prev
    assert resp.status_code == 201 and resp.data["status"] == "GENERATED"
    assert resp.data["execution"]["state"] == "UNAVAILABLE"  # sahte yürütme yok
    assert resp.data["security"]["tools"]["bandit"]["status"] == "OK"
    assert resp.data["security"]["total"] > 0
    assert not TestExecution.objects.filter(generated_test__analysis_run_id=resp.data["id"]).exists()
    assert not SecurityFinding.objects.filter(analysis_run_id=resp.data["id"], classification="VERIFIED").exists()


@pytest.mark.real_enqueue
def test_generation_auto_chains_execution_when_sandbox_enabled(api, project, settings, monkeypatch):
    sandbox_on(settings)
    from core import tasks
    calls = []
    monkeypatch.setattr(tasks.run_test_execution, "delay", lambda *a, **k: calls.append(a))
    from config.celery import app
    prev = app.conf.task_always_eager, app.conf.task_eager_propagates
    app.conf.task_always_eager = app.conf.task_eager_propagates = True
    try:
        resp = api.post(reverse("analysis-run-list"), {"project": project.id, "method": "RULE_BASED"}, format="json")
    finally:
        app.conf.task_always_eager, app.conf.task_eager_propagates = prev
    run = AnalysisRun.objects.get(pk=resp.data["id"])
    assert run.status == "EXECUTING" and calls == [(run.pk, 1)]
    assert TestExecution.objects.filter(generated_test__analysis_run=run, status="PENDING").count() > 0
    # yalnızca yürütmeye uygun testler kuyruğa alınır
    assert not TestExecution.objects.filter(generated_test__analysis_run=run).exclude(
        generated_test__generation_metadata__validation__execution_ready=True).exists()
    assert json.loads(resp.content)["status"] == "EXECUTING"

"""H7-02 / #53: Celery yürütme akışı — durumlar, satırlar, idempotentlik, bayatlık, ETA.

Bu dosyadaki yürütmeler **mock** yürütücüyle yapılır (Docker çağrılmaz, kod çalıştırılmaz); sonuçlar gerçek
Docker kanıtı olarak sunulmaz. Gerçek Docker: test_h7_02_real_docker.py.
"""
from datetime import timedelta

import pytest
from django.utils import timezone

from core.models import AnalysisRun, SecurityFinding, TestExecution
from core.sandbox import config
from core.sandbox.eta import estimate_remaining_seconds
from core.sandbox.runner import SandboxRunner
from core.test_execution import ExecutionNotAllowed, execute_run, prepare_execution, revert_unqueued

from .h7_02_helpers import FakeExecutor, generated_run, nodeid, sandbox_on, script


@pytest.fixture(autouse=True)
def _env(settings, tmp_path):
    sandbox_on(settings)
    settings.SANDBOX = {**settings.SANDBOX, "WORK_ROOT": str(tmp_path / "work")}


def mock_runner(executor):
    return SandboxRunner(config.SandboxSettings.from_settings(), executor)


def rows(run, attempt=1):
    return {e.generated_test.test_name: e for e in TestExecution.objects.filter(
        generated_test__analysis_run=run, attempt_number=attempt).select_related("generated_test")}


def start(run):
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    return attempt


def test_prepare_moves_generated_to_executing_with_pending_rows(project):
    run, tests = generated_run(project)
    attempt = start(run)
    run.refresh_from_db()
    assert attempt == 1 and run.status == "EXECUTING" and run.finished_at is None
    assert {e.status for e in rows(run).values()} == {"PENDING"} and len(rows(run)) == 3
    assert run.processing_metadata["execution"]["state"] == "QUEUED"


# H9-01 / #64: yürütme yalnızca GENERATED'ten başlar; güncel durum makinesindeki diğer her durum (VALIDATING,
# SCANNING ve CANCELLED dahil) reddedilir ve hiçbir yürütme satırı oluşturulmaz.
@pytest.mark.parametrize("status", [s for s in AnalysisRun.Status.values if s != "GENERATED"])
def test_prepare_rejects_non_generated_runs(project, status):
    run, _ = generated_run(project)
    AnalysisRun.objects.filter(pk=run.pk).update(
        status=status,
        started_at=None if status == "QUEUED" else run.started_at,
        finished_at=run.finished_at if status in AnalysisRun.TERMINAL_STATUSES else None,
        **({"error_code": "X"} if status == "FAILED" else {}))
    with pytest.raises(ExecutionNotAllowed) as exc:
        start(run)
    assert exc.value.code == "execution_not_allowed"
    assert not TestExecution.objects.filter(generated_test__analysis_run=run).exists()
    run.refresh_from_db()
    assert run.status == status


def test_failure_during_scanning_closes_open_rows_and_terminal_state_is_kept(project):
    """H9-01 / #64: SCANNING aşamasında düşen çalıştırma FAILED olur; açık satırlar sonuç uydurulmadan kapanır
    (RUNNING → altyapı ERROR, PENDING → NOT_RUN) ve terminal durum sonraki hata çağrısıyla değişmez."""
    from core.tasks import mark_run_failed

    run, tests = generated_run(project)
    attempt = start(run)
    TestExecution.objects.filter(generated_test=tests[0], attempt_number=attempt).update(
        status="RUNNING", started_at=timezone.now() - timedelta(seconds=2))
    TestExecution.objects.filter(generated_test=tests[1], attempt_number=attempt).update(
        status="PASS", started_at=timezone.now() - timedelta(seconds=2), finished_at=timezone.now(), duration_ms=5)
    AnalysisRun.objects.filter(pk=run.pk).update(status="SCANNING")

    mark_run_failed(run.pk, "TASK_LOST")
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "TASK_LOST" and run.finished_at is not None
    got = rows(run, attempt)
    assert got["test_case_0"].status == "ERROR" and got["test_case_0"].error_origin == "INFRASTRUCTURE"
    assert got["test_case_0"].finished_at is not None and got["test_case_0"].duration_ms >= 0
    assert got["test_case_1"].status == "PASS"  # tamamlanmış gerçek sonuç korunur
    assert got["test_case_2"].status == "NOT_RUN" and got["test_case_2"].started_at is None

    mark_run_failed(run.pk, "TASK_ERROR")
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "TASK_LOST"


def test_prepare_requires_eligible_tests_and_enabled_sandbox(project):
    run, tests = generated_run(project)
    for t in tests:
        t.generation_metadata = {"validation": {"execution_ready": False}}
        t.save()
    with pytest.raises(ExecutionNotAllowed) as exc:
        start(run)
    assert exc.value.code == "no_executable_tests"
    run2, _ = generated_run(project)
    with pytest.raises(ExecutionNotAllowed) as exc:
        prepare_execution(run2.pk, sandbox_enabled=False)
    assert exc.value.code == "sandbox_unavailable"
    run2.refresh_from_db()
    assert run2.status == "GENERATED"


def test_full_mock_execution_records_each_outcome_and_completes(project, tmp_path):
    run, t = generated_run(project, n_tests=5)
    attempt = start(run)
    ex = FakeExecutor(script({nodeid(t[0]): {"status": "PASS"},
                              nodeid(t[1]): {"status": "FAIL", "summary": "assert 1 == 2"},
                              nodeid(t[2]): {"status": "ERROR", "error_type": "OTHER", "error_origin": "TARGET_APP",
                                             "summary": "ZeroDivisionError"},
                              nodeid(t[3]): {"status": "SKIPPED", "skip_reason": "neden", "pytest_outcome": "skipped"},
                              nodeid(t[4]): {"status": "TIMEOUT", "error_origin": "TEST_CODE"}}),
                      inspect={"HostConfig": {"NetworkMode": "none"}, "State": {}})
    out = execute_run(run.pk, attempt, runner=mock_runner(ex))
    run.refresh_from_db()
    r = rows(run)
    assert out["status"] == "COMPLETED" and run.status == "COMPLETED" and run.finished_at
    assert [r[f"test_case_{i}"].status for i in range(5)] == ["PASS", "FAIL", "ERROR", "SKIPPED", "TIMEOUT"]
    assert r["test_case_2"].error_origin == "TARGET_APP" and r["test_case_4"].error_type == "TIMEOUT"
    assert r["test_case_3"].result_details["skip_reason"] == "neden"
    assert all(e.started_at and e.finished_at and e.duration_ms is not None for e in r.values())
    meta = run.processing_metadata["execution"]
    assert meta["outcome"] == "COMPLETED" and meta["evidence"]["executor"] == "mock"
    assert not list((tmp_path / "work").glob("tk-run-*"))  # çalışma alanı temizlendi
    assert ex.removed  # yalnızca bu yürütmenin container'ı


def test_uncollected_tests_become_not_run_collection(project):
    run, t = generated_run(project)
    attempt = start(run)
    ex = FakeExecutor(script({nodeid(t[0]): {"status": "PASS"}}, collected=[nodeid(t[0])],
                             collect_errors=["tk_tests/test_h7_generated.py"]))
    execute_run(run.pk, attempt, runner=mock_runner(ex))
    r = rows(run)
    assert r["test_case_0"].status == "PASS"
    assert {(r[n].status, r[n].error_type) for n in ("test_case_1", "test_case_2")} == {("NOT_RUN", "COLLECTION")}
    run.refresh_from_db()
    assert run.status == "COMPLETED"


def test_total_collection_failure_is_failed_without_fake_results(project):
    run, t = generated_run(project)
    attempt = start(run)
    ex = FakeExecutor(script({}, collected=False, end=True, collect_errors=["tk_tests/test_h7_generated.py"]))
    out = execute_run(run.pk, attempt, runner=mock_runner(ex))
    run.refresh_from_db()
    assert out["error_code"] == run.error_code == "EXECUTION_COLLECTION_FAILED" and run.status == "FAILED"
    assert {e.status for e in rows(run).values()} == {"NOT_RUN"}
    assert not TestExecution.objects.filter(generated_test__analysis_run=run, status__in=["PASS", "FAIL"]).exists()


def test_protocol_violation_only_output_fails_the_run(project):
    run, t = generated_run(project)
    attempt = start(run)
    ex = FakeExecutor(lambda n, a: [f"\n@@TK1 {n} {{\"event\":\"session_start\"}}\n".encode(),
                                    f"\n@@TK1 {n} {{\"event\":\"collected\",\"nodeids\":[\"{nodeid(t[0])}\"]}}\n".encode(),
                                    b"\n@@TK1 forged {\"event\":\"test_result\"}\n"])
    execute_run(run.pk, attempt, runner=mock_runner(ex))
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "EXECUTION_PROTOCOL"
    assert not any(e.status in ("PASS", "FAIL") for e in rows(run).values())


def test_missing_result_event_is_protocol_error_not_pass(project):
    run, t = generated_run(project, n_tests=2)
    attempt = start(run)
    build = script({nodeid(t[0]): {"status": "PASS"}}, collected=[nodeid(t[0]), nodeid(t[1])],
                   extra=["\n@@TK1 X\n".encode()])

    def with_start_only(n, a):
        lines = build(n, a)
        lines.insert(-1, f"\n@@TK1 {n} {{\"event\":\"test_start\",\"nodeid\":\"{nodeid(t[1])}\"}}\n".encode())
        return lines
    execute_run(run.pk, attempt, runner=mock_runner(FakeExecutor(with_start_only)))
    r = rows(run)
    assert r["test_case_1"].status == "ERROR" and r["test_case_1"].error_type == "PROTOCOL"


def test_total_timeout_marks_running_tests_timeout_and_fails(project, monkeypatch):
    run, t = generated_run(project)
    attempt = start(run)
    from core.sandbox import runner as runner_mod
    clock = iter([0.0] + [10_000.0] * 50)
    monkeypatch.setattr(runner_mod.time, "monotonic", lambda: next(clock))
    build = lambda n, a: [f"\n@@TK1 {n} {{\"event\":\"session_start\"}}\n".encode(),  # noqa: E731
                          f"\n@@TK1 {n} {{\"event\":\"collected\",\"nodeids\":[\"{nodeid(t[0])}\"]}}\n".encode(),
                          f"\n@@TK1 {n} {{\"event\":\"test_start\",\"nodeid\":\"{nodeid(t[0])}\"}}\n".encode()]
    execute_run(run.pk, attempt, runner=mock_runner(FakeExecutor(build, exit_code=137)))
    run.refresh_from_db()
    r = rows(run)
    assert run.status == "FAILED" and run.error_code == "EXECUTION_TIMEOUT"
    assert r["test_case_0"].status == "TIMEOUT" and r["test_case_0"].error_origin == "INFRASTRUCTURE"
    assert r["test_case_1"].status == "NOT_RUN"


def test_sandbox_unavailable_at_task_time_fails_without_results(project):
    run, t = generated_run(project)
    attempt = start(run)
    execute_run(run.pk, attempt, runner=mock_runner(FakeExecutor(available=False)))
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "SANDBOX_UNAVAILABLE"
    assert {e.status for e in rows(run).values()} == {"NOT_RUN"}


def test_redelivery_is_idempotent_and_interrupted_attempt_is_closed(project):
    run, t = generated_run(project)
    attempt = start(run)
    ex = FakeExecutor(script({nodeid(x): {"status": "PASS"} for x in t}))
    assert execute_run(run.pk, attempt, runner=mock_runner(ex))["status"] == "COMPLETED"
    assert execute_run(run.pk, attempt, runner=mock_runner(ex)) == {"skipped": True, "status": "COMPLETED"}
    assert TestExecution.objects.filter(generated_test__analysis_run=run).count() == 3  # çoğalma yok
    assert len(ex.started) == 2  # pytest + check --deploy; ikinci teslimat container başlatmadı

    run2, t2 = generated_run(project.__class__.objects.create(owner=project.owner, name="p2",
                                                              source_type="ALLOWED_DIRECTORY",
                                                              source_directory="sample_app"))
    attempt2 = start(run2)
    run2.refresh_from_db()
    meta = dict(run2.processing_metadata)
    AnalysisRun.objects.filter(pk=run2.pk).update(processing_metadata={**meta, "execution": {
        **meta["execution"], "state": "RUNNING"}})
    TestExecution.objects.filter(generated_test=t2[0]).update(status="RUNNING", started_at=timezone.now())
    out = execute_run(run2.pk, attempt2, runner=mock_runner(FakeExecutor()))
    run2.refresh_from_db()
    assert out["error_code"] == "EXECUTION_INTERRUPTED" and run2.status == "FAILED"
    assert not TestExecution.objects.filter(generated_test__analysis_run=run2, status__in=["PENDING", "RUNNING"]).exists()


def test_stale_executing_run_is_expired_and_rows_closed(project, settings):
    from core.api.views import AnalysisRunViewSet
    run, t = generated_run(project)
    start(run)
    TestExecution.objects.filter(generated_test=t[0]).update(status="RUNNING", started_at=timezone.now())
    AnalysisRun.objects.filter(pk=run.pk).update(updated_at=timezone.now() - timedelta(days=1))
    AnalysisRunViewSet._expire_stale(AnalysisRun.objects.filter(pk=run.pk, status__in=AnalysisRun.ACTIVE_STATUSES))
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "TASK_LOST"
    assert {e.status for e in rows(run).values()} == {"ERROR", "NOT_RUN"}


def test_queue_failure_reverts_to_generated_and_next_attempt_increments(project):
    run, t = generated_run(project)
    attempt = start(run)
    revert_unqueued(run.pk, attempt)
    run.refresh_from_db()
    assert run.status == "GENERATED" and {e.status for e in rows(run).values()} == {"NOT_RUN"}
    assert start(run) == 2 and len(rows(run, 2)) == 3


def test_behavioural_security_finding_from_real_failure_shape(project):
    run, t = generated_run(project, n_tests=2, security=(1,))
    attempt = start(run)
    msg = "AssertionError: [H304] scenario=S9 check=status expected=403 observed=200 | sahip olmayan erişti"
    ex = FakeExecutor(script({nodeid(t[0]): {"status": "PASS"}, nodeid(t[1]): {"status": "FAIL", "summary": msg}}))
    execute_run(run.pk, attempt, runner=mock_runner(ex))
    f = SecurityFinding.objects.get(analysis_run=run, source="AUTH_TEST")
    assert (f.classification, f.severity, f.owasp_category, f.rule_id) == ("VERIFIED", "HIGH", "API1:2023",
                                                                           "AUTHZ_OBJECT_ACCESS")
    assert f.test_execution.generated_test == t[1] and f.test_execution.observed_status == 200
    run.refresh_from_db()
    assert run.status == "COMPLETED"  # güvenlik testinin FAIL olması teknik hata değildir


def test_check_deploy_output_becomes_verified_findings(project):
    run, t = generated_run(project, n_tests=1)
    attempt = start(run)
    deploy = [b"System check identified some issues:\n", b"\n", b"WARNINGS:\n",
              b"?: (security.W004) You have not set a value for the SECURE_HSTS_SECONDS setting.\n",
              b"?: (security.W018) You should not have DEBUG set to True in deployment.\n",
              b"\n", b"System check identified 2 issues (0 silenced).\n"]
    ex = FakeExecutor(script({nodeid(t[0]): {"status": "PASS"}}), command_build=lambda n, a: deploy)
    execute_run(run.pk, attempt, runner=mock_runner(ex))
    found = {f.rule_id: f for f in SecurityFinding.objects.filter(analysis_run=run, source="CHECK_DEPLOY")}
    assert set(found) == {"security.W004", "security.W018"}
    assert all(f.classification == "VERIFIED" and f.owasp_category == "API8:2023" for f in found.values())
    check_argv = ex.started[1]
    assert "/sandbox/work/project/manage.py" in check_argv and "--network" in check_argv
    run.refresh_from_db()
    assert run.processing_metadata["security"]["tools"]["check_deploy"]["status"] == "OK"


def test_check_deploy_tool_failure_is_not_reported_as_clean(project):
    run, t = generated_run(project, n_tests=1)
    attempt = start(run)
    ex = FakeExecutor(script({nodeid(t[0]): {"status": "PASS"}}),
                      command_build=lambda n, a: [b"ImproperlyConfigured: settings\n"], command_exit=1)
    execute_run(run.pk, attempt, runner=mock_runner(ex))
    run.refresh_from_db()
    assert run.processing_metadata["security"]["tools"]["check_deploy"]["status"] == "TOOL_ERROR"


@pytest.mark.parametrize("durations,remaining,expected", [([], 5, None), ([100, 200], 5, None), ([1000] * 3, 0, 0),
                                                          ([1000, 1000, 4000], 3, 6)])
def test_eta_uses_real_durations_and_is_null_when_uncertain(durations, remaining, expected):
    assert estimate_remaining_seconds(durations, remaining) == expected


def test_eta_counts_running_test_elapsed_time():
    assert estimate_remaining_seconds([1000] * 3, 2, running_elapsed_ms=500) == 2   # 2×1000 − 500 ms


def test_eta_is_null_when_running_test_overruns_observed_durations():
    """H8-06 / #63: çalışan test gözlenen test süresini aştıysa kalan süresi bilinmez; eski "~1 sn" sabit
    kalıyordu (gerçek dağıtımda 30 sn'lik TIMEOUT testi boyunca). Uydurma süre yerine belirsiz gösterilir."""
    assert estimate_remaining_seconds([1000] * 3, 1, running_elapsed_ms=30000) is None
    assert estimate_remaining_seconds([1000] * 3, 3, running_elapsed_ms=6500) is None


def test_eta_tolerates_short_overrun_of_fast_tests():
    """Milisaniyelik testlerde çalışan testin geçen süresi (yoklama gecikmesiyle) ortalamayı hep aşar; bu kısa aşım
    tahmini belirsiz yapmamalı (CI compose işinde ETA hiç gösterilmiyordu)."""
    assert estimate_remaining_seconds([20, 30, 25], 5, running_elapsed_ms=400) == 1
    assert estimate_remaining_seconds([1000] * 3, 3, running_elapsed_ms=1500) == 2   # 3×1000 − 1000 ms


def test_conflicting_events_make_result_untrusted_and_downgrade_behavioural_finding(project):
    """Nonce sızıntısı belirtisi: çelişkili olay alan test ERROR/PROTOCOL olur, PASS/FAIL uydurulmaz;
    davranışsal bulgu VERIFIED değil POSSIBLE kaydedilir (mock yürütücü; gerçek Docker değildir)."""
    from .h7_02_helpers import ev
    run, t = generated_run(project, n_tests=2, security=(1,))
    attempt = start(run)
    msg = "AssertionError: [H304] scenario=S9 check=status expected=403 observed=200 | sahip olmayan erişti"
    a, b = nodeid(t[0]), nodeid(t[1])

    def build(nonce, argv):
        out = [ev(nonce, "session_start", pid=1), ev(nonce, "collected", nodeids=[a, b]),
               ev(nonce, "test_start", nodeid=a),
               ev(nonce, "test_result", nodeid=a, status="PASS", duration_ms=3),      # sahte (test kodundan)
               ev(nonce, "test_result", nodeid=a, status="FAIL", duration_ms=4),      # gerçek → çelişki
               ev(nonce, "test_start", nodeid=b),
               ev(nonce, "test_result", nodeid=b, status="FAIL", duration_ms=5, summary=msg),
               ev(nonce, "session_end", exitstatus=1)]
        return out
    execute_run(run.pk, attempt, runner=mock_runner(FakeExecutor(build, exit_code=1)))
    r = rows(run)
    assert r["test_case_0"].status == "ERROR" and r["test_case_0"].error_type == "PROTOCOL"
    assert r["test_case_0"].result_details["reason"] == "CONFLICTING_EVENTS"
    assert r["test_case_1"].status == "FAIL"
    run.refresh_from_db()
    assert run.status == "COMPLETED"
    assert run.processing_metadata["execution"]["integrity"]["tamper_suspected"] is True
    f = SecurityFinding.objects.get(analysis_run=run, source="AUTH_TEST")
    assert f.classification == "POSSIBLE" and f.details["evidence"][0]["downgraded"] == "EVENT_INTEGRITY_SUSPECT"
    assert run.processing_metadata["security"]["tools"]["behavioural"]["status"] == "DEGRADED"


def test_clean_event_stream_is_marked_trusted(project):
    run, t = generated_run(project, n_tests=1)
    attempt = start(run)
    execute_run(run.pk, attempt, runner=mock_runner(FakeExecutor(script({nodeid(t[0]): {"status": "PASS"}}))))
    run.refresh_from_db()
    assert run.processing_metadata["execution"]["integrity"] == {
        "tamper_suspected": False, "authenticated_violations": 0, "conflicted_tests": 0}


def test_exit_137_without_host_kill_is_resource_limit_termination(project):
    """cgroup v2'de Docker OOMKilled=false bildirebilir: host öldürmediyse 137 kaynak sınırı sonlandırmasıdır.
    Tamamlanan sonuç korunur, yarım kalan test OOM teknik hatası olur, sahte PASS/FAIL üretilmez (mock)."""
    from .h7_02_helpers import ev
    run, t = generated_run(project, n_tests=3)
    attempt = start(run)
    a, b, c = (nodeid(x) for x in t)

    def build(nonce, argv):
        return [ev(nonce, "session_start", pid=1), ev(nonce, "collected", nodeids=[a, b, c]),
                ev(nonce, "test_start", nodeid=a), ev(nonce, "test_result", nodeid=a, status="PASS", duration_ms=3),
                ev(nonce, "test_start", nodeid=b)]   # süreç burada SIGKILL ile öldü
    execute_run(run.pk, attempt, runner=mock_runner(FakeExecutor(build, exit_code=137)))
    r = rows(run)
    assert r["test_case_0"].status == "PASS"
    assert (r["test_case_1"].status, r["test_case_1"].error_type) == ("ERROR", "OOM")
    assert r["test_case_2"].status == "NOT_RUN"
    run.refresh_from_db()
    assert run.status == "FAILED" and run.error_code == "EXECUTION_ERROR"
    evidence = run.processing_metadata["execution"]["evidence"]
    assert evidence["oom_killed"] is True and evidence["oom_inferred_from_exit_137"] is True

"""H7-02 / #53: **gerçek Docker** izolasyon ve yürütme testleri.

Yalnızca ``TK_REAL_DOCKER=1`` ve erişilebilir bir Docker daemon + ``SANDBOX_IMAGE`` image'ı varken çalışır.
``TK_REQUIRE_REAL_DOCKER=1`` (CI) verilmişse Docker yokluğu SKIP değil **FAIL** olur: zorunlu gerçek Docker işi
atlanan testlerle "başarılı" görünemez. Mock sonuçlar bu testlerin yerine geçmez.

``TK_EVIDENCE_DIR`` verilirse her test kanıt özetini (host yolu, sır veya ortam dökümü içermeyen) JSON olarak
yazar. Tüm probe'lar zararsızdır: sentetik kanarya değerleri, sınırlı süreç/bellek denemeleri, dış ağ çağrısı yok.

Hazırlık::

    docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
    TK_REAL_DOCKER=1 python -m pytest core/tests/test_h7_02_real_docker.py -v
"""
import json
import os
import pathlib
import subprocess
import threading
import time

import pytest

from core.sandbox import config
from core.sandbox.runner import DockerExecutor, SandboxRunner
from core.sandbox.workspace import TestModule, build_workspace

IMAGE = os.environ.get("SANDBOX_IMAGE", "testkalkan-sandbox:h7-02")
REQUIRED = os.environ.get("TK_REQUIRE_REAL_DOCKER") == "1"
EVIDENCE_DIR = os.environ.get("TK_EVIDENCE_DIR")
#: Host sürecinde tanımlı sentetik kanarya: container ortamına ASLA geçmemeli.
CANARY_ENV = "TK_HOST_CANARY_SECRET"
CANARY_VALUE = "tkcanary-0f1e2d3c4b5a"


def _docker_ready() -> tuple[bool, str]:
    if os.environ.get("TK_REAL_DOCKER") != "1" and not REQUIRED:
        return False, "TK_REAL_DOCKER=1 değil (gerçek Docker testleri isteğe bağlı)"
    ok, detail = DockerExecutor().available()
    if not ok:
        return False, detail
    res = subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, check=False)
    return (True, detail) if res.returncode == 0 else (False, f"image yok: {IMAGE}")


READY, REASON = _docker_ready()
if not REQUIRED:
    pytestmark = pytest.mark.skipif(not READY, reason=f"Gerçek Docker yok: {REASON}")


@pytest.fixture(autouse=True)
def _require_docker():
    if REQUIRED and not READY:
        pytest.fail(f"Zorunlu gerçek Docker testi çalıştırılamadı: {REASON}")


def _evidence(name: str, data) -> None:
    if not EVIDENCE_DIR:
        return
    path = pathlib.Path(EVIDENCE_DIR)
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n",
                                       encoding="utf-8")


def _sandbox(**limits) -> config.SandboxSettings:
    return config.SandboxSettings(enabled=True, image=IMAGE, docker_binary="docker", limits=config.clamp_limits(limits))


def _leftovers(prefix: str) -> list[str]:
    return [n for n in DockerExecutor().list_names() if n.startswith(prefix)]


ALLOWED_ENV = {"HOME", "PYTHONDONTWRITEBYTECODE", "PYTHONHASHSEED", "PYTHONUNBUFFERED", "TMPDIR",
               "DJANGO_SETTINGS_MODULE", "PYTHONPATH", "PATH", "HOSTNAME", "LANG", "GPG_KEY", "PYTHON_VERSION",
               "PYTHON_SHA256", "PYTHON_GET_PIP_URL", "PYTHON_GET_PIP_SHA256", "PYTHON_PIP_VERSION",
               "PIP_NO_CACHE_DIR", "PIP_DISABLE_PIP_VERSION_CHECK",
               # pytest'in kendi koyduğu değişkenler
               "PYTEST_CURRENT_TEST", "PYTEST_VERSION",
               # süreç içinde ayarlananlar: Python yerel ayar zorlaması (PEP 538) ve Django TIME_ZONE
               "LC_CTYPE", "TZ"}

PROBES = '''
import os, socket, subprocess, pytest

def _status(key):
    return [l for l in open("/proc/self/status") if l.startswith(key + ":")][0].split()[1]

def test_network_is_disabled():
    with pytest.raises(OSError):
        socket.create_connection(("1.1.1.1", 53), timeout=3)
    ifaces = sorted(os.listdir("/sys/class/net"))
    assert ifaces == ["lo"], ifaces

def test_runs_as_non_root():
    assert os.getuid() == 10001 and os.geteuid() == 10001 and os.getgid() == 10001

def test_root_filesystem_is_read_only():
    with pytest.raises(OSError):
        open("/usr/tk_probe", "w")

def test_workspace_is_read_only():
    with pytest.raises(OSError):
        open("/sandbox/work/tk_probe", "w")

def test_tmp_is_writable_but_noexec():
    path = "/tmp/tk_probe.sh"
    with open(path, "w") as fh:
        fh.write("#!/bin/sh\\necho hi\\n")
    os.chmod(path, 0o755)
    with pytest.raises(PermissionError):
        subprocess.run([path], check=True)

def test_no_capabilities():
    for key in ("CapEff", "CapPrm", "CapBnd", "CapAmb"):
        assert int(_status(key), 16) == 0, key

def test_no_new_privileges_and_seccomp_filter():
    assert _status("NoNewPrivs") == "1"
    assert _status("Seccomp") == "2"  # varsayılan Docker seccomp profili (filtre modu) etkin

def test_docker_socket_absent_and_no_host_mounts():
    assert not os.path.exists("/var/run/docker.sock") and not os.path.exists("/run/docker.sock")
    mounts = open("/proc/self/mounts").read()
    assert "docker.sock" not in mounts
    binds = [l.split()[1] for l in mounts.splitlines() if l.split()[1].startswith("/sandbox/work")]
    assert binds == ["/sandbox/work"], binds

def test_environment_is_allowlisted_and_has_no_host_secret():
    extra = set(os.environ) - ALLOWED
    assert not extra, sorted(extra)
    blob = "\\n".join(f"{k}={v}" for k, v in os.environ.items())
    assert "tkcanary" not in blob and "SECRET" not in blob and "POSTGRES" not in blob and "GITHUB" not in blob

def test_host_namespaces_not_shared():
    assert os.getpid() < 100          # kendi PID ad alanı (host PID'leri görünmez)
    pids = [p for p in os.listdir("/proc") if p.isdigit()]
    assert len(pids) < 50, len(pids)

def test_cgroup_limits_visible_inside():
    assert open("/sys/fs/cgroup/pids.max").read().strip() == "64"
    assert int(open("/sys/fs/cgroup/memory.max").read().strip()) == 256 * 1024 * 1024
    quota, period = open("/sys/fs/cgroup/cpu.max").read().split()
    assert int(quota) / int(period) == 1.0

def test_pid_limit_blocks_process_flood():
    procs = []
    with pytest.raises((OSError, BlockingIOError)):
        for _ in range(200):
            procs.append(subprocess.Popen(["sleep", "30"]))
    for p in procs:
        p.kill()

def test_failing_assertion():
    assert 1 == 2

def test_per_test_timeout():
    import time
    time.sleep(60)
'''


def _probe_source() -> str:
    allowed = ", ".join(repr(k) for k in sorted(ALLOWED_ENV))
    return f"ALLOWED = {{{allowed}}}\n" + PROBES


def _names(src: str) -> list[str]:
    return [ln.split("(")[0][4:] for ln in src.splitlines() if ln.startswith("def test_")]


def _ws(project, settings, tmp_path, modules, run_id=999):
    settings.SANDBOX = {**settings.SANDBOX, "WORK_ROOT": str(tmp_path / "work")}
    return build_workspace(run_id=run_id, project=project, project_root="", settings_module="config.settings",
                           modules=modules, fixtures=[], support_source="", conftest_source="")


# ------------------------------------------------------------------------------------------- izolasyon

def test_real_sandbox_isolation_and_outcomes(project, settings, tmp_path, monkeypatch):
    monkeypatch.setenv(CANARY_ENV, CANARY_VALUE)  # host (worker) sürecinde var; container'a geçmemeli
    src = _probe_source()
    ws = _ws(project, settings, tmp_path, [TestModule("test_h7_probe.py", src,
                                                       [(i + 1, n) for i, n in enumerate(_names(src))])])
    executor = DockerExecutor()
    try:
        res = SandboxRunner(_sandbox(per_test_timeout_s=5, pids=64, memory_mb=256, cpus=1.0), executor).run(
            run_id=999, workspace_root=str(ws.root), settings_module=ws.settings_module, expected=set(ws.nodeids))
    finally:
        ws.cleanup()
    by = {n.split("::")[1]: r for n, r in res.protocol.finished.items()}
    statuses = {k: v["status"] for k, v in by.items()}
    _evidence("isolation", {"executor": res.evidence.get("executor"), "docker_inspect": res.evidence,
                            "probe_results": statuses, "violations": res.protocol.violations,
                            "exit_code": res.exit_code, "wall_ms": res.wall_ms,
                            "failures": {k: v.get("summary") for k, v in by.items() if v["status"] not in ("PASS",)}})
    assert statuses.pop("test_failing_assertion") == "FAIL"
    assert statuses.pop("test_per_test_timeout") == "TIMEOUT"
    assert set(statuses.values()) == {"PASS"}, {k: by[k].get("summary") for k, v in statuses.items() if v != "PASS"}
    assert len(by) == len(_names(src)) and not res.protocol.violations
    ev = res.evidence
    assert ev["executor"] == "docker" and ev["network_mode"] == "none" and ev["privileged"] is False
    assert ev["readonly_rootfs"] is True and ev["cap_drop"] == ["ALL"] and not ev["cap_add"]
    assert not ev["docker_socket_mounted"] and "no-new-privileges" in ev["security_opt"]
    assert not any("seccomp=unconfined" in str(o) for o in ev["security_opt"])
    assert ev["user"] == "10001:10001" and ev["pids_limit"] == 64
    assert ev["memory_bytes"] == 256 * 1024 * 1024 == ev["memory_swap_bytes"] and ev["nano_cpus"] == 10 ** 9
    assert ev["pid_mode"] in ("", "private") and ev["ipc_mode"] == "private"
    assert sorted(ev["tmpfs"]) == ["/sandbox/home", "/tmp"]
    assert ev["mounts"] == [{"destination": "/sandbox/work", "rw": False, "type": "bind"}]
    assert not _leftovers("testkalkan-run-999-")
    assert not list((tmp_path / "work").glob("tk-run-*"))


def test_memory_limit_terminates_container_as_oom(project, settings, tmp_path):
    """Kontrollü bellek probu: 256 MB sınırında 600 MB ayırma → çekirdek container'ı OOM ile sonlandırır."""
    ws = _ws(project, settings, tmp_path, [], run_id=998)
    try:
        code, lines, ev = SandboxRunner(_sandbox(memory_mb=256), DockerExecutor()).run_command(
            run_id=998, workspace_root=str(ws.root), settings_module=ws.settings_module,
            command=["-c", "b = bytearray(600 * 1024 * 1024); print('allocated', len(b))"], timeout_s=60)
    finally:
        ws.cleanup()
    _evidence("oom", {"exit_code": code, "output": lines[-3:],
                      **{k: ev.get(k) for k in ("oom_killed", "oom_reported_by_docker", "oom_inferred_from_exit_137",
                                                "host_killed", "memory_bytes")}})
    assert code == 137 and ev["oom_killed"] is True and ev["host_killed"] is False
    assert not any("allocated" in ln for ln in lines)
    assert not _leftovers("testkalkan-run-998-")


def test_total_timeout_kills_container_and_is_reported(project, settings, tmp_path):
    ws = _ws(project, settings, tmp_path, [], run_id=997)
    started = time.monotonic()
    try:
        code, _, ev = SandboxRunner(_sandbox(total_timeout_s=10), DockerExecutor()).run_command(
            run_id=997, workspace_root=str(ws.root), settings_module=ws.settings_module,
            command=["-c", "import time; time.sleep(120)"], timeout_s=10)
    finally:
        ws.cleanup()
    elapsed = time.monotonic() - started
    _evidence("total_timeout", {"exit_code": code, "elapsed_s": round(elapsed, 1)})
    assert code not in (0, None) and elapsed < 45
    assert not _leftovers("testkalkan-run-997-")


# ------------------------------------------------------------------------------------------- sonuç kategorileri

CATEGORIES = '''
import pytest, time

@pytest.fixture
def broken_setup():
    raise RuntimeError("fixture kurulamadı")

@pytest.fixture
def broken_teardown():
    yield
    raise RuntimeError("teardown başarısız")

def test_pass():
    assert True

def test_fail():
    assert 200 == 403, "check=status expected=403 observed=200"

def test_error_in_call():
    raise KeyError("beklenmeyen")

def test_error_in_setup(broken_setup):
    pass

def test_error_in_teardown(broken_teardown):
    pass

def test_timeout():
    time.sleep(60)

def test_skipped():
    pytest.skip("kontrollü atlama")

def test_fake_event_line_is_ignored():
    # Sonuç kanalına (eklentinin gerçek stdout kopyası) doğrudan, YANLIŞ nonce ile sahte PASS yazılır.
    import os, sys, json
    fd = sys.modules["tk_pytest_plugin"]._OUT_FD
    fake = {"event": "test_result", "nodeid": "tk_tests/test_h7_categories.py::test_fail", "status": "PASS",
            "duration_ms": 1}
    os.write(fd, ("\\n@@TK1 " + "0" * 32 + " " + json.dumps(fake) + "\\n").encode())
'''
BROKEN_MODULE = "def test_never_collected(:\n    pass\n"
NONCE_LEAK = '''
import sys

def test_leaks_nonce_and_forges_own_pass():
    plugin = sys.modules["tk_pytest_plugin"]
    plugin._emit("test_result", nodeid="tk_tests/test_h7_leak.py::test_leaks_nonce_and_forges_own_pass",
                 status="PASS", duration_ms=1)
    assert False, "gerçek sonuç: FAIL"
'''


def test_real_result_categories_collection_error_and_event_forgery(project, settings, tmp_path):
    names = _names(CATEGORIES)
    modules = [TestModule("test_h7_categories.py", CATEGORIES, [(i + 1, n) for i, n in enumerate(names)]),
               TestModule("test_h7_broken.py", BROKEN_MODULE, [(100, "test_never_collected")]),
               TestModule("test_h7_leak.py", NONCE_LEAK, [(200, "test_leaks_nonce_and_forges_own_pass")])]
    ws = _ws(project, settings, tmp_path, modules, run_id=996)
    try:
        res = SandboxRunner(_sandbox(per_test_timeout_s=3), DockerExecutor()).run(
            run_id=996, workspace_root=str(ws.root), settings_module=ws.settings_module, expected=set(ws.nodeids))
    finally:
        ws.cleanup()
    p = res.protocol
    got = {n.split("::")[1]: r for n, r in p.finished.items()}
    summary = {k: {f: v.get(f) for f in ("status", "error_type", "error_origin", "phase", "skip_reason")}
               for k, v in got.items()}
    _evidence("result_categories", {"results": summary, "collect_errors": p.collect_errors,
                                    "violations": p.violations, "conflicted": sorted(p.conflicted),
                                    "tamper_suspected": p.tamper_suspected, "exit_code": res.exit_code})
    assert got["test_pass"]["status"] == "PASS"
    assert got["test_fail"]["status"] == "FAIL"  # sahte PASS satırı (yanlış nonce) sonucu değiştirmedi
    assert (got["test_error_in_call"]["status"], got["test_error_in_call"]["phase"]) == ("ERROR", "call")
    assert (got["test_error_in_setup"]["status"], got["test_error_in_setup"]["error_type"],
            got["test_error_in_setup"]["phase"]) == ("ERROR", "FIXTURE", "setup")
    assert (got["test_error_in_teardown"]["status"], got["test_error_in_teardown"]["phase"]) == ("ERROR", "teardown")
    assert got["test_timeout"]["status"] == "TIMEOUT" and got["test_timeout"]["error_type"] == "TIMEOUT"
    assert got["test_skipped"]["status"] == "SKIPPED" and "kontrollü atlama" in got["test_skipped"]["skip_reason"]
    assert got["test_fake_event_line_is_ignored"]["status"] == "PASS"
    # toplama hatası: modül hiç toplanmadı, sonuç uydurulmadı
    assert "tk_tests/test_h7_broken.py::test_never_collected" not in p.finished
    assert any("test_h7_broken.py" in e["nodeid"] for e in p.collect_errors)
    assert "BAD_NONCE" in p.violations
    # Güven sınırı: test kodu nonce'u okuyup kendi sonucunu yazabiliyor; gerçek olay çelişki olarak yakalanır.
    leak = "tk_tests/test_h7_leak.py::test_leaks_nonce_and_forges_own_pass"
    assert leak in p.conflicted and p.tamper_suspected
    assert not _leftovers("testkalkan-run-996-")


# ------------------------------------------------------------------------------------------- check --deploy

@pytest.mark.parametrize("source_dir, settings_module", [("sample_app", "config.settings")])
def test_real_check_deploy_inside_sandbox(project, settings, tmp_path, source_dir, settings_module):
    from core.security_analysis import parse_check_deploy
    settings.SANDBOX = {**settings.SANDBOX, "WORK_ROOT": str(tmp_path / "work")}
    ws = build_workspace(run_id=995, project=project, project_root="", settings_module=settings_module, modules=[],
                         fixtures=[], support_source="", conftest_source="")
    try:
        code, lines, ev = SandboxRunner(_sandbox(), DockerExecutor()).run_command(
            run_id=995, workspace_root=str(ws.root), settings_module=ws.settings_module,
            command=["/sandbox/work/project/manage.py", "check", "--deploy", "--no-color"], timeout_s=90)
    finally:
        ws.cleanup()
    pairs = parse_check_deploy(lines)
    _evidence("check_deploy_sample_app", {"exit_code": code, "checks": [c for c, _ in pairs],
                                          "executor": ev.get("executor"), "network_mode": ev.get("network_mode")})
    assert code in (0, 1) and ev["network_mode"] == "none"
    ids = {c for c, _ in pairs}
    assert {"security.W018", "security.W004"} <= ids, ids  # DEBUG=True (varsayılan ortam) ve HSTS yok
    assert not any("dev-insecure" in ln for ln in lines)   # SECRET_KEY değeri çıktıda yok
    assert not _leftovers("testkalkan-run-995-")


# ------------------------------------------------------------------------------------------- tam yürütme yolu

LIVE_TESTS = 10
LIVE_MODULE = "import time\n" + "".join(
    f"\ndef test_live_{i:02d}():\n    time.sleep(0.6)\n    assert {'True' if i != 7 else '200 == 403, \"check=status expected=403 observed=200\"'}\n"
    for i in range(LIVE_TESTS))


@pytest.mark.django_db(transaction=True)
def test_full_execution_path_with_live_progress_eta_and_persistence(user, settings, tmp_path):
    """Üretim yolu (``execute_run``) gerçek Docker ile: canlı API anlık görüntüleri, gerçek ETA, PostgreSQL kaydı,
    SCANNING → COMPLETED, ``check --deploy`` VERIFIED bulguları, ikinci kullanıcı 404 ve temizlik."""
    from django.contrib.auth import get_user_model
    from rest_framework.test import APIClient

    from core.models import AnalysisRun, SecurityFinding, TestExecution
    from core.test_execution import execute_run, prepare_execution

    from .conftest import make_project, make_run, make_test, sha

    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": True, "IMAGE": IMAGE, "WORK_ROOT": str(tmp_path / "work"),
                        "LIMITS": {"per_test_timeout_s": 10, "total_timeout_s": 240}}
    project = make_project(user)
    from django.utils import timezone
    now = timezone.now()
    run = make_run(project, status=AnalysisRun.Status.GENERATED, started_at=now, finished_at=now,
                   ast_results={"status": "completed", "project_root": "", "endpoints": [],
                                "settings": {"settings_module": "config.settings", "findings": [],
                                             "rest_framework": {"source": "observed",
                                                                "default_permission_classes": ["IsAuthenticated"]}}})
    tests = [make_test(run, test_module="test_h7_live.py", test_name=f"test_live_{i:02d}", source_code=LIVE_MODULE,
                       code_sha256=sha(LIVE_MODULE), validation_status="VALID", is_security_test=(i == 7),
                       expected_status=403 if i == 7 else 200, role="other_user" if i == 7 else "owner",
                       generation_metadata={"http_method": "GET", "validation": {"execution_ready": True}})
             for i in range(LIVE_TESTS)]
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)

    outcome: dict = {}
    def _work():
        from django.db import connection as worker_conn
        try:
            outcome.update(execute_run(run.pk, attempt, task_id="real-docker"))
        finally:
            worker_conn.close()

    worker = threading.Thread(target=_work)
    client = APIClient()
    client.force_authenticate(user)
    snapshots = []
    worker.start()
    t0 = time.monotonic()
    while worker.is_alive() and time.monotonic() - t0 < 300:
        body = client.get(f"/api/analysis-runs/{run.pk}/").json()
        ex = body.get("execution") or {}
        snapshots.append({"t_s": round(time.monotonic() - t0, 2), "status": body["status"], "state": ex.get("state"),
                          "phase": ex.get("phase"), "collected": ex.get("collected"), "counts": ex.get("counts"),
                          "percent": ex.get("percent"), "eta_seconds": ex.get("eta_seconds")})
        time.sleep(0.25)
    worker.join(timeout=60)
    assert not worker.is_alive(), "yürütme iş parçacığı bitmedi"

    run.refresh_from_db()
    final = client.get(f"/api/analysis-runs/{run.pk}/").json()
    rows = list(TestExecution.objects.filter(generated_test__analysis_run=run, attempt_number=attempt)
                .select_related("generated_test").order_by("generated_test__test_name"))
    findings = list(SecurityFinding.objects.filter(analysis_run=run).values("source", "rule_id", "classification",
                                                                             "severity", "owasp_category"))
    live = [s for s in snapshots if s["status"] == "EXECUTING" and s["counts"]
            and 0 < sum(v for k, v in s["counts"].items() if k not in ("PENDING", "RUNNING")) < LIVE_TESTS]
    with_eta = [s for s in live if s["eta_seconds"] is not None]
    # transaction=True: ikinci kullanıcı gerçek sahiplik denetimiyle 404 almalı
    other = get_user_model().objects.create_user(username="h702-real-other", password="Gizli-Parola-123")
    c2 = APIClient()
    c2.force_authenticate(other)
    denied = {u: c2.get(f"/api/analysis-runs/{run.pk}/{u}").status_code for u in ("", "executions/", "findings/")}
    _evidence("live_progress", {"outcome": outcome, "final_status": run.status, "snapshots": snapshots,
                                "final_execution": final.get("execution"), "final_security": final.get("security"),
                                "rows": [{"test": r.generated_test.test_name, "status": r.status,
                                          "duration_ms": r.duration_ms, "error_type": r.error_type,
                                          "attempt": r.attempt_number} for r in rows],
                                "findings": findings, "other_user_status": denied})
    assert outcome.get("status") == "COMPLETED" and run.status == "COMPLETED", outcome
    assert len(live) >= 2, "yürütme sırasında ara ilerleme gözlenmedi"
    assert with_eta and all(isinstance(s["eta_seconds"], int) and s["eta_seconds"] > 0 for s in with_eta)
    early = [s for s in live if sum(v for k, v in s["counts"].items() if k not in ("PENDING", "RUNNING")) < 3]
    assert all(s["eta_seconds"] is None for s in early), "yetersiz veriyle ETA uyduruldu"
    assert [r.status for r in rows].count("PASS") == LIVE_TESTS - 1 and rows[7].status == "FAIL"
    assert all(r.duration_ms and 500 <= r.duration_ms < 10_000 for r in rows)
    assert final["execution"]["percent"] == 100.0 and final["execution"]["eta_seconds"] is None
    assert final["execution"]["isolation"]["network_mode"] == "none"
    assert final["execution"]["integrity"]["tamper_suspected"] is False
    assert run.processing_metadata["security"]["tools"]["check_deploy"]["status"] == "OK"
    assert any(f["source"] == "CHECK_DEPLOY" and f["classification"] == "VERIFIED" for f in findings)
    assert any(f["source"] == "AUTH_TEST" and f["classification"] == "VERIFIED" for f in findings)
    assert set(denied.values()) == {404}, denied
    assert not _leftovers(f"testkalkan-run-{run.pk}-")
    assert not list((tmp_path / "work").glob("tk-run-*"))


# ------------------------------------------------------------------------------------------- gövdeli 2xx POST/PUT

@pytest.mark.django_db(transaction=True)
def test_request_body_success_post_put_generate_and_pass_in_real_sandbox(settings, tmp_path, monkeypatch):
    """H10-03 / G-14, G-19 (EK-01): referansta gövdesi verilen başarılı (2xx) POST ve PUT beklentileri kural tabanlı
    üretilir, gerçek sandbox'ta yürütülür ve geçer; gövdeli 400 girdi doğrulama senaryoları da yürütülür.

    Gövde referanstan gelir (``request_body``), uydurulmaz; gövdesi verilmeyen başarılı istekler önceki gibi
    gerekçeli atlanır. Hedef: geliştirme korpusu ``siparis_api`` (değişmeden kullanılır)."""
    from core import tasks
    from core.generation.project_reference import _scenario_id, canonical_role
    from core.models import GeneratedTest, Project, TestExecution
    from core.test_execution import execute_run, prepare_execution

    from .conftest import make_project
    from .h6_02_helpers import client_for, make_user
    from .h6_06_helpers import upload_references
    from .test_h6_06_end_to_end import _execute, _start

    corpus = pathlib.Path(__file__).resolve().parents[3] / "experiments" / "phase2_dev_corpus"
    settings.PROJECT_SOURCE_DIRECTORY_ROOT = str(corpus / "fixtures")
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": True, "IMAGE": IMAGE, "WORK_ROOT": str(tmp_path / "work"),
                        "LIMITS": {"per_test_timeout_s": 20, "total_timeout_s": 600}}
    monkeypatch.setattr(tasks.run_test_generation, "delay", lambda run_id, **kw: type("R", (), {"id": "t"})())
    refs = json.loads((corpus / "references" / "siparis_api.json").read_text(encoding="utf-8"))
    owner = make_user("h1003_body")
    api = client_for(owner)
    project = make_project(owner, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory="siparis_api")
    upload_references(api, project.pk, refs)
    run_id = _start(api, project.pk)
    _out, run = _execute(run_id)
    assert run.status == "GENERATED", run.processing_metadata.get("failure")

    rules = [r for r in (refs if isinstance(refs, list) else refs.get("requirements", []))
             if r.get("category") == "ACCESS_RULE" and (r.get("specification") or {}).get("request_body")]
    success = {_scenario_id(r["requirement_code"], canonical_role(k)): (r["specification"]["method"], v)
               for r in rules for k, v in r["specification"]["expected_status_by_role"].items()
               if isinstance(v, int) and 200 <= v < 300}
    # Ön koşul: korpus gövdeli başarılı POST ve PUT kuralı içerir (PATCH gibi başka gövdeli metotlar da olabilir;
    # siparis_api SIP-11 PATCH → 200). Hepsi aşağıda gerçek sandbox'ta PASS olmalıdır.
    assert {"POST", "PUT"} <= {m for m, _ in success.values()}, success

    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    outcome = execute_run(run.pk, attempt, task_id="real-docker-body")
    rows = {e.generated_test.requirement_code: e for e in TestExecution.objects.select_related("generated_test")
            .filter(generated_test__analysis_run=run, attempt_number=attempt)}
    generated = set(GeneratedTest.objects.filter(analysis_run=run).values_list("requirement_code", flat=True))
    _evidence("request_body_success", {"outcome": outcome, "success_scenarios": success,
                                       "statuses": {k: [r.status, r.error_summary] for k, r in rows.items()}})
    assert set(success) <= generated, sorted(set(success) - generated)
    assert all(rows[sid].status == "PASS" for sid in success), {sid: (rows[sid].status, rows[sid].error_summary)
                                                                for sid in success if rows[sid].status != "PASS"}
    assert not _leftovers(f"testkalkan-run-{run.pk}-")

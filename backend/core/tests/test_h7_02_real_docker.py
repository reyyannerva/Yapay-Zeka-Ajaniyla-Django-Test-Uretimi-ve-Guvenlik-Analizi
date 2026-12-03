"""H7-02 / #53: **gerçek Docker** izolasyon ve yürütme testleri.

Yalnızca ``TK_REAL_DOCKER=1`` ve erişilebilir bir Docker daemon + ``SANDBOX_IMAGE`` image'ı varken çalışır.
Aksi hâlde açıkça SKIP edilir — mock sonuçlar bu testlerin yerine geçmez ve gerçek Docker kanıtı sayılmaz.

Hazırlık::

    docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
    TK_REAL_DOCKER=1 python -m pytest core/tests/test_h7_02_real_docker.py -v
"""
import os

import pytest

from core.sandbox import config
from core.sandbox.runner import DockerExecutor, SandboxRunner
from core.sandbox.workspace import TestModule, build_workspace

IMAGE = os.environ.get("SANDBOX_IMAGE", "testkalkan-sandbox:h7-02")


def _docker_ready() -> tuple[bool, str]:
    if os.environ.get("TK_REAL_DOCKER") != "1":
        return False, "TK_REAL_DOCKER=1 değil (gerçek Docker testleri isteğe bağlı)"
    ok, detail = DockerExecutor().available()
    return ok, detail


READY, REASON = _docker_ready()
pytestmark = pytest.mark.skipif(not READY, reason=f"Gerçek Docker yok: {REASON}")

PROBES = '''
import os, socket, subprocess, pytest

def test_network_is_disabled():
    with pytest.raises(OSError):
        socket.create_connection(("1.1.1.1", 53), timeout=3)

def test_runs_as_non_root():
    assert os.getuid() == 10001 and os.geteuid() == 10001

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
    caps = [l for l in open("/proc/self/status") if l.startswith("CapEff")][0].split()[1]
    assert int(caps, 16) == 0

def test_no_new_privileges():
    flag = [l for l in open("/proc/self/status") if l.startswith("NoNewPrivs")][0].split()[1]
    assert flag == "1"

def test_docker_socket_absent_and_env_clean():
    assert not os.path.exists("/var/run/docker.sock")
    assert "SECRET_KEY" not in os.environ and "DATABASE_URL" not in os.environ

def test_pid_limit_blocks_fork_bomb():
    procs = []
    with pytest.raises((OSError, BlockingIOError)):
        for _ in range(2000):
            procs.append(subprocess.Popen(["sleep", "30"]))
    for p in procs:
        p.kill()

def test_failing_assertion():
    assert 1 == 2

def test_per_test_timeout():
    import time
    time.sleep(60)
'''


@pytest.fixture
def ws(project, settings, tmp_path):
    settings.SANDBOX = {**settings.SANDBOX, "WORK_ROOT": str(tmp_path / "work")}
    names = [ln.split("(")[0][4:] for ln in PROBES.splitlines() if ln.startswith("def test_")]
    w = build_workspace(run_id=999, project=project, project_root="", settings_module="config.settings",
                        modules=[TestModule("test_h7_probe.py", PROBES, [(i + 1, n) for i, n in enumerate(names)])],
                        fixtures=[], support_source="", conftest_source="")
    yield w
    w.cleanup()


def test_real_sandbox_isolation_and_outcomes(ws):
    sandbox = config.SandboxSettings(enabled=True, image=IMAGE, docker_binary="docker",
                                     limits=config.clamp_limits({"per_test_timeout_s": 5, "pids": 64}))
    executor = DockerExecutor()
    res = SandboxRunner(sandbox, executor).run(run_id=999, workspace_root=str(ws.root),
                                               settings_module=ws.settings_module, expected=set(ws.nodeids))
    by = {n.split("::")[1]: r["status"] for n, r in res.protocol.finished.items()}
    assert by.pop("test_failing_assertion") == "FAIL"
    assert by.pop("test_per_test_timeout") == "TIMEOUT"
    assert set(by.values()) == {"PASS"}, by
    ev = res.evidence
    assert ev["executor"] == "docker" and ev["network_mode"] == "none" and ev["privileged"] is False
    assert ev["readonly_rootfs"] is True and ev["cap_drop"] == ["ALL"] and not ev["docker_socket_mounted"]
    assert ev["user"] == "10001:10001" and ev["pids_limit"] == 64
    assert not [n for n in executor.list_names() if n.startswith("testkalkan-run-999-")]  # container silindi

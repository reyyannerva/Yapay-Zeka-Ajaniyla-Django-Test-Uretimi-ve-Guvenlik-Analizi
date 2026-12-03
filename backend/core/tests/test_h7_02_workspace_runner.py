"""H7-02 / #53: güvenli çalışma alanı ve runner orkestrasyonu (**mock** yürütücü; Docker çağrılmaz)."""
import hashlib
import io
import stat
import zipfile
from pathlib import Path

import pytest
from django.core.files.base import ContentFile

from core.models import GeneratedTest, Project
from core.sandbox import config
from core.sandbox.runner import SandboxError, SandboxRunner, isolation_evidence
from core.sandbox.workspace import (TestModule, WorkspaceError, WorkspaceLimits, build_workspace, group_modules,
                                    remove_workspace, sandbox_settings_source)

from .conftest import make_project, make_test
from .h7_02_helpers import FakeExecutor, ev, script

SUPPORT = "# h304 destek\n"
CONFTEST = "# conftest\n"


@pytest.fixture(autouse=True)
def _work_root(settings, tmp_path):
    settings.SANDBOX = {**settings.SANDBOX, "WORK_ROOT": str(tmp_path / "work")}


def build(project, modules=(), root="", **kw):
    return build_workspace(run_id=7, project=project, project_root=root, settings_module="config.settings",
                           modules=list(modules), fixtures=["users"], support_source=SUPPORT,
                           conftest_source=CONFTEST, **kw)


def zip_project(user, entries: dict, symlinks=()):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
        for name in symlinks:
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(info, "/etc/passwd")
    return make_project(user, source_type=Project.SourceType.ARCHIVE, source_directory=None,
                        source_archive=ContentFile(buf.getvalue(), name="p.zip"),
                        archive_sha256=hashlib.sha256(buf.getvalue()).hexdigest())


def test_directory_workspace_layout_and_nodeids(project):
    mod = TestModule("test_h7_x.py", "def test_a():\n    assert 1\n", [(11, "test_a")])
    ws = build(project, [mod])
    try:
        assert (ws.root / "project" / "manage.py").is_file()
        assert (ws.root / "tk_tests" / "test_h7_x.py").read_text() == mod.code
        assert (ws.root / "tk_tests" / "conftest.py").read_text() == CONFTEST
        assert (ws.root / "tk_tests" / "h304_support.py").read_text() == SUPPORT
        assert (ws.root / "tk_runner" / "tk_pytest_plugin.py").is_file()
        shim = (ws.root / "tk_runner" / "tk_sandbox_settings.py").read_text()
        assert "from config.settings import *" in shim and "sqlite3" in shim and "'PASSWORD'" not in shim and "'HOST'" not in shim
        assert ws.nodeids == {"tk_tests/test_h7_x.py::test_a": 11}
        assert ws.settings_module == "tk_sandbox_settings"
        assert not list((ws.root / "project").rglob("__pycache__"))
    finally:
        ws.cleanup()
    assert not ws.root.exists()


def test_archive_unsafe_entries_are_skipped_and_original_upload_unchanged(user):
    p = zip_project(user, {"app/manage.py": "x", "app/core/views.py": "y", "../evil.py": "z", "/abs.py": "z",
                           "app/.bandit": "[bandit]\nskips=B602", "app/conftest.py": "import os",
                           "app/pytest.ini": "[pytest]", "app/.git/config": "x", "app/big.bin": "x"},
                    symlinks=["app/link.py"])
    with p.source_archive.open("rb") as fh:
        before = hashlib.sha256(fh.read()).hexdigest()
    ws = build(p, root="app")
    try:
        files = sorted(x.relative_to(ws.root / "project").as_posix() for x in (ws.root / "project").rglob("*")
                       if x.is_file())
        assert files == ["core/views.py", "manage.py"]
        reasons = {e["reason"] for e in ws.skipped_entries}
        assert "SYMLINK" in reasons
        assert all("evil" not in str(e) for e in ws.skipped_entries)
    finally:
        ws.cleanup()
    with p.source_archive.open("rb") as fh:
        assert hashlib.sha256(fh.read()).hexdigest() == before


def test_resource_limits_are_enforced_and_workspace_removed(user, tmp_path):
    p = zip_project(user, {"manage.py": "x", **{f"m{i}.py": "x" for i in range(10)}})
    with pytest.raises(WorkspaceError) as exc:
        build(p, limits=WorkspaceLimits(max_files=5))
    assert exc.value.code == "RESOURCE_LIMIT"
    assert not list((tmp_path / "work").glob("tk-run-*"))  # yarım çalışma alanı bırakılmaz


def test_missing_manage_py_and_bad_settings_are_rejected(user):
    p = zip_project(user, {"core/views.py": "x"})
    with pytest.raises(WorkspaceError):
        build(p)
    with pytest.raises(WorkspaceError):
        sandbox_settings_source("config.settings; import os")


def test_remove_workspace_only_deletes_sandbox_dirs(tmp_path):
    victim = tmp_path / "work" / "important"
    victim.mkdir(parents=True)
    with pytest.raises(WorkspaceError):
        remove_workspace(victim)
    with pytest.raises(WorkspaceError):
        remove_workspace(Path("/tmp/tk-run-1-x"))  # çalışma kökü dışında
    assert victim.exists()


def test_group_modules_rejects_conflicts_and_unsafe_names(run):
    a = make_test(run, test_module="test_ok.py", test_name="test_a", source_code="A")
    b = make_test(run, test_module="test_ok.py", test_name="test_b", source_code="A")
    c1 = make_test(run, test_module="test_conflict.py", test_name="test_c", source_code="C1")
    c2 = make_test(run, test_module="test_conflict.py", test_name="test_d", source_code="C2")
    # Veritabanı kısıtı bu adı zaten reddeder; group_modules ikinci savunma hattıdır (kaydedilmemiş nesne).
    bad = GeneratedTest(pk=10**9, analysis_run=run, test_module="../evil.py", test_name="test_e", source_code="E")
    modules, rejected = group_modules([a, b, c1, c2, bad])
    assert [(m.module, [n for _, n in m.tests]) for m in modules] == [("test_ok.py", ["test_a", "test_b"])]
    assert {(r["generated_test"], r["reason"]) for r in rejected} == {
        (c1.pk, "MODULE_CONFLICT"), (c2.pk, "MODULE_CONFLICT"), (bad.pk, "UNSAFE_NAME")}


# --------------------------------------------------------------------------------------- runner (mock)

def runner(executor, **limits):
    s = config.SandboxSettings(enabled=True, image="testkalkan-sandbox:h7-02", docker_binary="docker",
                               limits=config.SandboxLimits(**limits) if limits else config.SandboxLimits())
    return SandboxRunner(s, executor)


A = "tk_tests/test_m.py::test_a"


def test_runner_refuses_when_disabled_or_docker_unavailable():
    off = SandboxRunner(config.SandboxSettings(enabled=False, image="x", docker_binary="docker",
                                               limits=config.SandboxLimits()), FakeExecutor())
    with pytest.raises(SandboxError) as e:
        off.ensure_available()
    assert e.value.code == "SANDBOX_UNAVAILABLE"
    with pytest.raises(SandboxError):
        runner(FakeExecutor(available=False)).ensure_available()


def test_runner_streams_events_sends_nonce_on_stdin_and_always_removes_container():
    ex = FakeExecutor(script({A: {"status": "PASS"}}), inspect={"HostConfig": {"NetworkMode": "none"}, "State": {}})
    seen = []
    res = runner(ex).run(run_id=3, workspace_root="/w/tk-run-3", settings_module="tk_sandbox_settings",
                         expected={A}, on_event=lambda e: seen.append((e.kind, e.nodeid)),
                         on_collected=lambda ids: seen.append(("collected", tuple(ids))))
    assert seen == [("collected", (A,)), ("start", A), ("result", A)]
    assert len(ex.procs[0].nonce) == 32 and ex.procs[0].nonce not in " ".join(ex.started[0])
    assert ex.removed and ex.removed[0].startswith("testkalkan-run-3-")
    assert res.evidence["executor"] == "mock" and res.evidence["network_mode"] == "none"
    assert "--continue-on-collection-errors" in ex.started[0]


def test_runner_kills_on_output_limit_and_masks_output_tail():
    noisy = lambda n, a: [b"Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOjF9.c2lnbmF0dXJlXzEyMzQ1Njc4OQ\n"] + \
        [b"x" * 1000 + b"\n"] * 200  # noqa: E731
    ex = FakeExecutor(noisy)
    res = runner(ex, output_bytes=64 * 1024).run(run_id=4, workspace_root="/w/tk-run-4",
                                                 settings_module="tk_sandbox_settings", expected={A})
    assert res.output_truncated and ex.killed and ex.removed
    assert not any("eyJzdWIiOjF9" in line for line in res.output_tail)


def test_runner_removes_container_even_if_callback_raises():
    ex = FakeExecutor(script({A: {"status": "PASS"}}))

    def boom(_):
        raise RuntimeError("db down")
    with pytest.raises(RuntimeError):
        runner(ex).run(run_id=5, workspace_root="/w/tk-run-5", settings_module="tk_sandbox_settings",
                       expected={A}, on_event=boom)
    assert ex.removed


def test_isolation_evidence_summarises_inspect_without_host_paths():
    info = {"Config": {"User": "10001:10001"}, "State": {"OOMKilled": True, "ExitCode": 137},
            "HostConfig": {"NetworkMode": "none", "Privileged": False, "ReadonlyRootfs": True, "CapDrop": ["ALL"],
                           "SecurityOpt": ["no-new-privileges"], "PidsLimit": 256, "Memory": 805306368,
                           "Tmpfs": {"/tmp": "rw,noexec"}},
            "Mounts": [{"Type": "bind", "Source": "/srv/secret/host/path", "Destination": "/sandbox/work", "RW": False}]}
    e = isolation_evidence(info)
    assert e["oom_killed"] and e["readonly_rootfs"] and e["cap_drop"] == ["ALL"] and not e["docker_socket_mounted"]
    assert "/srv/secret" not in str(e)
    assert isolation_evidence(None) == {"available": False}


def test_forged_events_from_container_are_counted_as_violations():
    forged = script({A: {"status": "PASS"}}, extra=[ev("wrongnonce", "test_result", nodeid=A, status="FAIL",
                                                       duration_ms=1)])
    res = runner(FakeExecutor(forged)).run(run_id=6, workspace_root="/w/tk-run-6",
                                           settings_module="tk_sandbox_settings", expected={A})
    assert res.protocol.finished[A]["status"] == "PASS" and "BAD_NONCE" in res.protocol.violations

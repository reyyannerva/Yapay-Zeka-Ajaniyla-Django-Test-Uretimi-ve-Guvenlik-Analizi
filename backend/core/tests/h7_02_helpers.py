"""H7-02 / #53 test yardımcıları.

``FakeExecutor`` **mock** yürütücüdür: Docker çağırmaz, hiçbir kodu çalıştırmaz; yalnızca senaryoda verilen
protokol satırlarını üretir. Sonuçları ``evidence["executor"] == "mock"`` olarak etiketlenir ve hiçbir yerde
gerçek Docker sonucu olarak sunulmaz (gerçek Docker testleri: test_h7_02_real_docker.py).
"""
from __future__ import annotations

import json
from datetime import timedelta

from django.utils import timezone

from core.models import AnalysisRun, GeneratedTest

from .conftest import make_run, make_test, sha


def ev(nonce: str, event: str, **data) -> bytes:
    return f"\n@@TK1 {nonce} {json.dumps({'event': event, **data})}\n".encode()


def script(results: dict[str, dict], *, collected=None, end=True, extra=None, collect_errors=()):
    """Mock pytest oturumu: ``results`` = node id → sonuç alanları (status, duration_ms, ...)."""
    def build(nonce: str, argv: list[str]) -> list[bytes]:
        out = [b"=== mock pytest (Docker yok) ===\n", ev(nonce, "session_start", pid=1)]
        for nid in collect_errors:
            out.append(ev(nonce, "collect_error", nodeid=nid, summary="ImportError: x"))
        if collected is not False:
            out.append(ev(nonce, "collected", nodeids=list(collected if collected is not None else results)))
        for nid, r in results.items():
            out.append(ev(nonce, "test_start", nodeid=nid))
            out.append(ev(nonce, "test_result", nodeid=nid, **{"duration_ms": 12, **r}))
        out += list(extra or [])
        if end:
            # Gerçek pytest sözleşmesi: FAIL/ERROR/TIMEOUT varsa çıkış 1 (H7-05 çıkış-sonuç tutarlılığı).
            failing = any(r.get("status") in ("FAIL", "ERROR", "TIMEOUT") for r in results.values())
            out.append(ev(nonce, "session_end", exitstatus=1 if failing or collect_errors else 0))
        return out
    return build


class _Stdin:
    def __init__(self, proc):
        self.proc = proc

    def write(self, data: bytes):
        self.proc.nonce += data.decode()

    def close(self):
        self.proc.nonce = self.proc.nonce.strip()


class FakeProc:
    def __init__(self, build, argv, exit_code):
        self.build, self.argv, self.exit_code = build, argv, exit_code
        self.nonce = ""
        self.stdin = _Stdin(self)
        self.stdout = self
        self._lines = None
        self.killed = False

    def readline(self):
        if self._lines is None:
            chunks = self.build(self.nonce.strip(), self.argv)
            self._lines = iter([ln for c in chunks for ln in c.splitlines(keepends=True)])  # gerçek readline gibi
        return next(self._lines, b"")

    def wait(self, timeout=None):
        if self.exit_code is None:
            # Varsayılan: senaryonun bildirdiği oturum sonu durumu (gerçek pytest süreç çıkış kodu ile aynıdır).
            for chunk in self.build(self.nonce.strip(), self.argv):
                for line in chunk.splitlines():
                    if b'"session_end"' in line:
                        import json as _json
                        return _json.loads(line.split(b" ", 2)[2]).get("exitstatus", 0)
            return 0
        return self.exit_code

    def kill(self):
        self.killed = True


class FakeExecutor:
    name = "mock"
    binary = "docker"

    def __init__(self, build=None, *, available=True, exit_code=None, inspect=None, command_build=None,
                 command_exit=0):
        self.build = build or script({})
        self.available_ok = available
        self.exit_code = exit_code
        self.inspect_data = inspect
        self.command_build = command_build
        self.command_exit = command_exit
        self.started: list[list[str]] = []
        self.killed: list[str] = []
        self.removed: list[str] = []
        self.procs: list[FakeProc] = []

    def available(self):
        return (True, "mock") if self.available_ok else (False, "Docker daemon erişilemez.")

    def start(self, argv):
        self.started.append(argv)
        is_check = "check" in argv and "--deploy" in argv
        build = (self.command_build or (lambda n, a: [b"System check identified no issues (0 silenced).\n"])) \
            if is_check else self.build
        proc = FakeProc(build, argv, self.command_exit if is_check else self.exit_code)
        self.procs.append(proc)
        return proc

    def kill(self, name):
        self.killed.append(name)

    def inspect(self, name):
        return self.inspect_data

    def remove(self, name):
        self.removed.append(name)


def sandbox_on(settings, **limits):
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": True, "IMAGE": "testkalkan-sandbox:h7-02",
                        "LIMITS": {**settings.SANDBOX.get("LIMITS", {}), **limits}}


def generated_run(project, n_tests=3, *, security=(), module="test_h7_generated.py"):
    """Sentetik GENERATED kayıt (gerçek sample_app dizini + minimal AST sonucu). Kod çalıştırılmaz."""
    now = timezone.now()
    run = make_run(project, status=AnalysisRun.Status.GENERATED, started_at=now - timedelta(seconds=5), finished_at=now,
                   ast_results={"status": "completed", "project_root": "", "endpoints": [],
                                "settings": {"settings_module": "config.settings", "findings": [],
                                             "rest_framework": {"source": "observed",
                                                                "default_permission_classes": ["IsAuthenticated"]}}})
    code = "import pytest\n" + "".join(f"\ndef test_case_{i}():\n    assert True\n" for i in range(n_tests))
    tests = []
    for i in range(n_tests):
        tests.append(make_test(run, test_module=module, test_name=f"test_case_{i}", source_code=code,
                               code_sha256=sha(code), validation_status=GeneratedTest.ValidationStatus.VALID,
                               is_security_test=i in security, expected_status=403 if i in security else 200,
                               role="other_user" if i in security else "owner",
                               generation_metadata={"http_method": "GET", "validation": {"execution_ready": True}}))
    return run, tests


def nodeid(t) -> str:
    return f"tk_tests/{t.test_module}::{t.test_name}"

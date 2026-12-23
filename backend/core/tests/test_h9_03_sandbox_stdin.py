"""H9-03 / #66 (Q-10) regresyon testleri: sandbox stdin'i container çalışırken yarı kapatılmaz.

Kök neden (e2e/h9-03 SBX-02 sondası, gerçek Docker + sandbox-gate + socket-proxy): socket-proxy yükseltilmiş attach
bağlantısında bir yön bitince iki yönü birden kapatıyor. Host nonce'u yazıp stdin'i hemen kapattığında, EOF
container'ın ilk çıktısından önce ulaşırsa stdout akışı kayboluyordu (eşzamanlı başlangıçta olay akışı yok →
EXECUTION_COLLECTION_FAILED). Buradaki sahte süreç bu davranışı birebir modeller: stdin, okunmamış çıktı varken
kapatılırsa kalan çıktı kaybolur. Docker çağrılmaz; gerçek yol için e2e/h9-03 SBX-02 adımına bakın.
"""
from __future__ import annotations

import json

from core.sandbox import config
from core.sandbox.runner import SandboxRunner

WORKSPACE = "/tmp/tk-run-h903-stdin"  # yalnızca argv'ye yazılır; dosya sistemine dokunulmaz
NODE = "tk_tests/test_x.py::test_a"


def _ev(nonce: str, event: str, **data) -> bytes:
    return f"\n@@TK1 {nonce} {json.dumps({'event': event, **data})}\n".encode()


class _HalfCloseKillsStream:
    """Yarı kapatmayı desteklemeyen proxy arkasındaki ``docker run -i`` süreci."""

    def __init__(self, protocol: bool):
        self.protocol = protocol
        self.written = b""
        self.stdin_closed = False
        self.closed_with_unread_output = False
        self.stdin = self
        self.stdout = self
        self._lines = None

    # stdin
    def write(self, data: bytes):
        assert not self.stdin_closed
        self.written += data

    def flush(self):
        pass

    def close(self):
        if not self.stdin_closed and self._pending():
            self.closed_with_unread_output = True
            self._lines = iter(())  # proxy iki yönü de kapattı: kalan çıktı kaybolur
        self.stdin_closed = True

    # stdout
    def _pending(self) -> bool:
        if self._lines is None:
            return True
        self._lines, probe = _peek(self._lines)
        return probe

    def readline(self):
        if self._lines is None:
            nonce = self.written.decode().strip()
            if self.protocol:
                chunks = [_ev(nonce, "session_start", pid=1), _ev(nonce, "collected", nodeids=[NODE]),
                          _ev(nonce, "test_start", nodeid=NODE),
                          _ev(nonce, "test_result", nodeid=NODE, status="PASS", duration_ms=3),
                          _ev(nonce, "session_end", exitstatus=0)]
            else:
                chunks = [b"System check identified no issues (0 silenced).\n"]
            self._lines = iter([ln for c in chunks for ln in c.splitlines(keepends=True)])
        return next(self._lines, b"")

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


def _peek(it):
    items = list(it)
    return iter(items), bool(items)


class _Executor:
    name = "mock"
    binary = "docker"

    def __init__(self, protocol: bool = True):
        self.protocol = protocol
        self.procs: list[_HalfCloseKillsStream] = []

    def start(self, argv):
        proc = _HalfCloseKillsStream(self.protocol)
        self.procs.append(proc)
        return proc

    def kill(self, name):
        pass

    def inspect(self, name):
        return None

    def remove(self, name):
        return True


def _runner(executor) -> SandboxRunner:
    settings = config.SandboxSettings(enabled=True, image="testkalkan-sandbox:h7-02", docker_binary="docker",
                                      limits=config.clamp_limits({}))
    return SandboxRunner(settings, executor)


def test_run_keeps_stdin_open_until_output_ends_so_events_are_not_lost():
    ex = _Executor()
    res = _runner(ex).run(run_id=1, workspace_root=WORKSPACE, settings_module="p.settings", expected={NODE})
    proc = ex.procs[0]
    assert proc.written.endswith(b"\n") and len(proc.written.strip()) == 32  # nonce yalnızca stdin ile
    assert not proc.closed_with_unread_output
    assert proc.stdin_closed  # süreç bitince kapatılır (kaynak sızıntısı yok)
    assert res.protocol.collected == [NODE]
    assert NODE in res.protocol.finished and res.protocol.session_end is not None
    assert res.protocol.violations == []


def test_run_command_does_not_half_close_stdin_before_output():
    ex = _Executor(protocol=False)
    code, lines, _ = _runner(ex).run_command(run_id=2, workspace_root=WORKSPACE, settings_module="p.settings",
                                             command=["manage.py", "check", "--deploy"])
    proc = ex.procs[0]
    assert code == 0 and not proc.closed_with_unread_output and proc.stdin_closed
    assert lines == ["System check identified no issues (0 silenced)."]
    assert proc.written == b""  # protokolsüz komuta stdin'den hiçbir şey gönderilmez

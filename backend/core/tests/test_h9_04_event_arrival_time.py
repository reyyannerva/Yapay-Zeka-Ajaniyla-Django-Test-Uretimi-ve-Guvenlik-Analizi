"""Regresyon: sandbox olaylarının host'a geliş anı, olay işleme gecikmesinden bağımsız damgalanır.

Main CI 51383096567 (1e5db18) gerçek Docker testinde 0,6 sn süren bir test 290 ms kaydedildi. Neden: stdout senkron
okunuyordu; bir sonuç olayının işlenmesi (DB yazımı, ilerleme) sürerken sonraki testin "start" satırı akışta bekliyor
ve host tarafı süre üst sınırı (start → result) bu bekleme kadar kısalıyordu. Burada sahte süreç satırları gerçek
zamanlamayla üretir; tüketici ilk sonuç olayında bilinçli olarak yavaşlar. Docker çağrılmaz.
"""
from __future__ import annotations

import time

from .test_h9_03_sandbox_stdin import WORKSPACE, _ev, _runner

A, B = "tk_tests/test_x.py::test_a", "tk_tests/test_x.py::test_b"
B_DURATION_S = 0.6
SLOW_CONSUMER_S = 0.4


class _TimedProc:
    def __init__(self):
        self.written, self.stdin, self.stdout, self._lines, self._t0 = b"", self, self, None, None

    def write(self, data: bytes):
        self.written += data

    def flush(self):
        pass

    def close(self):
        pass

    def readline(self):
        if self._lines is None:
            n = self.written.decode().strip()
            plan = [(0.00, _ev(n, "session_start", pid=1)), (0.00, _ev(n, "collected", nodeids=[A, B])),
                    (0.00, _ev(n, "test_start", nodeid=A)),
                    (0.05, _ev(n, "test_result", nodeid=A, status="PASS", duration_ms=50)),
                    (0.06, _ev(n, "test_start", nodeid=B)),
                    (0.06 + B_DURATION_S, _ev(n, "test_result", nodeid=B, status="PASS",
                                              duration_ms=int(B_DURATION_S * 1000))),
                    (0.70, _ev(n, "session_end", exitstatus=0))]
            self._lines = iter([(at, ln) for at, chunk in plan for ln in chunk.splitlines(keepends=True)])
            self._t0 = time.monotonic()
        at, line = next(self._lines, (None, b""))
        if at is not None:
            time.sleep(max(0.0, self._t0 + at - time.monotonic()))
        return line

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


class _Executor:
    name, binary = "mock", "docker"

    def start(self, argv):
        return _TimedProc()

    def kill(self, name):
        pass

    def inspect(self, name):
        return None

    def remove(self, name):
        return True


def test_arrival_time_is_not_delayed_by_slow_event_processing():
    seen: dict[tuple[str, str], float] = {}

    def on_event(ev):
        seen[(ev.kind, ev.nodeid)] = ev.received_at
        if ev.kind == "result" and ev.nodeid == A:
            time.sleep(SLOW_CONSUMER_S)  # ör. yavaş DB yazımı / ilerleme güncellemesi

    res = _runner(_Executor()).run(run_id=3, workspace_root=WORKSPACE, settings_module="p.settings",
                                   expected={A, B}, on_event=on_event)
    assert res.protocol.violations == [] and set(res.protocol.finished) == {A, B}
    observed_b = seen[("result", B)] - seen[("start", B)]
    # Senkron okumada start(B) ancak tüketici bitince damgalanırdı: ~0,6 - 0,4 = ~0,2 sn.
    assert observed_b >= B_DURATION_S - 0.05, observed_b
    assert all(v is not None for v in seen.values())

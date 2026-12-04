"""TestKalkan sandbox Pytest eklentisi — H7-02 / Issue #53.

YALNIZCA sandbox container'ı içinde çalışır (``python -m pytest -p tk_pytest_plugin``). Backend veya
Celery worker bu dosyayı import ETMEZ; host bu dosyayı yalnızca metin olarak workspace'e kopyalar.

Protokol: her olay, eklentinin import anında kopyaladığı gerçek stdout'a tek satır olarak yazılır::

    @@TK1 <nonce> <json>

``nonce`` host tarafından container stdin'ine yazılır ve eklenti import anında (test modülleri import
edilmeden önce) ham fd 0'dan okuyup stdin'i /dev/null'a çevirir; test kodu ortam değişkeninden veya /proc'tan okuyamaz. Yine de
test kodu aynı Python sürecinde çalıştığı için bu bir **bütünlük garantisi değildir**: host her olayı şema,
boyut, kimlik ve durum geçişi kurallarıyla doğrular ve container çıkış/zaman aşımı bilgisini ayrıca kullanır
(core/sandbox/protocol.py).
"""
from __future__ import annotations

import json
import os
import signal
import sys

PREFIX = "@@TK1"
_OUT_FD = os.dup(1)  # import anı: pytest çıktı yakalaması henüz başlamadı → gerçek stdout


def _read_nonce() -> str:
    """Nonce'u ham fd 0'dan okur (pytest yakalamasını atlar), sonra stdin'i /dev/null'a çevirir."""
    buf = b""
    try:
        while len(buf) < 80 and not buf.endswith(b"\n"):
            chunk = os.read(0, 1)
            if not chunk:
                break
            buf += chunk
    except OSError:
        buf = b""
    try:
        null = os.open(os.devnull, os.O_RDONLY)
        os.dup2(null, 0)
        os.close(null)
    except OSError:
        pass
    return buf.decode("ascii", errors="ignore").strip()[:64]


# Yalnızca sandbox'ta ``-p tk_pytest_plugin`` olarak yüklendiğinde okunur; host testleri ``classify`` için
# ``core.sandbox.plugin.tk_pytest_plugin`` adıyla import ettiğinde stdin'e dokunulmaz.
_NONCE = _read_nonce() if __name__ == "tk_pytest_plugin" else ""  # import anı: test modülleri henüz yok
_TESTS_DIR_MARK = os.sep + "tk_tests" + os.sep
#: Hedef projenin container içindeki kökü (workspace düzeni: core/sandbox/workspace.py).
_PROJECT_DIR = "/sandbox/work/project/"
_PER_TEST_TIMEOUT = 0
_REPORTS: dict[str, dict] = {}
_MAX_TEXT = 600


class TkTestTimeout(BaseException):
    """Test başına süre aşımı (``except Exception`` ile yutulamaz)."""


def _emit(event: str, **data) -> None:
    payload = json.dumps({"event": event, **data}, ensure_ascii=True, separators=(",", ":"), default=str)
    # Baştaki satır sonu: pytest'in ilerleme karakterleri (".", "F") satır sonu olmadan yazılır; olay her zaman
    # yeni bir satırda başlamalı ki host ayrıştırıcısı onu kaçırmasın.
    os.write(_OUT_FD, f"\n{PREFIX} {_NONCE} {payload}\n".encode("ascii"))


def _short(text: str) -> str:
    text = (text or "").strip()
    return text if len(text) <= _MAX_TEXT else text[:_MAX_TEXT] + " …"


def pytest_addoption(parser):
    parser.addoption("--tk-per-test-timeout", type=int, default=30)


def pytest_configure(config):
    global _PER_TEST_TIMEOUT
    _PER_TEST_TIMEOUT = max(1, int(config.getoption("--tk-per-test-timeout")))
    _emit("session_start", pid=os.getpid())


def pytest_collectreport(report):
    if report.failed:
        _emit("collect_error", nodeid=report.nodeid, summary=_short(str(report.longrepr).splitlines()[-1]
                                                                     if report.longrepr else ""))


def pytest_collection_finish(session):
    _emit("collected", nodeids=[item.nodeid for item in session.items])


def _alarm(signum, frame):  # noqa: ARG001
    raise TkTestTimeout(f"Test başına süre sınırı ({_PER_TEST_TIMEOUT} sn) aşıldı")


def pytest_runtest_logstart(nodeid, location):  # noqa: ARG001
    _REPORTS[nodeid] = {"phases": {}, "duration": 0.0}
    _emit("test_start", nodeid=nodeid)
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(_PER_TEST_TIMEOUT)


def _origin(report) -> str:
    """Hatanın son çerçevesi üretilen test dosyasında mı, hedef uygulamada mı?"""
    try:
        entries = report.longrepr.reprtraceback.reprentries
        paths = [e.reprfileloc.path for e in entries if getattr(e, "reprfileloc", None)]
    except AttributeError:
        return "TEST_CODE"
    # H7-05 (H703-D06): yapılandırılmış traceback kanıtı — fixture yükleme/serileştirme çerçevesi varsa hata
    # hedef projenin fixture VERİSİNDEN kaynaklanır (ileti metnine bakılmaz).
    norm = [str(p).replace(os.sep, "/") for p in paths]
    if any(p.endswith("/django/core/management/commands/loaddata.py") or "/django/core/serializers/" in p
           for p in norm):
        return "TARGET_APP"
    for path in reversed(paths):
        p = str(path)
        if "site-packages" in p or p.startswith(sys.prefix) or p.endswith("tk_pytest_plugin.py"):
            continue
        return "TEST_CODE" if _TESTS_DIR_MARK in os.sep + p.lstrip(os.sep) or p.startswith("tk_tests") \
            else "TARGET_APP"
    return "TEST_CODE"


import pytest  # noqa: E402  (container içinde yüklü)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Gerçek istisna türünü rapora ekler (metin ayrıştırmasına güvenilmez)."""
    outcome = yield
    report = outcome.get_result()
    exc = call.excinfo
    if exc is not None:
        report.tk_exc = ("TkTestTimeout" if exc.errisinstance(TkTestTimeout)
                         else "AssertionError" if exc.errisinstance(AssertionError) else exc.typename)


def _exc_name(report) -> str:
    return getattr(report, "tk_exc", "")


def pytest_runtest_logreport(report):
    state = _REPORTS.setdefault(report.nodeid, {"phases": {}, "duration": 0.0})
    state["duration"] += float(getattr(report, "duration", 0.0) or 0.0)
    info = {"outcome": report.outcome, "exc": _exc_name(report) if report.failed else "",
            "wasxfail": hasattr(report, "wasxfail")}
    if report.failed:
        info["summary"] = _short(getattr(report.longrepr, "reprcrash", None) and report.longrepr.reprcrash.message
                                 or str(report.longrepr).splitlines()[-1])
        info["origin"] = _origin(report)
        # Hata iletisi hedef projedeki bir dosyayı gösteriyorsa (ör. bozuk fixture JSON'u loaddata'da), kusur
        # üretilen testte değil hedef projededir.
        if info["origin"] == "TEST_CODE" and _PROJECT_DIR in info["summary"]:
            info["origin"] = "TARGET_APP"
    if report.skipped:
        reason = report.longrepr[2] if isinstance(report.longrepr, tuple) else getattr(report, "wasxfail", "")
        info["reason"] = _short(str(reason).removeprefix("Skipped: "))
    state["phases"][report.when] = info


def classify(phases: dict) -> dict:
    """Aşama raporlarını tek sonuca indirger (saf fonksiyon; host testlerinde de aynı kurallar)."""
    setup, call, teardown = phases.get("setup", {}), phases.get("call", {}), phases.get("teardown", {})
    for ph in (setup, call, teardown):
        if ph.get("outcome") == "failed" and ph.get("exc") == "TkTestTimeout":
            return {"status": "TIMEOUT", "error_type": "TIMEOUT", "error_origin": "TEST_CODE",
                    "summary": ph.get("summary", "")}
    if setup.get("outcome") == "failed":
        return {"status": "ERROR", "error_type": "FIXTURE", "error_origin": setup.get("origin", "TEST_CODE"),
                "summary": setup.get("summary", ""), "phase": "setup"}
    if setup.get("outcome") == "skipped":
        return {"status": "SKIPPED", "skip_reason": setup.get("reason", ""),
                "pytest_outcome": "xfailed" if setup.get("wasxfail") else "skipped"}
    if call.get("wasxfail"):
        # xfail/xpass: üretilen testlerde beklenmez; sessizce PASS/FAIL sayılmaz.
        if call.get("outcome") == "skipped":
            return {"status": "SKIPPED", "skip_reason": "xfail: " + call.get("reason", ""), "pytest_outcome": "xfailed"}
        return {"status": "ERROR", "error_type": "OTHER", "error_origin": "TEST_CODE", "pytest_outcome": "xpassed",
                "summary": "Beklenen başarısızlık (xfail) gerçekleşmedi: XPASS"}
    if call.get("outcome") == "skipped":
        return {"status": "SKIPPED", "skip_reason": call.get("reason", ""), "pytest_outcome": "skipped"}
    if call.get("outcome") == "failed":
        if call.get("exc") == "AssertionError":
            return {"status": "FAIL", "summary": call.get("summary", ""), "error_origin": None}
        return {"status": "ERROR", "error_type": "OTHER", "error_origin": call.get("origin", "TEST_CODE"),
                "summary": call.get("summary", ""), "phase": "call"}
    if teardown.get("outcome") == "failed":
        return {"status": "ERROR", "error_type": "FIXTURE", "error_origin": teardown.get("origin", "TEST_CODE"),
                "summary": teardown.get("summary", ""), "phase": "teardown"}
    if call.get("outcome") == "passed":
        return {"status": "PASS"}
    return {"status": "ERROR", "error_type": "OTHER", "error_origin": "INFRASTRUCTURE",
            "summary": "Test çağrı aşamasına ulaşmadı"}


def pytest_runtest_logfinish(nodeid, location):  # noqa: ARG001
    signal.alarm(0)
    state = _REPORTS.pop(nodeid, {"phases": {}, "duration": 0.0})
    result = classify(state["phases"])
    _emit("test_result", nodeid=nodeid, duration_ms=int(round(state["duration"] * 1000)), **result)


def pytest_sessionfinish(session, exitstatus):
    signal.alarm(0)
    _emit("session_end", exitstatus=int(exitstatus), testscollected=int(getattr(session, "testscollected", 0)))

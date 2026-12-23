"""Sandbox sonuç protokolünün host tarafı doğrulaması — H7-02 / Issue #53.

Container'dan gelen her bayt **güvenilmeyen veridir**. Bu modül:

* yalnızca ``@@TK1 <nonce> <json>`` biçimindeki ve doğru nonce'u taşıyan satırları olay sayar;
* olay şemasını, alan türlerini ve boyutları denetler;
* yalnızca beklenen (host'un yazdığı testlerden türeyen) node ID'leri kabul eder;
* durum geçişlerini zorlar (``collected`` → ``test_start`` → ``test_result``; test başına tek sonuç);
* süreleri host'un gözlediği duvar saatine göre sınırlar.

İhlal eden satır olay olarak işlenmez, ``violations`` listesine yazılır (güvenli özetle). Olay dışı satırlar
çıktı özetine (maskelenmiş, boyutu sınırlı) eklenir. Böylece test kodunun stdout'a yazdığı sahte satırlar
nonce'u bilmeden sonuç üretemez; nonce'u ele geçirse bile bilinmeyen test, çift sonuç veya sıra dışı olay
üretemez.

**Güven sınırı (bütünlük garantisi DEĞİLDİR):** eklenti test kodu ile aynı Python sürecinde çalışır. Kötü
niyetli test veya hedef uygulama kodu nonce'u bellekten okuyup *kendi* sonucunu gerçek sonuçtan önce yazabilir.
Bu durumda gerçek olay ``DUPLICATE_*`` ihlali üretir; ilgili test ``conflicted`` olarak işaretlenir ve host
sonucu güvenilmez sayar (bkz. ``core.test_execution``). Çelişki üretmeden, yalnızca sahte olayla başlayıp
gerçek olayı bastıran (ör. ``os._exit``) senaryolar ``session_end``/çıkış kodu tutarlılığıyla kısmen yakalanır.
Sonuç: kontrollü fixture'lardaki sonuçlar güvenilirdir; güvenilmeyen hedef kodun bildirdiği sonuçlar,
özellikle "açık yok" yönündeki PASS sonuçları, kanıt değeri sınırlı veridir.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

PREFIX = "@@TK1"
MAX_LINE_BYTES = 64 * 1024
MAX_NODEIDS = 5000
MAX_TEXT = 600
_NODEID_RX = re.compile(r"^[A-Za-z0-9_./-]{1,300}::[A-Za-z_][A-Za-z0-9_]{0,200}$")
_STATUSES = {"PASS", "FAIL", "ERROR", "TIMEOUT", "SKIPPED"}
_ERROR_TYPES = {"IMPORT", "FIXTURE", "SYNTAX", "TIMEOUT", "OOM", "OTHER", "COLLECTION", "PROTOCOL"}
_ORIGINS = {"TEST_CODE", "TARGET_APP", "INFRASTRUCTURE"}
_PYTEST_OUTCOMES = {"skipped", "xfailed", "xpassed"}
#: Eklentinin gerçek toplama sonucunu bildirdiği, kurcalama göstermeyen ihlaller.
_BENIGN = frozenset({"UNEXPECTED_NODEIDS"})


@dataclass
class TestEvent:
    kind: str                 # "start" | "result"
    nodeid: str
    data: dict = field(default_factory=dict)
    received_at: float | None = None  # host: satırın akıştan okunduğu monotonic an (süre üst sınırı için)


@dataclass
class ProtocolState:
    """Bir yürütmenin protokol durumu (host tarafında tutulur)."""
    nonce: str
    expected: frozenset[str]
    max_duration_ms: int
    collected: list[str] | None = None
    collect_errors: list[dict] = field(default_factory=list)
    started: set[str] = field(default_factory=set)
    finished: dict[str, dict] = field(default_factory=dict)
    session_started: bool = False
    session_end: dict | None = None
    violations: list[str] = field(default_factory=list)
    unexpected_collected: list[str] = field(default_factory=list)
    #: Çelişkili olay alan (ikinci start/result) testler. İlk kabul edilen sonuç da artık güvenilir değildir:
    #: aynı süreçteki test kodu nonce'u okuyup kendi sonucunu önceden yazmış olabilir (bkz. modül notu).
    conflicted: set[str] = field(default_factory=set)
    #: Doğru nonce taşıyan ama kurala uymayan olay sayısı (nonce'un sızdığının işareti).
    authenticated_violations: int = 0

    def violate(self, reason: str) -> None:
        if len(self.violations) < 50:
            self.violations.append(reason)

    @property
    def tamper_suspected(self) -> bool:
        """Yanlış nonce'lu sahte satır (BAD_NONCE) zararsızdır: reddedilir. Doğru nonce ile kural dışı olay ise
        nonce'un container içinde ele geçirildiğini gösterir; bu durumda bütün olay akışı şüphelidir."""
        return bool(self.conflicted) or self.authenticated_violations > 0


def check_exit_result_consistency(state: ProtocolState, exit_code: int | None, *, killed: bool) -> None:
    """H7-05 (güven sınırı): host'un gözlediği container çıkış kodu, bildirilen sonuç kümesiyle uyumlu olmalı.

    Pytest sözleşmesi: tüm testler PASS/SKIPPED ise çıkış 0; en az bir FAIL/ERROR/TIMEOUT varsa 1. Çelişki,
    olay akışının (veya çıkış kodunun) test süreci içinden değiştirildiğini gösterir → akış şüphelidir. Toplama
    hatası (``collect_errors``) da 1'e yol açabileceği için 1 + yalnızca PASS durumu toplama hatası varsa kabul edilir."""
    if killed or exit_code is None or state.session_end is None or not state.finished:
        return
    # Katı olmayan XPASS pytest'te çıkış 0 verir; eklenti onu ERROR olarak sınıflandırır → hesaba katılmaz.
    failing = any(r["status"] in ("FAIL", "ERROR", "TIMEOUT") and r.get("pytest_outcome") != "xpassed"
                  for r in state.finished.values())
    if (exit_code == 0 and failing) or (exit_code == 1 and not failing and not state.collect_errors):
        state.violate("EXIT_RESULT_MISMATCH")
        state.authenticated_violations += 1


def check_exit_consistency(state: ProtocolState, exit_code: int | None, *, killed: bool) -> None:
    """Container'ın host tarafından gözlenen çıkış kodu ile eklentinin bildirdiği ``exitstatus`` uyuşmalı.

    Pytest çıkış kodu doğrudan sürecin çıkış kodudur; farklıysa olay akışı ile gerçek süreç sonucu çelişir
    (ör. test kodu sahte ``session_end`` yazdı veya süreç bildirimden sonra çöktü)."""
    if killed or exit_code is None or state.session_end is None:
        return
    reported = state.session_end.get("exitstatus")
    if reported is None or reported != exit_code:
        state.violate("EXIT_MISMATCH")
        state.authenticated_violations += 1


def _text(value, limit: int = MAX_TEXT) -> str:
    if not isinstance(value, str):
        return ""
    value = value.replace("\x00", "")
    return value if len(value) <= limit else value[:limit] + " …"


def parse_line(line: bytes, state: ProtocolState) -> list[TestEvent] | None:
    """Bir stdout satırını işler. Olay satırı değilse ``None`` (çıktı özetine gider)."""
    if len(line) > MAX_LINE_BYTES:
        if line.startswith(PREFIX.encode()):
            state.violate("OVERSIZED_EVENT")
            return []
        return None
    try:
        text = line.decode("utf-8").rstrip("\r\n")
    except UnicodeDecodeError:
        return None
    if not text.startswith(PREFIX + " "):
        return None
    parts = text.split(" ", 2)
    if len(parts) != 3 or not state.nonce or parts[1] != state.nonce:
        state.violate("BAD_NONCE")      # sahte olay denemesi (ör. test kodunun print'i)
        return []
    try:
        payload = json.loads(parts[2])
    except ValueError:
        state.violate("BAD_JSON")
        return []
    if not isinstance(payload, dict) or not isinstance(payload.get("event"), str):
        state.violate("BAD_SCHEMA")
        return []
    return _apply(payload, state)


def _apply(p: dict, state: ProtocolState) -> list[TestEvent]:
    before = len(state.violations)
    try:
        return _apply_inner(p, state)
    finally:
        # Buraya yalnızca doğru nonce'lu satırlar ulaşır: kural ihlali nonce sızıntısı belirtisidir.
        if any(v not in _BENIGN for v in state.violations[before:]):
            state.authenticated_violations += 1


def _apply_inner(p: dict, state: ProtocolState) -> list[TestEvent]:
    event = p["event"]
    if event == "session_start":
        if state.session_started:
            state.violate("DUPLICATE_SESSION_START")
        state.session_started = True
        return []
    if not state.session_started:
        state.violate("EVENT_BEFORE_SESSION")
        return []
    if event == "collect_error":
        nodeid = _text(p.get("nodeid"), 300)
        if len(state.collect_errors) < 200:
            state.collect_errors.append({"nodeid": nodeid, "summary": _text(p.get("summary"))})
        return []
    if event == "collected":
        ids = p.get("nodeids")
        if state.collected is not None:
            state.violate("DUPLICATE_COLLECTED")
            return []
        if not isinstance(ids, list) or len(ids) > MAX_NODEIDS or not all(isinstance(i, str) for i in ids):
            state.violate("BAD_COLLECTED")
            state.collected = []
            return []
        known = [i for i in ids if i in state.expected]
        state.unexpected_collected = [i[:300] for i in ids if i not in state.expected][:50]
        if state.unexpected_collected:
            state.violate("UNEXPECTED_NODEIDS")
        state.collected = list(dict.fromkeys(known))
        return []
    if event in ("test_start", "test_result"):
        nodeid = p.get("nodeid")
        if not isinstance(nodeid, str) or not _NODEID_RX.match(nodeid) or nodeid not in state.expected:
            state.violate("UNKNOWN_NODEID")
            return []
        if state.collected is None or nodeid not in state.collected:
            state.violate("NOT_COLLECTED")
            return []
        if event == "test_start":
            if nodeid in state.started:
                state.violate("DUPLICATE_START")
                state.conflicted.add(nodeid)
                return []
            state.started.add(nodeid)
            return [TestEvent("start", nodeid)]
        if nodeid not in state.started:
            state.violate("RESULT_WITHOUT_START")
            return []
        if nodeid in state.finished:
            state.violate("DUPLICATE_RESULT")
            state.conflicted.add(nodeid)
            return []
        result = _validate_result(p, state)
        if result is None:
            state.violate("BAD_RESULT")
            return []
        state.finished[nodeid] = result
        return [TestEvent("result", nodeid, result)]
    if event == "session_end":
        if state.session_end is not None:
            state.violate("DUPLICATE_SESSION_END")
            return []
        code = p.get("exitstatus")
        state.session_end = {"exitstatus": code if isinstance(code, int) and 0 <= code <= 255 else None}
        return []
    state.violate("UNKNOWN_EVENT")
    return []


def _validate_result(p: dict, state: ProtocolState) -> dict | None:
    status = p.get("status")
    if status not in _STATUSES:
        return None
    duration = p.get("duration_ms")
    if isinstance(duration, bool) or not isinstance(duration, int) or duration < 0:
        return None
    error_type = p.get("error_type")
    origin = p.get("error_origin")
    if error_type is not None and error_type not in _ERROR_TYPES:
        return None
    if origin is not None and origin not in _ORIGINS:
        return None
    if status == "ERROR" and (error_type is None or error_type == "TIMEOUT"):
        return None
    if status == "TIMEOUT":
        error_type = "TIMEOUT"
    elif status != "ERROR":
        error_type = None
    outcome = p.get("pytest_outcome")
    return {
        "status": status,
        # Container saatine güvenilmez: süre, host'un gözlediği toplam süreyi aşamaz.
        "duration_ms": min(duration, state.max_duration_ms),
        "error_type": error_type,
        "error_origin": origin if status in ("ERROR", "TIMEOUT", "FAIL") else None,
        "summary": _text(p.get("summary")),
        "skip_reason": _text(p.get("skip_reason")) if status == "SKIPPED" else "",
        "pytest_outcome": outcome if outcome in _PYTEST_OUTCOMES else None,
        "phase": p.get("phase") if p.get("phase") in ("setup", "call", "teardown") else None,
    }

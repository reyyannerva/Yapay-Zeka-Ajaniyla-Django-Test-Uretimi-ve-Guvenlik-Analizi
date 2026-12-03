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


@dataclass
class TestEvent:
    kind: str                 # "start" | "result"
    nodeid: str
    data: dict = field(default_factory=dict)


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

    def violate(self, reason: str) -> None:
        if len(self.violations) < 50:
            self.violations.append(reason)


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
                return []
            state.started.add(nodeid)
            return [TestEvent("start", nodeid)]
        if nodeid not in state.started:
            state.violate("RESULT_WITHOUT_START")
            return []
        if nodeid in state.finished:
            state.violate("DUPLICATE_RESULT")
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

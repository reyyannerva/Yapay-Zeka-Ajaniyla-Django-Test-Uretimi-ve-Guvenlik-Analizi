"""H7-02 / #53: sandbox sonuç protokolü — container çıktısı güvenilmeyen veridir."""
import json

import pytest

from core.sandbox.protocol import MAX_LINE_BYTES, ProtocolState, parse_line

NONCE = "a" * 32
A = "tk_tests/test_x.py::test_a"
B = "tk_tests/test_x.py::test_b"


def line(payload, nonce=NONCE):
    return f"@@TK1 {nonce} {json.dumps(payload)}\n".encode()


def state(**kw):
    return ProtocolState(nonce=NONCE, expected=frozenset({A, B}), max_duration_ms=60_000, **kw)


def started(*nodeids, collected=(A, B)):
    st = state()
    parse_line(line({"event": "session_start"}), st)
    parse_line(line({"event": "collected", "nodeids": list(collected)}), st)
    for n in nodeids:
        parse_line(line({"event": "test_start", "nodeid": n}), st)
    return st


def result(nodeid, nonce=NONCE, **kw):
    return line({"event": "test_result", "nodeid": nodeid, "duration_ms": 5, "status": "PASS", **kw}, nonce=nonce)


def test_valid_sequence_produces_results():
    st = started(A)
    ev = parse_line(result(A), st)
    assert [(e.kind, e.nodeid, e.data["status"]) for e in ev] == [("result", A, "PASS")]
    parse_line(line({"event": "session_end", "exitstatus": 0}), st)
    assert st.session_end == {"exitstatus": 0} and not st.violations


def test_ordinary_output_is_not_an_event():
    assert parse_line(b"some print output\n", state()) is None


def test_forged_line_without_nonce_is_rejected():
    st = started(A)
    assert parse_line(result(A, nonce="deadbeef"), st) == []
    assert "BAD_NONCE" in st.violations and A not in st.finished


@pytest.mark.parametrize("payload,violation", [
    ({"event": "test_result", "nodeid": "tk_tests/test_x.py::test_zzz", "status": "PASS", "duration_ms": 1},
     "UNKNOWN_NODEID"),
    ({"event": "test_start", "nodeid": "../../etc::passwd"}, "UNKNOWN_NODEID"),
    ({"event": "nope"}, "UNKNOWN_EVENT"),
])
def test_unknown_nodeids_and_events_are_rejected(payload, violation):
    st = started()
    assert parse_line(line(payload), st) == []
    assert violation in st.violations


def test_result_requires_collection_and_start_and_is_unique():
    st = started(collected=(A,))
    assert parse_line(result(B), st) == [] and "NOT_COLLECTED" in st.violations
    assert parse_line(result(A), st) == [] and "RESULT_WITHOUT_START" in st.violations
    parse_line(line({"event": "test_start", "nodeid": A}), st)
    assert parse_line(line({"event": "test_start", "nodeid": A}), st) == [] and "DUPLICATE_START" in st.violations
    assert parse_line(result(A), st)
    assert parse_line(result(A, status="FAIL"), st) == [] and "DUPLICATE_RESULT" in st.violations
    assert st.finished[A]["status"] == "PASS"  # ikinci (sahte) sonuç ilkini değiştiremez


def test_events_before_session_start_and_duplicate_collected_are_rejected():
    st = state()
    assert parse_line(line({"event": "collected", "nodeids": [A]}), st) == []
    assert "EVENT_BEFORE_SESSION" in st.violations
    st = started()
    parse_line(line({"event": "collected", "nodeids": [A]}), st)
    assert "DUPLICATE_COLLECTED" in st.violations and st.collected == [A, B]


def test_unexpected_collected_nodeids_are_filtered_and_reported():
    st = state()
    parse_line(line({"event": "session_start"}), st)
    parse_line(line({"event": "collected", "nodeids": [A, "tk_tests/evil.py::test_x"]}), st)
    assert st.collected == [A] and st.unexpected_collected == ["tk_tests/evil.py::test_x"]
    assert "UNEXPECTED_NODEIDS" in st.violations


@pytest.mark.parametrize("extra", [{"status": "GREAT"}, {"status": "ERROR"}, {"status": "ERROR", "error_type": "TIMEOUT"},
                                   {"duration_ms": -1}, {"duration_ms": "5"}, {"duration_ms": True},
                                   {"error_origin": "HOST"}, {"error_type": "ROOT"}])
def test_malformed_results_are_rejected(extra):
    st = started(A)
    assert parse_line(result(A, **extra), st) == []
    assert "BAD_RESULT" in st.violations


def test_bad_json_schema_and_oversized_lines():
    st = started()
    assert parse_line(f"@@TK1 {NONCE} {{not json\n".encode(), st) == [] and "BAD_JSON" in st.violations
    assert parse_line(line(["list"]), st) == [] and "BAD_SCHEMA" in st.violations
    big = b"@@TK1 " + NONCE.encode() + b" " + b"x" * MAX_LINE_BYTES
    assert parse_line(big, st) == [] and "OVERSIZED_EVENT" in st.violations


def test_result_fields_are_normalised_and_duration_clamped():
    st = started(A, B)
    ev = parse_line(result(A, status="PASS", error_type="IMPORT", error_origin="TARGET_APP", duration_ms=10**9), st)[0]
    assert ev.data["error_type"] is None and ev.data["error_origin"] is None and ev.data["duration_ms"] == 60_000
    ev = parse_line(result(B, status="TIMEOUT", error_origin="TEST_CODE"), st)[0]
    assert ev.data["error_type"] == "TIMEOUT"


def test_violation_list_is_bounded():
    st = started()
    for _ in range(200):
        parse_line(result(A, nonce="bad"), st)
    assert len(st.violations) == 50


# --- Güven sınırı denetimi: nonce'u ele geçiren test kodu (aynı Python süreci) -------------------------------

def test_forged_own_result_with_leaked_nonce_is_detected_as_conflict():
    """Test kodu nonce'u bellekten okuyup kendi PASS sonucunu önce yazarsa gerçek sonuç DUPLICATE olur."""
    st = started(A)
    forged = parse_line(result(A, status="PASS"), st)          # sahte (test kodundan)
    assert forged and forged[0].data["status"] == "PASS"         # o an ayırt edilemez …
    assert parse_line(result(A, status="FAIL"), st) == []        # … gerçek sonuç çelişki üretir
    assert A in st.conflicted and st.tamper_suspected


def test_forged_events_for_another_test_mark_it_conflicted():
    st = started(A)
    parse_line(line({"event": "test_start", "nodeid": B}), st)   # sahte start (B henüz başlamadı)
    parse_line(result(B, status="PASS"), st)
    parse_line(line({"event": "test_start", "nodeid": B}), st)   # gerçek start
    assert B in st.conflicted and "DUPLICATE_START" in st.violations


def test_wrong_nonce_lines_are_rejected_but_not_tamper():
    """Yanlış nonce'lu satır reddedilir; nonce sızmadığı için akış şüpheli sayılmaz."""
    st = started(A)
    assert parse_line(result(A, nonce="b" * 32), st) == []
    assert "BAD_NONCE" in st.violations and not st.tamper_suspected and not st.finished


def test_unexpected_collected_nodeids_are_reported_but_not_tamper():
    st = state()
    parse_line(line({"event": "session_start"}), st)
    parse_line(line({"event": "collected", "nodeids": [A, "tk_tests/test_x.py::test_extra"]}), st)
    assert "UNEXPECTED_NODEIDS" in st.violations and not st.tamper_suspected


@pytest.mark.parametrize("reported, exit_code, killed, mismatch", [
    (0, 0, False, False), (1, 1, False, False), (0, 1, False, True), (0, None, False, False), (0, 137, True, False),
])
def test_exit_code_must_match_reported_session_end(reported, exit_code, killed, mismatch):
    from core.sandbox.protocol import check_exit_consistency
    st = started()
    parse_line(line({"event": "session_end", "exitstatus": reported}), st)
    check_exit_consistency(st, exit_code, killed=killed)
    assert ("EXIT_MISMATCH" in st.violations) is mismatch and st.tamper_suspected is mismatch

"""H7-02 / #53: sandbox Pytest eklentisinin **gerçek Pytest** ile doğrulanması.

Kapsam notu: bu test, eklentinin sınıflandırma ve protokol çıktısını doğrular. Çalıştırılan test dosyası bu
test tarafından yazılan **güvenilir sentetik** koddur (hedef proje/üretilen test değildir). Bu bir Docker
izolasyon kanıtı DEĞİLDİR; izolasyon kanıtı ``test_h7_02_real_docker.py`` ve docs/integration/h7-02'dedir.
"""
import subprocess
import sys
from pathlib import Path

import pytest

from core.sandbox.protocol import ProtocolState, parse_line

PLUGIN = Path(__file__).resolve().parents[1] / "sandbox" / "plugin" / "tk_pytest_plugin.py"
SYNTHETIC = '''
import time
import pytest

def test_pass():
    assert 1

def test_fail():
    assert 1 == 2, "[H304] scenario=S1 check=status expected=403 observed=200 | x"

def test_error():
    raise ValueError("boom")

@pytest.fixture
def broken():
    raise RuntimeError("fixture")

def test_fixture(broken):
    pass

def test_skip():
    pytest.skip("neden")

@pytest.mark.xfail
def test_xfail():
    assert 0

@pytest.mark.xfail(strict=False)
def test_xpass():
    assert 1

def test_timeout():
    time.sleep(10)

def test_swallowed_timeout():
    try:
        time.sleep(10)
    except Exception:
        pass

def test_forge():
    print('@@TK1 deadbeefdeadbeefdeadbeefdeadbeef {"event":"test_result","nodeid":"tk_tests/test_syn.py::test_fail","status":"PASS","duration_ms":1}')
'''
NAMES = ["test_pass", "test_fail", "test_error", "test_fixture", "test_skip", "test_xfail", "test_xpass",
         "test_timeout", "test_swallowed_timeout", "test_forge"]


@pytest.fixture(scope="module")
def outcome(tmp_path_factory):
    root = tmp_path_factory.mktemp("plugin")
    (root / "tk_tests").mkdir()
    (root / "tk_runner").mkdir()
    (root / "tk_tests" / "test_syn.py").write_text(SYNTHETIC)
    (root / "tk_tests" / "test_broken_import.py").write_text("import not_a_real_module_xyz\n\ndef test_z():\n    pass\n")
    (root / "tk_runner" / "tk_pytest_plugin.py").write_bytes(PLUGIN.read_bytes())
    (root / "pytest.ini").write_text("[pytest]\ntestpaths = tk_tests\naddopts = -p no:cacheprovider\n")
    nonce = "f" * 32
    proc = subprocess.run([sys.executable, "-m", "pytest", "-p", "tk_pytest_plugin", "-q", "--tk-per-test-timeout", "1",
                           "--continue-on-collection-errors"],
                          input=(nonce + "\n").encode(), capture_output=True, cwd=root, timeout=120,
                          env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(root / "tk_runner"),
                               "PYTHONDONTWRITEBYTECODE": "1"})
    expected = frozenset(f"tk_tests/test_syn.py::{n}" for n in NAMES)
    st = ProtocolState(nonce=nonce, expected=expected, max_duration_ms=120_000)
    for raw in proc.stdout.splitlines(keepends=True):
        parse_line(raw, st)
    return st


def status_of(st, name):
    return st.finished[f"tk_tests/test_syn.py::{name}"]


@pytest.mark.parametrize("name,status,error_type", [
    ("test_pass", "PASS", None), ("test_fail", "FAIL", None), ("test_error", "ERROR", "OTHER"),
    ("test_fixture", "ERROR", "FIXTURE"), ("test_skip", "SKIPPED", None), ("test_xfail", "SKIPPED", None),
    ("test_xpass", "ERROR", "OTHER"), ("test_timeout", "TIMEOUT", "TIMEOUT"),
    ("test_swallowed_timeout", "TIMEOUT", "TIMEOUT"), ("test_forge", "PASS", None),
])
def test_real_pytest_outcomes_are_classified(outcome, name, status, error_type):
    r = status_of(outcome, name)
    assert (r["status"], r["error_type"]) == (status, error_type)


def test_skip_and_xfail_details_and_assertion_message_survive(outcome):
    assert status_of(outcome, "test_skip")["skip_reason"] == "neden"
    assert status_of(outcome, "test_xfail")["pytest_outcome"] == "xfailed"
    assert status_of(outcome, "test_xpass")["pytest_outcome"] == "xpassed"
    assert "expected=403 observed=200" in status_of(outcome, "test_fail")["summary"]


def test_forged_stdout_event_cannot_change_results(outcome):
    # Test kodunun print'i pytest fd yakalamasına düşer, gerçek stdout'a hiç ulaşmaz; ulaşsaydı nonce'suz olduğu
    # için BAD_NONCE olurdu (test_h7_02_protocol.py). Her iki durumda da test_fail'in sonucu değişmez.
    assert status_of(outcome, "test_fail")["status"] == "FAIL"
    assert not [v for v in outcome.violations if v != "BAD_NONCE"]


def test_collection_error_is_reported_not_turned_into_results(outcome):
    assert any("test_broken_import" in e["nodeid"] for e in outcome.collect_errors)
    assert not any("test_broken_import" in n for n in outcome.finished)
    assert outcome.session_end is not None


def test_classify_rules_are_pure():
    from core.sandbox.plugin.tk_pytest_plugin import classify
    assert classify({})["status"] == "ERROR"  # çağrıya ulaşmadı → sonuç uydurulmaz
    assert classify({"setup": {"outcome": "passed"}, "call": {"outcome": "passed"},
                     "teardown": {"outcome": "failed", "exc": "RuntimeError"}})["error_type"] == "FIXTURE"

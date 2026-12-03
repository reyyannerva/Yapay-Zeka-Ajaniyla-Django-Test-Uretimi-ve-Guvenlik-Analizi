"""H7-03 / #54 — sürpriz veri kümesinin bütünlüğü ve etiket sızıntısı denetimleri (yalnızca standart kütüphane)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
LEAK_WORDS = ("kusur", "flaw", "zafiyet", "vulnerab", "bola", "bfla", "api1:", "api2:", "api5:",
              "authz_", "authn_", "hidden", "gizli etiket")


def _run(*args):
    return subprocess.run([sys.executable, str(SCRIPTS / "freeze.py"), *args], capture_output=True, text=True)


def test_frozen_files_unchanged():
    res = _run("verify")
    assert res.returncode == 0, res.stdout + res.stderr


def test_sealed_reference_set_integrity_without_opening():
    res = _run("sealed")
    assert res.returncode == 0 and json.loads(res.stdout)["ok"] is True, res.stdout


def test_references_carry_no_evaluation_labels():
    """Üreticiye giden referanslarda kontrollü kusur, OWASP veya beklenen bulgu bilgisi yok."""
    for ref in (ROOT / "references").glob("*.json"):
        text = ref.read_text(encoding="utf-8").lower()
        assert not [w for w in LEAK_WORDS if w in text], ref.name
        for item in json.loads(ref.read_text(encoding="utf-8")):
            assert set(item) <= {"requirement_code", "category", "title", "expected_result", "specification"}


def test_fixture_sources_carry_no_evaluation_labels():
    for py in (ROOT / "fixtures").rglob("*.py"):
        text = py.read_text(encoding="utf-8").lower()
        assert not [w for w in ("kusur", "flaw", "vulnerab", "bola", "bfla", "owasp") if w in text], py


def test_manifest_ids_unique_and_five_methods_covered():
    m = json.loads((ROOT / "scenario_manifest.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in m["scenarios"]]
    assert len(ids) == len(set(ids)) == m["scenario_count"]
    assert {s["http_method"] for s in m["scenarios"] if s["http_method"]} == {"GET", "POST", "PUT", "PATCH", "DELETE"}


def test_oracle_had_no_mismatch():
    data = json.loads((ROOT / "evaluation" / "oracle_verification.json").read_text(encoding="utf-8"))
    assert data["mismatches"] == 0

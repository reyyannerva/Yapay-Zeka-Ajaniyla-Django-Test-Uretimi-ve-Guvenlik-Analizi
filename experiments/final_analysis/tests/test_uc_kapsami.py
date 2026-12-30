"""Nihai uygulamalarda uç nokta kapsamı: geliştirmedeki ``endpoint_coverage_v1`` tanımı aynen uygulanır."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE)]
import uc_kapsami as uk  # noqa: E402

SET = ROOT / "docs/evaluation/h10-02/nihai-kume"
REFERENCE = json.loads((SET / "uygulama_1/reference.json").read_text(encoding="utf-8"))


def _doc(tests, method_key="direct-v2", model="OLLAMA/qwen2.5-coder:3b", rep="1"):
    return {"variant": f"x-{method_key}-r{rep}", "method_key": method_key, "model": model, "rep": rep,
            "commit": "abc1234", "runs": [{"project": "uygulama_1", "reference": REFERENCE, "tests": tests}]}


def _test(sid, status, engine="LLM"):
    return {"scenario": sid, "engine": engine, "execution": {"status": status}}


def test_meaningful_execution_covers_operation_and_error_does_not():
    r = uk.kapsam(_doc([_test("MSR-01-ANONYMOUS", "PASS"), _test("MSR-03-USER", "ERROR")]), SET)
    t = r["totals"]
    assert t["ops"] == 11 and t["covered"] == 1 and t["covered_llm"] == 1


def test_fail_counts_and_same_operation_is_counted_once():
    tests = [_test("MSR-04-USER", "FAIL"), _test("MSR-04-OWNER", "PASS"), _test("MSR-05-OWNER", "FAIL")]
    assert uk.kapsam(_doc(tests), SET)["totals"]["covered"] == 2   # GET ve PATCH /api/beyanlar/{pk}/


def test_fallback_rule_test_is_not_llm_coverage():
    r = uk.kapsam(_doc([_test("MSR-01-ANONYMOUS", "PASS", engine="RULE_BASED")], method_key="hybrid-v2"), SET)
    assert r["totals"]["covered"] == 1 and r["totals"]["covered_llm"] == 0


def test_reference_ceiling_counts_operations_targeted_by_reference():
    r = uk.kapsam(_doc([]), SET)
    assert r["totals"]["ref_targeted"] == 10                          # GET /api/beyanlar/ için kural yok
    assert r["projects"]["uygulama_1"]["not_targeted_by_reference"] == ["GET /api/beyanlar/"]


def test_unknown_project_is_rejected():
    d = _doc([])
    d["runs"][0]["project"] = "yok"
    with pytest.raises(SystemExit):
        uk.kapsam(d, SET)


def test_cli_writes_json_and_markdown(tmp_path):
    paths = []
    for i, (m, model) in enumerate([("rule-based", ""), ("direct-v2", "OLLAMA/qwen2.5-coder:3b")]):
        p = tmp_path / f"d{i}" / "diagnostic.json"
        p.parent.mkdir()
        p.write_text(json.dumps(_doc([_test("MSR-01-ANONYMOUS", "PASS",
                                            engine="RULE_BASED" if m == "rule-based" else "LLM")],
                                     method_key=m, model=model)), encoding="utf-8")
        paths.append(p)
    out = tmp_path / "o"
    uk.main(["--set", str(SET), "--diagnostic", *map(str, paths), "--out", str(out)])
    data = json.loads((out / "uc-kapsami.json").read_text(encoding="utf-8"))
    assert data["yontem"] == "endpoint_coverage_v1" and len(data["kosular"]) == 2
    assert data["kosular"][0]["yontem"] == "rule-based"
    md = (out / "uc-kapsami.md").read_text(encoding="utf-8")
    assert "elle düzenlemeyin" in md and "1/11" in md

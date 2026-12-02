"""Katman C bütünlük testleri — Hafta 6 nihai denetimi (H6-05 / #49 genişlemesi).

Hedef uygulamayı çalıştırmaz; donmuş veri, tekillik, plan dağılımı, aile ayrımı, etiket maskesi ve kayıtlı
kanıtların tutarlılığını denetler."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from experiments.h5_05_hybrid_experiment import reference
from experiments.h6_final_scenario_expansion import dedup, run

LAYER = Path(run.LAYER)


def _j(name):
    return json.loads((LAYER / name).read_text(encoding="utf-8"))


def test_frozen_inputs_unchanged():
    assert run.verify_frozen() == []


def test_103_unique_scenarios_without_semantic_duplicates():
    r = dedup.check()
    assert r["counts"] == {"H3-01": 38, "H5-05-B": 17, "W6-C": 48} and r["unique_scenarios"] == 103
    assert r["duplicate_ids"] == r["duplicate_exact_keys"] == r["semantic_duplicates_involving_layer_c"] == []


def test_distribution_matches_h6_02_plan():
    sc = _j("scenarios.json")["scenarios"]
    fam = Counter(s["id"][:6] for s in sc)
    assert fam == {"SC-IDV": 10, "SC-MAS": 6, "SC-TOK": 6, "SC-OBJ": 7, "SC-ADM": 7, "SC-STA": 4, "SC-CFG": 4,
                   "SC-HTB": 4}
    assert Counter(s["http_method"] for s in sc) == {"GET": 11, "POST": 11, "PUT": 9, "PATCH": 10, "DELETE": 7}
    flaws = Counter(s["id"][:6] for s in sc if s["is_intentional_flaw"])
    assert flaws == {"SC-IDV": 1, "SC-MAS": 1, "SC-OBJ": 1, "SC-STA": 1, "SC-CFG": 2}


def test_family_split_has_no_leakage_and_subset_is_predeclared():
    split = _j("split.json")
    dev, test = set(split["families"]["dev"]), set(split["families"]["test"])
    assert not dev & test
    for sid, part in split["scenario_split"].items():
        assert sid[:6] in split["families"][part]
    assert len(split["llm_subset"]) == 8 and len({s[:6] for s in split["llm_subset"]}) == 8


def test_generator_inputs_carry_no_evaluation_labels():
    for name in ("reference_requirements.json", "scenarios.json"):
        view = json.loads((run.INPUTS / name).read_text(encoding="utf-8"))
        reference.assert_no_label_leak(view)
    masked = {s["id"]: s for s in json.loads((run.INPUTS / "scenarios.json").read_text("utf-8"))["scenarios"]}
    gt = {r["scenario_id"]: r for r in _j("ground_truth.json")["records"]}
    assert all(masked[s]["expected_http_status"] == gt[s]["expected_result"]["secure_status"] for s in gt)


def test_known_flaws_were_verified_against_target_before_generation():
    oracle = _j("oracle_verification.json")
    assert oracle["verified"] == oracle["of"] == 48 and oracle["problems"] == []
    assert "oracle_verification.json" in _j("FROZEN.json")["sha256"]


def test_recorded_results_are_real_executions_and_consistent():
    ev = json.loads((run.RESULTS / "evaluation.json").read_text(encoding="utf-8"))
    rb = ev["methods"]["rule_based"]["all"]
    assert rb["scenarios"] == 48 and sum(rb["outcomes"].values()) == 48
    c = rb["confusion"]
    assert c["TP"] + c["FN"] == 6 and c["TP"] + c["FP"] + c["FN"] + c["TN"] + c["EXCLUDED"] == 48
    for sid, rec in ev["per_scenario"].items():
        for method in ("rule_based", "llm", "hybrid"):
            if method in rec and rec[method]["execution_outcome"] in ("PASS", "FAIL"):
                assert (run.REPO / rec[method]["evidence_dir"] / "run.log").exists(), (sid, method)

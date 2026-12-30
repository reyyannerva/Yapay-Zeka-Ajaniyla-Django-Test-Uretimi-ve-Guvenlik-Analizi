"""dev_stats.py: yöntem adlarının eşlenmesi ve eşleştirilmiş karşılaştırma (sentetik girdiyle)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dev_stats import (method_key, paired_units, pairwise_mcnemar, planned_from_reference, scenario_outcomes,
                       untraced, _f, mutation_row)  # noqa: E402


@pytest.mark.parametrize("variant, expected", [
    ("mut5-rule-based", "rule-based"), ("cov-rule-based", "rule-based"),
    ("mut6-direct-v2-scientific", "direct-v2-scientific"), ("cov-scaffold-v5r", "scaffold-v5r"),
])
def test_method_key_aligns_mutation_and_diagnostic_variants(variant, expected):
    assert method_key(variant) == expected


def test_scenario_outcomes_are_keyed_by_project_variant_and_scenario():
    evaluation = {"per_variant": [
        {"project": "p", "variant": "original", "per_scenario": {"S1": "TP", "S2": "TN"}},
        {"project": "p", "variant": "m1", "per_scenario": {"S1": "FN"}},
    ]}
    assert scenario_outcomes(evaluation) == {"p|original|S1": "TP", "p|original|S2": "TN", "p|m1|S1": "FN"}


def test_pairwise_mcnemar_uses_only_shared_units_and_reports_exact_p():
    a = {f"u{i}": "TP" for i in range(6)} | {"x": "TP"}
    b = {f"u{i}": "FN" for i in range(6)}
    rows = pairwise_mcnemar({"A": a, "B": b})
    assert rows == [{"a": "A", "b": "B", "shared": 6, "only_a_correct": 6, "only_b_correct": 0,
                     "p_value": 0.03125, "p_holm": 0.03125}]


def _ev(per_variant):
    return {"per_variant": [{"project": "p", "variant": v, "per_scenario": ps, "attempted": att}
                            for v, ps, att in per_variant]}


def test_paired_units_fill_unclaimed_attempted_unit_as_implicit_tn():
    # A, mutant m1'de değişmeyen güvenli S2 için yanlış iddiada bulunmuş (FP); B denemiş ama iddia etmemiş:
    # puanlayıcı B için S2'yi yazmaz, eşleştirmede B için örtük TN (doğru) olmalıdır.
    a = _ev([("original", {"S1": "TN", "S2": "TN"}, ["S1", "S2"]), ("m1", {"S1": "TP", "S2": "FP"}, ["S1", "S2"])])
    b = _ev([("original", {"S1": "TN", "S2": "TN"}, ["S1", "S2"]), ("m1", {"S1": "TP"}, ["S1", "S2"])])
    units, excluded = paired_units({"A": a, "B": b})
    assert units["B"]["p|m1|S2"] == "TN" and units["A"]["p|m1|S2"] == "FP"
    assert excluded == {"A": 0, "B": 0}
    assert pairwise_mcnemar(units)[0] == {"a": "A", "b": "B", "shared": 4, "only_a_correct": 0,
                                               "only_b_correct": 1, "p_value": 1.0, "p_holm": 1.0}


def test_paired_units_leave_out_unattempted_unit_and_count_it():
    a = _ev([("original", {"S1": "TP", "S2": "TN"}, ["S1", "S2"])])
    b = _ev([("original", {"S1": "TP"}, ["S1"])])          # B, S2'yi hiç denemedi
    units, excluded = paired_units({"A": a, "B": b})
    assert "p|original|S2" not in units["B"] and excluded == {"A": 0, "B": 1}


def test_planned_scenarios_come_from_reference_not_from_what_was_generated():
    # Payda yöntemden bağımsızdır (H9-06 denetimiyle aynı): referanstaki her ACCESS_RULE rol satırı bir senaryo.
    run = {"project": "p", "tests": [{"scenario": "R-01-ANONYMOUS"}],
           "skipped": [{"scenario_id": "R-02-USER"}],
           "reference": [
               {"requirement_code": "R-01", "category": "ACCESS_RULE",
                "specification": {"expected_status_by_role": {"anonim": 403, "kullanici": 200}}},
               {"requirement_code": "R-02", "category": "ACCESS_RULE",
                "specification": {"expected_status_by_role": {"kullanici": 200}}},
               {"requirement_code": "R-03", "category": "INPUT_RULE", "specification": {}}]}
    assert planned_from_reference({"runs": [run]}) == {"p|R-01-ANONYMOUS", "p|R-01-USER", "p|R-02-USER"}
    assert untraced({"runs": [run]}) == ["p|R-01-USER"]


def test_rates_are_stored_at_full_precision_and_rounded_once_for_display():
    # 94/99 = 0,94949…: önce 4 haneye (0,9495) sonra 3 haneye yuvarlamak 0,950 verir; doğrusu 0,949.
    row = mutation_row({"totals": {"killed": 94, "non_equivalent": 99}})
    assert row["score"] == 94 / 99 and _f(row["score"]) == "0,949"


def test_pairwise_mcnemar_reports_holm_adjusted_p_over_all_pairs():
    a = {f"u{i}": "TP" for i in range(6)}
    b = {f"u{i}": "FN" for i in range(6)}
    rows = pairwise_mcnemar({"A": a, "B": b, "C": dict(a)})
    # p(A,B)=p(B,C)=0,03125, p(A,C)=1 → Holm: 3×0,03125=0,09375; 2×0,03125=0,0625→0,09375 (monoton); 1
    assert [r["p_holm"] for r in rows] == pytest.approx([0.09375, 1.0, 0.09375])

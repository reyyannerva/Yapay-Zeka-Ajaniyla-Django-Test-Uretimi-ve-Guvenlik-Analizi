"""H10-02 makale istatistikleri: güven aralıkları ve eşleştirilmiş yöntem karşılaştırması."""
import pytest

from agent.evaluation.significance import (
    bootstrap_f1_interval,
    counts_from_outcomes,
    f1_from_counts,
    holm_adjust,
    mcnemar_exact,
    paired_discordance,
    wilson_interval,
)


def test_wilson_interval_matches_hand_computed_value():
    lo, hi = wilson_interval(8, 10)
    assert lo == pytest.approx(0.4902, abs=1e-4)
    assert hi == pytest.approx(0.9433, abs=1e-4)


def test_wilson_interval_at_zero_successes_starts_at_zero():
    lo, hi = wilson_interval(0, 10)
    assert lo == 0.0
    assert hi == pytest.approx(0.2775, abs=1e-4)


def test_wilson_interval_is_undefined_without_trials():
    assert wilson_interval(0, 0) is None


def test_wilson_interval_rejects_impossible_counts():
    with pytest.raises(ValueError):
        wilson_interval(11, 10)


@pytest.mark.parametrize("b, c, expected", [(0, 6, 0.03125), (1, 9, 0.021484375), (3, 3, 1.0), (0, 0, 1.0)])
def test_mcnemar_exact_two_sided_p_value(b, c, expected):
    assert mcnemar_exact(b, c) == pytest.approx(expected)


def test_counts_from_outcomes_counts_mismatch_as_false_positive_and_false_negative():
    counts = counts_from_outcomes(["TP", "TP", "FN", "FP", "TN", "MISMATCH"])
    assert counts == {"tp": 2, "fp": 2, "fn": 2, "tn": 1}


def test_f1_from_counts():
    assert f1_from_counts(51, 2, 2) == pytest.approx(0.9623, abs=1e-4)
    assert f1_from_counts(0, 2, 3) == 0.0


def test_f1_follows_preregistered_formula_when_precision_or_recall_is_undefined():
    # metrik-tanimlari.md §3: F1 = 2·TP / (2·TP + FP + FN); yalnızca bu payda 0 ise tanımsız. Açıklar varken hiçbir
    # şey tespit etmeyen yöntem 0 alır (tanımsız sayılıp ortalamadan düşmez); hiç açık yokken yanlış alarm da 0'dır.
    assert f1_from_counts(0, 0, 3) == 0.0
    assert f1_from_counts(0, 3, 0) == 0.0
    assert f1_from_counts(0, 0, 0) is None


def test_bootstrap_interval_is_degenerate_when_every_scenario_is_correct():
    assert bootstrap_f1_interval(["TP"] * 20 + ["TN"] * 5, n_boot=500, seed=1) == (1.0, 1.0)


def test_bootstrap_interval_is_reproducible_and_contains_point_estimate():
    outcomes = ["TP"] * 30 + ["FN"] * 4 + ["FP"] * 3 + ["TN"] * 20 + ["MISMATCH"]
    first = bootstrap_f1_interval(outcomes, n_boot=2000, seed=7)
    assert first == bootstrap_f1_interval(outcomes, n_boot=2000, seed=7)
    c = counts_from_outcomes(outcomes)
    point = f1_from_counts(c["tp"], c["fp"], c["fn"])
    assert first[0] <= point <= first[1]
    assert first[0] < first[1]


def test_paired_discordance_counts_only_shared_scenarios():
    a = {"S1": "TP", "S2": "FN", "S3": "TN", "S4": "TP", "S5": "TP"}
    b = {"S1": "FN", "S2": "TP", "S3": "FP", "S4": "TP", "S6": "TP"}
    # S1, S3: yalnız A doğru; S2: yalnız B doğru; S4 ikisi de doğru; S5/S6 ortak değil
    assert paired_discordance(a, b) == {"only_a_correct": 2, "only_b_correct": 1, "both_correct": 1,
                                        "both_wrong": 0, "shared": 4}


def test_holm_adjustment_is_step_down_monotone_and_capped_at_one():
    # Elle: sıralı p = 0,01 0,02 0,03 0,5; çarpanlar 4 3 2 1 → 0,04 0,06 0,06(monoton) 0,5; özgün sırada döner.
    assert holm_adjust([0.03, 0.01, 0.5, 0.02]) == pytest.approx([0.06, 0.04, 0.5, 0.06])
    assert holm_adjust([0.5, 0.6]) == [1.0, 1.0]
    assert holm_adjust([]) == []

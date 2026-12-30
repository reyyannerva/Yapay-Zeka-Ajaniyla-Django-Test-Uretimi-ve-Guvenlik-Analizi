"""scenario_score_v2 deterministik birim testleri (geliştirme verisi; nihai küme kullanılmaz)."""
from agent.evaluation.scenario_scoring import DetectionV2, LabeledScenarioV2, score_v2

VULN_USER = LabeledScenarioV2("E1-USER", "/api/t/1/", "PATCH", "USER", True, 403, "BOLA")
SAFE_ANON = LabeledScenarioV2("E1-ANONYMOUS", "/api/t/1/", "PATCH", "ANONYMOUS", False, 401)
SAFE_OTHER = LabeledScenarioV2("E2-USER", "/api/t/2/", "DELETE", "USER", False, 403)


def det(endpoint="/api/t/1/", method="PATCH", actor="USER", vtype="BOLA", expected=403, observed=200,
        status="FAIL", cls="VERIFIED"):
    return DetectionV2(endpoint, method, actor, vtype, expected, observed, status, cls)


def outcomes(r):
    return (r.tp, r.fp, r.fn, r.tn)


def test_positive_correct_detection_is_tp_and_other_actor_is_not_fp():
    # v1 kusuru: aynı uçtaki güvenli ANONYMOUS senaryosu da FP sayılırdı.
    r = score_v2([VULN_USER, SAFE_ANON, SAFE_OTHER], [det()])
    assert outcomes(r) == (1, 0, 0, 2) and r.f1 == 1.0


def test_negative_with_detection_is_fp():
    r = score_v2([SAFE_OTHER], [det(endpoint="/api/t/2/", method="DELETE")])
    assert outcomes(r) == (0, 1, 0, 0)


def test_all_four_conditions_required():
    assert score_v2([VULN_USER], [det(endpoint="/api/x/1/")]).per_scenario["E1-USER"] == "FN"   # uç
    assert score_v2([VULN_USER], [det(vtype="BFLA")]).per_scenario["E1-USER"] == "MISMATCH"     # tür
    assert score_v2([VULN_USER], [det(expected=404)]).per_scenario["E1-USER"] == "MISMATCH"     # davranış
    r = score_v2([VULN_USER], [det(status="ERROR", observed=None, cls=None)])                    # kanıt
    assert r.per_scenario["E1-USER"] == "FN" and len(r.uncertain_detections) == 1


def test_technical_error_or_non_access_deviation_is_not_a_vulnerability():
    r = score_v2([SAFE_OTHER], [det(endpoint="/api/t/2/", method="DELETE", observed=500, cls=None)])
    assert outcomes(r) == (0, 0, 0, 1) and r.uncertain_detections[0]["observed_status"] == 500


def test_duplicates_count_once():
    r = score_v2([VULN_USER], [det(), det(), det(cls=None)])
    assert outcomes(r) == (1, 0, 0, 0) and r.duplicate_detections == 2


def test_ambiguous_label_and_missing_execution_are_reported_not_scored():
    amb = LabeledScenarioV2("E3-USER", "/api/t/3/", "GET", "USER", False, 403, applicable=False,
                            note="gözlenen 500: etiket belirsiz")
    r = score_v2([amb, SAFE_OTHER], [], attempted=set())
    assert outcomes(r) == (0, 0, 0, 0)
    assert r.unsupported == ["E3-USER"] and r.not_attempted == ["E2-USER"]
    d = r.as_dict()
    assert d["evaluation_coverage"] == 0.0 and d["unsupported_reasons"]["E3-USER"].startswith("gözlenen")


def test_detection_without_observed_status_is_uncertain_even_if_verified():
    r = score_v2([VULN_USER], [det(observed=None)])
    assert r.tp == 0 and r.fn == 1 and r.uncertain_detections


def test_type_agnostic_scoring_counts_wrong_type_detection_as_tp():
    # H10-02 (G-11 kararı): birincil metrik "açık tespit edildi mi"; tür doğruluğu ayrı ikincil metriktir.
    r = score_v2([VULN_USER], [det(vtype="BFLA")], match_type=False)
    assert r.per_scenario["E1-USER"] == "TP" and outcomes(r) == (1, 0, 0, 0)


def test_type_agnostic_scoring_still_requires_expected_behaviour():
    assert score_v2([VULN_USER], [det(vtype="BFLA", expected=404)], match_type=False).per_scenario[
        "E1-USER"] == "MISMATCH"

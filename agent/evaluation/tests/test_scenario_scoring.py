"""scenario_score_v2 (aktörsüz girdide v1) deterministik birim testleri (geliştirme verisi; nihai küme kullanılmaz)."""
from agent.evaluation.scenario_scoring import Detection, LabeledScenario, score

BOLA = LabeledScenario("S1", "/api/t/1/", "PATCH", True, 403, "BOLA")
SAFE = LabeledScenario("S2", "/api/t/2/", "DELETE", False, 403)


def fail(endpoint="/api/t/1/", method="PATCH", vtype="BOLA", expected=403, observed=200, status="FAIL", cls=None):
    return Detection(endpoint, method, vtype, expected, status, observed, cls)


def test_correct_detection_is_true_positive():
    r = score([BOLA, SAFE], [fail()])
    assert (r.tp, r.fp, r.fn, r.tn) == (1, 0, 0, 1) and r.f1 == 1.0


def test_wrong_endpoint_is_not_credited():
    r = score([BOLA], [fail(endpoint="/api/baska/1/")])
    assert (r.tp, r.fn) == (0, 1) and r.unmatched_detections


def test_wrong_vulnerability_category_is_mismatch():
    r = score([BOLA], [fail(vtype="BFLA")])
    assert (r.tp, r.fp, r.fn) == (0, 1, 1) and r.per_scenario["S1"] == "MISMATCH"


def test_wrong_expected_behavior_is_mismatch():
    r = score([BOLA], [fail(expected=401)])
    assert r.per_scenario["S1"] == "MISMATCH"


def test_missing_evidence_is_not_a_detection():
    r = score([BOLA], [fail(status="ERROR", observed=None), fail(status="PASS", observed=403)])
    assert (r.tp, r.fn) == (0, 1)


def test_verified_finding_counts_as_evidence():
    r = score([BOLA], [fail(status=None, observed=None, cls="VERIFIED")])
    assert r.tp == 1


def test_possible_static_warning_is_not_a_detection():
    r = score([SAFE], [Detection("/api/t/2/", "DELETE", "BOLA", 403, None, None, "POSSIBLE")])
    assert (r.fp, r.tn) == (0, 1)


def test_duplicate_findings_count_once():
    r = score([BOLA], [fail(), fail(), fail(cls="VERIFIED")])
    assert (r.tp, r.fp) == (1, 0)


def test_secure_negative_with_claim_is_false_positive():
    r = score([SAFE], [fail(endpoint="/api/t/2/", method="DELETE", observed=204)])
    assert (r.fp, r.tn) == (1, 0)


def test_missed_vulnerability_is_false_negative():
    r = score([BOLA, SAFE], [])
    assert (r.fn, r.tn) == (1, 1) and r.recall == 0.0 and r.precision is None and r.f1 is None


def test_zero_denominators_return_none_not_zero_division():
    r = score([SAFE], [])
    assert r.precision is None and r.recall is None and r.f1 is None


def test_unsupported_and_not_attempted_are_reported_separately():
    na = LabeledScenario("S3", "/api/x/", "GET", True, 401, "AUTHN_MISSING", applicable=False)
    r = score([BOLA, na], [fail()], attempted={"S1"})
    assert r.unsupported == ["S3"] and r.tp == 1
    r2 = score([BOLA], [fail()], attempted=set())
    assert r2.not_attempted == ["S1"] and (r2.tp, r2.fn) == (0, 0)


# ---------------------------------------------------------------- PDQ-AI: aynı uçta rol başına senaryolar

ANON = LabeledScenario("K-1-ANONYMOUS", "/api/k/1/", "GET", False, 401, None, actor="anonymous")
OTHER = LabeledScenario("K-1-USER", "/api/k/1/", "GET", True, 404, "BOLA", actor="user")


def test_detection_for_one_role_is_not_charged_to_another_role_on_same_endpoint():
    """v1 hatası: tespit senaryoya yalnızca (endpoint, metot) ile bağlanıyordu; aynı uçtaki güvenli anonim senaryo
    BOLA tespiti yüzünden FP sayılıyordu."""
    r = score([ANON, OTHER], [Detection("/api/k/1/", "GET", "BOLA", 404, "FAIL", 200, None, actor="user")])
    assert r.per_scenario == {"K-1-ANONYMOUS": "TN", "K-1-USER": "TP"}
    assert (r.tp, r.fp, r.fn, r.tn) == (1, 0, 0, 1)


def test_detection_with_wrong_actor_is_not_credited_to_vulnerable_role():
    r = score([ANON, OTHER], [Detection("/api/k/1/", "GET", "AUTHN_MISSING", 401, "FAIL", 200, None, actor="anonymous")])
    assert r.per_scenario == {"K-1-ANONYMOUS": "FP", "K-1-USER": "FN"}


def test_actorless_detection_keeps_v1_endpoint_level_behaviour():
    r = score([BOLA, SAFE], [fail()])
    assert (r.tp, r.fp, r.fn, r.tn) == (1, 0, 0, 1)

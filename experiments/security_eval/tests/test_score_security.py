"""score_security.py için sentetik (elle yazılmış) mutation_harness_v2 çıktısıyla denetim."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from score_security import evaluate  # noqa: E402

REF = [
    {"requirement_code": "T-01", "category": "ACCESS_RULE",
     "specification": {"endpoint": "/api/t/1/", "method": "GET",
                       "expected_status_by_role": {"anonim": 401, "kullanici": 404, "sahip": 200}}},
    {"requirement_code": "T-02", "category": "ACCESS_RULE",
     "specification": {"endpoint": "/api/rapor/", "method": "GET",
                       "expected_status_by_role": {"kullanici": 403}}},
]
PLANNED = [{"scenario_id": "T-01-ANONYMOUS", "user": None}, {"scenario_id": "T-01-USER", "user": "u2"},
           {"scenario_id": "T-01-OWNER", "user": "u1"}, {"scenario_id": "T-02-USER", "user": "u2"}]
BASE = {"GET /api/t/1/  @anonim": 401, "GET /api/t/1/  @u2": 404, "GET /api/t/1/  @u1": 200,
        "GET /api/rapor/  @u2": 200}   # T-02-USER özgün uygulamada açıklı (BFLA)
ROUTES = {"/api/t/1/": ["pk"], "/api/rapor/": []}


def ev(sid, rule, exp, obs, cls="VERIFIED"):
    return {"source": "AUTH_TEST", "rule_id": rule, "classification": cls,
            "evidence": [{"source": "AUTH_TEST", "requirement_code": sid, "expected_status": exp,
                          "observed_status": obs, "classification": cls}]}


def run_tests(t1a="PASS", t1u="PASS", t2u=("FAIL", 200)):
    return {"T-01-ANONYMOUS": {"status": t1a, "observed_status": None},
            "T-01-USER": {"status": t1u, "observed_status": None},
            "T-02-USER": {"status": t2u[0], "observed_status": t2u[1]}}


def project(mutants):
    return {"project": "p", "reference": REF, "planned": PLANNED,
            "original_probe": {"results": BASE, "routes": ROUTES},
            "original_tests": [{"scenario": k, "execution": v} for k, v in run_tests().items()],
            "original_findings": [ev("T-02-USER", "AUTHZ_FUNCTION_ACCESS", 403, 200)], "mutants": mutants}


def test_original_tp_and_tn_and_mutant_bola_tp():
    m_bola = {"mutant_id": "m1", "classification": "NON_EQUIVALENT",
              "probe_changes": [{"request": "GET /api/t/1/  @u2", "original": 404, "mutant": 200}],
              "mutant_tests": run_tests(t1u=("FAIL")) | {"T-01-USER": {"status": "FAIL", "observed_status": 200}},
              "mutant_findings": [ev("T-02-USER", "AUTHZ_FUNCTION_ACCESS", 403, 200),
                                  ev("T-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200),
                                  ev("T-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200)]}
    r = evaluate({"projects": [project([m_bola])]})
    s = r["scenario_level"]
    # özgün: T-02-USER TP, T-01-ANONYMOUS TN, T-01-USER TN; mutant: değişen T-01-USER TP (T-02 tekrar sayılmaz)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (2, 0, 0, 2) and s["f1"] == 1.0
    # özgündeki T-02 bulgusu mutantta tekrar sayılmaz; aynı senaryoya iki bulgu tek kayıt
    assert r["finding_level"]["correct"] == 2 and r["finding_level"]["findings"] == 2


def test_missed_seeded_vulnerability_is_fn_and_error_is_not_attempted():
    m = {"mutant_id": "m2", "classification": "NON_EQUIVALENT",
         "probe_changes": [{"request": "GET /api/t/1/  @anonim", "original": 401, "mutant": 200},
                           {"request": "GET /api/t/1/  @u2", "original": 404, "mutant": 500}],
         "mutant_tests": run_tests(t1a="PASS", t1u="ERROR"), "mutant_findings": []}
    r = evaluate({"projects": [project([m])]})
    pv = r["per_variant"][1]
    assert pv["per_scenario"] == {"T-01-ANONYMOUS": "FN"}           # yürütüldü ama açığı yakalamadı
    assert "T-01-USER" in pv["unsupported_reasons"]                  # 500 → etiket belirsiz, puanlanmaz


def test_wrong_type_is_mismatch_and_claim_on_unchanged_secure_scenario_is_fp():
    m = {"mutant_id": "m3", "classification": "NON_EQUIVALENT",
         "probe_changes": [{"request": "GET /api/t/1/  @u2", "original": 404, "mutant": 200}],
         "mutant_tests": run_tests() | {"T-01-USER": {"status": "FAIL", "observed_status": 200},
                                         "T-01-ANONYMOUS": {"status": "FAIL", "observed_status": 200}},
         "mutant_findings": [ev("T-01-USER", "AUTHZ_FUNCTION_ACCESS", 404, 200),
                             ev("T-01-ANONYMOUS", "AUTHN_MISSING", 401, 200)]}
    r = evaluate({"projects": [project([m])]})
    pv = r["per_variant"][1]
    assert pv["per_scenario"] == {"T-01-USER": "MISMATCH", "T-01-ANONYMOUS": "FP"}


def test_equivalent_and_unexecuted_mutants_are_not_variants():
    eq = {"mutant_id": "e", "classification": "EQUIVALENT_UNDER_PROBE"}
    r = evaluate({"projects": [project([eq])]})
    assert r["scenario_level"]["variants"] == 1


def test_vuln_type_follows_reference_roles_not_route_shape():
    from score_security import vuln_type
    routes = {"/api/kurslar/MAT101/": ["kod"]}
    # "Kursu yalnızca personel siler": rota argümanlı ama rol düzeyli kural → BFLA.
    assert vuln_type("USER", "/api/kurslar/MAT101/", routes, frozenset({"ADMIN"})) == "BFLA"
    # Sahibe açık kural: sahibi olmayan kullanıcının erişimi nesne düzeyli → BOLA.
    assert vuln_type("USER", "/api/kurslar/MAT101/", routes, frozenset({"OWNER", "ADMIN"})) == "BOLA"
    # Referans rol bilgisi yoksa rota şekline geri düşülür; eski kural duyarlılık için korunur.
    assert vuln_type("USER", "/api/kurslar/MAT101/", routes) == "BOLA"
    assert vuln_type("USER", "/api/kurslar/MAT101/", routes, frozenset({"ADMIN"}), "route_kwargs") == "BOLA"
    assert vuln_type("ANONYMOUS", "/x/", {}) == "AUTHN_MISSING"


def test_type_agnostic_evaluation_counts_wrong_type_as_detection_and_reports_type_separately():
    # H10-02 (G-11): birincil metrik tespittir; tür hatası bulgu düzeyinde ``wrong_type`` olarak ayrı kalır.
    m = {"mutant_id": "m3", "classification": "NON_EQUIVALENT",
         "probe_changes": [{"request": "GET /api/t/1/  @u2", "original": 404, "mutant": 200}],
         "mutant_tests": run_tests() | {"T-01-USER": {"status": "FAIL", "observed_status": 200}},
         "mutant_findings": [ev("T-01-USER", "AUTHZ_FUNCTION_ACCESS", 404, 200)]}
    r = evaluate({"projects": [project([m])]}, match_type=False)
    assert r["per_variant"][1]["per_scenario"] == {"T-01-USER": "TP"}
    assert r["match_type"] is False and r["finding_level"]["wrong_type"] == 1


def test_per_variant_reports_attempted_scenarios_for_paired_comparison():
    # Eşleştirilmiş karşılaştırma (H10-02), yöntemin denediği ama puanlanmayan birimi (iddiasız, değişmeyen güvenli
    # senaryo) örtük TN sayabilmek için varyant başına denenen senaryoları bilmelidir.
    m = {"mutant_id": "m1", "classification": "NON_EQUIVALENT",
         "probe_changes": [{"request": "GET /api/t/1/  @u2", "original": 404, "mutant": 200}],
         "mutant_tests": run_tests(t1a="ERROR") | {"T-01-USER": {"status": "FAIL", "observed_status": 200}},
         "mutant_findings": [ev("T-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200)]}
    pv = {v["variant"]: v for v in evaluate({"projects": [project([m])]})["per_variant"]}
    assert pv["original"]["attempted"] == ["T-01-ANONYMOUS", "T-01-USER", "T-02-USER"]
    assert pv["m1"]["attempted"] == ["T-01-USER", "T-02-USER"]

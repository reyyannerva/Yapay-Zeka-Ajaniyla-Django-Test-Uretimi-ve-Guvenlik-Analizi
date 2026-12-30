"""Ortak senaryo tablosu ve kapsam duyarlılık analizi (keşifsel; ön kayıtlı metrikleri değiştirmez)."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
FINAL_EVAL = HERE.parent / "final_eval"
sys.path[:0] = [str(HERE), str(FINAL_EVAL / "tests")]
import senaryo_tablosu as st  # noqa: E402
from test_final_eval import PASS, _diag, _finding, make_set  # noqa: E402

VULN_FAIL = {"status": "FAIL", "observed_status": 200}


# ------------------------------------------------------------------ aşama
@pytest.mark.parametrize("test, skipped, expected", [
    (None, {"code": "MISSING_SCENARIO_DATA"}, "atlandi"),
    (None, None, "izsiz"),
    ({"execution": None}, None, "yurutulmedi"),
    ({"execution": {"status": "NOT_EXECUTED"}}, None, "yurutulmedi"),
    ({"execution": {"status": "PASS", "observed_status": None}}, None, "yurutuldu"),
    ({"execution": {"status": "FAIL", "observed_status": 200}}, None, "yurutuldu"),
    ({"execution": {"status": "FAIL", "observed_status": None}}, None, "yurutme_hatasi"),
    ({"execution": {"status": "ERROR", "observed_status": None}}, None, "yurutme_hatasi"),
    ({"execution": {"status": "TIMEOUT"}}, None, "yurutme_hatasi"),
])
def test_stage(test, skipped, expected):
    assert st.asama(test, skipped) == expected


def test_executed_stage_matches_scorer_attempted_definition():
    from score_security import attempted
    cases = {"a": {"status": "PASS"}, "b": {"status": "FAIL", "observed_status": 403},
             "c": {"status": "FAIL", "observed_status": None}, "d": {"status": "ERROR"}, "e": None}
    tried = attempted(cases)
    for sid, ex in cases.items():
        assert (st.asama({"execution": ex}, None) == "yurutuldu") is (sid in tried)


# ------------------------------------------------------------------ üretilmeme nedeni
def test_reason_from_skipped_then_from_diagnostics():
    run = {"skipped": [{"scenario_id": "APP-01-OWNER", "code": "MISSING_SCENARIO_DATA", "detail": "sahiplik"}],
           "diagnostics": ["Kural tabanlı: APP-02-USER üretilmedi (INVALID_STATUS): secure_status=409; x"]}
    assert st.uretilmeme_nedeni(run, "APP-01-OWNER") == ("MISSING_SCENARIO_DATA", "sahiplik")
    assert st.uretilmeme_nedeni(run, "APP-02-USER") == ("INVALID_STATUS", "secure_status=409; x")
    assert st.uretilmeme_nedeni(run, "APP-01-USER") == ("", "")


# ------------------------------------------------------------------ satırlar
def _doc_with_gap():
    d = _diag({"APP-01-ANONYMOUS": PASS, "APP-01-USER": VULN_FAIL},
              [_finding("APP-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200)])
    d["runs"][0]["skipped"] = [{"scenario_id": "APP-01-OWNER", "code": "MISSING_SCENARIO_DATA", "detail": "s"}]
    d["runs"][0]["tests"][0]["llm"] = {"prompt_tokens": 10, "completion_tokens": 5, "latency_ms": 700}
    return d


def test_rows_cover_every_planned_scenario_without_labels():
    rows = st.satirlar(_doc_with_gap())
    by = {r["senaryo"]: r for r in rows}
    assert set(by) == {"APP-01-ANONYMOUS", "APP-01-USER", "APP-01-OWNER", "APP-02-USER"}
    assert by["APP-01-OWNER"]["asama"] == "atlandi"
    assert by["APP-01-OWNER"]["neden_kodu"] == "MISSING_SCENARIO_DATA"
    assert by["APP-02-USER"]["asama"] == "izsiz"
    assert by["APP-01-USER"]["bulgu"] is True and by["APP-01-USER"]["bulgu_turu"] == "BOLA"
    assert by["APP-01-ANONYMOUS"]["bulgu"] is False
    assert by["APP-01-USER"]["beklenen_durum"] == 404 and by["APP-01-USER"]["rol"] == "USER"
    assert by["APP-01-ANONYMOUS"]["prompt_token"] == 10 and by["APP-01-ANONYMOUS"]["llm_ms"] == 700
    assert by["APP-01-ANONYMOUS"]["model"] == "qwen2.5-coder:3b"
    assert "acik" not in by["APP-01-USER"]  # etiket verilmeden etiket sütunu yok


def test_rows_with_labels_agree_with_final_scorer(tmp_path):
    root = make_set(tmp_path)
    rows = {r["senaryo"]: r for r in st.satirlar(_doc_with_gap(), root)}
    assert rows["APP-01-USER"]["tespit_sonucu"] == "TP"
    assert rows["APP-01-ANONYMOUS"]["tespit_sonucu"] == "TN"
    assert rows["APP-01-OWNER"]["tespit_sonucu"] == ""          # tespit kümesinde değil (beklenen 200)
    assert rows["APP-02-USER"]["tespit_sonucu"] == ""           # girdi doğrulama
    assert rows["APP-01-USER"]["dogru_sonuc"] is True
    assert rows["APP-01-OWNER"]["dogru_sonuc"] is False
    assert rows["APP-01-USER"]["acik"] is True and rows["APP-01-USER"]["acik_turu"] == "BOLA"


def test_not_attempted_detection_scenario_is_marked(tmp_path):
    root = make_set(tmp_path)
    d = _diag({"APP-01-ANONYMOUS": PASS}, [])
    rows = {r["senaryo"]: r for r in st.satirlar(d, root)}
    assert rows["APP-01-USER"]["tespit_sonucu"] == "DENENMEDI"
    assert rows["APP-01-USER"]["asama"] == "izsiz"


# ------------------------------------------------------------------ duyarlılık
def test_sensitivity_counts_untried_vulnerable_as_fn(tmp_path):
    root = make_set(tmp_path)
    d = _diag({"APP-01-ANONYMOUS": PASS}, [])
    s = st.duyarlilik(d, root)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (0, 0, 0, 1)
    assert s["denenmeyen"] == 1 and s["denenmeyen_acikli"] == 1 and s["denenmeyen_guvenli"] == 0
    assert s["f1_onkayitli"] is None          # 2TP+FP+FN = 0 → tanımsız
    assert s["f1_duyarlilik"] == 0.0          # açıklı denenmeyen FN sayılınca
    assert s["tespit_kumesi"] == 2 and s["kapsam"] == pytest.approx(0.5)


def test_sensitivity_equals_primary_when_everything_tried(tmp_path):
    root = make_set(tmp_path)
    d = _diag({"APP-01-ANONYMOUS": PASS, "APP-01-USER": VULN_FAIL},
              [_finding("APP-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200)])
    s = st.duyarlilik(d, root)
    assert s["f1_onkayitli"] == s["f1_duyarlilik"] == 1.0 and s["kapsam"] == 1.0


def test_sensitivity_type_matched_uses_same_untried_set(tmp_path):
    root = make_set(tmp_path)
    d = _diag({"APP-01-ANONYMOUS": PASS, "APP-01-USER": VULN_FAIL},
              [_finding("APP-01-USER", "AUTHZ_FUNCTION_ACCESS", 404, 200)])
    s = st.duyarlilik(d, root, match_type=True)
    assert (s["tp"], s["fp"], s["fn"]) == (0, 1, 1) and s["f1_duyarlilik"] == 0.0


# ------------------------------------------------------------------ kayıt düzeltmeli (gözlenen durum kurtarma)
@pytest.mark.parametrize("summary, expected, observed", [
    ("AssertionError: [H304] scenario=X check=status expected=400 observed=200 | sahip 400", 400, 200),
    ('assert 200 == 404\n +  where 200 = <Response status_code=200, "application/json">.status_code', 404, 200),
    ("assert 204 == 404\n +  where 204 = <Response status_code=204>.status_code", 404, 204),
    ("assert 200 == 404\n +  where 200 = <Response status_code=200>.status_code", 403, None),  # beklenti farklı
    ("assert 200 == 404", 404, None),                                                       # yanıt kanıtı yok
    ("KeyError: 'id'", 404, None),
])
def test_recover_observed_mirrors_product_parser(summary, expected, observed):
    assert st.gozlenen_kurtar(summary, expected) == observed


def test_completed_record_turns_hidden_miss_into_fn_and_fixes_correctness(tmp_path):
    root = make_set(tmp_path)
    d = _diag({"APP-01-ANONYMOUS": PASS,
               "APP-01-USER": {"status": "FAIL", "observed_status": None,
                               "error_summary": "assert 200 == 404\n +  where 200 = <Response status_code=200>.x"},
               "APP-02-USER": {"status": "FAIL", "observed_status": None,
                               "error_summary": "[H304] scenario=APP-02-USER check=status expected=400 observed=201"}},
              [])
    assert st.duyarlilik(d, root)["denenmeyen_acikli"] == 1           # ön kayıtlı: gizli kayıp "denenmedi"
    fixed, n = st.kayit_tamamla(d)
    assert n == 2 and d["runs"][0]["tests"][1]["execution"]["observed_status"] is None  # özgün kanıt değişmez
    s = st.duyarlilik(fixed, root)
    assert (s["tp"], s["fn"], s["denenmeyen_acikli"]) == (0, 1, 0)    # bulgu yok → FN
    rows = {r["senaryo"]: r for r in st.satirlar(fixed, root)}
    assert rows["APP-02-USER"]["dogru_sonuc"] is True                  # 2xx gözlenen FAIL: kusuru yakaladı


# ------------------------------------------------------------------ betimsel ve CLI
def test_descriptive_sums_llm_cost_and_counts_fallback():
    d = _doc_with_gap()
    d["runs"][0]["timing"] = {"llm_latency_ms": 900, "prompt_tokens": 30, "completion_tokens": 8}
    d["runs"][0]["llm_calls"] = 2
    d["runs"][0]["tests"][1]["engine"] = "RULE_BASED"
    b = st.betimsel(d, "\tElapsed (wall clock) time (h:mm:ss or m:ss): 17:48.36\n")
    assert (b["llm_ms"], b["prompt_token"], b["completion_token"], b["llm_cagri"]) == (900, 30, 8, 2)
    assert b["uretilen_test"] == 2 and b["yedek_test"] == 1
    assert b["is_suresi_s"] == pytest.approx(17 * 60 + 48.36)


def test_elapsed_parses_hours():
    assert st._elapsed_s("Elapsed (wall clock) time (h:mm:ss or m:ss): 1:02:03\n") == 3723
    assert st._elapsed_s("yok") is None


def test_build_writes_csv_json_md(tmp_path):
    root = make_set(tmp_path)
    p = tmp_path / "k" / "diagnostic.json"
    p.parent.mkdir()
    p.write_text(json.dumps(_doc_with_gap()), encoding="utf-8")
    out = tmp_path / "o"
    st.main(["--set", str(root), "--diagnostic", str(p), "--out", str(out)])
    data = json.loads((out / "senaryo-tablosu.json").read_text(encoding="utf-8"))
    assert len(data["satirlar"]) == 4 and data["kesifsel"] is True
    assert data["kosular"][0]["kayit_duzeltmeli"]["tamamlanan_test"] == 0
    csv_text = (out / "senaryo-tablosu.csv").read_text(encoding="utf-8-sig")
    assert csv_text.splitlines()[0].startswith("model,yontem,tekrar,uygulama,senaryo")
    md = (out / "senaryo-analizi.md").read_text(encoding="utf-8")
    assert "Keşifsel" in md and "elle düzenlemeyin" in md

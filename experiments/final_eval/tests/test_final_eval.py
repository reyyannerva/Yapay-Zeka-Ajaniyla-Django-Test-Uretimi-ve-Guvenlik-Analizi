"""Nihai koşu zinciri: mühür doğrulama, etiket okuma, puanlama, istatistik ve deneme kümesi (sentetik girdiyle)."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import build_dryrun_set  # noqa: E402
import final_stats  # noqa: E402
from kume import apps, check_consistency, normalize, seal_entries, set_root, verify  # noqa: E402
from score_final import correct_outcome, evaluate_final  # noqa: E402

REFERENCE = [
    {"requirement_code": "ROL-ANONIM", "category": "ROLE", "title": "Ziyaretçi",
     "specification": {"schema_version": 1, "role": "anonim"}},
    {"requirement_code": "APP-01", "category": "ACCESS_RULE", "title": "Nesneyi yalnızca sahibi görür",
     "expected_result": "anonim 401, kullanıcı 404, sahip 200",
     "specification": {"schema_version": 1, "endpoint": "/api/n/1/", "method": "GET",
                       "expected_status_by_role": {"anonim": 401, "kullanici": 404, "sahip": 200}}},
    {"requirement_code": "APP-02", "category": "ACCESS_RULE", "title": "Geçersiz gövde reddedilir",
     "expected_result": "kullanıcı 400",
     "specification": {"schema_version": 1, "endpoint": "/api/n/", "method": "POST",
                       "expected_status_by_role": {"kullanici": 400}, "request_body": {"ad": ""}}},
]


def _gt_row(sid, role, method, endpoint, kind, expected, vulnerable, vtype=None, applicable=True):
    return {"scenario_id": sid, "requirement_code": sid.rsplit("-", 1)[0], "role": role, "method": method,
            "endpoint": endpoint, "request_body": None, "kind": kind, "expected_secure_status": expected,
            "vulnerable": vulnerable, "vulnerability_type": vtype, "applicable": applicable, "gerekce": "§1"}


GROUND_TRUTH = {"kume_surumu": 1, "uygulama": "app", "senaryolar": [
    _gt_row("APP-01-ANONYMOUS", "anonim", "GET", "/api/n/1/", "erisim", 401, False),
    _gt_row("APP-01-USER", "kullanici", "GET", "/api/n/1/", "erisim", 404, True, "API1:2023"),
    _gt_row("APP-01-OWNER", "sahip", "GET", "/api/n/1/", "erisim", 200, False),
    _gt_row("APP-02-USER", "kullanici", "POST", "/api/n/", "girdi_dogrulama", 400, True),
]}


def make_set(tmp_path: Path, gt=None) -> Path:
    root = tmp_path / "cozulmus" / "nihai-kume"
    d = root / "app"
    (d / "proje").mkdir(parents=True)
    (d / "proje" / "manage.py").write_text("print('x')\n", encoding="utf-8")
    (d / "reference.json").write_text(json.dumps(REFERENCE), encoding="utf-8")
    (d / "ground_truth.json").write_text(json.dumps(gt or GROUND_TRUTH), encoding="utf-8")
    (root / "kontrol-raporu.md").write_text("ok\n", encoding="utf-8")
    return root


def seal_of(root: Path, prefix="nihai-kume/") -> dict:
    return {"olusturma_tarihi": "2026-12-30", "dosyalar": [
        {"yol": prefix + p.relative_to(root).as_posix(), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in sorted(root.rglob("*")) if p.is_file()]}


# ------------------------------------------------------------------ mühür
def test_seal_entries_accepts_list_and_mapping_forms():
    h = "a" * 64
    assert seal_entries({"dosyalar": [{"yol": "nihai-kume/x/a.json", "sha256": h}]}) == {"x/a.json": h}
    assert seal_entries({"files": {"x\\a.json": h.upper()}}) == {"x/a.json": h}
    assert normalize("./nihai-kume/x/a.json") == "x/a.json"


def test_seal_entries_rejects_conflicting_digests_for_same_file():
    with pytest.raises(ValueError):
        seal_entries({"a": [{"yol": "x/a", "sha256": "a" * 64}, {"yol": "x/a", "sha256": "b" * 64}]})


def test_verify_passes_for_intact_set_with_any_root_folder_name(tmp_path):
    root = make_set(tmp_path)
    assert verify(root, seal_of(root))["ok"]
    assert verify(root, seal_of(root, prefix="baska-ad/"))["ok"]


@pytest.mark.parametrize("tamper", ["modify", "add", "remove"])
def test_verify_fails_on_modified_added_or_missing_file(tmp_path, tamper):
    root = make_set(tmp_path)
    seal = seal_of(root)
    if tamper == "modify":
        (root / "app" / "ground_truth.json").write_text("{}", encoding="utf-8")
    elif tamper == "add":
        (root / "app" / "ek.txt").write_text("x", encoding="utf-8")
    else:
        (root / "kontrol-raporu.md").unlink()
    report = verify(root, seal)
    assert not report["ok"]
    assert report["mismatched"] or report["unsealed"] or report["missing"]


def test_verify_fails_on_empty_seal(tmp_path):
    assert not verify(make_set(tmp_path), {"dosyalar": []})["ok"]


def test_set_root_and_consistency(tmp_path):
    root = make_set(tmp_path)
    assert set_root(tmp_path / "cozulmus") == root
    assert check_consistency(root) == {"app": {"scenarios": 4, "applicable": 4}}


def test_consistency_rejects_missing_label_and_status_drift(tmp_path):
    gt = copy.deepcopy(GROUND_TRUTH)
    gt["senaryolar"].pop()
    with pytest.raises(SystemExit):
        check_consistency(make_set(tmp_path / "a", gt))
    gt = copy.deepcopy(GROUND_TRUTH)
    gt["senaryolar"][0]["expected_secure_status"] = 403
    with pytest.raises(SystemExit):
        check_consistency(make_set(tmp_path / "b", gt))


# ------------------------------------------------------------------ puanlama
def _finding(sid, rule, expected, observed):
    return {"rule_id": rule, "classification": "VERIFIED", "details": {"evidence": [
        {"source": "AUTH_TEST", "requirement_code": sid, "expected_status": expected, "observed_status": observed,
         "classification": "VERIFIED"}]}}


def _diag(executions: dict, findings: list, variant="v", method_key="direct-v2-scientific", rep="1",
          model="OLLAMA/qwen2.5-coder:3b"):
    tests = [{"scenario": sid, "test_name": f"test_{i}", "engine": "LLM", "source_code": "def test_x():\n    pass\n",
              "validation": {"first_pass_outcome": "VALID"}, "execution": ex} for i, (sid, ex) in
             enumerate(executions.items())]
    return {"variant": variant, "method_key": method_key, "rep": rep, "model": model, "commit": "abc1234",
            "runs": [{"project": "app", "reference": REFERENCE, "tests": tests, "findings": findings, "skipped": []}]}


PASS = {"status": "PASS", "observed_status": None}


def test_detection_counts_against_ground_truth(tmp_path):
    root = make_set(tmp_path)
    found = _diag({"APP-01-ANONYMOUS": PASS, "APP-01-USER": {"status": "FAIL", "observed_status": 200}},
                  [_finding("APP-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200)])
    s = evaluate_final(found, root)["scenario_level"]
    assert (s["tp"], s["fp"], s["fn"], s["tn"], s["f1"]) == (1, 0, 0, 1, 1.0)
    missed = _diag({"APP-01-ANONYMOUS": PASS, "APP-01-USER": {"status": "PASS", "observed_status": None}}, [])
    s = evaluate_final(missed, root)["scenario_level"]
    assert (s["tp"], s["fn"], s["tn"]) == (0, 1, 1)


def test_not_attempted_scenario_is_outside_f1_and_counted(tmp_path):
    root = make_set(tmp_path)
    s = evaluate_final(_diag({"APP-01-ANONYMOUS": PASS}, []), root)["scenario_level"]
    assert (s["tp"], s["fn"], s["tn"], s["not_attempted"]) == (0, 0, 1, 1)


def test_type_matched_scoring_counts_wrong_type_as_fp_and_fn(tmp_path):
    root = make_set(tmp_path)
    d = _diag({"APP-01-ANONYMOUS": PASS, "APP-01-USER": {"status": "FAIL", "observed_status": 200}},
              [_finding("APP-01-USER", "AUTHZ_FUNCTION_ACCESS", 404, 200)])
    assert evaluate_final(d, root, match_type=False)["scenario_level"]["tp"] == 1
    s = evaluate_final(d, root, match_type=True)["scenario_level"]
    assert (s["tp"], s["fp"], s["fn"]) == (0, 1, 1)


def test_input_validation_scenarios_are_scored_only_for_correctness(tmp_path):
    root = make_set(tmp_path)
    d = _diag({"APP-02-USER": {"status": "FAIL", "observed_status": 201}, "APP-01-OWNER": PASS}, [])
    ev = evaluate_final(d, root)
    assert "APP-02-USER" not in ev["per_variant"][0]["per_scenario"]
    assert ev["correctness"]["per_scenario"]["app|APP-02-USER"] is True
    assert ev["correctness"]["per_scenario"]["app|APP-01-OWNER"] is True
    assert ev["correctness"]["per_scenario"]["app|APP-01-USER"] is False  # test üretilmedi → doğru değil
    assert ev["correctness"]["applicable"] == 4


@pytest.mark.parametrize("vulnerable, execution, expected", [
    (True, {"status": "FAIL", "observed_status": 200}, True),
    (True, {"status": "FAIL", "observed_status": 403}, False),
    (True, {"status": "ERROR", "observed_status": None}, False),
    (False, {"status": "PASS", "observed_status": None}, True),
    (False, {"status": "FAIL", "observed_status": 200}, False),
    (False, None, False),
])
def test_correct_outcome(vulnerable, execution, expected):
    assert correct_outcome({"vulnerable": vulnerable}, execution) is expected


# ------------------------------------------------------------------ istatistik
def test_final_stats_groups_by_model_and_rep_and_reuses_rule_based(tmp_path):
    root = make_set(tmp_path)
    good = {"APP-01-ANONYMOUS": PASS, "APP-01-USER": {"status": "FAIL", "observed_status": 200}}
    paths = []
    specs = [("rule-based", "1", "OLLAMA/", [_finding("APP-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200)])]
    for rep in ("1", "2", "3"):
        specs.append(("direct-v2-scientific", rep, "OLLAMA/qwen2.5-coder:3b",
                      [_finding("APP-01-USER", "AUTHZ_OBJECT_ACCESS", 404, 200)] if rep != "2" else []))
    for i, (m, rep, model, finds) in enumerate(specs):
        p = tmp_path / f"d{i}" / "diagnostic.json"
        p.parent.mkdir()
        p.write_text(json.dumps(_diag(good, finds, variant=f"x-{m}-r{rep}", method_key=m, rep=rep, model=model)),
                     encoding="utf-8")
        paths.append(p)
    data = final_stats.build(root, paths, "dry_run")
    table = data["models"]["qwen2.5-coder:3b"]
    assert list(table) == ["rule-based", "direct-v2-scientific"]
    assert set(table["direct-v2-scientific"]["reps"]) == {1, 2, 3}
    assert table["direct-v2-scientific"]["summary"]["f1"] == pytest.approx(
        {"mean": 2 / 3, "min": 0.0, "max": 1.0, "n": 3})
    assert table["rule-based"]["reps"][1]["detection"]["f1"] == 1.0
    assert set(data["mcnemar"]["qwen2.5-coder:3b"]) == {"1", "2", "3"}
    md = final_stats.to_markdown(data)
    assert "Deneme koşusudur" in md and "qwen2.5-coder:3b" in md


def test_final_stats_rejects_duplicate_run(tmp_path):
    root = make_set(tmp_path)
    paths = []
    for i in range(2):
        p = tmp_path / f"d{i}" / "diagnostic.json"
        p.parent.mkdir()
        p.write_text(json.dumps(_diag({"APP-01-ANONYMOUS": PASS}, [])), encoding="utf-8")
        paths.append(p)
    with pytest.raises(SystemExit):
        final_stats.build(root, paths, "final")


# ------------------------------------------------------------------ deneme kümesi
def test_dryrun_set_is_consistent_and_sealed(tmp_path):
    out = tmp_path / "nihai-kume"
    seal = build_dryrun_set.build(out)  # bütün uygulamalar
    assert verify(out, seal)["ok"]
    report = check_consistency(out)
    assert set(report) == set(build_dryrun_set.APPS)
    assert sum(r["scenarios"] for r in report.values()) == 102
    assert set(apps(out)) == set(build_dryrun_set.APPS)
    rows = [s for a in apps(out).values() for s in json.loads((a / "ground_truth.json").read_text("utf-8"))["senaryolar"]]
    assert any(s["vulnerable"] for s in rows)
    assert all(s["vulnerability_type"] in ("API1:2023", "API2:2023", "API5:2023") for s in rows
               if s["vulnerable"] and s["kind"] == "erisim")


def test_dryrun_set_subset_matches_final_scale(tmp_path):
    out = tmp_path / "nihai-kume"
    seal = build_dryrun_set.build(out, ["destek_api", "ekipman_api", "rota_api"])
    assert verify(out, seal)["ok"]
    assert sum(r["scenarios"] for r in check_consistency(out).values()) == 40


# ------------------------------------------------------------------ arşiv kimliği (mühürdeki "arsiv" nesnesi)
from kume import archive_digest, main as kume_main  # noqa: E402

ARCHIVE_SEAL = {"olusturma": "2026-12-30", "arsiv": {"yol": "nihai-kume.7z", "sha256": "c" * 64, "bayt": 10},
                "senaryo_sayilari": {"toplam": 4}}


def test_archive_object_is_identity_not_a_file_entry(tmp_path):
    root = make_set(tmp_path)
    seal = {**ARCHIVE_SEAL, **seal_of(root)}
    assert not any(k.endswith(".7z") for k in seal_entries(seal))
    assert verify(root, seal)["ok"]
    assert archive_digest(seal) == "c" * 64
    assert archive_digest({"archive_sha256": "D" * 64}) == "d" * 64
    assert archive_digest(seal_of(root)) is None


def _run_cli(tmp_path, seal, archive_bytes):
    root = make_set(tmp_path)
    seal = {**seal, **seal_of(root)}
    (tmp_path / "muhur.json").write_text(json.dumps(seal), encoding="utf-8")
    arc = tmp_path / "kume.7z"
    arc.write_bytes(archive_bytes)
    return kume_main(["dogrula", str(tmp_path / "cozulmus"), str(tmp_path / "muhur.json"), str(tmp_path / "r.json"),
                      str(arc)])


def test_cli_accepts_archive_matching_seal(tmp_path):
    data = b"sifreli-arsiv"
    seal = {"arsiv": {"yol": "nihai-kume.7z", "sha256": hashlib.sha256(data).hexdigest()}}
    assert _run_cli(tmp_path, seal, data) == 0
    assert json.loads((tmp_path / "r.json").read_text("utf-8"))["archive_ok"] is True


def test_cli_stops_when_archive_differs_from_seal(tmp_path):
    with pytest.raises(SystemExit):
        _run_cli(tmp_path, ARCHIVE_SEAL, b"baska-arsiv")
    assert json.loads((tmp_path / "r.json").read_text("utf-8"))["archive_ok"] is False

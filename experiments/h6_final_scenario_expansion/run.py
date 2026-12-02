"""Katman C deney yürütücüsü — Hafta 6 nihai denetimi (H6-05 / #49 genişlemesi).

Adımlar (``python -m experiments.h6_final_scenario_expansion.run <komut>``):

* ``freeze``  — ground truth, senaryolar, ayrım ve kehanet kanıtını üretimden ÖNCE dondurur (``FROZEN.json``).
* ``verify``  — dondurma özetlerini doğrular.
* ``generate``— etiket maskeli girdilerle H3-04 kural tabanlı üreticiyi 48 senaryonun TAMAMINDA çalıştırır.
* ``llm``     — önceden seçilmiş temsilî alt kümede (8) H3-05 Groq LLM üretimi (gerçek ağ çağrısı; anahtar
                yalnızca ortamda/proxy'de, hiçbir dosyaya yazılmaz).
* ``evaluate``— H6-04 statik doğrulama (+ en fazla bir onarım) ve #32 değerlendirme hattıyla GERÇEK pytest
                yürütmesi (kural tabanlı 48; LLM ve hibrit yalnız alt küme), metrikler ve kanıt dosyaları.

Paylaşılan paketler (``agent.evaluation``, ``agent.test_generation.*``, H5-05 hibrit/yürütücü) DEĞİŞTİRİLMEZ;
yalnızca çağrılır. Statik doğrulama ``PASS`` sayılmaz; yürütme sonucu ayrı alandadır.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from argparse import Namespace
from collections import Counter
from fractions import Fraction
from pathlib import Path

from agent.evaluation import manifest as mf
from agent.evaluation.artifacts import llm_artifacts, rule_based_artifacts

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LAYER = HERE / "layer_c"
INPUTS = LAYER / "generator_inputs"
RB = LAYER / "generated" / "rule_based"
LLM = LAYER / "generated" / "llm"
RESULTS = HERE / "results"
SAMPLE_APP = REPO / "benchmarks/drf_fixtures/sample_app"
ENDPOINTS = REPO / "experiments/h3_04_rule_based_baseline/endpoint_summary.json"
SC_SCHEMA = REPO / "benchmarks/drf_fixtures/scenarios/scenarios.schema.json"
GT_SCHEMA = REPO / "benchmarks/reference_cases/ground_truth.schema.json"
FROZEN_FILES = ["scenarios.json", "ground_truth.json", "split.json", "oracle_verification.json"]
EXTERNAL_FROZEN = [ENDPOINTS, SC_SCHEMA, GT_SCHEMA,
                   *sorted(p for p in (SAMPLE_APP / "catalog").rglob("*") if p.is_file() and p.suffix in (".py", ".json")
                           and "__pycache__" not in p.parts)]


def _load(name: str) -> dict:
    return json.loads((LAYER / name).read_text(encoding="utf-8"))


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=1) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


# ----------------------------------------------------------------------------- dondurma

def _digests() -> dict[str, str]:
    out = {name: mf.sha256(LAYER / name) for name in FROZEN_FILES}
    out.update({mf.rel(p): mf.sha256(p) for p in EXTERNAL_FROZEN})
    return out


def freeze() -> dict:
    from datetime import datetime, timezone
    if (LAYER / "FROZEN.json").exists():
        raise SystemExit("FROZEN.json zaten var; dondurulmuş veri yeniden yazılmaz.")
    doc = {"frozen": "Katman C ground truth, senaryolar, aile ayrımı ve kehanet kanıtı — ÜRETİMDEN ÖNCE donduruldu",
           "frozen_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
           "hash_method": "SHA-256, CRLF→LF normalleştirilmiş içerik (agent.evaluation.manifest.sha256)",
           "rules": ["Ground truth üretim sonuçları görülmeden yazıldı ve kehanetle doğrulandı.",
                     "Sonuçlar görüldükten sonra ground truth, senaryo kümesi ve ayrım değiştirilmez.",
                     "Mühürlü H3-03 test kümesi (test_set.json) açılmadı/kullanılmadı.",
                     "Test aileleri (split.json) kural tabanlı üreticiyi ayarlamak için kullanılmaz."],
           "history": [{"version": "1.0.0", "record": "FROZEN_v1.0.0.json", "superseded_because": (
               "SC-HTB-001 rol etiketi fixture ile çelişiyordu (user ↔ alice makale 1'in sahibi); kural tabanlı "
               "üreticinin girdi doğrulaması ROLE_MISMATCH/INVALID_INPUT verdi. Rol 'owner' yapıldı; beklenen durum "
               "(405), uç, gövde ve diğer 47 senaryo değişmedi. Hiçbir test yürütülmeden düzeltildi.")}],
           "sha256": _digests()}
    _write(LAYER / "FROZEN.json", doc)
    return doc


def verify_frozen() -> list[str]:
    frozen = _load("FROZEN.json")["sha256"]
    now = _digests()
    return [f"değişmiş/eksik: {k}" for k, v in frozen.items() if now.get(k) != v]


def _require_frozen() -> None:
    problems = verify_frozen()
    if problems:
        raise mf.IntegrityError("Katman C donmuş girdileri doğrulanamadı: " + "; ".join(problems))


# ----------------------------------------------------------------------------- üretim

def prepare_inputs() -> dict[str, str]:
    """Etiket maskeli üretici girdileri (H5-05 ``reference`` modülü; kusur etiketi üreticiye gitmez)."""
    from experiments.h5_05_hybrid_experiment import reference
    gt, sc = _load("ground_truth.json"), _load("scenarios.json")
    views = {"reference_requirements.json": reference.reference_view(gt),
             "scenarios.json": reference.scenario_view(sc, gt)}
    for name, view in views.items():
        reference.assert_no_label_leak(view)
        _write(INPUTS / name, json.dumps(view, ensure_ascii=False, indent=2) + "\n")
    return {name: mf.sha256(INPUTS / name) for name in views}


def generate_rule_based() -> dict:
    from agent.test_generation.rule_based.__main__ import cmd_generate
    _require_frozen()
    prepare_inputs()
    args = Namespace(endpoints=ENDPOINTS, ground_truth=INPUTS / "reference_requirements.json",
                     ground_truth_schema=GT_SCHEMA, scenarios=INPUTS / "scenarios.json", scenarios_schema=SC_SCHEMA,
                     out=RB / "generated_tests", reports=RB / "reports")
    cmd_generate(args)
    return mf.load_json(RB / "reports" / "generation_report.json")["status_counts"]


def generate_llm(subset: list[str]) -> int:
    _require_frozen()
    prepare_inputs()
    cmd = [sys.executable, "-m", "agent.test_generation.llm", "generate", "--endpoints", str(ENDPOINTS),
           "--ground-truth", str(INPUTS / "reference_requirements.json"), "--scenarios", str(INPUTS / "scenarios.json"),
           "--out", str(LLM / "generated_tests"), "--raw", str(LLM / "raw_responses"),
           "--reports", str(LLM / "reports"), "--prompts-sent", str(LLM / "prompts_sent"),
           "--only", ",".join(subset), "--max-retries", "2", "--inter-delay", "2"]
    code = subprocess.run(cmd, cwd=REPO).returncode
    write_llm_support()
    _relativize(LLM / "reports")
    return code


def _relativize(folder: Path) -> None:
    """Raporlardaki mutlak yerel yolları depo köküne göreli yapar (yerel dizin bilgisi depoya girmez)."""
    prefix = REPO.as_posix().rstrip("/") + "/"
    for path in folder.glob("*.*"):
        text = path.read_text(encoding="utf-8")
        if prefix in text:
            path.write_text(text.replace(prefix, ""), encoding="utf-8", newline="\n")


def write_llm_support() -> None:
    """H3-05'in destek ``conftest.py``'si (fixture adları ``users``/``articles`` sample_app ile birebir; uyarlama
    gerekmez). LLM test kodu değiştirilmez."""
    from agent.test_generation.llm.runner import CONFTEST
    _write(LLM / "generated_tests" / "conftest.py", CONFTEST)


# ----------------------------------------------------------------------------- değerlendirme

def _alignment_reference(sid: str, gt: dict, sc: dict) -> dict:
    return {"requirement_code": sid, "category": "ACCESS_RULE",
            "specification": {"endpoint": sc["endpoint"], "method": gt["http_method"],
                              "expected_status_by_role": {gt["user_role"]: gt["expected_result"]["secure_status"]}}}


def static_validation(arts: dict, gt: dict, scen: dict) -> dict[str, dict]:
    """H6-04 doğrulayıcısı (en fazla bir onarım). Sonuç yürütme değildir."""
    from agent.test_generation.validation.service import validate_generated_test
    out = {}
    for sid, items in arts.items():
        if len(items) != 1:
            out[sid] = {"outcome": "NO_ARTIFACT" if not items else "DUPLICATE_ARTIFACT"}
            continue
        a = items[0]
        v = validate_generated_test(a.source, _alignment_reference(sid, gt[sid], scen[sid]),
                                    module_name=f"test_{sid.lower().replace('-', '_')}.py", test_name=a.function)
        al = v.reference_alignment
        out[sid] = {"outcome": v.outcome.value, "first_pass": v.first_pass_outcome.value,
                    "execution_ready": v.execution_ready, "repair_count": v.repair_count,
                    "repair_reason": v.repair_reason or None,
                    "alignment": al.status_consistency.value if al else "not_applicable",
                    "alignment_detail": al.as_dict() if al else None,
                    "issues": [i.type.value for i in v.issues]}
    return out


def _f(num: int, den: int) -> dict:
    return {"count": num, "of": den, "value": None if den == 0 else round(float(Fraction(num, den)), 4),
            "display": "tanımsız (payda 0)" if den == 0 else f"{num}/{den} = {Fraction(num, den) * 100:.1f}%".replace(
                "Fraction", "")}


def _pct(num: int, den: int) -> dict:
    if den == 0:
        return {"count": num, "of": den, "value": None, "display": "tanımsız (payda 0)"}
    return {"count": num, "of": den, "value": round(num / den, 4), "display": f"{num}/{den} = {100 * num / den:.1f}%"}


def metrics(rows: list[dict], static: dict[str, dict], ids: list[str]) -> dict:
    cells = Counter(r["confusion_cell"] for r in rows)
    tp, fp, fn, tn = (cells.get(k, 0) for k in ("TP", "FP", "FN", "TN"))
    p = None if tp + fp == 0 else Fraction(tp, tp + fp)
    rc = None if tp + fn == 0 else Fraction(tp, tp + fn)
    f1 = None if not p or not rc else 2 * p * rc / (p + rc)
    st = [static[s] for s in ids if s in static]
    generated = sum(1 for s in st if s["outcome"] not in ("NO_ARTIFACT", "DUPLICATE_ARTIFACT"))
    executed = sum(1 for r in rows if r["outcome"] in ("PASS", "FAIL"))
    return {
        "scenarios": len(ids),
        "coverage_generated": _pct(generated, len(ids)),
        "first_pass_syntax": _pct(sum(1 for s in st if "SYNTAX_ERROR" not in s.get("issues", [])
                                      and s["outcome"] not in ("NO_ARTIFACT", "DUPLICATE_ARTIFACT")
                                      and s.get("first_pass") != "INVALID_SYNTAX"), generated),
        "first_pass_technical_valid": _pct(sum(1 for s in st if s.get("first_pass") == "VALID"),
                                           generated),
        "after_repair_execution_ready": _pct(sum(1 for s in st if s.get("execution_ready")), generated),
        "repairs": sum(s.get("repair_count", 0) for s in st),
        "reference_aligned": _pct(sum(1 for s in st if s.get("alignment") == "certain"), generated),
        "runnable_real_execution": _pct(executed, len(ids)),
        "outcomes": dict(Counter(r["outcome"] for r in rows)),
        "confusion": {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "EXCLUDED": cells.get("EXCLUDED", 0)},
        "precision": None if p is None else round(float(p), 4), "recall": None if rc is None else round(float(rc), 4),
        "f1": None if f1 is None else round(float(f1), 4),
        "f1_display": "tanımsız (TP+FP veya TP+FN = 0)" if f1 is None else f"{float(f1):.3f}",
        "targets": {"runnable>=70%": None if not ids else executed / len(ids) >= 0.7,
                    "f1>=0.80": None if f1 is None else f1 >= Fraction(4, 5)},
    }


def evaluate(timeout: int) -> dict:
    from experiments.h5_05_hybrid_experiment import hybrid, runner
    from experiments.h5_05_hybrid_experiment.normalize import routes_from_endpoint_summary
    _require_frozen()
    gt_doc, split = _load("ground_truth.json"), _load("split.json")
    ids = [r["scenario_id"] for r in gt_doc["records"]]
    gt = {r["scenario_id"]: r for r in gt_doc["records"]}
    masked = {s["id"]: s for s in json.loads((INPUTS / "scenarios.json").read_text("utf-8"))["scenarios"]}
    layer = {"layer": "C", "ids": ids, "ground_truth": gt, "scenarios": masked, "target_app": SAMPLE_APP}
    subset = split["llm_subset"]
    arts = {"rule_based": rule_based_artifacts(ids, base=RB)}
    llm_ok = (LLM / "reports" / "generation_report.json").exists()
    if llm_ok and not (LLM / "generated_tests" / "conftest.py").exists():
        write_llm_support()
    arts["llm"] = llm_artifacts(subset, base=LLM) if llm_ok else {s: [] for s in subset}
    routes = routes_from_endpoint_summary(mf.load_json(ENDPOINTS))
    hyb, decisions = {}, []
    for sid in subset:
        art, dec, _c = hybrid.merge("C", runner.reference_for(layer, sid), arts["rule_based"].get(sid, []),
                                    arts["llm"].get(sid, []), routes)
        hyb[sid] = [art] if art else []
        decisions.append({"scenario_id": sid, "decision": getattr(dec, "decision", None) or str(dec)[:300]})
    arts["hybrid"] = hyb
    out = {"methods": {}, "per_scenario": {}}
    for method, method_ids in (("rule_based", ids), ("llm", subset), ("hybrid", subset)):
        a = {s: arts[method].get(s, []) for s in method_ids}
        static = static_validation(a, gt, masked)
        manifest = [{"scenario_id": s, "layer": "C", "generation_method": method,
                     "input_hash": mf.sha256(INPUTS / "scenarios.json"), "evaluation_eligibility": "eligible",
                     "ineligibility_reason": None} for s in method_ids]
        sub = dict(layer, ids=method_ids)
        rows, env = runner.execute(sub, method, a, manifest, RESULTS, timeout, False)
        by_split = {}
        for part in ("dev", "test"):
            pids = [s for s in method_ids if split["scenario_split"][s] == part]
            by_split[part] = metrics([r for r in rows if r["scenario_id"] in pids], static, pids)
        out["methods"][method] = {"all": metrics(rows, static, method_ids), **by_split, "environment": env,
                                  "status": "GENERATED" if method != "llm" or llm_ok else "BLOCKED"}
        for r in rows:
            sid = r["scenario_id"]
            out["per_scenario"].setdefault(sid, {
                "scenario_id": sid, "split": split["scenario_split"][sid], "family": sid[:6],
                "http_method": gt[sid]["http_method"], "endpoint": masked[sid]["endpoint"],
                "role": gt[sid]["user_role"], "expected_secure_status": gt[sid]["expected_result"]["secure_status"],
                "is_known_flaw": gt[sid]["is_known_flaw"], "reference_id": f"{sid}:expected_result"})
            out["per_scenario"][sid][method] = {
                "artifact": r.get("artifact_origin"), "test_function": r.get("test_function"),
                "syntax_valid": r.get("syntax_valid"), "static_validation": static[sid],
                "execution_outcome": r["outcome"], "observed_status": r.get("observed_status"),
                "confusion_cell": r["confusion_cell"],
                "evidence_dir": mf.rel(RESULTS / "logs" / "C" / method / sid)}
    out["hybrid_decisions"] = decisions
    out["llm_subset"] = subset
    _write(RESULTS / "evaluation.json", out)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m experiments.h6_final_scenario_expansion.run")
    ap.add_argument("command", choices=["freeze", "verify", "generate", "llm", "evaluate"])
    ap.add_argument("--timeout", type=int, default=120)
    args = ap.parse_args(argv)
    if args.command == "freeze":
        print(json.dumps(freeze()["sha256"], indent=1))
    elif args.command == "verify":
        problems = verify_frozen()
        print("Katman C dondurma: " + ("OK" if not problems else "; ".join(problems)))
        return 1 if problems else 0
    elif args.command == "generate":
        print(generate_rule_based())
    elif args.command == "llm":
        return generate_llm(_load("split.json")["llm_subset"])
    else:
        res = evaluate(args.timeout)
        for m, info in res["methods"].items():
            a = info["all"]
            print(f"{m:10s} senaryo={a['scenarios']} yürütülen={a['runnable_real_execution']['display']} "
                  f"TP/FP/FN/TN={a['confusion']} F1={a['f1_display']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

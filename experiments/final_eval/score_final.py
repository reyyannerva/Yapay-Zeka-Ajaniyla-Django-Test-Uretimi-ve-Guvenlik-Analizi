"""Nihai küme puanlaması: ``scenario_score_v2`` aynen, etiket kahini kümenin ``ground_truth.json`` dosyası.

Geliştirme puanlamasıyla (experiments/security_eval/score_security.py) farkı yalnızca etiketin kaynağıdır
(metrik-tanimlari.md §2): yoklama yerine muhafızın mühürlediği etiket kullanılır. Nihai kümede mutant yoktur; tek
varyant özgün uygulamadır.

* **Tespit kümesi**: ``kind == "erisim"`` ve beklenen güvenli durumu ret (401/403/404) olan senaryolar. Ürün yalnızca
  erişim kuralları için güvenlik bulgusu üretir; girdi doğrulama senaryoları tespit F1'ine girmez, doğru sonuç
  metriğinde ölçülür.
* **Açıklık türü**: etiketin OWASP kodu (API1→BOLA, API2→kimlik doğrulama eksikliği, API5→BFLA).
* **Doğru sonuç** (protokol §7): uygulanabilir her senaryoda üretilen testin yürütme sonucu etiketle uyumlu mu?
  Açıklı senaryoda doğru sonuç, gözlenen durumu 2xx olan FAIL'dir; güvenli senaryoda PASS'tir. Test üretilmemiş,
  yürütülmemiş ya da başka bir sonuç vermiş senaryo doğru sayılmaz (payda uygulanabilir senaryoların tamamıdır).
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "experiments/security_eval"), str(ROOT / "experiments/mutation")]
from agent.evaluation.scenario_scoring import LabeledScenarioV2, score_v2  # noqa: E402
from kume import CANONICAL_ROLE, DENY, OWASP_TO_TYPE, apps, load_ground_truth  # noqa: E402
from score_security import attempted, detections, sid_of  # noqa: E402


def labels_for(rows: list[dict]) -> tuple[list[LabeledScenarioV2], dict[str, dict]]:
    labels, spec = [], {}
    for s in rows:
        if s["kind"] != "erisim" or s["expected_secure_status"] not in DENY:
            continue
        role = CANONICAL_ROLE[s["role"]]
        spec[s["scenario_id"]] = {"sid": s["scenario_id"], "endpoint": s["endpoint"], "method": s["method"].upper(),
                                  "role": role}
        labels.append(LabeledScenarioV2(
            scenario_id=s["scenario_id"], endpoint=s["endpoint"], method=s["method"].upper(), actor=role,
            vulnerable=bool(s["vulnerable"]), expected_secure_status=s["expected_secure_status"],
            vulnerability_type=OWASP_TO_TYPE.get(s.get("vulnerability_type")) if s["vulnerable"] else None,
            applicable=bool(s["applicable"]), note="" if s["applicable"] else (s.get("gerekce") or "")))
    return labels, spec


def correct_outcome(s: dict, execution: dict | None) -> bool:
    if not execution:
        return False
    if s["vulnerable"]:
        obs = execution.get("observed_status")
        return execution.get("status") == "FAIL" and isinstance(obs, int) and 200 <= obs < 300
    return execution.get("status") == "PASS"


def evaluate_final(diag: dict, set_root: Path, match_type: bool = False) -> dict:
    """``score_security.evaluate`` ile aynı biçimde değerlendirme (``per_variant`` / ``scenario_level``)."""
    app_dirs = apps(set_root)
    tot, finding_level, correctness = Counter(), Counter(), Counter()
    per_variant, correct_by_scenario = [], {}
    for run in diag["runs"]:
        if run["project"] not in app_dirs:
            raise SystemExit(f"koşudaki uygulama kümede yok: {run['project']}")
        rows = load_ground_truth(app_dirs[run["project"]])
        labels, spec = labels_for(rows)
        tests = {t["scenario"]: t["execution"] for t in run["tests"]}
        dets = detections(run["findings"], spec)
        r = score_v2(labels, dets, attempted(tests), match_type=match_type).as_dict()
        for k in ("tp", "fp", "fn", "tn"):
            tot[k] += r[k]
        tot["unsupported"] += len(r["unsupported"])
        tot["not_attempted"] += len(r["not_attempted"])
        tot["uncertain_detections"] += len(r["uncertain_detections"])
        tot["duplicate_detections"] += r["duplicate_detections"]
        lab = {lb.scenario_id: lb for lb in labels}
        seen = set()
        for d in dets:
            sid = sid_of(d, list(spec.values()))
            if sid in seen:
                continue
            seen.add(sid)
            lb = lab[sid]
            finding_level["findings"] += 1
            if lb.applicable and lb.vulnerable and lb.vulnerability_type == d.vulnerability_type:
                finding_level["correct"] += 1
            elif lb.applicable and lb.vulnerable:
                finding_level["wrong_type"] += 1
            elif not lb.applicable:
                finding_level["unlabeled"] += 1
            else:
                finding_level["on_secure_scenario"] += 1
        for s in rows:
            if not s["applicable"]:
                continue
            ok = correct_outcome(s, tests.get(s["scenario_id"]))
            correct_by_scenario[f"{run['project']}|{s['scenario_id']}"] = ok
            correctness["applicable"] += 1
            correctness["correct"] += ok
        per_variant.append({"project": run["project"], "variant": "original",
                            **{k: r[k] for k in ("tp", "fp", "fn", "tn")}, "per_scenario": r["per_scenario"],
                            "not_attempted": r["not_attempted"], "unsupported_reasons": r["unsupported_reasons"],
                            "attempted": sorted(attempted(tests))})
    tp, fp, fn = tot["tp"], tot["fp"], tot["fn"]
    p = tp / (tp + fp) if tp + fp else None
    rc = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {"scorer": "scenario_score_v2", "labeling": "ground_truth", "match_type": match_type,
            "variant": diag.get("variant"), "model": diag.get("model"), "commit": diag.get("commit"),
            "scenario_level": {**dict(tot), "precision": p, "recall": rc, "f1": f1, "variants": len(per_variant)},
            "finding_level": dict(finding_level), "per_variant": per_variant,
            "correctness": {**dict(correctness), "per_scenario": correct_by_scenario}}

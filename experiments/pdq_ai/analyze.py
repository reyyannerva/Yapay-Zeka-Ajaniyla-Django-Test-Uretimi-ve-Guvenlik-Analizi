"""PDQ-AI tanı koşularının özeti: yöntem başlıkları ayrı, tekrarlar ortalama ve min–maks ile.

Kullanım (depo kökünden): python experiments/pdq_ai/analyze.py <kök_dizin> [--rb <kural_tabanlı diagnostic.json>]
<kök_dizin> altında ``<sağlayıcı_model>/<varyant>/r<n>/diagnostic.json`` düzeni beklenir (``pdq_local_runner/diag.sh``).

Yöntem başlıkları (öneri formu + PDQ ayrımı; birbirine karıştırılmaz):
* ``kural_tabanli`` — RULE_BASED.
* ``saf_dogrudan_llm`` — DIRECT_LLM, referans filtresi KAPALI (bilimsel tanım; aktör/referans denetimi yalnızca kayıt).
* ``yapilandirilmis_baglam_llm`` — DIRECT_LLM, referans filtresi açık, iskelet olmayan istem (v2/v3/v4/v6).
* ``iskelet_destekli_llm`` — pytest_v5_scaffold (test kodunun büyük kısmı deterministik; doğrudan LLM sayılmaz).
* ``hibrit`` — HYBRID; LLM testi, kural tabanlı ikame ve yalnızca LLM'in ürettiği senaryolar AYRI sayılır.

Ölçütler: ``compare.summarize`` (34 eşleştirilmiş vaka doğruluğu, düzeltmesiz ilk geçiş çalıştırılabilirliği) +
doğrulama sorun türleri, düzeltme sayısı, LLM kaydı eşleşmesi, token/gecikme, kurs/sipariş için senaryo F1
(``scenario_score_v2``). Ölçülmemiş değer üretilmez: veri yoksa alan ``None`` kalır.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/audit_llm_diag"), str(ROOT / "experiments/phase2_dev_corpus")]

import compare  # noqa: E402
import score_corpus  # noqa: E402
from agent.evaluation.scenario_scoring import Detection, score  # noqa: E402

SCAFFOLD = {"pytest_v5_scaffold"}


def method_label(data: dict) -> str:
    run = data["runs"][0]
    method = run["method"]
    protocol = run.get("protocol") or {}
    if method == "RULE_BASED":
        return "kural_tabanli"
    if method == "HYBRID":
        return "hibrit"
    if (protocol.get("prompt_version") or data.get("prompt_version")) in SCAFFOLD:
        return "iskelet_destekli_llm"
    if str(data.get("direct_reference_filter", "true")).lower() == "false" or protocol.get("reference_filtering") is False:
        return "saf_dogrudan_llm"
    return "yapilandirilmis_baglam_llm"


def _issues(t: dict) -> list[str]:
    v = t.get("validation") or {}
    out = []
    for i in v.get("issues") or []:
        kind = i.get("type")
        if kind == "REFERENCE_MISMATCH" and ("Aktör" in i.get("message", "") or "kimlik" in i.get("message", "")):
            kind = "REFERENCE_MISMATCH_ACTOR"
        out.append(kind)
    return out


def security_f1(data: dict) -> dict | None:
    labels_path = ROOT / "experiments/phase2_dev_corpus/security_labels.json"
    vulnerable = json.loads(labels_path.read_text(encoding="utf-8"))["vulnerable"]
    scenarios, detections, attempted = [], [], set()
    for run in data["runs"]:
        if run["project"] not in ("siparis_api", "kurs_api"):
            continue
        scen = score_corpus.labeled(run["reference"], vulnerable)
        spec = {s.scenario_id: s for s in scen}
        scenarios += scen
        attempted |= {t["scenario"] for t in run["tests"] if t["execution"]}
        for f in run.get("findings") or []:
            if f["source"] != "AUTH_TEST":
                continue
            # Davranışsal bulgunun senaryo bağlantısı kanıt kayıtlarındadır (details.evidence[]); eski biçimde üst düzey.
            details = f.get("details") or {}
            evidence = [e for e in details.get("evidence") or [] if e.get("source") == "AUTH_TEST"]
            for d in evidence or [details]:
                s = spec.get(d.get("requirement_code"))
                if s is None:
                    continue
                detections.append(Detection(s.endpoint, s.method,
                                            score_corpus.RULE_TO_TYPE.get(f["rule_id"], f["rule_id"]),
                                            d.get("expected_status"), "FAIL", d.get("observed_status"),
                                            f["classification"], actor=s.actor))
    if not scenarios:
        return None
    r = score(scenarios, detections, attempted).as_dict()
    return {k: r[k] for k in ("scorer_version", "tp", "fp", "fn", "tn", "precision", "recall", "f1")} | {
        "not_attempted": len(r["not_attempted"])}


def one(data: dict, rb_scenarios: dict[str, set[str]] | None) -> dict:
    base = compare.summarize(data)
    tests = [(run["project"], t) for run in data["runs"] for t in run["tests"]]
    llm_tests = [t for _p, t in tests if t.get("engine") == "LLM"]
    # Ürün kaydı (LlmCall.generated_test, DB) birincil kaynaktır; yoksa tanı betiğinin bellek içi yakalaması kullanılır.
    linked = [(t.get("db_llm_calls") or [None])[0] or t.get("llm") for t in llm_tests]
    linked = [x for x in linked if x]
    issues = Counter(k for _p, t in tests for k in _issues(t))
    out = {
        "label": method_label(data), "model": data.get("model"), "prompt_version": data.get("prompt_version"),
        "paired34_correct": base["paired34_correct"], "first_pass_executable": base["first_pass_executable"],
        "outcomes": base["outcomes"], "engines": base["engines"],
        "repaired": sum(1 for _p, t in tests if (t.get("repair_count") or 0) > 0),
        "validation_issues": dict(sorted(issues.items())),
        "run_status": sorted({run["run_status"] for run in data["runs"]}),
        "llm_tests": len(llm_tests), "llm_records_linked": len(linked),
        "mean_latency_ms": round(statistics.mean(x["latency_ms"] for x in linked if x.get("latency_ms") is not None), 1)
        if any(x.get("latency_ms") is not None for x in linked) else None,
        "completion_tokens": sum(x.get("completion_tokens") or 0 for x in linked) if linked else None,
        "security": security_f1(data),
    }
    if out["label"] == "hibrit":
        by_project = {}
        for p, t in tests:
            by_project.setdefault(p, []).append(t)
        llm_only = []
        if rb_scenarios is not None:
            llm_only = [f"{p}:{t['scenario']}" for p, t in tests
                        if t.get("engine") == "LLM" and t["scenario"] not in rb_scenarios.get(p, set())]
        out["hybrid"] = {
            "llm_kept": sum(1 for t in llm_tests if t.get("execution")),
            "rule_based_substituted": sum(1 for _p, t in tests if t.get("engine") != "LLM"),
            "llm_only_scenarios": llm_only if rb_scenarios is not None else None,
            "llm_only_pass_or_fail": sum(1 for p, t in tests if f"{p}:{t['scenario']}" in llm_only
                                         and (t.get("execution") or {}).get("status") in ("PASS", "FAIL")),
        }
    return out


_PREFIX_PROJECT = {"DST": "destek_api", "EKP": "ekipman_api", "ROT": "rota_api", "KRS": "kurs_api",
                   "SIP": "siparis_api"}


def fix_projects(data: dict) -> dict:
    """119fe31 öncesi diagnose.py çıktılarında ``project`` alanı son testin adıyla eziliyordu; proje adı senaryo
    önekinden (DST/EKP/ROT/KRS/SIP) geri kazanılır. Doğru kayıtlara dokunulmaz."""
    for run in data["runs"]:
        if run["project"] in _PREFIX_PROJECT.values():
            continue
        prefixes = {t["scenario"].split("-")[0] for t in run["tests"] if t.get("scenario")}
        if len(prefixes) == 1 and (p := prefixes.pop()) in _PREFIX_PROJECT:
            run["project"] = _PREFIX_PROJECT[p]
    return data


def _frac(s: str) -> tuple[int, int]:
    a, b = s.split("/")
    return int(a), int(b)


def aggregate(reps: list[dict]) -> dict:
    agg = {"reps": len(reps), "label": reps[0]["label"], "model": reps[0]["model"],
           "prompt_version": reps[0]["prompt_version"]}
    for key in ("paired34_correct", "first_pass_executable"):
        vals = [_frac(r[key]) for r in reps]
        nums = [a for a, _b in vals]
        agg[key] = {"mean": round(statistics.mean(nums), 2), "min": min(nums), "max": max(nums),
                    "of": sorted({b for _a, b in vals}), "values": nums}
    f1s = [r["security"]["f1"] for r in reps if r.get("security") and r["security"].get("f1") is not None]
    agg["security_f1"] = {"mean": round(statistics.mean(f1s), 4), "min": min(f1s), "max": max(f1s)} if f1s else None
    agg["validation_issues"] = dict(sum((Counter(r["validation_issues"]) for r in reps), Counter()))
    agg["repaired_total"] = sum(r["repaired"] for r in reps)
    lat = [r["mean_latency_ms"] for r in reps if r["mean_latency_ms"] is not None]
    agg["mean_latency_ms"] = round(statistics.mean(lat), 1) if lat else None
    agg["llm_records_linked"] = f"{sum(r['llm_records_linked'] for r in reps)}/{sum(r['llm_tests'] for r in reps)}"
    if "hybrid" in reps[0]:
        agg["hybrid"] = [r["hybrid"] for r in reps]
    return agg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--rb", help="Hibritte LLM'e özgü senaryoları ayırmak için kural tabanlı diagnostic.json")
    a = ap.parse_args()
    rb = None
    if a.rb:
        rb_data = fix_projects(json.loads(Path(a.rb).read_text(encoding="utf-8")))
        rb = {run["project"]: {t["scenario"] for t in run["tests"]} for run in rb_data["runs"]}
    groups: dict[tuple[str, str], list[dict]] = {}
    for f in sorted(Path(a.root).glob("*/*/r*/diagnostic.json")):
        model_dir, variant = f.parts[-4], f.parts[-3]
        data = fix_projects(json.loads(f.read_text(encoding="utf-8")))
        groups.setdefault((model_dir, variant), []).append(one(data, rb))
    print(json.dumps({f"{m}/{v}": aggregate(r) for (m, v), r in sorted(groups.items())}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

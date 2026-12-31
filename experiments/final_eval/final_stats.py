"""Nihai (bağımsız) küme istatistikleri: modele ve tekrara göre tespit, doğru sonuç ve ilk geçiş tabloları.

Tanımlar önceden kaydedildi (docs/evaluation/h10-02/metrik-tanimlari.md); hesaplar geliştirme istatistiklerinin
(experiments/paper_stats/dev_stats.py) fonksiyonlarıyla aynıdır:

* birincil: türden bağımsız senaryo F1 (bootstrap %95 aralık, 10 000 örneklem, tohum 0), Wilson aralıkları;
* ikincil: tür eşleşmeli F1 ve tür doğruluğu; doğru sonuç oranı; ham ve aktör düzeltmeli ilk geçiş;
* eşleştirilmiş karşılaştırma: her model ve tekrar için yöntem çiftleri arasında kesin McNemar, aile içinde Holm.
* LLM yöntemleri 3 tekrar: nokta tahmini tekrarların ortalaması ve en küçük–en büyük aralığı; **karar 1. tekrara
  göredir** (önceden belirlendi). Kural tabanlı yöntem deterministiktir, tek koşulur ve her model tablosunda aynı
  satırla gösterilir.

Kullanım:
  python experiments/final_eval/final_stats.py --set <küme_kökü> --diagnostic <diagnostic.json> [...] \
      --json <çıktı.json> --md <çıktı.md> [--kind final|dry_run|post_fix]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "experiments/paper_stats")]
from dev_stats import (  # noqa: E402
    LABELS, N_BOOT, ORDER, SEED, _ci, _f, _interval, _sha256, first_pass_row, paired_units, pairwise_mcnemar,
    planned_from_reference, scenario_outcomes, untraced)
from agent.evaluation.significance import (  # noqa: E402
    bootstrap_f1_interval, counts_from_outcomes, f1_from_counts, wilson_interval)
from score_final import evaluate_final  # noqa: E402

RULE = "rule-based"


def detection_row(ev: dict) -> dict:
    outcomes = list(scenario_outcomes(ev).values())
    c = counts_from_outcomes(outcomes)
    s = ev["scenario_level"]
    if (c["tp"], c["fp"], c["fn"], c["tn"]) != (s["tp"], s["fp"], s["fn"], s["tn"]):
        raise SystemExit(f"Senaryo sonuçları toplamla uyuşmuyor: {ev.get('variant')}")
    fl = ev["finding_level"]
    typed = fl.get("correct", 0) + fl.get("wrong_type", 0)
    return {**c, "not_attempted": s.get("not_attempted", 0), "unsupported": s.get("unsupported", 0),
            "f1": f1_from_counts(c["tp"], c["fp"], c["fn"]),
            "f1_ci95": _interval(bootstrap_f1_interval(outcomes, n_boot=N_BOOT, seed=SEED)),
            "precision_ci95": _interval(wilson_interval(c["tp"], c["tp"] + c["fp"])),
            "recall_ci95": _interval(wilson_interval(c["tp"], c["tp"] + c["fn"])),
            "type_accuracy": None if not typed else fl.get("correct", 0) / typed, "type_accuracy_n": typed}


def correctness_row(ev: dict) -> dict:
    c = ev["correctness"]
    n, k = c.get("applicable", 0), c.get("correct", 0)
    return {"applicable": n, "correct": k, "rate": k / n if n else None,
            "rate_ci95": _interval(wilson_interval(k, n))}


def identity(doc: dict) -> tuple[str, str, int]:
    """(model, yöntem, tekrar). Kural tabanlı koşunun modeli yoktur."""
    method = doc.get("method_key") or doc["variant"]
    rep = int(doc.get("rep") or 1)
    model = "" if method == RULE else (doc.get("model") or "").split("/", 1)[-1]
    if method != RULE and not model:
        raise SystemExit(f"LLM koşusunun modeli kayıtlı değil: {doc.get('variant')}")
    return model, method, rep


def _summary(values: list[float | None]) -> dict:
    vals = [v for v in values if v is not None]
    return {"mean": statistics.fmean(vals) if vals else None, "min": min(vals) if vals else None,
            "max": max(vals) if vals else None, "n": len(vals)}


def build(set_root: Path, diagnostic_paths: list[Path], kind: str) -> dict:
    out = {"kind": kind, "independent": kind == "final", "bootstrap": {"n": N_BOOT, "seed": SEED},
           "labeling": "ground_truth", "decision_rep": 1, "sources": [], "models": {}, "mcnemar": {}}
    runs: dict[tuple, dict] = {}
    for p in diagnostic_paths:
        doc = json.loads(p.read_text(encoding="utf-8"))
        key = identity(doc)
        if key in runs:
            raise SystemExit(f"aynı (model, yöntem, tekrar) iki kez: {key}")
        out["sources"].append({"dir": p.parent.name, "file": p.name, "sha256": _sha256(p), "variant": doc["variant"],
                               "commit": doc.get("commit"), "model": doc.get("model"), "method": key[1],
                               "rep": key[2]})
        agnostic = evaluate_final(doc, set_root, match_type=False)
        matched = evaluate_final(doc, set_root, match_type=True)
        first = first_pass_row(doc, len(planned_from_reference(doc)))
        first["missing_without_reason"] = untraced(doc)
        runs[key] = {"agnostic": agnostic, "matched": matched,
                     "row": {"detection": detection_row(agnostic), "detection_type_matched": detection_row(matched),
                             "correctness": correctness_row(agnostic), "first_pass": first,
                             "fallback_tests": sum(t.get("engine") == "RULE_BASED" for r in doc["runs"]
                                                   for t in r["tests"]) if key[1] != RULE else None}}
    rule = [v for k, v in runs.items() if k[1] == RULE]
    if len(rule) > 1:
        raise SystemExit("kural tabanlı yöntem birden çok kez koşulmuş")
    models = sorted({k[0] for k in runs if k[1] != RULE})
    for model in models:
        methods = ([RULE] if rule else []) + [m for m in ORDER if m != RULE and any(
            k[0] == model and k[1] == m for k in runs)] + sorted({k[1] for k in runs if k[0] == model} - set(ORDER))
        table = {}
        for m in methods:
            reps = {1: rule[0]} if m == RULE else {k[2]: v for k, v in runs.items() if k[0] == model and k[1] == m}
            rows = {r: reps[r]["row"] for r in sorted(reps)}
            table[m] = {"reps": rows, "summary": {
                "f1": _summary([x["detection"]["f1"] for x in rows.values()]),
                "f1_type_matched": _summary([x["detection_type_matched"]["f1"] for x in rows.values()]),
                "correctness": _summary([x["correctness"]["rate"] for x in rows.values()]),
                "first_pass": _summary([x["first_pass"]["first_pass"] for x in rows.values()])}}
        out["models"][model] = table
        out["mcnemar"][model] = {}
        rep_ids = sorted({k[2] for k in runs if k[0] == model})
        for rep in rep_ids:
            evs = {m: (rule[0] if m == RULE else runs.get((model, m, rep))) for m in methods}
            evs = {m: v for m, v in evs.items() if v is not None}
            fam = {}
            for name, part in (("detection", "agnostic"), ("detection_type_matched", "matched")):
                units, excluded = paired_units({m: v[part] for m, v in evs.items()})
                fam[name] = {"units": len(set().union(*units.values())) if units else 0,
                             "excluded_not_attempted": excluded, "pairs": pairwise_mcnemar(units)}
            out["mcnemar"][model][str(rep)] = fam
    return out


def to_markdown(data: dict) -> str:
    name = lambda k: LABELS.get(k, k)  # noqa: E731
    final = data["kind"] == "final"
    L = ["<!-- experiments/final_eval/final_stats.py tarafından üretilir; elle düzenlemeyin. -->", "",
         "# H10-02 — Nihai bağımsız küme sonuçları" if final else
         "# H10-07 — Sonradan iyileştirme değerlendirmesi (bağımsız değil)" if data["kind"] == "post_fix" else
         "# H10-02 — Deneme koşusu (geliştirme verisi)", ""]
    L.append("**Bağımsız nihai kümedir.**" if final else
             "**Bağımsız sonuç değildir.** Küme, nihai koşudan sonra açılmış ve düzeltmelerin kök neden analizinde "
             "kullanılmıştır (protokol §8). Sonuçlar makaledeki önceden kayıtlı sonuçların yerine geçmez."
             if data["kind"] == "post_fix" else
             "**Deneme koşusudur: geliştirme verisi, bağımsız sonuç değildir.** Amaç nihai iş akışını sınamaktır.")
    L += [f"Tanımlar: [metrik-tanimlari.md](metrik-tanimlari.md). Bootstrap: {data['bootstrap']['n']} örneklem, "
          f"tohum {data['bootstrap']['seed']}. Aralıklar %95. Karar {data['decision_rep']}. tekrara göredir "
          "(önceden belirlendi); ortalama ve en küçük–en büyük aralık ayrıca verilir.", ""]
    for model, table in data["models"].items():
        L += [f"## Model: `{model}`", "", "### Güvenlik tespiti (birincil: türden bağımsız)", "",
              "| Yöntem | Tekrar | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | F1, tür eşleşmeli | Tür doğruluğu |",
              "|---|---|---:|---:|---:|---:|---:|---|---|---|"]
        for m, t in table.items():
            for rep, r in t["reps"].items():
                d, dt = r["detection"], r["detection_type_matched"]
                ta = "—" if d["type_accuracy"] is None else f"{_f(d['type_accuracy'])} (n={d['type_accuracy_n']})"
                L.append(f"| {name(m)} | {rep} | {d['tp']} | {d['fp']} | {d['fn']} | {d['tn']} | {d['not_attempted']} "
                         f"| {_f(d['f1'])} {_ci(d['f1_ci95'])} | {_f(dt['f1'])} | {ta} |")
        L += ["", "Tekrar özeti (F1, türden bağımsız): " + "; ".join(
            f"{name(m)} ort. {_f(t['summary']['f1']['mean'])} [{_f(t['summary']['f1']['min'])}–"
            f"{_f(t['summary']['f1']['max'])}]" for m, t in table.items()), ""]
        L += ["### Doğru sonuç ve ilk geçiş", "",
              "| Yöntem | Tekrar | Doğru sonuç [%95 GA] | Planlı | Ham ilk geçiş [%95 GA] | Aktör düzeltmeli ilk geçiş "
              "| Yedek (kural tabanlı) test | Gerekçesiz eksik |", "|---|---|---|---:|---|---|---:|---|"]
        for m, t in table.items():
            for rep, r in t["reps"].items():
                c, fp = r["correctness"], r["first_pass"]
                miss = ", ".join(fp["missing_without_reason"]).replace("|", " / ") or "—"
                fb = "—" if r["fallback_tests"] is None else r["fallback_tests"]
                L.append(f"| {name(m)} | {rep} | {c['correct']}/{c['applicable']} = {_f(c['rate'])} "
                         f"{_ci(c['rate_ci95'])} | {fp['planned']} | {_f(fp['first_pass'])} {_ci(fp['first_pass_ci95'])} "
                         f"| {_f(fp['first_pass_actor_correct'])} | {fb} | {miss} |")
        L.append("")
        for rep, fam in data["mcnemar"].get(model, {}).items():
            for title, key in (("türden bağımsız", "detection"), ("tür eşleşmeli", "detection_type_matched")):
                f = fam[key]
                L += [f"### Eşleştirilmiş karşılaştırma — {rep}. tekrar, {title} (kesin McNemar, Holm)", "",
                      f"Birim: {f['units']}. Denenmediği için çıkarılan: " + ", ".join(
                          f"{name(m)} {n}" for m, n in f["excluded_not_attempted"].items()) + ".", "",
                      "| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |",
                      "|---|---|---:|---:|---:|---:|---:|"]
                L += [f"| {name(p['a'])} | {name(p['b'])} | {p['shared']} | {p['only_a_correct']} | "
                      f"{p['only_b_correct']} | {_f(p['p_value'])} | {_f(p['p_holm'])} |" for p in f["pairs"]]
                L.append("")
    L += ["## Kaynaklar", "", "| Klasör | Dosya | SHA-256 | Yöntem | Tekrar | Model | Commit |", "|---|---|---|---|---:|---|---|"]
    L += [f"| {s['dir']} | {s['file']} | `{s['sha256']}` | {name(s['method'])} | {s['rep']} | {s['model'] or '—'} "
          f"| {(s['commit'] or '—')[:7]} |" for s in data["sources"]]
    return "\n".join(L) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--set", type=Path, required=True)
    ap.add_argument("--diagnostic", type=Path, nargs="+", required=True)
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--md", type=Path, required=True)
    ap.add_argument("--kind", choices=("final", "dry_run", "post_fix"), default="final")
    a = ap.parse_args(argv)
    data = build(a.set, a.diagnostic, a.kind)
    a.json.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    a.md.write_text(to_markdown(data), encoding="utf-8")


if __name__ == "__main__":
    main()

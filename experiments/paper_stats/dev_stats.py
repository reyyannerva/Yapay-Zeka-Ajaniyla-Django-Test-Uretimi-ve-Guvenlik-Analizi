"""Makale geliştirme tabloları (H10-02, #71): güven aralıkları, türden bağımsız tespit, aktör düzeltmeli ilk geçiş.

GELİŞTİRME verisidir; bağımsız nihai sonuç değildir. Girdi, CI artefaktlarındaki ham dosyalardır (depoda değil;
yerel arşiv ve ileride Zenodo):

* ``mutation.json`` (mut5 49760319601 / mut6 49766345575): senaryo düzeyi güvenlik tespiti ve mutasyon skoru.
* ``diagnostic.json`` (49752394942): ilk geçiş doğrulama sonucu ve test kaynak kodu (aktör yeniden hesabı).

Tanımlar: ``docs/evaluation/h10-02/metrik-tanimlari.md``. Hiçbir deney yeniden koşulmaz; sonuçlar ham veriden
deterministik olarak (sabit bootstrap tohumu) hesaplanır.

Kullanım::

    python experiments/paper_stats/dev_stats.py --mutation <mutation.json> ... --diagnostic <diagnostic.json> ... \
        --json docs/evaluation/h10-02/gelistirme-istatistikleri.json --md docs/evaluation/h10-02/gelistirme-istatistikleri.md
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "experiments/security_eval"), str(ROOT / "experiments/mutation")]
from actor_replay import first_pass_summary  # noqa: E402
from agent.evaluation.significance import (  # noqa: E402
    bootstrap_f1_interval, counts_from_outcomes, f1_from_counts, holm_adjust, mcnemar_exact, paired_discordance, wilson_interval)
from score_security import ROLE, evaluate  # noqa: E402

PREFIXES = ("mut5-", "mut6-", "cov-")
N_BOOT = 10_000
SEED = 0
LABELS = {"rule-based": "Kural tabanlı", "scaffold-v5r": "İskelet destekli LLM (v5)",
          "direct-v2": "Doğrudan LLM (direct-v2)", "direct-v2-scientific": "Doğrudan LLM, bilimsel protokol",
          "hybrid-v2": "Hibrit (hybrid-v2)"}
ORDER = list(LABELS)


def method_key(variant: str) -> str:
    for p in PREFIXES:
        if variant.startswith(p):
            return variant[len(p):]
    return variant


def scenario_outcomes(evaluation: dict) -> dict[str, str]:
    return {f"{pv['project']}|{pv['variant']}|{sid}": o
            for pv in evaluation["per_variant"] for sid, o in pv["per_scenario"].items()}


def paired_units(evaluations: dict[str, dict]) -> tuple[dict[str, dict[str, str]], dict[str, int]]:
    """Yöntemleri ortak bir birim kümesinde hizalar (eşleştirilmiş karşılaştırma için).

    Puanlayıcı mutantlarda etiketi değişmeyen güvenli senaryoyu yalnızca o yöntem orada tespit iddia ettiyse (FP)
    yazar; bu yüzden puanlanan birimler yönteme göre değişir. Birim kümesi bütün yöntemlerin birleşimidir. Bir
    yöntemde yazılmamış birim, yöntem senaryoyu o varyantta denediyse örtük TN'dir (denendi, iddia yok, etiket
    güvenli); denemediyse yöntem için karşılaştırma dışıdır ve ``excluded`` içinde sayılır.
    """
    scored = {m: scenario_outcomes(ev) for m, ev in evaluations.items()}
    tried = {m: {f"{pv['project']}|{pv['variant']}|{sid}" for pv in ev["per_variant"] for sid in pv["attempted"]}
             for m, ev in evaluations.items()}
    universe = set().union(*scored.values()) if scored else set()
    units, excluded = {}, {}
    for m in evaluations:
        units[m] = dict(scored[m])
        excluded[m] = 0
        for u in universe - set(scored[m]):
            if u in tried[m]:
                units[m][u] = "TN"
            else:
                excluded[m] += 1
    return units, excluded


def pairwise_mcnemar(by_method: dict[str, dict[str, str]]) -> list[dict]:
    rows = []
    for a, b in itertools.combinations(list(by_method), 2):
        d = paired_discordance(by_method[a], by_method[b])
        rows.append({"a": a, "b": b, "shared": d["shared"], "only_a_correct": d["only_a_correct"],
                     "only_b_correct": d["only_b_correct"],
                     "p_value": mcnemar_exact(d["only_a_correct"], d["only_b_correct"])})
    for r, adj in zip(rows, holm_adjust([r["p_value"] for r in rows])):
        r["p_holm"] = adj
    return rows


def _interval(iv):
    # Tam hassasiyet saklanır; yuvarlama yalnızca görüntüde (çift yuvarlama 94/99'u 0,950 gösteriyordu).
    return None if iv is None else [iv[0], iv[1]]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run_id(path: Path) -> str | None:
    m = re.search(r"-(\d{8,})$", path.parent.name)
    return m.group(1) if m else None


def security_row(doc: dict, match_type: bool) -> tuple[dict, dict]:
    ev = evaluate(doc, "reference_roles", match_type=match_type)
    outcomes = scenario_outcomes(ev)
    c = counts_from_outcomes(outcomes.values())
    s = ev["scenario_level"]
    if (c["tp"], c["fp"], c["fn"], c["tn"]) != (s["tp"], s["fp"], s["fn"], s["tn"]):
        raise SystemExit(f"Senaryo sonuçları toplamla uyuşmuyor: {doc.get('variant')}")
    fl = ev["finding_level"]
    typed = fl.get("correct", 0) + fl.get("wrong_type", 0)
    row = {**c, "not_attempted": s.get("not_attempted", 0), "unsupported": s.get("unsupported", 0),
           "f1": f1_from_counts(c["tp"], c["fp"], c["fn"]),
           "f1_ci95": _interval(bootstrap_f1_interval(list(outcomes.values()), n_boot=N_BOOT, seed=SEED)),
           "precision_ci95": _interval(wilson_interval(c["tp"], c["tp"] + c["fp"])),
           "recall_ci95": _interval(wilson_interval(c["tp"], c["tp"] + c["fn"])),
           "type_accuracy": None if not typed else fl.get("correct", 0) / typed,
           "type_accuracy_n": typed}
    return row, ev


def mutation_row(doc: dict) -> dict:
    t = doc["totals"]
    return {"killed": t["killed"], "non_equivalent": t["non_equivalent"],
            "score": t["killed"] / t["non_equivalent"],
            "score_ci95": _interval(wilson_interval(t["killed"], t["non_equivalent"]))}


def first_pass_row(doc: dict, planned: int) -> dict:
    s = first_pass_summary(doc["runs"])
    return {"planned": planned, "generated": s["generated"], "first_pass_valid": s["first_pass_valid"],
            "first_pass": s["first_pass_valid"] / planned,
            "first_pass_ci95": _interval(wilson_interval(s["first_pass_valid"], planned)),
            "actor_mismatch": s["actor_mismatch"], "actor_undecidable": s["actor_undecidable"],
            "actor_correct": s["first_pass_valid_actor_correct"],
            "first_pass_actor_correct": s["first_pass_valid_actor_correct"] / planned,
            "first_pass_actor_correct_ci95": _interval(wilson_interval(s["first_pass_valid_actor_correct"], planned))}


def planned_from_reference(doc: dict) -> set[str]:
    """Payda (yöntemden bağımsız, H9-06 ``experiments/lifecycle/audit.py`` ile aynı): referanstaki her ACCESS_RULE
    kuralının her rol satırı bir planlı senaryodur. Anahtar ``proje|senaryo``."""
    out = set()
    for r in doc["runs"]:
        if not r.get("reference"):
            raise SystemExit(f"Koşu referansı taşımıyor, payda türetilemez: {r.get('project')}")
        out |= {f"{r['project']}|{x['requirement_code']}-{ROLE.get(k, k.upper())}" for x in r["reference"]
                if x.get("category") == "ACCESS_RULE" for k in x["specification"]["expected_status_by_role"]}
    return out


def untraced(doc: dict) -> list[str]:
    """Planlanıp ne üretilen ne de gerekçeyle atlanan senaryolar (ürün kaydında izi olmayan kayıp)."""
    seen = {f"{r['project']}|{t['scenario']}" for r in doc["runs"] for t in r["tests"]} | \
           {f"{r['project']}|{k['scenario_id']}" for r in doc["runs"] for k in r.get("skipped") or []}
    return sorted(planned_from_reference(doc) - seen)


def build(mutation_paths: list[Path], diagnostic_paths: list[Path]) -> dict:
    out = {"kind": "development_data", "independent": False, "bootstrap": {"n": N_BOOT, "seed": SEED},
           "labeling": "reference_roles", "sources": [], "methods": {}, "mcnemar": {}}
    primary, typed = {}, {}
    for p in mutation_paths:
        doc = json.loads(p.read_text(encoding="utf-8"))
        key = method_key(doc["variant"])
        out["sources"].append({"dir": p.parent.name, "file": p.name, "sha256": _sha256(p),
                               "variant": doc["variant"], "run_id": _run_id(p),
                               "commit": doc.get("commit"), "model": doc.get("model")})
        agnostic, ev_a = security_row(doc, match_type=False)
        matched, ev_t = security_row(doc, match_type=True)
        out["methods"].setdefault(key, {})["detection"] = agnostic
        out["methods"][key]["detection_type_matched"] = matched
        out["methods"][key]["mutation"] = mutation_row(doc)
        primary[key], typed[key] = ev_a, ev_t
    diags = [(p, json.loads(p.read_text(encoding="utf-8"))) for p in diagnostic_paths]
    for p, doc in diags:
        key = method_key(doc["variant"])
        out["sources"].append({"dir": p.parent.name, "file": p.name, "sha256": _sha256(p),
                               "variant": doc["variant"], "run_id": _run_id(p),
                               "commit": doc.get("commit"), "model": doc.get("model")})
        row = first_pass_row(doc, len(planned_from_reference(doc)))
        row["missing_without_reason"] = untraced(doc)
        out["methods"].setdefault(key, {})["first_pass"] = row
    order = [k for k in ORDER if k in primary] + [k for k in primary if k not in ORDER]
    for name, evs in (("detection", primary), ("detection_type_matched", typed)):
        units, excluded = paired_units({k: evs[k] for k in order})
        out["mcnemar"][name] = {"units": len(set().union(*units.values())) if units else 0,
                                "excluded_not_attempted": excluded, "pairs": pairwise_mcnemar(units)}
    return out


def _f(x, digits=3):
    return "—" if x is None else f"{x:.{digits}f}".replace(".", ",")


def _ci(iv):
    return "—" if iv is None else f"[{_f(iv[0])}; {_f(iv[1])}]"


def to_markdown(data: dict) -> str:
    keys = [k for k in ORDER if k in data["methods"]] + [k for k in data["methods"] if k not in ORDER]
    name = lambda k: LABELS.get(k, k)  # noqa: E731
    L = ["<!-- experiments/paper_stats/dev_stats.py tarafından üretilir; elle düzenlemeyin. -->", "",
         "# H10-02 — Geliştirme verisi istatistikleri", "",
         "**Geliştirme verisidir; bağımsız nihai sonuç değildir.** Tanımlar: "
         "[metrik-tanimlari.md](metrik-tanimlari.md). Bootstrap: "
         f"{data['bootstrap']['n']} örneklem, tohum {data['bootstrap']['seed']}. Aralıklar %95.", "",
         "## 1. Güvenlik tespiti (birincil: türden bağımsız)", "",
         "| Yöntem | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | Precision GA | Recall GA | "
         "F1, tür eşleşmeli [%95 GA] | Tür doğruluğu |",
         "|---|---:|---:|---:|---:|---:|---|---|---|---|---|"]
    for k in keys:
        m = data["methods"][k]
        if "detection" not in m:
            continue
        d, t = m["detection"], m["detection_type_matched"]
        L.append(f"| {name(k)} | {d['tp']} | {d['fp']} | {d['fn']} | {d['tn']} | {d['not_attempted']} | "
                 f"{_f(d['f1'])} {_ci(d['f1_ci95'])} | {_ci(d['precision_ci95'])} | {_ci(d['recall_ci95'])} | "
                 f"{_f(t['f1'])} {_ci(t['f1_ci95'])} | {_f(d['type_accuracy'])} (n={d['type_accuracy_n']}) |")
    L += ["", "## 2. Mutasyon skoru", "", "| Yöntem | Öldürülen / eşdeğer olmayan | Skor [%95 GA] |", "|---|---|---|"]
    for k in keys:
        mu = data["methods"][k].get("mutation")
        if mu:
            L.append(f"| {name(k)} | {mu['killed']}/{mu['non_equivalent']} | {_f(mu['score'])} {_ci(mu['score_ci95'])} |")
    L += ["", "## 3. İlk geçiş çalıştırılabilirliği (payda: referanstaki planlı senaryolar)", "",
          "| Yöntem | Planlı | Üretilen | İlk geçişte VALID | Ham [%95 GA] | Yanlış aktör | Karar verilemeyen | "
          "Aktör düzeltmeli [%95 GA] | Gerekçesiz eksik |",
          "|---|---:|---:|---:|---|---:|---:|---|---|"]
    for k in keys:
        fp = data["methods"][k].get("first_pass")
        if fp:
            miss = ", ".join(u.replace("|", " / ") for u in fp["missing_without_reason"]) or "—"
            L.append(f"| {name(k)} | {fp['planned']} | {fp['generated']} | {fp['first_pass_valid']} | "
                     f"{_f(fp['first_pass'])} {_ci(fp['first_pass_ci95'])} | {fp['actor_mismatch']} | "
                     f"{fp['actor_undecidable']} | {_f(fp['first_pass_actor_correct'])} "
                     f"{_ci(fp['first_pass_actor_correct_ci95'])} | {miss} |")
    for no, title, mc in (("4", "türden bağımsız tespit", data["mcnemar"]["detection"]),
                          ("5", "tür eşleşmeli tespit", data["mcnemar"]["detection_type_matched"])):
        ex = ", ".join(f"{name(k)} {v}" for k, v in mc["excluded_not_attempted"].items())
        L += ["", f"## {no}. Eşleştirilmiş karşılaştırma — kesin McNemar ({title})", "",
              f"Birim kümesi: bütün yöntemlerin puanlanan birimlerinin birleşimi ({mc['units']} birim; birim = "
              "proje × varyant × senaryo). Yöntemin denediği ama puanlayıcının yazmadığı birim örtük TN sayılır; "
              f"denemediği birim o yöntemin karşılaştırmalarından çıkarılır (çıkarılan: {ex}). Doğru = TP veya TN.", "",
              "| A | B | Ortak birim | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |",
              "|---|---|---:|---:|---:|---:|---:|"]
        L += [f"| {name(r['a'])} | {name(r['b'])} | {r['shared']} | {r['only_a_correct']} | {r['only_b_correct']} | "
              f"{_f(r['p_value'])} | {_f(r['p_holm'])} |" for r in mc["pairs"]]
    L += ["", "## Kaynaklar", "", "Girdiler CI artefaktlarıdır (depoda değil); SHA-256 özetleri arşiv kopyasının "
          "bozulmadığını doğrulamak içindir.", "",
          "| Dosya | Varyant | CI koşusu | Commit | Model | SHA-256 |", "|---|---|---|---|---|---|"]
    L += [f"| `{s['dir']}/{s['file']}` | {s['variant']} | {s['run_id'] or '—'} | `{(s['commit'] or '')[:7]}` | "
          f"{s['model'] or '—'} | `{s['sha256'][:16]}…` |" for s in data["sources"]]
    return "\n".join(L) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mutation", nargs="*", type=Path, default=[])
    ap.add_argument("--diagnostic", nargs="*", type=Path, default=[])
    ap.add_argument("--json", type=Path)
    ap.add_argument("--md", type=Path)
    a = ap.parse_args(argv)
    data = build(a.mutation, a.diagnostic)
    if a.json:
        a.json.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    md = to_markdown(data)
    if a.md:
        a.md.write_bytes(md.encode("utf-8"))
    else:
        sys.stdout.write(md)


if __name__ == "__main__":
    main()

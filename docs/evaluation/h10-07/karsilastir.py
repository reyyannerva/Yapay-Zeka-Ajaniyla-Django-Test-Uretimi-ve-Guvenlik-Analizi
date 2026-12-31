"""rc1 (bağımsız, önceden kayıtlı) ile v1 düzeltmeli (sonradan iyileştirme, bağımsız değil) koşularını karşılaştırır.

Yeni puanlama kuralı tanımlamaz. Girdiler, iki koşunun aynı araçlarla üretilmiş çıktılarıdır:
  * ``final_stats.py`` → ``sonuclar.json`` (ön kayıtlı metrikler);
  * ``experiments/final_analysis/senaryo_tablosu.py`` → ``senaryo-tablosu.json`` (keşifsel: kapsam duyarlılığı,
    senaryo aşamaları, betimsel maliyet).

Kullanım:
  python karsilastir.py --once <rc1 sonuclar.json> <rc1 senaryo-tablosu.json> \\
                        --sonra <v1 sonuclar.json> <v1 senaryo-tablosu.json> --json <çıktı> --md <çıktı>
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

ORDER = ["rule-based", "scaffold-v5r", "direct-v2", "direct-v2-scientific", "hybrid-v2"]
LABEL = {"rule-based": "Kural tabanlı", "scaffold-v5r": "İskelet destekli LLM (v5)", "direct-v2": "Doğrudan LLM",
         "direct-v2-scientific": "Doğrudan LLM, bilimsel", "hybrid-v2": "Hibrit"}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _final_rows(stats: dict) -> dict:
    """(model, yöntem, tekrar) → ön kayıtlı metrikler. Kural tabanlı her model tablosunda aynıdır."""
    out = {}
    for model, table in stats["models"].items():
        for method, data in table.items():
            for rep, r in data["reps"].items():
                d, dt, c, fp = r["detection"], r["detection_type_matched"], r["correctness"], r["first_pass"]
                out[(model, method, int(rep))] = {
                    "tp": d["tp"], "fp": d["fp"], "fn": d["fn"], "tn": d["tn"], "denenmeyen": d["not_attempted"],
                    "f1": d["f1"], "f1_tur": dt["f1"], "tur_dogrulugu": d.get("type_accuracy"),
                    "dogru": c["correct"], "uygulanabilir": c["applicable"],
                    "planli": fp["planned"], "uretilen": fp["generated"], "ilk_gecis": fp["first_pass"],
                    "ilk_gecis_aktor": fp["first_pass_actor_correct"], "yedek_test": r.get("fallback_tests", 0),
                }
    return out


def _explor(table: dict) -> tuple[dict, dict]:
    runs, cells = {}, defaultdict(dict)
    for k in table["kosular"]:
        runs[(k["model"], k["yontem"], int(k["tekrar"]))] = {
            "kapsam": k["duyarlilik"]["kapsam"], "f1_duyarlilik": k["duyarlilik"]["f1_duyarlilik"],
            "denenmeyen_acikli": k["duyarlilik"]["denenmeyen_acikli"], "asamalar": k["asamalar"],
            "llm_ms": k["betimsel"]["llm_ms"], "token": k["betimsel"]["prompt_token"] + k["betimsel"]["completion_token"],
            "is_suresi_s": k["betimsel"]["is_suresi_s"]}
    for s in table["satirlar"]:
        cells[(s["model"], s["yontem"], int(s["tekrar"]))][f'{s["uygulama"]}|{s["senaryo"]}'] = s
    return runs, cells


def _key_for(model: str, method: str, rep: int, runs: dict):
    if method == "rule-based":
        return next((k for k in runs if k[1] == "rule-based"), None)
    return (model, method, rep)


def build(before_stats, before_tab, after_stats, after_tab) -> dict:
    fb, fa = _final_rows(before_stats), _final_rows(after_stats)
    eb, cb = _explor(before_tab)
    ea, ca = _explor(after_tab)
    rows, transitions = [], {}
    for (model, method, rep) in sorted(fb, key=lambda k: (k[0], ORDER.index(k[1]), k[2])):
        if (model, method, rep) not in fa:
            rows.append({"model": model, "yontem": method, "tekrar": rep, "eksik": "sonraki koşuda yok"})
            continue
        kb, ka = _key_for(model, method, rep, eb), _key_for(model, method, rep, ea)
        row = {"model": model, "yontem": method, "tekrar": rep, "once": {**fb[(model, method, rep)], **eb.get(kb, {})},
               "sonra": {**fa[(model, method, rep)], **ea.get(ka, {})}}
        rows.append(row)
        if kb in cb and ka in ca and (method, rep) not in transitions.get(model, {}):
            t = Counter()
            changed = []
            for sid, s in cb[kb].items():
                a = ca[ka].get(sid)
                if a is None:
                    t["sonrakinde_yok"] += 1
                    continue
                pair = (str(s.get("dogru_sonuc")), str(a.get("dogru_sonuc")))
                kind = {("False", "True"): "dogruya_dondu", ("True", "False"): "yanlisa_dondu"}.get(pair, "degismedi")
                t[kind] += 1
                if kind != "degismedi":
                    changed.append({"senaryo": sid, "degisim": kind, "once_asama": s["asama"], "sonra_asama": a["asama"],
                                    "once_gozlenen": s.get("gozlenen_durum"), "sonra_gozlenen": a.get("gozlenen_durum"),
                                    "beklenen": s.get("beklenen_durum")})
            transitions.setdefault(model, {})[(method, rep)] = {"sayilar": dict(t), "degisenler": changed}
    return {"tur": "karsilastirma", "once": "v1.0-rc1 (bağımsız, önceden kayıtlı)",
            "sonra": "v1 düzeltmeli (sonradan iyileştirme, bağımsız değil)", "satirlar": rows,
            "senaryo_gecisleri": {m: {f"{k[0]}|r{k[1]}": v for k, v in d.items()} for m, d in transitions.items()}}


def _f(x, nd=3):
    return "—" if x is None else (f"{x:.{nd}f}".replace(".", ",") if isinstance(x, float) else str(x))


def to_markdown(data: dict) -> str:
    L = ["<!-- docs/evaluation/h10-07/karsilastir.py tarafından üretilir; elle düzenlemeyin. -->", "",
         "# rc1 ile v1 düzeltmeli koşunun karşılaştırması", "",
         f"- **Önce:** {data['once']}.", f"- **Sonra:** {data['sonra']}.",
         "- Fark bir genelleme kanıtı değildir; düzeltmelerin bu kümede amaçlanan etkiyi gösterip göstermediğinin "
         "kontrolüdür (protokol: `iyilestirme-protokolu.md`).", ""]
    models = sorted({r["model"] for r in data["satirlar"]})
    for model in models:
        L += [f"## Model: `{model}`", "", "### Ön kayıtlı metrikler (aynı tanım, iki koşu)", "",
              "| Yöntem | T | TP/FP/FN/denenmeyen (önce → sonra) | F1 | F1 tür eşleşmeli | Doğru sonuç | Üretilen/planlı | İlk geçiş (ham) |",
              "|---|---:|---|---|---|---|---|---|"]
        for r in data["satirlar"]:
            if r["model"] != model:
                continue
            if "eksik" in r:
                L.append(f"| {LABEL[r['yontem']]} | {r['tekrar']} | {r['eksik']} |||||")
                continue
            b, a = r["once"], r["sonra"]
            L.append(f"| {LABEL[r['yontem']]} | {r['tekrar']} | {b['tp']}/{b['fp']}/{b['fn']}/{b['denenmeyen']} → "
                     f"{a['tp']}/{a['fp']}/{a['fn']}/{a['denenmeyen']} | {_f(b['f1'])} → {_f(a['f1'])} | "
                     f"{_f(b['f1_tur'])} → {_f(a['f1_tur'])} | {b['dogru']}/{b['uygulanabilir']} → "
                     f"{a['dogru']}/{a['uygulanabilir']} | {b['uretilen']}/{b['planli']} → {a['uretilen']}/{a['planli']} | "
                     f"{_f(b['ilk_gecis'])} → {_f(a['ilk_gecis'])} |")
        L += ["", "### Keşifsel: kapsam duyarlılığı ve maliyet", "",
              "| Yöntem | T | Kapsam | F1 (denenmeyen açıklı = FN) | Denenmeyen açıklı | Atlanan senaryo | LLM süresi (sn) | Token |",
              "|---|---:|---|---|---|---|---|---|"]
        for r in data["satirlar"]:
            if r["model"] != model or "eksik" in r or "kapsam" not in r["once"] or "kapsam" not in r["sonra"]:
                continue
            b, a = r["once"], r["sonra"]
            L.append(f"| {LABEL[r['yontem']]} | {r['tekrar']} | {_f(b['kapsam'])} → {_f(a['kapsam'])} | "
                     f"{_f(b['f1_duyarlilik'])} → {_f(a['f1_duyarlilik'])} | {b['denenmeyen_acikli']} → "
                     f"{a['denenmeyen_acikli']} | {b['asamalar'].get('atlandi', 0)} → {a['asamalar'].get('atlandi', 0)} | "
                     f"{_f(b['llm_ms'] / 1000, 0)} → {_f(a['llm_ms'] / 1000, 0)} | {b['token']} → {a['token']} |")
        tr = data["senaryo_gecisleri"].get(model, {})
        if tr:
            L += ["", "### Senaryo düzeyinde doğru sonuç geçişleri", "",
                  "| Yöntem, tekrar | Doğruya dönen | Yanlışa dönen | Değişmeyen | Yanlışa dönenler |", "|---|---:|---:|---:|---|"]
            for k, v in tr.items():
                m, rep = k.split("|")
                bad = ", ".join(c["senaryo"] for c in v["degisenler"] if c["degisim"] == "yanlisa_dondu") or "—"
                L.append(f"| {LABEL[m]}, {rep} | {v['sayilar'].get('dogruya_dondu', 0)} | "
                         f"{v['sayilar'].get('yanlisa_dondu', 0)} | {v['sayilar'].get('degismedi', 0)} | {bad} |")
        L.append("")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--once", nargs=2, type=Path, required=True)
    ap.add_argument("--sonra", nargs=2, type=Path, required=True)
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--md", type=Path, required=True)
    a = ap.parse_args()
    data = build(_load(a.once[0]), _load(a.once[1]), _load(a.sonra[0]), _load(a.sonra[1]))
    a.json.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    a.md.write_text(to_markdown(data), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

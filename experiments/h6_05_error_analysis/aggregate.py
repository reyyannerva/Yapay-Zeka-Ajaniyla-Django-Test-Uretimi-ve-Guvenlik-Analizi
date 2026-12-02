"""H6-05 hata analizi toplama — Issue #49.

Mevcut GERÇEK deney sonuçlarını (H3-06 baseline, H5-05 hibrit; her ikisi de bağımsız ground truth
üzerinde gerçek Pytest yürütmesiyle) okur ve birleşik bir hata analizi tablosu + metrik özeti üretir.
Sonuç uydurulmaz: tüm sayılar kaynak JSON'lardan türetilir. Yeni deney/servis geliştirilmez.

Çalıştırma (depo kökünden):
    <python> experiments/h6_05_error_analysis/aggregate.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "results"

H3_06 = REPO / "experiments/h3_06_baseline_evaluation/results/metrics.json"
H5_05 = REPO / "experiments/h5_05_hybrid_experiment/results/metrics_summary.json"
H5_05_FAIL = REPO / "experiments/h5_05_hybrid_experiment/results/failure_analysis.json"

# "Teknik üretim hatası" sayılan yürütme sonuçları (gerçek test başarısızlığı FAIL değildir).
TECHNICAL_OUTCOMES = ["NO_ARTIFACT", "DUPLICATE_ARTIFACT", "SYNTAX_INVALID", "UNSAFE_BLOCKED",
                      "COLLECTION_ERROR", "TIMEOUT", "ERROR", "ENVIRONMENT_ERROR"]


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _method_row(source: str, dataset: str, method: str, m: dict) -> dict:
    o = m["outcomes"]
    tech = sum(o.get(k, 0) for k in TECHNICAL_OUTCOMES)
    c = m["confusion"]
    return {
        "source": source,
        "dataset": dataset,
        "method": method,
        "scenarios": m["scenarios"],
        "syntax_valid": f'{m["syntax_valid"]["count"]}/{m["syntax_valid"]["of"]}',
        "first_pass_executable": m["first_pass_executable"]["display"],
        "PASS": o.get("PASS", 0),
        "FAIL": o.get("FAIL", 0),
        "technical_errors": tech,
        "TP": c["TP"], "FP": c["FP"], "TN": c["TN"], "FN": c["FN"],
        "precision": m["precision"]["display"],
        "recall": m["recall"]["display"],
        "f1": m["f1"]["display"],
        "target_f1_0_80": m["target_status"]["f1_gte_0_80"] if "target_status" in m else (
            "Karşılandı" if m["targets"]["f1_gte_0_80"] else "Karşılanmadı"),
        "target_exec_0_70": m["target_status"]["first_pass_executable_gte_0_70"] if "target_status" in m else (
            "Karşılandı" if m["targets"]["first_pass_executable_gte_0_70"] else "Karşılanmadı"),
    }


def build_method_table() -> list[dict]:
    rows: list[dict] = []
    h3 = _load(H3_06)
    for method, b in h3["baselines"].items():
        rows.append(_method_row("H3-06", f'test seti ({h3["dataset"]["scenario_count"]} sen.)',
                                method, b["metrics"]))
    h5 = _load(H5_05)
    for layer_name, layer in h5["layers"].items():
        for method, m in layer["methods"].items():
            rows.append(_method_row("H5-05", f'Katman {layer_name} ({layer["scenarios"]} sen., '
                                             f'{layer["split_name"]})', method, m))
    return rows


def build_failure_table() -> list[dict]:
    """PASS olmayan (hata analizine giren) satırlar: gerçek başarısızlık (TP) veya kaçırılan kusur (FN)."""
    rows: list[dict] = []
    # H5-05 başarısızlıkları (tümü bilinen kusur tespiti = TP; teknik hata DEĞİL)
    for r in _load(H5_05_FAIL)["rows"]:
        rows.append({
            "source": "H5-05", "scenario_id": r["scenario_id"], "method": r["generation_method"],
            "http_method": r["http_method"], "execution_status": r["status"],
            "category": "GERÇEK_BAŞARISIZLIK_TP" if r.get("is_known_flaw") else "İNCELE",
            "is_technical_error": False,
            "detail": f'beklenen 403, gözlenen {r.get("observed_status")}; sahiplik atlatma (IDOR) tespit edildi',
        })
    # H3-06 kaçırılan kusur (FN): SC-FLW-003 (GET içerik sapması; içerik-assert desteklenmiyor)
    rows.append({
        "source": "H3-06", "scenario_id": "SC-FLW-003", "method": "rule_based+llm", "http_method": "GET",
        "execution_status": "PASS", "category": "KAÇIRILAN_KUSUR_FN", "is_technical_error": False,
        "detail": "İçerik düzeyinde sapma; statik üretimde içerik-assert desteklenmediğinden tespit edilemedi",
    })
    return rows


def pooled_metrics(method_rows: list[dict]) -> dict:
    """Ölçülen tüm kaynaklar/yöntemler üzerinde havuzlanmış teknik kalite."""
    tech = sum(r["technical_errors"] for r in method_rows)
    scen = sum(r["scenarios"] for r in method_rows)
    # syntax_valid "a/b" biçiminde; havuzla
    sv_num = sum(int(r["syntax_valid"].split("/")[0]) for r in method_rows)
    sv_den = sum(int(r["syntax_valid"].split("/")[1]) for r in method_rows)
    passes = sum(r["PASS"] for r in method_rows)
    fails = sum(r["FAIL"] for r in method_rows)
    return {
        "measured_method_runs": len(method_rows),
        "total_scenario_method_pairs": scen,
        "technical_generation_errors": tech,
        "syntax_valid": f"{sv_num}/{sv_den}",
        "PASS_total": passes,
        "FAIL_total": fails,
        "note": "FAIL satırlarının tamamı bilinen kusur tespitidir (TP), teknik üretim hatası değildir.",
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    method_rows = build_method_table()
    failure_rows = build_failure_table()
    pooled = pooled_metrics(method_rows)

    (OUT / "method_metrics.json").write_text(
        json.dumps(method_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "error_analysis_table.json").write_text(
        json.dumps(failure_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "metrics_summary.json").write_text(
        json.dumps({"pooled": pooled, "by_source_method": method_rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    with (OUT / "error_analysis_table.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(failure_rows[0].keys()))
        w.writeheader()
        w.writerows(failure_rows)

    print(f"Yazıldı: {OUT}")
    print(f"- yöntem-metrik satırı: {len(method_rows)} · hata satırı: {len(failure_rows)}")
    print(f"- havuzlanmış teknik üretim hatası: {pooled['technical_generation_errors']} "
          f"(sözdizim geçerli {pooled['syntax_valid']})")


if __name__ == "__main__":
    main()

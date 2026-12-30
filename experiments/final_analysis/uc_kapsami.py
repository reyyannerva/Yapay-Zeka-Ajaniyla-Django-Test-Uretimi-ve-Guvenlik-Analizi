"""Nihai koşuda uç nokta kapsamı (betimsel; ``endpoint_coverage_v1`` tanımı aynen).

Tanım ve hesap ``experiments/endpoint_coverage/coverage.py`` içindedir ve değiştirilmez: payda, ürün AST'inin
keşfettiği (yol şablonu, metot) işlemleridir (çerçevenin ürettiği API kökü hariç). Pay, yürütmede anlamlı sonuç
(PASS ya da FAIL) veren en az bir testin hedeflediği işlemlerdir. Yedek kural testleri (``engine=RULE_BASED``,
yöntem ≠ kural tabanlı) LLM kapsamına katılmaz. Bu betik yalnızca ölçüt betiğinin proje eşlemesini (geliştirme
fixture'ları) nihai kümenin uygulama klasörleriyle değiştirir.

Ön kayıtta uç nokta kapsamı yalnızca betimsel raporlanır (nihai-kosu-manifest.json, ``metrik_kapsami``);
çıkarımsal test yapılmaz. AST analizi Django kurulumu gerektirmez ve hedef kodu çalıştırmaz.

Kullanım:
  python experiments/final_analysis/uc_kapsami.py --set docs/evaluation/h10-02/nihai-kume \\
      --diagnostic <diagnostic.json> [...] --out <klasör>
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "experiments/final_eval"), str(ROOT / "experiments/paper_stats")]
from final_stats import RULE, identity  # noqa: E402
from dev_stats import LABELS, ORDER  # noqa: E402

# Ölçüt betiği adıyla değil yoluyla yüklenir: ``coverage`` adı test kapsamı paketiyle çakışır.
_spec = importlib.util.spec_from_file_location("endpoint_coverage_v1", ROOT / "experiments/endpoint_coverage/coverage.py")
_cov = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cov)


def kapsam(doc: dict, set_root: Path) -> dict:
    """``endpoint_coverage_v1`` sonucu; proje → nihai kümedeki ``<uygulama>/proje`` klasörü."""
    apps = {d.parent.name: d for d in sorted(Path(set_root).glob("*/proje")) if d.is_dir()}
    unknown = sorted({r["project"] for r in doc["runs"]} - set(apps))
    if unknown:
        raise SystemExit(f"koşudaki uygulama kümede yok: {unknown}")
    saved = _cov.FIXTURES
    _cov.FIXTURES = {name: str(path.resolve()) for name, path in apps.items()}
    try:
        out = _cov.score(doc)
        # Tavan: referansta en az bir erişim kuralının hedeflediği işlemler. Kuralı olmayan işlem hiçbir yöntemle
        # kapsanamaz; tanımın paydası değişmez, bu yalnızca okuma kolaylığı için ayrıca verilir.
        out["totals"]["ref_targeted"] = 0
        for run in doc["runs"]:
            ops = _cov.ast_operations(run["project"])
            templates = {p for p, _m in ops}
            targeted = {(_cov.template_for(r["specification"]["endpoint"], templates),
                         r["specification"]["method"].upper())
                        for r in run.get("reference") or [] if r.get("category") == "ACCESS_RULE"} & ops
            proj = out["projects"][run["project"]]
            proj["ref_targeted"] = len(targeted)
            proj["not_targeted_by_reference"] = sorted(f"{m} {p}" for p, m in ops - targeted)
            out["totals"]["ref_targeted"] += len(targeted)
        return out
    finally:
        _cov.FIXTURES = saved


def build(diagnostic_paths: list[Path], set_root: Path) -> dict:
    data = {"yontem": "endpoint_coverage_v1", "betimsel": True,
            "kaynak": "experiments/final_analysis/uc_kapsami.py", "kosular": []}
    seen = set()
    for p in diagnostic_paths:
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        key = identity(doc)
        if key in seen:
            raise SystemExit(f"aynı (model, yöntem, tekrar) iki kez: {key}")
        seen.add(key)
        r = kapsam(doc, set_root)
        data["kosular"].append({"model": key[0], "yontem": key[1], "tekrar": key[2], "kaynak": Path(p).parent.name,
                                **r["totals"], "uygulamalar": r["projects"]})
    order = {m: i for i, m in enumerate(ORDER)}
    data["kosular"].sort(key=lambda r: (r["model"], order.get(r["yontem"], 99), r["tekrar"]))
    return data


def _ratio(k: int, n: int) -> str:
    return f"{k}/{n} ({k / n:.3f})".replace(".", ",") if n else "—"


def to_markdown(data: dict) -> str:
    L = ["<!-- experiments/final_analysis/uc_kapsami.py tarafından üretilir; elle düzenlemeyin. -->", "",
         "# H10-02 — Nihai koşu: uç nokta kapsamı (betimsel)", "",
         "Tanım `endpoint_coverage_v1` (`experiments/endpoint_coverage/coverage.py`): AST'nin keşfettiği (yol, metot) "
         "işlemlerinden yürütmede anlamlı sonuç (PASS ya da FAIL) veren en az bir testle sınananların oranı. Yedek kural "
         "testleri LLM kapsamına katılmaz. Ön kayıt gereği yalnızca betimseldir.", "",
         "| Koşu | Kapsanan işlem | LLM testleriyle kapsanan |", "|---|---|---|"]
    first = data["kosular"][0] if data["kosular"] else None
    if first:
        L[-2:-2] = [f"Referansın en az bir erişim kuralıyla hedeflediği işlem sayısı: {first['ref_targeted']}/"
                    f"{first['ops']}. Kuralı olmayan işlemler hiçbir yöntemle kapsanamaz (tavan); payda tanım gereği "
                    "değişmez.", ""]
    for r in data["kosular"]:
        name = LABELS.get(r["yontem"], r["yontem"])
        if r["yontem"] != RULE:
            name = f"{name} · `{r['model']}` · r{r['tekrar']}"
        llm = "—" if r["yontem"] == RULE else _ratio(r["covered_llm"], r["ops"])
        L.append(f"| {name} | {_ratio(r['covered'], r['ops'])} | {llm} |")
    rule = next((r for r in data["kosular"] if r["yontem"] == RULE), None)
    if rule:
        L += ["", "## Uygulama başına işlemler (kural tabanlı koşu)", "",
              "| Uygulama | AST işlemi | Referansın hedeflediği | Kapsanan | Kapsanmayan | Referansta kuralı yok |",
              "|---|---:|---:|---:|---|---|"]
        for app, v in sorted(rule["uygulamalar"].items()):
            L.append(f"| {app} | {v['ast_operations']} | {v['ref_targeted']} | {v['covered']} | "
                     f"{', '.join(f'`{u}`' for u in v['uncovered']) or '—'} | "
                     f"{', '.join(f'`{u}`' for u in v['not_targeted_by_reference']) or '—'} |")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--diagnostic", nargs="+", required=True, type=Path)
    ap.add_argument("--set", required=True, type=Path, help="nihai küme kökü (uygulama klasörlerini taşıyan)")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    data = build(a.diagnostic, a.set)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "uc-kapsami.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                                           encoding="utf-8", newline="\n")
    (a.out / "uc-kapsami.md").write_text(to_markdown(data), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

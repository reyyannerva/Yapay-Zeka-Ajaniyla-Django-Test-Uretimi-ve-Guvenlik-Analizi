"""Endpoint kapsamı (öneri formu tanımı): en az bir GEÇERLİ testle kapsanan / keşfedilen desteklenen endpoint.

Kullanım (depo kökünden, backend bağımlılıklarıyla):
    python experiments/endpoint_coverage/coverage.py <diagnostic.json> [...] > çıktı.json

* Payda: ürün AST'inin keşfettiği işlemler (yol şablonu, metot) — çerçevenin ürettiği API kökü hariç.
* Pay: doğrulamada yürütmeye uygun bulunmuş (VALID/UNVERIFIABLE) ve yürütmede anlamlı sonuç vermiş (PASS ya da
  FAIL) en az bir testin hedeflediği işlemler. ERROR/TIMEOUT/NOT_EXECUTED kapsamaz. Yedek kural testleri
  (``engine=RULE_BASED``, yöntem ≠ RULE_BASED) ayrıca sayılır ve LLM kapsamına katılmaz.
* Test → işlem eşlemesi: senaryo kimliğinden gereksinim kodu, referanstan metot ve somut uç nokta; somut yol AST
  şablonuna eşlenir. Diagnostic yapıtları depoya eklenmez; çıktı koşu kimliklerini içerir.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = {
    "destek_api": "experiments/h7_03_surprise_inputs/fixtures/destek_api",
    "ekipman_api": "experiments/h7_03_surprise_inputs/fixtures/ekipman_api",
    "rota_api": "experiments/audit_llm_diag/fixtures/rota_api",
    "siparis_api": "experiments/phase2_dev_corpus/fixtures/siparis_api",
    "kurs_api": "experiments/phase2_dev_corpus/fixtures/kurs_api",
}
MEANINGFUL = {"PASS", "FAIL"}


def ast_operations(project: str) -> set[tuple[str, str]]:
    from core.ast_analysis import analyze_files
    d = ROOT / FIXTURES[project]
    files = {str(p.relative_to(d)).replace("\\", "/"): p.read_bytes() for p in d.rglob("*.py")
             if "__pycache__" not in p.parts}
    ops = set()
    for e in analyze_files(files).get("endpoints") or []:
        if "FRAMEWORK_GENERATED_ROOT" in (e.get("uncertainties") or []):
            continue
        for m in e.get("operations") or {}:
            ops.add((e["path"], m.upper()))
    return ops


def template_for(concrete: str, templates: set[str]) -> str | None:
    concrete = concrete.split("?")[0]
    concrete = concrete if concrete.endswith("/") else concrete + "/"
    for t in sorted(templates, key=lambda x: (x.count("{"), -len(x))):
        rx = "^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(t)) + "$"
        if re.match(rx, concrete):
            return t
    return None


def score(diag: dict) -> dict:
    out = {"variant": diag.get("variant"), "commit": diag.get("commit"), "projects": {}}
    tot = {"ops": 0, "covered": 0, "covered_llm": 0}
    for run in diag["runs"]:
        project = run["project"]
        if project not in FIXTURES:
            continue
        if not run.get("reference"):
            out["projects"][project] = {"status": "NO_REFERENCE_IN_ARTIFACT"}  # eski yapıt biçimi: ölçülemez
            continue
        ops = ast_operations(project)
        templates = {p for p, _m in ops}
        specs = {r["requirement_code"]: r["specification"] for r in run.get("reference") or []
                 if r.get("category") == "ACCESS_RULE"}
        covered, covered_llm, unmapped = set(), set(), []
        for t in run.get("tests") or []:
            if (t.get("execution") or {}).get("status") not in MEANINGFUL:
                continue
            code = t["scenario"].rsplit("-", 1)[0]
            spec = specs.get(code)
            if not spec:
                unmapped.append(t["scenario"])
                continue
            op = (template_for(spec["endpoint"], templates), spec["method"].upper())
            if op not in ops:
                unmapped.append(t["scenario"])
                continue
            covered.add(op)
            if t.get("engine") == "LLM":
                covered_llm.add(op)
        out["projects"][project] = {
            "ast_operations": len(ops), "covered": len(covered), "covered_by_llm_tests": len(covered_llm),
            "uncovered": sorted(f"{m} {p}" for p, m in ops - covered),
            # ör. koleksiyon ucunda PUT → 405: keşfedilmiş bir işlemi hedeflemeyen negatif senaryolar
            "tests_outside_discovered_ops": unmapped,
        }
        tot["ops"] += len(ops)
        tot["covered"] += len(covered)
        tot["covered_llm"] += len(covered_llm)
    out["totals"] = {**tot, "endpoint_coverage": tot["covered"] / tot["ops"] if tot["ops"] else None,
                     "endpoint_coverage_llm_only": tot["covered_llm"] / tot["ops"] if tot["ops"] else None}
    return out


def main(paths: list[str]) -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    results = [score(json.loads(Path(p).read_text(encoding="utf-8"))) for p in paths]
    json.dump({"method": "endpoint_coverage_v1", "results": results}, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main(sys.argv[1:])

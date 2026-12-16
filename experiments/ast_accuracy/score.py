"""AST uç nokta keşfi doğruluğu: ürün AST çıktısı ↔ bağımsız çalışma zamanı URL çözümleyicisi.

Kullanım (depo kökünden; backend bağımlılıkları ve ayrı bir hedef ortamı gerekir):
    python experiments/ast_accuracy/score.py <hedef_pythonpath> > experiments/ast_accuracy/results.json

Ölçütler (proje başına ve toplam, mikro):
* yol düzeyi P/R/F1 — normalize yol şablonu kümesi;
* işlem düzeyi P/R/F1 — (yol, metot); yalnızca çalışma zamanında metotları belli olan yollar (düz Django fonksiyon
  görünümleri ``ANY`` → işlem düzeyi dışı, ayrı sayılır);
* eşleşen DRF işlemlerinde izin sınıfı ve kimlik doğrulama sınıfı kümesi tam eşleşme oranı (dinamik olanlar hariç).
Yalnızca depodaki kontrollü geliştirme uygulamaları kullanılır; mühürlü H3-03 kümesi ve nihai küme kullanılmaz.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from runtime_routes import norm  # noqa: E402

#: Çalıştırılamaz statik AST fixture'ları (dosyalarında "çalıştırılmaz" yazar; eksik INSTALLED_APPS / ortam sırrı):
#: çalışma zamanı yer gerçeği yok, değiştirilmeden dışarıda bırakılır.
EXCLUDED = {
    "backend/core/tests/ast_projects/django_lab": "yalnızca statik AST girdisi; INSTALLED_APPS yok, içe aktarılamaz",
    "backend/core/tests/ast_projects/drf_lab": "yalnızca statik AST girdisi; ortam sırrı gerektirir",
}
PROJECTS = [
    "backend/core/tests/ast_projects/kutuphane_api",
    "benchmarks/drf_fixtures/sample_app",
    "docs/demo/h7-05/demo-verileri/ornek-proje",
    "experiments/h5_05_hybrid_experiment/layer_b/target_app",
    "experiments/audit_llm_diag/fixtures/rota_api",
    "experiments/h7_03_surprise_inputs/fixtures/bellek_api",
    "experiments/h7_03_surprise_inputs/fixtures/destek_api",
    "experiments/h7_03_surprise_inputs/fixtures/ekipman_api",
    "experiments/h7_03_surprise_inputs/fixtures/etkinlik_api",
    "experiments/h7_03_surprise_inputs/fixtures/gozcu_api",
    "experiments/h7_03_surprise_inputs/fixtures/randevu_api",
    "experiments/h7_03_surprise_inputs/v1_1/fixtures/bellek_api_v11",
    "experiments/h7_03_surprise_inputs/v1_1/fixtures/gozcu_api_v11",
    "experiments/phase2_dev_corpus/fixtures/kurs_api",
    "experiments/phase2_dev_corpus/fixtures/siparis_api",
]
_SETTINGS_RX = re.compile(r"DJANGO_SETTINGS_MODULE['\"]\s*,\s*['\"]([\w.]+)['\"]")


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f}


def runtime(project: Path, target_pythonpath: str) -> dict:
    settings_module = _SETTINGS_RX.search((project / "manage.py").read_text(encoding="utf-8")).group(1)
    out = Path(tempfile.mkdtemp(prefix="tk-ast-acc-")) / "routes.json"
    env = {**os.environ, "PYTHONPATH": target_pythonpath, "PYTHONIOENCODING": "utf-8"}
    env.pop("DJANGO_SETTINGS_MODULE", None)
    proc = subprocess.run([sys.executable, str(HERE / "runtime_routes.py"), str(project), settings_module, str(out)],
                          env=env, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not out.exists():
        return {"status": "ERROR", "error": (proc.stderr or "")[-400:]}
    return json.loads(out.read_text(encoding="utf-8"))


def ast_side(project: Path) -> dict:
    from core.ast_analysis import analyze_files
    files = {str(p.relative_to(project)).replace("\\", "/"): p.read_bytes()
             for p in project.rglob("*.py") if "__pycache__" not in p.parts}
    report = analyze_files(files)
    routes: dict[str, dict] = {}
    for e in report.get("endpoints") or []:
        ops = routes.setdefault(norm(e["path"]), {})
        for m, o in (e.get("operations") or {}).items():
            ops[m.upper()] = {
                "permission_classes": sorted((o.get("authorization") or {}).get("permission_classes") or []),
                "authentication_classes": sorted((o.get("authentication") or {}).get("classes") or []),
                "permission_evidence": (o.get("authorization") or {}).get("evidence"),
            }
    return {"routes": routes, "unresolved": len(report.get("unresolved") or []), "status": report.get("status")}


def compare(ast: dict, rt: dict) -> dict:
    a_paths, r_paths = set(ast["routes"]), set(rt["routes"])
    known = {p for p, ops in rt["routes"].items() if "ANY" not in ops}
    a_ops = {(p, m) for p in a_paths & known | (a_paths - r_paths) for m in ast["routes"][p]}
    r_ops = {(p, m) for p in known for m in rt["routes"][p]}
    perm = {"compared": 0, "exact": 0, "abstained": 0, "dynamic_skipped": 0, "mismatches": []}
    auth = {"compared": 0, "exact": 0, "abstained": 0, "dynamic_skipped": 0, "mismatches": []}
    for p, m in sorted(a_ops & r_ops):
        r, a = rt["routes"][p][m], ast["routes"][p][m]
        if r.get("kind") != "drf":
            continue
        for key, bucket, dyn in (("permission_classes", perm, "permissions_dynamic"),
                                 ("authentication_classes", auth, "authentication_dynamic")):
            if r.get(dyn):
                bucket["dynamic_skipped"] += 1
                continue
            bucket["compared"] += 1
            if a[key] == r[key]:
                bucket["exact"] += 1
            elif key == "permission_classes" and a.get("permission_evidence") == "unknown":
                bucket["abstained"] += 1  # AST açıkça "bilinmiyor" dedi (yanlış değer üretmedi)
                bucket["mismatches"].append({"op": f"{m} {p}", "ast": "UNKNOWN", "runtime": r[key]})
            else:
                bucket["mismatches"].append({"op": f"{m} {p}", "ast": a[key], "runtime": r[key]})
    return {
        "paths": prf(len(a_paths & r_paths), len(a_paths - r_paths), len(r_paths - a_paths)),
        "operations": prf(len(a_ops & r_ops), len(a_ops - r_ops), len(r_ops - a_ops)),
        "paths_any_method": sorted(r_paths - known),
        "false_positive_ops": sorted(f"{m} {p}" for p, m in a_ops - r_ops),
        "missed_ops": sorted(f"{m} {p}" for p, m in r_ops - a_ops),
        "permission_classes": perm, "authentication_classes": auth,
        "ast_unresolved": ast["unresolved"],
    }


def main(target_pythonpath: str) -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    per, tot = {}, {"paths": [0, 0, 0], "operations": [0, 0, 0], "perm": [0, 0, 0, 0], "auth": [0, 0, 0, 0]}
    for rel in PROJECTS:
        project = ROOT / rel
        rt = runtime(project, target_pythonpath)
        if rt.get("status") != "OK":
            per[rel] = {"status": "RUNTIME_ERROR", "error": rt.get("error")}
            continue
        c = compare(ast_side(project), rt)
        per[rel] = c
        for k in ("paths", "operations"):
            for i, f in enumerate(("tp", "fp", "fn")):
                tot[k][i] += c[k][f]
        for k, src in (("perm", "permission_classes"), ("auth", "authentication_classes")):
            tot[k][0] += c[src]["compared"]
            tot[k][1] += c[src]["exact"]
            tot[k][2] += c[src]["dynamic_skipped"]
            tot[k][3] += c[src]["abstained"]
    out = {
        "method": "ast_vs_runtime_url_resolver_v1",
        "projects": len(PROJECTS), "excluded": EXCLUDED, "errors": [k for k, v in per.items() if v.get("status") == "RUNTIME_ERROR"],
        "totals": {
            "paths": prf(*tot["paths"]), "operations": prf(*tot["operations"]),
            "permission_exact": {"compared": tot["perm"][0], "exact": tot["perm"][1], "dynamic_skipped": tot["perm"][2],
                                 "abstained": tot["perm"][3],
                                 "wrong": tot["perm"][0] - tot["perm"][1] - tot["perm"][3],
                                 "rate": tot["perm"][1] / tot["perm"][0] if tot["perm"][0] else None},
            "authentication_exact": {"compared": tot["auth"][0], "exact": tot["auth"][1],
                                     "dynamic_skipped": tot["auth"][2],
                                     "rate": tot["auth"][1] / tot["auth"][0] if tot["auth"][0] else None},
        },
        "per_project": per,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main(sys.argv[1])

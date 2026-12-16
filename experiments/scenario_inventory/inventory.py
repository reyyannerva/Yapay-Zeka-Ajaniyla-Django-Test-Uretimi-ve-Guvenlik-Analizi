"""Senaryo envanteri ve tekilleştirme (Hafta 1–7 denetimi, Faz C).

Anlamsal senaryo anahtarı: (proje ailesi, HTTP metodu, normalize uç nokta, aktör rolü, beklenen durum, gövde
var/yok). Bir senaryo-yöntem çifti, üretilen aday, yürütülen test, ürün birim testi ve tekrar koşu ayrı kavramlardır;
burada yalnızca ANLAMSAL SENARYO sayılır.

Mühürlü H3-03 kümesi (``benchmarks/reference_cases``) AÇILMAZ; sayısı belgelerden (H3-06 methodology.md: 18 test +
20 geliştirme) alınır ve kimlikleri bilinmediğinden tekilleştirmeye katılmaz.

Kullanım: python experiments/scenario_inventory/inventory.py > experiments/scenario_inventory/inventory.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROLE = {"anonim": "anonymous", "anonymous": "anonymous", "kullanici": "user", "user": "user", "sahip": "owner",
        "owner": "owner", "yonetici": "admin", "admin": "admin", "personel": "admin"}


def norm_path(p: str) -> str:
    return re.sub(r"/\d+/", "/{id}/", (p or "").rstrip("/") + "/")


def from_access_rules(family: str, path: Path, source: str):
    for r in json.loads(path.read_text(encoding="utf-8")):
        if r.get("category") != "ACCESS_RULE":
            continue
        s = r["specification"]
        for role, status in (s.get("expected_status_by_role") or {}).items():
            yield {"source": source, "family": family, "id": f"{r['requirement_code']}-{ROLE.get(role, role)}",
                   "method": s["method"].upper(), "endpoint": norm_path(s["endpoint"]),
                   "role": ROLE.get(role, role), "status": status, "body": bool(s.get("request_body")),
                   "body_key": json.dumps(s.get("request_body"), sort_keys=True, ensure_ascii=False)
                   if s.get("request_body") else ""}


def from_ground_truth(family: str, scen_path: Path, gt_path: Path, source: str):
    scen = {s["id"]: s for s in json.loads(scen_path.read_text(encoding="utf-8"))["scenarios"]}
    for g in json.loads(gt_path.read_text(encoding="utf-8"))["records"]:
        s = scen.get(g["scenario_id"], {})
        exp = g.get("expected_result") or {}
        yield {"source": source, "family": family, "id": g["scenario_id"],
               "method": (s.get("http_method") or g.get("http_method") or "").upper(),
               "endpoint": norm_path(s.get("endpoint") or ""),
               "role": ROLE.get(s.get("user_role") or g.get("user_role") or "", s.get("user_role") or "?"),
               "status": exp.get("secure_status", s.get("expected_http_status")),
               "body": bool(s.get("request_input")),
               "body_key": json.dumps(s.get("request_input"), sort_keys=True, ensure_ascii=False)
               if s.get("request_input") else "", "known_flaw": bool(g.get("is_known_flaw"))}


def collect():
    items = []
    h703 = ROOT / "experiments/h7_03_surprise_inputs/references"
    for f in sorted(h703.glob("*.json")):
        items += from_access_rules(f"h703:{f.stem}", f, "H7-03")
    for f in sorted((ROOT / "backend/core/tests/ast_projects/references").glob("*.json")):
        items += from_access_rules(f"h606:{f.stem}", f, "H6-06/H6-07")
    items += from_access_rules("demo:magaza", ROOT / "docs/demo/h7-05/demo-verileri/referans-gereksinimler.json", "H5-06/H7-05 demo")
    items += from_access_rules("audit:rota_api", ROOT / "experiments/audit_llm_diag/references/rota_api.json", "Denetim teşhisi")
    for f in sorted((ROOT / "experiments/phase2_dev_corpus/references").glob("*.json")):
        items += from_access_rules(f"phase2:{f.stem}", f, "Faz II geliştirme")
    # PyGoat geliştirme modülleri (experiments/pygoat_eval/split.json); nihai kümeye ayrılan modüller burada YOK.
    items += from_access_rules("pygoat:dev", ROOT / "experiments/pygoat_eval/references/pygoat_dev.json",
                               "PyGoat geliştirme")
    for layer, fam, src in (("experiments/h5_05_hybrid_experiment/layer_b", "h505:layer_b", "H5-05"),
                            ("experiments/h6_final_scenario_expansion/layer_c", "h3:sample_app_layer_c", "H6 Katman C")):
        d = ROOT / layer
        try:
            items += from_ground_truth(fam, d / "scenarios.json", d / "ground_truth.json", src)
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            items.append({"source": src, "error": f"okunamadı: {exc}"})
    return items


def main() -> None:
    items = [i for i in collect() if "error" not in i]
    errors = [i for i in collect() if "error" in i]
    seen, unique, dup = {}, [], []
    for i in items:
        key = (i["family"], i["method"], i["endpoint"], i["role"], i["status"], i["body_key"])
        if key in seen:
            dup.append({"id": i["id"], "duplicate_of": seen[key]})
        else:
            seen[key] = i["id"]
            unique.append(i)
    out = {
        "definition": "anlamsal senaryo = (aile, metot, normalize uç nokta, rol, beklenen durum, kanonik gövde)",
        "sealed_h3_03_not_opened": {"documented_count": 38, "note": "18 test + 20 geliştirme; tekilleştirmeye katılmadı"},
        "total_rows": len(items), "unique": len(unique), "duplicates": len(dup),
        "families": len({i["family"] for i in unique}),
        "by_source": dict(Counter(i["source"] for i in unique)),
        "by_family": dict(Counter(i["family"] for i in unique)),
        "by_method": dict(Counter(i["method"] for i in unique)),
        "by_role": dict(Counter(i["role"] for i in unique)),
        "with_request_body": sum(1 for i in unique if i["body"]),
        "positive_2xx": sum(1 for i in unique if isinstance(i["status"], int) and i["status"] < 300),
        "errors": errors, "duplicate_rows": dup,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()

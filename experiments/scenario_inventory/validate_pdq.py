"""PDQ-D2 — senaryo envanterinin bağımsız doğrulaması (Reyyan'ın ``inventory.py``'si değiştirilmez, yeniden kullanılır).

Kullanım (depo kökünden):
  python experiments/scenario_inventory/validate_pdq.py [--diag <kök>] > experiments/scenario_inventory/validation_pdq.json

``inventory.py``'ye göre farklar (her biri ayrı raporlanır, sayılar şişirilmez):
1. **Eksik aileler:** #118 ile eklenen geliştirme korpusu (``kurs_api``, ``siparis_api``) envantere girmemişti.
2. **Gövde:** erişim kuralı satırlarında ``body`` her zaman ``False`` yazılıyordu; F-009'daki ``request_body``
   okunur (aynı metot/yol/rol, farklı gövde = farklı senaryo).
3. **Aileler arası yeniden adlandırma:** ad içermeyen davranış imzası (metot, yol BİÇİMİ, rol, durum, gövde) ile
   bir ailenin imza kümesi başka bir ailenin alt kümesiyse aile "yeniden adlandırma/varyant" işaretlenir ve ayrı
   aile sayılmaz (senaryoları da ayrı sayılmaz). Yalnızca ad/değer farkı olan satırlar böylece ayıklanır.
4. **Üretilebilir / doğrulanabilir / yürütülebilir:** yalnızca ölçüm verisi olan geliştirme aileleri için (tanı
   çıktıları); diğer ailelerde ``None`` (ölçülmedi). Senaryo ≠ senaryo-yöntem çifti ≠ aday ≠ yürütülen test.
Mühürlü H3-03 kümesi açılmaz; gelecekteki nihai küme oluşturulmaz.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import inventory as base  # noqa: E402  (Reyyan'ın toplayıcısı)

ROOT = base.ROOT
DEV_CORPUS = ROOT / "experiments/phase2_dev_corpus/references"
#: Tanı çıktısındaki proje adı → envanter ailesi (ölçülmüş geliştirme aileleri).
DEV_FAMILIES = {"destek_api": "h703:destek_api", "ekipman_api": "h703:ekipman_api", "rota_api": "audit:rota_api",
                "kurs_api": "dev:kurs_api", "siparis_api": "dev:siparis_api"}


def access_rules_with_body(family: str, path: Path, source: str):
    """``inventory.from_access_rules`` ile aynı; ek olarak F-009 ``request_body`` gövde sınıfını taşır."""
    for r in json.loads(path.read_text(encoding="utf-8")):
        if r.get("category") != "ACCESS_RULE":
            continue
        s = r["specification"]
        body = s.get("request_body")
        for role, status in (s.get("expected_status_by_role") or {}).items():
            yield {"source": source, "family": family, "id": f"{r['requirement_code']}-{base.ROLE.get(role, role)}",
                   "requirement_code": r["requirement_code"], "method": s["method"].upper(),
                   "endpoint": base.norm_path(s["endpoint"]), "role": base.ROLE.get(role, role), "status": status,
                   "body": body_class(body)}


def body_class(body) -> str:
    if body is None:
        return "yok"
    if body == {}:
        return "bos"
    return "dolu:" + ",".join(sorted(body)) if isinstance(body, dict) else "diger"


def collect() -> list[dict]:
    items = []
    for i in base.collect():
        if "error" in i:
            items.append(i)
            continue
        i = dict(i)
        i["body"] = "dolu" if i["body"] else "yok"
        items.append(i)
    # 2. Erişim kuralı ailelerini gövde bilgisiyle yeniden oku (aynı kaynaklar, aynı kimlikler)
    by_family = defaultdict(list)
    for i in items:
        by_family[i.get("family")].append(i)
    rebuilt = []
    sources = {f"h703:{f.stem}": (f, "H7-03") for f in (ROOT / "experiments/h7_03_surprise_inputs/references").glob("*.json")}
    sources |= {f"h606:{f.stem}": (f, "H6-06/H6-07")
                for f in (ROOT / "backend/core/tests/ast_projects/references").glob("*.json")}
    sources["demo:magaza"] = (ROOT / "docs/demo/h7-05/demo-verileri/referans-gereksinimler.json", "H5-06/H7-05 demo")
    sources["audit:rota_api"] = (ROOT / "experiments/audit_llm_diag/references/rota_api.json", "Denetim teşhisi")
    for fam, rows in by_family.items():
        if fam in sources:
            rebuilt += list(access_rules_with_body(fam, *sources[fam]))
        else:
            rebuilt += rows
    # 1. Eksik geliştirme korpusu aileleri
    for f in sorted(DEV_CORPUS.glob("*.json")):
        rebuilt += list(access_rules_with_body(f"dev:{f.stem}", f, "PDQ/#118 geliştirme korpusu"))
    return rebuilt


def shape(endpoint: str) -> str:
    """Yol biçimi: sabit bölümler ``S``, parametreler ``{id}`` (ad farkı imzayı değiştirmez)."""
    return "/" + "/".join("{id}" if seg == "{id}" else "S" for seg in endpoint.strip("/").split("/") if seg) + "/"


def signature(i: dict) -> tuple:
    return (i["method"], shape(i["endpoint"]), i["role"], i["status"], i["body"].split(":")[0])


def measured(diag_root: Path | None) -> dict[tuple[str, str], dict]:
    """(aile, senaryo kimliği) → ölçülen üretilebilir/doğrulanabilir/yürütülebilir (RB ve LLM ayrı)."""
    out: dict[tuple[str, str], dict] = defaultdict(lambda: {"rb": None, "llm": None})
    if not diag_root:
        return out
    for label, rel in (("rb", "ollama_qwen2.5-coder_7b/rule-based/r1"), ("llm", "ollama_qwen2.5-coder_7b/direct-v6/r1")):
        path = diag_root / rel / "diagnostic.json"
        if not path.exists():
            continue
        for run in json.loads(path.read_text(encoding="utf-8"))["runs"]:
            fam = DEV_FAMILIES.get(run["project"])
            skipped = {s["scenario_id"] for s in run.get("skipped", [])}
            for t in run["tests"]:
                ex = t.get("execution") or {}
                out[(fam, t["scenario"])][label] = {
                    "uretilebilir": True, "dogrulanabilir": t.get("db_validation") == "VALID",
                    "yurutulebilir": ex.get("status") in ("PASS", "FAIL"), "sonuc": ex.get("status")}
            for sid in skipped:
                out[(fam, sid)][label] = {"uretilebilir": False, "dogru_atlama_adayi": True}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--diag", help="pdq-out-matrix/diag kökü (ölçülmüş sütunlar için)")
    args = ap.parse_args()
    items = [i for i in collect() if "error" not in i]
    errors = [i for i in collect() if "error" in i]
    # Aile içi tekilleştirme (inventory.py ile aynı anahtar; gövde sınıfı artık gerçek)
    seen, unique, dup = {}, [], []
    for i in items:
        key = (i["family"], i["method"], i["endpoint"], i["role"], i["status"], i["body"])
        if key in seen:
            dup.append({"id": i["id"], "family": i["family"], "duplicate_of": seen[key]})
        else:
            seen[key] = i["id"]
            unique.append(i)
    # Aileler arası yeniden adlandırma: imza kümesi başka bir ailenin alt kümesi mi?
    fam_sigs = defaultdict(set)
    for i in unique:
        fam_sigs[i["family"]].add(signature(i))
    renamed = {}
    for a, sa in sorted(fam_sigs.items(), key=lambda kv: (len(kv[1]), kv[0])):
        for b, sb in fam_sigs.items():
            if a != b and b not in renamed and sa <= sb and (len(sa) < len(sb) or a > b):
                renamed[a] = b
                break
    kept = [i for i in unique if i["family"] not in renamed]
    meas = measured(Path(args.diag) if args.diag else None)
    dev_rows = []
    for i in kept:
        m = meas.get((i["family"], i["id"].upper()))  # tanı kimliği: <kod>-<ROL> (ör. DST-02-USER)
        if i["family"] in DEV_FAMILIES.values():
            dev_rows.append({"family": i["family"], "id": i["id"], "rb": (m or {}).get("rb"), "llm": (m or {}).get("llm")})
    out = {
        "definition": "anlamsal senaryo = (aile, metot, normalize uç nokta, rol, beklenen durum, gövde sınıfı); "
                      "aile, imza kümesi başka bir ailenin alt kümesi değilse ayrı sayılır",
        "base_inventory": {"unique": 190, "families": 13, "note": "inventory.json (Reyyan, #118)"},
        "total_rows": len(items), "unique_within_family": len(unique), "within_family_duplicates": len(dup),
        "renamed_or_variant_families": renamed,
        "unique_after_family_check": len(kept), "families": len({i["family"] for i in kept}),
        "by_family": dict(sorted(Counter(i["family"] for i in kept).items())),
        "by_method": dict(Counter(i["method"] for i in kept)), "by_role": dict(Counter(i["role"] for i in kept)),
        "by_body": dict(Counter(i["body"].split(":")[0] for i in kept)),
        "positive_2xx": sum(1 for i in kept if isinstance(i["status"], int) and i["status"] < 300),
        "behaviour_signatures": len({signature(i) for i in kept}),
        "measured_dev_scenarios": {
            "count": len(dev_rows),
            "rb_uretilen": sum(1 for r in dev_rows if (r["rb"] or {}).get("uretilebilir")),
            "rb_yurutulen": sum(1 for r in dev_rows if (r["rb"] or {}).get("yurutulebilir")),
            "llm_uretilen": sum(1 for r in dev_rows if (r["llm"] or {}).get("uretilebilir")),
            "llm_dogrulanan": sum(1 for r in dev_rows if (r["llm"] or {}).get("dogrulanabilir")),
            "llm_yurutulen": sum(1 for r in dev_rows if (r["llm"] or {}).get("yurutulebilir")),
            "olculmedi": sum(1 for r in dev_rows if r["rb"] is None and r["llm"] is None),
        },
        "errors": errors, "duplicate_rows": dup,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()

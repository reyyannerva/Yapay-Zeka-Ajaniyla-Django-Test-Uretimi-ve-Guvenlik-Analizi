"""PDQ-MUTATION — mutasyon koşusunda kullanılacak üretilmiş testleri tanı çıktılarından toplar ve dondurur.

Kullanım (depo kökünden):
  python experiments/pdq_mutation/collect_tests.py --out experiments/pdq_mutation/frozen_tests.json \
      kural_tabanli=<diagnostic.json> saf_dogrudan_llm=<diagnostic.json> ...

Yalnızca ürün akışında **yürütülmüş** (doğrulamadan geçmiş) testler alınır; ürünün yürütmediği aday, mutasyonda da
koşulmaz. Hibritte her testin motoru (LLM / RULE_BASED) korunur: LLM'in kural tabanlıya EK katkısı ayrı sayılır.
Kaynak kod değiştirilmez; her testin SHA-256'sı ve manifestonun özeti yazılır.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def collect(label: str, path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for run in data["runs"]:
        project = run["project"]
        for t in run["tests"]:
            if not t.get("execution") or not t.get("source_code"):
                continue  # ürün yürütmedi (geçersiz/uyumsuz aday): mutasyonda da yok
            out.append({"method": label, "project": project, "scenario": t["scenario"], "test_name": t["test_name"],
                        "engine": t["engine"], "source_code": t["source_code"], "source_sha256": sha(t["source_code"]),
                        "product_status": t["execution"]["status"]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("sources", nargs="+", help="etiket=diagnostic.json")
    args = ap.parse_args()
    tests, origin = [], {}
    for item in args.sources:
        label, _, path = item.partition("=")
        p = Path(path)
        tests += collect(label, p)
        origin[label] = {"diagnostic": p.as_posix().split("pdq-out")[-1], "diagnostic_sha256": sha(p.read_text(encoding="utf-8"))}
    body = {"version": "pdq_mutation_tests_v1", "origin": origin, "count": len(tests), "tests": tests}
    body["manifest_sha256"] = sha(json.dumps(tests, ensure_ascii=False, sort_keys=True))
    Path(args.out).write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    counts: dict[str, int] = {}
    for t in tests:
        counts[t["method"]] = counts.get(t["method"], 0) + 1
    print(json.dumps({"count": len(tests), "by_method": counts, "manifest_sha256": body["manifest_sha256"]}))


if __name__ == "__main__":
    main()

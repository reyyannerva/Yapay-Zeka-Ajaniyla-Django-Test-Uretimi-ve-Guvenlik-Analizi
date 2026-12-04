"""Teşhis çıktılarının özeti ve öncesi/sonrası karşılaştırması.

Kullanım: python experiments/audit_llm_diag/compare.py once.json [sonra.json]

Tanımlar (öneri formu): ilk geçiş çalıştırılabilirlik = düzeltme olmadan PASS veya FAIL (anlamlı sonuç) veren test /
toplam üretilen test. "doğru sonuç" yalnızca H7-03 eşleştirilmiş 34 vaka için, dondurulmuş beklentiyle hesaplanır
(beklenen atlama vakaları dahil).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAIRED = ROOT / "docs/integration/h7-05/evidence/h703-post/method_comparison.csv"


def expected() -> dict[str, str]:
    return {r["scenario"]: r["expected"] for r in csv.DictReader(open(PAIRED, encoding="utf-8"))}


def load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def rows(data: dict):
    for run in data["runs"]:
        for t in run["tests"]:
            yield run["project"], run["method"], t


def category(t: dict) -> str:
    ex = t["execution"]
    if ex:
        return ex["status"]
    return f"NOT_EXECUTED:{t['db_validation']}"


def summarize(data: dict, method: str | None = None) -> dict:
    method = method or data["runs"][0]["method"]
    items = [(p, t) for p, m, t in rows(data) if m == method]
    meaningful = [t for _p, t in items if t["execution"] and t["execution"]["status"] in ("PASS", "FAIL")
                  and t["repair_count"] == 0]
    c = Counter(category(t) for _p, t in items)
    nrm = sum(1 for _p, t in items if t["execution"]
              and "NoReverseMatch" in (t["execution"]["error_summary"] + t["execution"]["output_excerpt"]))
    llm = [t["llm"] for _p, t in items if t.get("llm")]
    exp, got = expected(), {t["scenario"]: category(t) for p, t in items if p != "rota_api"}
    skipped = {e["scenario_id"] for run in data["runs"] if run["method"] == method for e in run["skipped"]}
    executed_correct = sum(1 for sid, e in exp.items() if not e.startswith("ATLA") and got.get(sid) == e)
    skip_correct = sum(1 for sid, e in exp.items() if e.startswith("ATLA") and sid in skipped)
    correct = executed_correct + skip_correct
    engines = Counter(t["engine"] for _p, t in items)
    return {"variant": data.get("variant"), "method": method, "engines": dict(engines), "generated": len(items), "outcomes": dict(sorted(c.items())), "no_reverse_match": nrm,
            "first_pass_executable": f"{len(meaningful)}/{len(items)}",
            "paired34_correct": f"{correct}/{len(exp)}",
            "paired34_executed_correct": f"{executed_correct}/{sum(1 for e in exp.values() if not e.startswith('ATLA'))}",
            "paired34_correct_skips": f"{skip_correct}/{sum(1 for e in exp.values() if e.startswith('ATLA'))}",
            "completion_tokens": sum(x.get("completion_tokens") or 0 for x in llm),
            "prompt_tokens": sum(x.get("prompt_tokens") or 0 for x in llm),
            "latency_s": round(sum(x.get("latency_ms") or 0 for x in llm) / 1000, 1)}


def main(argv: list[str]) -> None:
    before = load(argv[1])
    out = {"before": {"commit": before["commit"], **summarize(before)}}
    if len(argv) > 2:
        after = load(argv[2])
        out["after"] = {"commit": after["commit"], **summarize(after)}
        b = {(p, t["scenario"]): category(t) for p, m, t in rows(before)}
        a = {(p, t["scenario"]): category(t) for p, m, t in rows(after)}
        out["changed"] = [f"{p}:{s} {b.get((p, s))} -> {a.get((p, s))}" for p, s in sorted(set(a) | set(b))
                          if a.get((p, s)) != b.get((p, s))]
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv)

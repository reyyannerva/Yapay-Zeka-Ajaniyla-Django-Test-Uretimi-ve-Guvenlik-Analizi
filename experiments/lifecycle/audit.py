"""Aday yaşam döngüsü ve senaryo doğruluğu denetimi (GELİŞTİRME verisi; experiments/lifecycle/oracle.json).

Payda: koşudaki TÜM planlı senaryolar (üretilen + ürünün atladığı). Başarısız üretim denemeleri paydadan
çıkarılmaz; fallback testi LLM çıktısı sayılmaz; iskelete yerleştirilen (scaffold) aday ayrı sayılır.

Tanımlar (test başına):
* first_pass_executable: onarımsız (repair_count=0) yürütülüp PASS/FAIL veren aday (ERROR/TIMEOUT yürütülebilir değil).
* post_repair_executable: en fazla bir teknik onarımdan sonra PASS/FAIL.
* correct: yürütülen testin sonucu kahinle tutarlı ve test beklenen durumu gerçekten doğruluyor:
  - kahin beklenen = gözlenen → test PASS ve kodda ``status_code == <beklenen>`` (ya da eşdeğeri) var;
  - kahin sapma gösteriyor → test FAIL (sapmayı yakaladı).
  PASS olup beklenen durumu doğrulamayan test "trivial" olarak YANLIŞ sayılır.
* legit_vulnerability_fail: doğru FAIL ve kahin, ret beklenirken erişim (2xx) gösteriyor.

Kullanım: python experiments/lifecycle/audit.py <diagnostic.json> [...]
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROLE = {"anonim": "ANONYMOUS", "kullanici": "USER", "sahip": "OWNER", "yonetici": "ADMIN"}
ORACLE = json.loads((Path(__file__).resolve().parent / "oracle.json").read_text(encoding="utf-8"))
_ASSERT_RX = re.compile(r"status_code\s*(?:==|in)\s*(?:\(?\s*(\d{3})|status\.HTTP_(\d{3}))|(\d{3})\s*==\s*\w*\.?status_code"
                        r"|assert_status\([^)]*?(\d{3})|HTTPStatus\.\w+")


def asserts_expected(code: str, expected: int) -> bool:
    for m in _ASSERT_RX.finditer(code or ""):
        nums = [g for g in m.groups() if g]
        if any(int(n) == expected for n in nums):
            return True
    # H3-04 kural tabanlı destek modülü: assert_status(response, <beklenen>, ...) / expected=<beklenen>
    return bool(re.search(rf"(?:expected(?:_status)?\s*=\s*|assert_status\(\s*\w+\s*,\s*){expected}\b", code or ""))


def rendered(t: dict) -> bool:
    raw = ((t.get("llm") or {}).get("raw_response")) or ""
    return t["engine"] == "LLM" and "def test_" not in raw and "def test_" in (t.get("source_code") or "")


def audit(d: dict) -> dict:
    c = Counter()
    wrong = []
    for run in d["runs"]:
        oracle = ORACLE[run["project"]]["scenarios"]
        # Payda referanstan gelir (üretilenden değil): referanstaki her rol senaryosu.
        ref_ids = [f"{r['requirement_code']}-{ROLE.get(k, k.upper())}" for r in run.get("reference") or []
                   if r.get("category") == "ACCESS_RULE" for k in r["specification"]["expected_status_by_role"]]
        got = {t["scenario"] for t in run["tests"]}
        skipped = {s.get("scenario_id") for s in run.get("skipped") or []}
        if not ref_ids:  # eski harness çıktısı referansı taşımıyor: payda üretilen + atlanan (işaretlenir)
            ref_ids = sorted(got | skipped)
            c["denominator_from_generated"] += 1
        c["planned_scenarios"] += len(ref_ids)
        c["product_skipped"] += len(skipped)
        missing = [i for i in ref_ids if i not in got and i not in skipped]
        c["not_generated_untraced"] += len(missing)
        for i in missing:
            wrong.append({"scenario": i, "status": None, "reason": "planlandı ama aday üretilmedi (iz yok)"})
        c["model_calls"] += run.get("llm_calls") or 0
        for t in run["tests"]:
            v = t.get("validation") or {}
            ex = t.get("execution") or {}
            st = ex.get("status")
            o = oracle.get(t["scenario"], {})
            llm = t["engine"] == "LLM"
            c["generated_llm" if llm else "generated_rule_based"] += 1
            if llm and d.get("variant", "").find("rule") < 0 and run["method"] != "RULE_BASED":
                pass
            if t["engine"] == "RULE_BASED" and run["method"] != "RULE_BASED":
                c["fallback_rule_based"] += 1
            if rendered(t):
                c["scaffold_rendered"] += 1
            if v.get("first_pass_outcome") == "VALID":
                c["first_pass_valid"] += 1
            if (t.get("repair_count") or 0) > 0:
                c["repaired"] += 1
            if t.get("db_validation") != "VALID":
                c[f"rejected_{t.get('db_validation')}"] += 1
            if st in ("PASS", "FAIL"):
                c["post_repair_executable"] += 1
                if not (t.get("repair_count") or 0):
                    c["first_pass_executable"] += 1
                if llm:
                    c["llm_executable"] += 1
            elif st in ("ERROR", "TIMEOUT"):
                c["technical_error"] += 1
            elif st is None:
                c["not_executed"] += 1
            if st not in ("PASS", "FAIL") or o.get("observed") is None:
                continue
            exp, obs = o["expected"], o["observed"]
            if exp == obs:
                ok = st == "PASS" and asserts_expected(t.get("source_code") or "", exp)
                reason = "PASS ama beklenen durum doğrulanmıyor" if st == "PASS" and not ok else \
                    ("uygulama beklendiği gibi ama test FAIL" if st == "FAIL" else "")
            else:
                ok = st == "FAIL"
                reason = "" if ok else "uygulama sapıyor ama test PASS"
                if ok and exp in (401, 403, 404) and isinstance(obs, int) and 200 <= obs < 300:
                    c["legit_vulnerability_fail"] += 1
            c["correct" if ok else "incorrect"] += 1
            if ok and llm:
                c["correct_llm"] += 1
            if not ok:
                wrong.append({"scenario": t["scenario"], "status": st, "expected": exp, "oracle": obs,
                              "reason": reason})
    n = c["planned_scenarios"]
    rate = (lambda k: round(c[k] / n, 4) if n else None)
    return {"variant": d.get("variant"), "model": d.get("model"), "commit": (d.get("commit") or "")[:7],
            "counts": dict(c), "first_pass_executability": rate("first_pass_executable"),
            "post_repair_executability": rate("post_repair_executable"),
            "scenario_correctness": rate("correct"),
            "llm_scenario_correctness": rate("correct_llm"), "incorrect": wrong}


if __name__ == "__main__":
    rows = [audit(json.loads(Path(p).read_text(encoding="utf-8"))) for p in sys.argv[1:]]
    print(json.dumps(rows, ensure_ascii=False, indent=1))

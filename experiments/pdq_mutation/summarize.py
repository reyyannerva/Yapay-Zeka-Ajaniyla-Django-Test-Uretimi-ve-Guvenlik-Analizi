"""PDQ-MUTATION — ``mutation_results.json`` özeti: yöntem başına skor, işleç dağılımı, LLM'in ek katkısı.

Kullanım: python experiments/pdq_mutation/summarize.py <mutation_results.json> [--md <çıktı.md>]

Skorlar (paydaya yalnızca geçerli mutantlar ve yöntemin o projede temel koşuda PASS olan testi olduğu mutantlar girer):
* ``alt_sinir``  = öldürülen / değerlendirilen (incelemesiz; eşdeğer adaylar ve belirsizler öldürülmemiş sayılır)
* ``ust_sinir``  = öldürülen / (değerlendirilen − eşdeğer aday) (eşdeğer adayların gerçekten eşdeğer çıktığı varsayımı)
Belirsiz (AMBIGUOUS/TIMEOUT) mutantlar her iki sınırda öldürülmemiş sayılır ve ayrıca listelenir. İnsan incelemesi
yapılmadan eşdeğerlik iddia edilmez.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

RB = "kural_tabanli"


def summarize(data: dict) -> dict:
    mutants = data["mutants"]
    valid = [m for m in mutants if not m["invalid"]]
    methods = sorted({k for m in valid for k in m["methods"]})
    per_method = {}
    for meth in methods:
        st = Counter(m["methods"][meth]["status"] for m in valid if meth in m["methods"])
        evaluated = sum(v for k, v in st.items() if k != "NO_ELIGIBLE")
        killed = st.get("KILLED", 0)
        equiv = sum(1 for m in valid if m.get("review") == "EQUIVALENT_CANDIDATE"
                    and m["methods"].get(meth, {}).get("status") not in (None, "NO_ELIGIBLE"))
        per_method[meth] = {
            "degerlendirilen": evaluated, "olduruldu": killed, "hayatta": st.get("SURVIVED", 0),
            "belirsiz": st.get("AMBIGUOUS", 0), "zaman_asimi": st.get("TIMEOUT", 0), "uygun_test_yok": st.get("NO_ELIGIBLE", 0),
            "alt_sinir": round(killed / evaluated, 3) if evaluated else None,
            "ust_sinir": round(killed / (evaluated - equiv), 3) if evaluated - equiv > 0 else None,
        }
    by_op = defaultdict(lambda: Counter())
    for m in mutants:
        key = "INVALID" if m["invalid"] else ("KILLED_ANY" if m.get("review") is None else m["review"])
        by_op[m["operator"]][key] += 1
    # LLM'in kural tabanlıya EK katkısı: RB'nin öldürmediği ama yöntemin öldürdüğü mutantlar
    extra = {}
    for meth in methods:
        if meth == RB:
            continue
        ids = [m["id"] for m in valid if m["methods"].get(meth, {}).get("status") == "KILLED"
               and m["methods"].get(RB, {}).get("status") != "KILLED"]
        extra[meth] = ids
    # Hibritte yalnızca LLM motorlu testlerin öldürdüğü mutantlar (ikame RB testleri hariç)
    hybrid_llm = {}
    for meth in methods:
        if not meth.startswith("hibrit"):
            continue
        hybrid_llm[meth] = sorted({m["id"] for m in valid if m["methods"].get(meth, {}).get("status") == "KILLED"
                                   and any(e.get("engine") == "LLM" for e in m["methods"][meth]["evidence"])
                                   and m["methods"].get(RB, {}).get("status") != "KILLED"})
    return {
        "envanter_sha256": data["inventory_sha256"], "test_manifest_sha256": data["manifest_sha256"],
        "toplam_mutant": len(mutants), "gecersiz": len(mutants) - len(valid),
        "gecersiz_ayrinti": [{"id": m["id"], "neden": m["invalid"]} for m in mutants if m["invalid"]],
        "en_az_bir_yontemce_oldurulen": sum(1 for m in valid if m.get("review") is None),
        "esdeger_aday_inceleme_bekliyor": [m["id"] for m in valid if m.get("review") == "EQUIVALENT_CANDIDATE"],
        "belirsiz_inceleme_bekliyor": [m["id"] for m in valid if m.get("review") == "AMBIGUOUS"],
        "yontemler": per_method, "isleclere_gore": {k: dict(v) for k, v in sorted(by_op.items())},
        "rb_disi_ek_oldurulen": extra, "hibritte_yalnizca_llm_testinin_ek_oldurdugu": hybrid_llm,
    }


def markdown(s: dict) -> str:
    rows = ["| Yöntem | Değerlendirilen | Öldürülen | Hayatta | Belirsiz | Alt sınır | Üst sınır | RB dışı ek |",
            "|---|---|---|---|---|---|---|---|"]
    for meth, v in s["yontemler"].items():
        ek = len(s["rb_disi_ek_oldurulen"].get(meth, [])) if meth != RB else "—"
        rows.append(f"| {meth} | {v['degerlendirilen']} | {v['olduruldu']} | {v['hayatta']} | {v['belirsiz']} | "
                    f"{v['alt_sinir']} | {v['ust_sinir']} | {ek} |")
    ops = ["| İşleç | " + " | ".join(["KILLED_ANY", "EQUIVALENT_CANDIDATE", "AMBIGUOUS", "INVALID"]) + " |",
           "|---|---|---|---|---|"]
    for op, c in s["isleclere_gore"].items():
        ops.append(f"| {op} | " + " | ".join(str(c.get(k, 0)) for k in
                                             ["KILLED_ANY", "EQUIVALENT_CANDIDATE", "AMBIGUOUS", "INVALID"]) + " |")
    return "\n".join(rows) + "\n\n" + "\n".join(ops) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--md")
    args = ap.parse_args()
    s = summarize(json.loads(Path(args.results).read_text(encoding="utf-8")))
    print(json.dumps(s, ensure_ascii=False, indent=1))
    if args.md:
        Path(args.md).write_text(markdown(s), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

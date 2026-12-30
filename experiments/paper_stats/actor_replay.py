"""K-2 (H10-02): kayıtlı test kodlarında aktör uyumunu güncel doğrulayıcıyla yeniden hesaplar.

``reference_alignment.actor_match`` alanı ``007df4e`` (2026-12-16) ile eklendi; geliştirme koşuları (ör. 49752394942,
``d8c9f83``) bu alanı taşımaz. Kayıtlı ``source_code`` statik olarak, ürünün kendi denetimiyle
(``check_reference_alignment``, ``actor_check_blocking=False``) yeniden değerlendirilir. Test yeniden üretilmez veya
çalıştırılmaz; ürün davranışı değişmez (karar: aktör denetimi uyarı olarak kalır).

Metrikler (payda: planlı senaryolar = üretilen testler + gerekçeli atlananlar):

* ``first_pass_valid``: ilk geçişte VALID (ham ilk geçiş çalıştırılabilirliği).
* ``first_pass_valid_actor_correct``: VALID ve aktörü yanlış OLMAYAN (``actor_match`` False değil). Karar
  verilemeyen (``None``) testler bu sayıya girer; ayrıca ``actor_undecidable`` olarak raporlanır.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agent.test_generation.validation.reference import check_reference_alignment  # noqa: E402

CANONICAL = {"ANONYMOUS": "anonymous", "USER": "user", "OWNER": "owner", "ADMIN": "admin"}
LABELS = {"anonim": "anonymous", "anonymous": "anonymous", "kullanici": "user", "user": "user",
          "sahip": "owner", "owner": "owner", "yonetici": "admin", "admin": "admin", "staff": "admin"}


def _rule(reference: list[dict], code: str) -> dict | None:
    return next((r for r in reference if r.get("category") == "ACCESS_RULE" and r.get("requirement_code") == code),
                None)


def replay_actor_match(test: dict, reference: list[dict]) -> bool | None:
    """Testin aktör uyumu: True / False / None (kural bulunamadı veya doğrulayıcı karar veremedi)."""
    code, _, role_key = test["scenario"].rpartition("-")
    role = CANONICAL.get(role_key)
    rule = _rule(reference, code)
    if role is None or rule is None:
        return None
    spec = rule["specification"]
    status = next((v for k, v in spec["expected_status_by_role"].items() if LABELS.get(str(k).lower()) == role),
                  None)
    if not isinstance(status, int):
        return None
    per_test = {"requirement_code": test["scenario"], "category": "ACCESS_RULE",
                "specification": {"endpoint": spec["endpoint"], "method": spec["method"],
                                  "expected_status_by_role": {role: status}}}
    alignment = check_reference_alignment(test["source_code"], per_test, focus_function=test.get("test_name"),
                                          actor_check_blocking=False)
    return None if alignment is None else alignment.actor_match


def first_pass_summary(runs: list[dict]) -> dict[str, int]:
    """Pay sayıları. Payda (planlı senaryo) buradan değil referanstan türetilir: ``dev_stats.planned_from_reference``
    — üretilen + atlanan toplamı, ürünün izini kaybettiği vakaları paydadan sessizce düşürürdü."""
    out = {"generated": 0, "first_pass_valid": 0, "actor_mismatch": 0, "actor_undecidable": 0,
           "first_pass_valid_actor_correct": 0}
    for run in runs:
        tests = run.get("tests") or []
        out["generated"] += len(tests)
        for t in tests:
            if (t.get("validation") or {}).get("first_pass_outcome") != "VALID":
                continue
            out["first_pass_valid"] += 1
            match = replay_actor_match(t, run.get("reference") or [])
            if match is False:
                out["actor_mismatch"] += 1
                continue
            if match is None:
                out["actor_undecidable"] += 1
            out["first_pass_valid_actor_correct"] += 1
    return out

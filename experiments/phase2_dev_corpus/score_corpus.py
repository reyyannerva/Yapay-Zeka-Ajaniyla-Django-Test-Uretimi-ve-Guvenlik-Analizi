"""Faz C geliştirme külliyatı: teşhis çıktısından senaryo düzeyinde güvenlik puanı (scenario_score_v1).

Güvenlik senaryosu: erişim reddi (401/403/404) bekleyen her rol senaryosu. Etiketler ``security_labels.json``
(geliştirme verisi). Tespit: AUTH_TEST kaynaklı VERIFIED bulgu (kanıt: yürütülen testte beklenen ret yerine 2xx).
Kullanım: python experiments/phase2_dev_corpus/score_corpus.py diagnostic.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agent.evaluation.scenario_scoring import Detection, LabeledScenario, score  # noqa: E402

ROLE = {"anonim": "ANONYMOUS", "kullanici": "USER", "sahip": "OWNER", "yonetici": "ADMIN"}
RULE_TO_TYPE = {"AUTHN_MISSING": "AUTHN_MISSING", "AUTHZ_OBJECT_ACCESS": "BOLA", "AUTHZ_FUNCTION_ACCESS": "BFLA"}


def labeled(reference: list[dict], vulnerable: dict) -> list[LabeledScenario]:
    out = []
    for r in reference:
        if r.get("category") != "ACCESS_RULE":
            continue
        s = r["specification"]
        for role, status in s["expected_status_by_role"].items():
            sid = f"{r['requirement_code']}-{ROLE.get(role, role.upper())}"
            if status not in (401, 403, 404):
                continue
            out.append(LabeledScenario(sid, s["endpoint"], s["method"], sid in vulnerable, status, vulnerable.get(sid)))
    return out


_STATUS_IN_SUMMARY = re.compile(r"observed=(\d{3})|status_code=(\d{3})")


def conclusive(test: dict, scenario: LabeledScenario | None) -> bool:
    """Senaryo yalnızca test, güvenli davranış hakkında kanıt ürettiyse denenmiş sayılır (TN/FN için şart).

    PASS: beklenen durum gözlendi. FAIL: yalnızca gözlenen durum, beklenen dışında bir **erişim** sonucunu
    gösteriyorsa kanıttır; ör. kimlik satırını atlayan testin 401'i, kullanıcı senaryosu için kanıt değildir
    (istek yanlış aktörle gönderildi). ERROR, yürütülmeyen ve kanıtsız FAIL ``not_attempted`` olur."""
    ex = test.get("execution") or {}
    if ex.get("status") == "PASS":
        return True
    if ex.get("status") != "FAIL" or scenario is None:
        return False
    m = _STATUS_IN_SUMMARY.search(ex.get("error_summary") or "")
    observed = ex.get("observed_status") or (int(m.group(1) or m.group(2)) if m else None)
    if observed is None:
        return False
    # Anonim olmayan senaryoda 401: istek kimliksiz gitti; davranış hakkında kanıt değil.
    return not (observed == 401 and not scenario.scenario_id.endswith("-ANONYMOUS"))


def main(path: str) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    vulnerable = json.loads((ROOT / "experiments/phase2_dev_corpus/security_labels.json").read_text(encoding="utf-8"))["vulnerable"]
    report = {}
    for run in data["runs"]:
        if run["project"] not in ("siparis_api", "kurs_api"):
            continue
        scen = labeled(run["reference"], vulnerable)
        spec = {s.scenario_id: s for s in scen}
        attempted = {t["scenario"] for t in run["tests"] if conclusive(t, spec.get(t["scenario"]))}
        dets = []
        for f in run["findings"]:
            if f["source"] != "AUTH_TEST":
                continue
            # Senaryo kimliği ve durum kodları bulgunun kanıt kayıtlarındadır (bir bulgu birden çok testi taşıyabilir).
            for ev in (f.get("details") or {}).get("evidence") or []:
                if ev.get("source") != "AUTH_TEST":
                    continue
                s = spec.get(ev.get("requirement_code"))
                if s is None:
                    continue
                dets.append(Detection(s.endpoint, s.method, RULE_TO_TYPE.get(f["rule_id"], f["rule_id"]),
                                      ev.get("expected_status"), "FAIL", ev.get("observed_status"),
                                      ev.get("classification") or f["classification"]))
        report[f"{run['project']}:{run['method']}"] = score(scen, dets, attempted).as_dict()
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])

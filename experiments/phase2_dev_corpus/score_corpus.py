"""Faz C geliştirme külliyatı: teşhis çıktısından senaryo düzeyinde güvenlik puanı (scenario_score_v2: tespit yalnızca
kendi rolünün senaryosuna bağlanır).

Güvenlik senaryosu: erişim reddi (401/403/404) bekleyen her rol senaryosu. Etiketler ``security_labels.json``
(geliştirme verisi). Tespit: AUTH_TEST kaynaklı VERIFIED bulgu (kanıt: yürütülen testte beklenen ret yerine 2xx).
Kullanım: python experiments/phase2_dev_corpus/score_corpus.py diagnostic.json
"""
from __future__ import annotations

import json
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
            out.append(LabeledScenario(sid, s["endpoint"], s["method"], sid in vulnerable, status, vulnerable.get(sid),
                                       actor=role))
    return out


def main(path: str) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    vulnerable = json.loads((ROOT / "experiments/phase2_dev_corpus/security_labels.json").read_text(encoding="utf-8"))["vulnerable"]
    report = {}
    for run in data["runs"]:
        if run["project"] not in ("siparis_api", "kurs_api"):
            continue
        scen = labeled(run["reference"], vulnerable)
        spec = {s.scenario_id: s for s in scen}
        attempted = {t["scenario"] for t in run["tests"] if t["execution"]}
        dets = []
        for f in run["findings"]:
            if f["source"] != "AUTH_TEST":
                continue
            req = (f.get("details") or {}).get("requirement_code")
            s = spec.get(req)
            if s is None:
                continue
            d = f.get("details") or {}
            dets.append(Detection(s.endpoint, s.method, RULE_TO_TYPE.get(f["rule_id"], f["rule_id"]),
                                  d.get("expected_status"), "FAIL", d.get("observed_status"), f["classification"],
                                  actor=s.actor))
        report[f"{run['project']}:{run['method']}"] = score(scen, dets, attempted).as_dict()
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])

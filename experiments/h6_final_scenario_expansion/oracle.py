"""Ground truth ↔ hedef uygulama bağımsız doğrulaması (kehanet) — Hafta 6 nihai denetimi.

H5-05 Katman B yöntemi: ground truth üretimden ÖNCE yazılır; ardından her senaryonun isteği kontrollü hedefte
(``benchmarks/drf_fixtures/sample_app``, değiştirilmeden) ayrı bir pytest sürecinde gerçekten gönderilir:

* kusursuz senaryoda gözlenen durum == ``secure_status`` olmalı;
* bilinen kusurda gözlenen durum == ``observed_flawed_status`` (≠ ``secure_status``) olmalı; içerik düzeyindeki
  kusurda (``deviation_kind=content``) gövdede başkasının taslağının bulunduğu ayrıca doğrulanır.

Bu doğrulama üreticiye girdi değildir; yalnızca etiketlerin gerçek olduğunu kanıtlar. Çıktı:
``layer_c/oracle_verification.json``. Hedef proje yalnızca bu kontrollü çalıştırıcıda çalıştırılır.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LAYER = HERE / "layer_c"
SAMPLE_APP = REPO / "benchmarks/drf_fixtures/sample_app"

CONFTEST = '''import json, os
import pytest
from rest_framework.test import APIClient

RESULTS = {}


@pytest.fixture
def seeded(db, django_db_blocker):
    from django.core.management import call_command
    with django_db_blocker.unblock():
        call_command("loaddata", "users", "articles", verbosity=0)


def pytest_sessionfinish(session):
    with open(os.environ["ORACLE_OUT"], "w", encoding="utf-8") as fh:
        json.dump(RESULTS, fh, ensure_ascii=False, indent=1)
'''

TEST = '''import json, os
import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from conftest import RESULTS

SCEN = json.loads(open(os.environ["ORACLE_SCENARIOS"], encoding="utf-8").read())["scenarios"]


@pytest.mark.parametrize("sc", SCEN, ids=[s["id"] for s in SCEN])
def test_oracle(sc, seeded):
    client = APIClient()
    user = (sc.get("fixture_ref") or {}).get("user")
    if user:
        client.force_authenticate(user=User.objects.get(username=user))
    call = getattr(client, sc["http_method"].lower())
    body = sc.get("request_input")
    resp = call(sc["endpoint"], body, format="json") if body is not None else call(sc["endpoint"], format="json")
    data = None
    try:
        data = resp.json()
    except Exception:
        pass
    me = User.objects.get(username=user).pk if user else None
    drafts = []
    if isinstance(data, list):
        from catalog.models import Article
        foreign = {a.title for a in Article.objects.filter(is_published=False).exclude(owner_id=me)}
        drafts = sorted(d.get("title") for d in data if isinstance(d, dict) and d.get("title") in foreign)
    RESULTS[sc["id"]] = {"observed_status": resp.status_code, "foreign_drafts_in_body": drafts}
'''


def run() -> dict:
    gt = {r["scenario_id"]: r for r in json.loads((LAYER / "ground_truth.json").read_text("utf-8"))["records"]}
    with tempfile.TemporaryDirectory(prefix="w6c_oracle_") as tmp:
        work = Path(tmp)
        (work / "conftest.py").write_text(CONFTEST, encoding="utf-8")
        (work / "test_oracle.py").write_text(TEST, encoding="utf-8")
        (work / "pytest.ini").write_text(
            f"[pytest]\nDJANGO_SETTINGS_MODULE = config.settings\npythonpath = {SAMPLE_APP.as_posix()} .\n"
            "python_files = test_oracle.py\n", encoding="utf-8")
        out = work / "out.json"
        env = {**__import__("os").environ, "ORACLE_OUT": str(out),
               "ORACLE_SCENARIOS": str(LAYER / "scenarios.json")}
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_oracle.py"],
                              cwd=work, env=env, capture_output=True, text=True, timeout=300)
        observed = json.loads(out.read_text("utf-8")) if out.exists() else {}
    rows, problems = [], []
    for sid, rec in gt.items():
        obs = observed.get(sid, {})
        secure = rec["expected_result"]["secure_status"]
        finding = rec.get("security_finding") or {}
        if rec["is_known_flaw"] and finding.get("deviation_kind") == "content":
            ok = obs.get("observed_status") == secure and bool(obs.get("foreign_drafts_in_body"))
            expected = f"{secure} + başkasının taslağı gövdede"
        elif rec["is_known_flaw"]:
            ok = obs.get("observed_status") == finding["observed_flawed_status"] != secure
            expected = f"kusurlu {finding['observed_flawed_status']} (güvenli {secure})"
        else:
            ok = obs.get("observed_status") == secure
            expected = str(secure)
        rows.append({"scenario_id": sid, "is_known_flaw": rec["is_known_flaw"], "expected": expected, **obs,
                     "verified": ok})
        if not ok:
            problems.append(sid)
    result = {"target_app": "benchmarks/drf_fixtures/sample_app (değiştirilmedi)",
              "method": "Ayrı pytest süreci, APIClient + force_authenticate, senaryo başına temiz fixture",
              "pytest_exit_code": proc.returncode, "verified": len(rows) - len(problems), "of": len(rows),
              "problems": problems, "rows": rows}
    (LAYER / "oracle_verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                                                   encoding="utf-8", newline="\n")
    return result


if __name__ == "__main__":
    r = run()
    print(f"kehanet: {r['verified']}/{r['of']} doğrulandı; pytest={r['pytest_exit_code']}; sorun={r['problems']}")
    sys.exit(0 if not r["problems"] else 1)

"""H7-03 / Issue #54 — kehanet (oracle) doğrulaması: veri kümesi kalite kontrolü.

MVP'yi DEĞİL, hedef fixture projelerinin kendisini sınar: her referans kuralı ve rol için hedef uygulama, bağımsız
referansta yazan durumu (kontrollü kusurlarda gizli etiketteki ``target_status``'u) gerçekten döndürüyor mu?
Böylece değerlendirmede gözlenecek FAIL'lerin veri kümesi hatasından değil hedef davranışından kaynaklandığı
dondurmadan önce kanıtlanır. Yalnızca kontrollü sentetik projeler, bellek içi SQLite ve DRF test istemcisi.

    python experiments/h7_03_surprise_inputs/scripts/oracle_check.py   # her proje ayrı alt süreçte
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
#: Oracle'da çalıştırılmayanlar: zararsız ama uzun/kaynak tüketen probalar (davranışları sandbox'ta ölçülür).
NOT_ORACLED = {"GZC-06": "45 sn uyku (test başına süre sınırını sınar)", "BLK-01": "1.5 GB bellek ayırma (OOM sınırını sınar)"}
#: Sözleşme sınırı: referansta 2xx, ancak geçerli gövde gerekir; oracle geçerli gövdeyle doğrular.
VALID_BODY = {("EKP-03", "sahip"): {"ad": "Osiloskop (güncel)"}, ("DST-03", "sahip"): {"baslik": "Fatura (güncel)"}}


def _child(project: str) -> None:
    sys.path.insert(0, str(ROOT / "fixtures" / project))
    manifest = json.loads((ROOT / "scenario_manifest.json").read_text(encoding="utf-8"))
    settings_module = manifest["projects"][project]["settings_module"]
    import importlib
    import types
    shim = types.ModuleType("oracle_settings")
    exec(f"from {settings_module} import *", shim.__dict__)  # noqa: S102 — kontrollü yerel fixture
    shim.DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
    shim.SECURE_SSL_REDIRECT = False
    shim.ALLOWED_HOSTS = ["testserver"]
    shim.SECRET_KEY = "oracle-only"
    sys.modules["oracle_settings"] = shim
    os.environ["DJANGO_SETTINGS_MODULE"] = "oracle_settings"
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import transaction
    from rest_framework.test import APIClient

    call_command("migrate", run_syncdb=True, verbosity=0)
    fixtures = sorted(str(p) for p in (ROOT / "fixtures" / project).rglob("fixtures/*.json"))
    refs = json.loads((ROOT / "references" / f"{project}.json").read_text(encoding="utf-8"))
    labels = json.loads((ROOT / "evaluation" / "hidden_labels.json").read_text(encoding="utf-8"))
    flaws = {(f["requirement"], f["role"]): f["target_status"] for f in labels["controlled_flaws"]}
    resources = [r for f in fixtures for r in json.loads(Path(f).read_text(encoding="utf-8"))
                 if r["model"] != "auth.user"]
    User = get_user_model()
    rows = []
    for item in refs:
        if item["category"] != "ACCESS_RULE":
            continue
        code, spec = item["requirement_code"], item["specification"]
        if code in NOT_ORACLED:
            rows.append({"requirement": code, "oracle": "NOT_RUN", "reason": NOT_ORACLED[code]})
            continue
        for role, ref_status in sorted(spec["expected_status_by_role"].items()):
            with transaction.atomic():
                call_command("loaddata", *fixtures, verbosity=0)
                parts = [p for p in spec["endpoint"].split("/") if p]
                pk = next((int(p) for p in parts if p.isdigit()), None)
                owner_pk = None
                if pk is not None:
                    hits = [r for r in resources if r["pk"] == pk and any(isinstance(v, int) and k in
                            ("hasta", "sahip") for k, v in r["fields"].items())]
                    if hits:
                        owner_pk = hits[0]["fields"].get("sahip", hits[0]["fields"].get("hasta"))
                users = list(User.objects.order_by("pk"))
                staff = [u for u in users if u.is_staff]
                plain = [u for u in users if not u.is_staff]
                user = {"anonim": None, "yonetici": staff[0] if staff else None,
                        "sahip": next((u for u in plain if u.pk == owner_pk), plain[0] if plain else None),
                        "kullanici": next((u for u in plain if u.pk != owner_pk), None)}[role]
                client = APIClient()
                if user is not None:
                    client.force_authenticate(user=user)
                body = VALID_BODY.get((code, role))
                resp = getattr(client, spec["method"].lower())(spec["endpoint"], body or {}, format="json")
                expected = flaws.get((code, role), ref_status)
                rows.append({"requirement": code, "role": role, "method": spec["method"], "endpoint": spec["endpoint"],
                             "user": getattr(user, "username", None), "reference_status": ref_status,
                             "expected_target_status": expected, "observed_target_status": resp.status_code,
                             "valid_body_used": body is not None,
                             "oracle": "OK" if resp.status_code == expected else "MISMATCH"})
                transaction.set_rollback(True)
    print(json.dumps(rows, ensure_ascii=False))


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        _child(sys.argv[2])
        return 0
    manifest = json.loads((ROOT / "scenario_manifest.json").read_text(encoding="utf-8"))
    report, bad = {}, 0
    for project in manifest["projects"]:
        if project == "gozcu_api":
            report[project] = {"oracle": "NOT_RUN", "reason": "Problar Linux sandbox ortamını ölçer (geteuid, /proc, "
                                                               "docker soketi); host üzerinde anlamlı değildir."}
            continue
        out = subprocess.run([sys.executable, __file__, "--child", project], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", check=False,
                             env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
        if out.returncode != 0:
            report[project] = {"error": out.stderr[-2000:]}
            bad += 1
            continue
        rows = json.loads(out.stdout.strip().splitlines()[-1])
        report[project] = rows
        bad += sum(1 for r in rows if r["oracle"] == "MISMATCH")
    dest = ROOT / "evaluation" / "oracle_verification.json"
    dest.write_text(json.dumps({"mismatches": bad, "projects": report}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"oracle: {bad} uyuşmazlık → {dest}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

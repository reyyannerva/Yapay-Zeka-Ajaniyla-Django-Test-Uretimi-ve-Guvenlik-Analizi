"""Senaryo doğruluğu kahini (GELİŞTİRME verisi): her rol senaryosunun gerçek uygulama davranışı.

1. Ürünün planlaması (yalnızca AST + referans; hedef import edilmez) senaryo → fixture kullanıcısı eşlemesini verir.
2. Bağımsız HTTP yoklaması (experiments/mutation/probe.py; üretilen testleri kullanmaz) her isteği her fixture
   kullanıcısı ve anonimle gönderir; senaryonun gerçek durumu, eşlenen aktörün yanıtıdır.

Kullanım (depo kökünden): PYTHONPATH=<backend bağımlılıkları> python experiments/lifecycle/build_oracle.py \
    <hedef bağımlılık yolu> > experiments/lifecycle/oracle.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT), str(ROOT / "experiments/mutation")]
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from agent.test_generation.rule_based import loaders as rb_loaders  # noqa: E402
from core.ast_analysis import analyze_files  # noqa: E402
from core.ast_analysis.summary import select_fixtures, to_endpoint_summary  # noqa: E402
from core.generation.project_reference import build_cases  # noqa: E402
from probe import request_key  # noqa: E402

H703, DIAG, P2 = ROOT / "experiments/h7_03_surprise_inputs", ROOT / "experiments/audit_llm_diag", \
    ROOT / "experiments/phase2_dev_corpus"
PROJECTS = {"destek_api": (H703 / "fixtures/destek_api", H703 / "references/destek_api.json"),
            "ekipman_api": (H703 / "fixtures/ekipman_api", H703 / "references/ekipman_api.json"),
            "rota_api": (DIAG / "fixtures/rota_api", DIAG / "references/rota_api.json"),
            "siparis_api": (P2 / "fixtures/siparis_api", P2 / "references/siparis_api.json"),
            "kurs_api": (P2 / "fixtures/kurs_api", P2 / "references/kurs_api.json")}
ROLE = {"anonim": "ANONYMOUS", "kullanici": "USER", "sahip": "OWNER", "yonetici": "ADMIN"}


def plan(src: Path, refs: list[dict]) -> tuple[dict, str]:
    files = {p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".py", ".json")}
    fixtures = {k: v for k, v in files.items() if "/fixtures/" in f"/{k}" and k.endswith(".json")}
    report = analyze_files(files)
    summary, _ = to_endpoint_summary(report, fixtures, src.name)
    parsed = rb_loaders.parse_endpoint_summary(summary)
    chosen = select_fixtures(report, fixtures)
    users = json.loads(fixtures[chosen["users"]]) if chosen["users"] else []
    resources = json.loads(fixtures[chosen["resources"]]) if chosen["resources"] else []
    _, _, _, rep = build_cases(refs, summary, parsed, users, resources)
    return {e["scenario_id"]: e for e in rep["entries"]}, (report.get("settings") or {}).get("settings_module")


def main(target_path: str) -> dict:
    out = {}
    for name, (src, ref) in PROJECTS.items():
        refs = json.loads(ref.read_text(encoding="utf-8"))
        entries, settings_module = plan(src, refs)
        reqs, seen = [], set()
        for r in refs:
            if r.get("category") != "ACCESS_RULE":
                continue
            s = r["specification"]
            k = (s["method"].upper(), s["endpoint"], json.dumps(s.get("request_body"), sort_keys=True))
            if k not in seen:
                seen.add(k)
                reqs.append({"method": s["method"].upper(), "path": s["endpoint"], "body": s.get("request_body")})
        work = Path(tempfile.mkdtemp(prefix="tk-oracle-"))
        (work / "spec.json").write_text(json.dumps({"project_dir": str(src), "settings_module": settings_module,
                                                    "requests": reqs}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("POSTGRES_", "DJANGO_"))}
        env["PYTHONPATH"] = target_path
        subprocess.run([sys.executable, str(ROOT / "experiments/mutation/probe.py"), str(work / "spec.json"),
                        str(work / "out.json")], env=env, check=True, cwd=str(work))
        probe = json.loads((work / "out.json").read_text(encoding="utf-8"))
        scen = {}
        for r in refs:
            if r.get("category") != "ACCESS_RULE":
                continue
            s = r["specification"]
            for role_label, status in s["expected_status_by_role"].items():
                sid = f"{r['requirement_code']}-{ROLE.get(role_label, role_label.upper())}"
                e = entries.get(sid, {})
                actor = e.get("user")
                observed = probe["results"].get(request_key(s["method"].upper(), s["endpoint"],
                                                            s.get("request_body"), actor)) \
                    if e.get("status") == "PLANNED" else None
                scen[sid] = {"expected": status, "observed": observed, "actor": actor,
                             "plan": e.get("status"), "skip_code": e.get("code"),
                             "method": s["method"].upper(), "endpoint": s["endpoint"]}
        out[name] = {"probe_status": probe["status"], "scenarios": scen}
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), ensure_ascii=False, indent=1, sort_keys=True))

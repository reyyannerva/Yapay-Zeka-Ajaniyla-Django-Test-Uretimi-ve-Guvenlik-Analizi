"""PDQ-MUTATION — dondurulmuş mutantları, dondurulmuş üretilmiş testlerle ürünün sandbox yolunda koşar.

Kullanım (backend/ içinden, Django ortam değişkenleriyle; ``mutation.sh`` sarar):
  python ../experiments/pdq_mutation/run.py --inventory ../experiments/pdq_mutation/mutants.json \
      --tests ../experiments/pdq_mutation/frozen_tests.json --out /out/mutation/<ad> [--projects destek_api,...]

Akış (her proje için):
1. Özgün fixture API ile yüklenir ve RULE_BASED analiz koşulur; yalnızca ürünün AST çıktısı (ayar modülü, proje kökü,
   fixture adları) alınır. Testler bu koşudan değil, dondurulmuş manifestodan gelir.
2. **Temel koşu:** tüm yöntemlerin testleri mutasyonsuz projede, tek çalışma alanında, ürünün ``build_workspace`` +
   ``SandboxRunner`` yoluyla (ağsız, root olmayan Docker) yürütülür.
3. Her mutant için aynı testler mutasyonlu kopyada yürütülür. Mutant envanterden yeniden üretilir ve SHA-256'sı
   doğrulanır.

Öldürme kuralı (sınıflandırma ``classify``): yalnızca temel koşuda PASS olan test öldürme kanıtı olabilir; mutantta
o test **assert FAIL** vermelidir (sandbox ``FAIL`` = AssertionError). ERROR (fixture/import/toplama), TIMEOUT ve
altyapı hataları öldürme sayılmaz. Mutant düzeyi, yöntem başına:
  KILLED      — en az bir uygun test öldürdü;
  TIMEOUT     — koşu zaman aşımına uğradı ve öldüren yok;
  AMBIGUOUS   — öldüren yok ama uygun testlerden en az biri mutantta ERROR verdi (insan incelemesi);
  SURVIVED    — uygun testlerin hepsi yine PASS (ya da uygun test yok değil, aşağı bakın);
  NO_ELIGIBLE — yöntemin bu projede temel koşuda PASS olan testi yok (paydaya girmez).
Proje düzeyinde mutant ``INVALID`` (yüklenemedi/toplanamadı) ise paydaya girmez ama sayısı raporlanır. Hiçbir yöntemin
öldüremediği geçerli mutant ``equivalent_candidate`` olarak insan incelemesine bırakılır (eşdeğerlik iddia edilmez).
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT), str(Path(__file__).resolve().parent)]
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from core.ast_analysis.source import read_project  # noqa: E402
from core.models import AnalysisRun  # noqa: E402
from core.sandbox.config import SandboxSettings  # noqa: E402
from core.sandbox.runner import SandboxRunner  # noqa: E402
from core.sandbox.workspace import TestModule, build_workspace  # noqa: E402
from core.test_execution import SANDBOX_HTTPS_CLIENT, _fixture_names  # noqa: E402

import inventory as inv  # noqa: E402

REFERENCES = {
    "destek_api": ROOT / "experiments/h7_03_surprise_inputs/references/destek_api.json",
    "ekipman_api": ROOT / "experiments/h7_03_surprise_inputs/references/ekipman_api.json",
    "rota_api": ROOT / "experiments/audit_llm_diag/references/rota_api.json",
    "kurs_api": ROOT / "experiments/phase2_dev_corpus/references/kurs_api.json",
    "siparis_api": ROOT / "experiments/phase2_dev_corpus/references/siparis_api.json",
}
_OBSERVED = re.compile(r"where (\d{3}) = <\w*Response[^>]*status_code=\1\b|assert (\d{3}) == \d{3}")
_SAFE = re.compile(r"[^a-z0-9_]")


def zip_tree(root: Path, name: str, override: dict[str, str] | None = None) -> bytes:
    override = override or {}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in sorted(root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                rel = p.relative_to(root).as_posix()
                data = override[rel].encode("utf-8") if rel in override else p.read_bytes()
                z.writestr(f"{name}/{rel}", data)
    return buf.getvalue()


class _Archive:
    """``build_workspace``'in beklediği ``project.source_archive`` arayüzü (bellek içi ZIP)."""

    def __init__(self, data: bytes):
        self.data = data

    def __bool__(self) -> bool:
        return True

    def open(self, _mode="rb"):
        return io.BytesIO(self.data)


def product_context(client: APIClient, project: str) -> dict:
    """Ürünün kendi AST çıktısından ayar modülü, proje kökü ve fixture adları (RULE_BASED analiz)."""
    root = inv.PROJECTS[project]
    archive = SimpleUploadedFile(f"{project}.zip", zip_tree(root, project), content_type="application/zip")
    resp = client.post("/api/projects/", {"name": f"mut-{project}", "archive": archive}, format="multipart")
    assert resp.status_code == 201, resp.content[:300]
    pid = resp.json()["id"]
    for item in json.loads(REFERENCES[project].read_text(encoding="utf-8")):
        r = client.post("/api/reference-requirements/", {**item, "project": pid, "source": "JSON_UPLOAD"}, format="json")
        assert r.status_code == 201, r.content[:300]
    r = client.post("/api/analysis-runs/", {"project": pid, "method": "RULE_BASED", "fallback_enabled": False},
                    format="json")
    assert r.status_code == 201, r.content[:300]
    run = AnalysisRun.objects.get(pk=r.json()["id"])
    report = run.ast_results or {}
    return {"run": run, "settings_module": (report.get("settings") or {}).get("settings_module") or "",
            "project_root": report.get("project_root") or "",
            "fixtures": _fixture_names(run, read_project(run.project))}


def build_modules(tests: list[dict]) -> tuple[list[TestModule], dict[int, dict]]:
    """Her (yöntem, özgün test kaynağı) ayrı modül; aynı kaynaktaki testler aynı modülde kalır."""
    modules: dict[str, TestModule] = {}
    index: dict[int, dict] = {}
    for i, t in enumerate(tests, start=1):
        tag = _SAFE.sub("_", t["method"].lower())
        mod = f"test_{tag}_{t['source_sha256'][:12]}.py"
        if mod not in modules:
            modules[mod] = TestModule(mod, t["source_code"], [])
        modules[mod].tests.append((i, t["test_name"]))
        index[i] = t
    return sorted(modules.values(), key=lambda m: m.module), index


def execute(ctx: dict, project: str, modules, run_key: int, override: dict[str, str] | None = None) -> dict:
    """Bir çalışma alanını kurup koşar; nodeid → sonuç ve koşu özeti döner (sonuç uydurulmaz)."""
    from agent.test_generation.rule_based import codegen
    from agent.test_generation.rule_based.runtime_support import __file__ as support_path

    archive = _Archive(zip_tree(inv.PROJECTS[project], project, override))
    fake_project = SimpleNamespace(source_type="ARCHIVE", source_archive=archive, source_directory="")
    support = Path(support_path).read_text(encoding="utf-8")
    ws = build_workspace(run_id=run_key, project=fake_project, project_root=ctx["project_root"],
                         settings_module=ctx["settings_module"], modules=modules, fixtures=ctx["fixtures"],
                         support_source=support,
                         conftest_source=codegen.build_conftest(ctx["fixtures"]) + SANDBOX_HTTPS_CLIENT)
    try:
        runner = SandboxRunner(SandboxSettings.from_settings())
        result = runner.run(run_id=run_key, workspace_root=str(ws.root), settings_module=ws.settings_module,
                            expected=set(ws.nodeids))
        proto = result.protocol
        by_id = {}
        for nodeid, pk in ws.nodeids.items():
            data = proto.finished.get(nodeid)
            by_id[pk] = {"status": data.get("status") if data else "NO_RESULT",
                         "error_type": (data or {}).get("error_type"), "summary": ((data or {}).get("summary") or "")[:400]}
        return {"tests": by_id, "timed_out": result.timed_out, "collected": proto.collected is not None,
                "collect_errors": [e.get("summary", "")[:200] for e in proto.collect_errors[:5]],
                "exit_code": result.exit_code, "wall_ms": result.wall_ms}
    finally:
        ws.cleanup()


def observed_status(summary: str) -> int | None:
    m = _OBSERVED.search(summary or "")
    if not m:
        return None
    return int(m.group(1) or m.group(2))


def classify(baseline: dict, mutant: dict, ids: list[int]) -> tuple[str, list[dict]]:
    eligible = [i for i in ids if baseline["tests"][i]["status"] == "PASS"]
    if not eligible:
        return "NO_ELIGIBLE", []
    evidence, errors = [], []
    for i in eligible:
        r = mutant["tests"][i]
        if r["status"] == "FAIL":
            evidence.append({"test": i, "observed_status": observed_status(r["summary"]), "summary": r["summary"][:200]})
        elif r["status"] in ("ERROR", "NO_RESULT", "NOT_RUN", "TIMEOUT"):
            # İnsan incelemesi için kanıt: öldürme SAYILMAZ (teknik hata ≠ assert başarısızlığı).
            errors.append({"test": i, "status": r["status"], "error_type": r["error_type"],
                           "summary": r["summary"][:200]})
    if evidence:
        return "KILLED", evidence
    if mutant["timed_out"]:
        return "TIMEOUT", errors[:3]
    if errors:
        return "AMBIGUOUS", errors[:3]
    return "SURVIVED", []


def mutant_invalid(mutant: dict, baseline: dict) -> str | None:
    """Mutasyonlu proje yüklenemedi mi? (temel koşuda toplanan testlerin HİÇBİRİ mutantta sonuç vermediyse)."""
    if not mutant["collected"]:
        return "COLLECTION_FAILED"
    ran = [i for i, r in baseline["tests"].items() if r["status"] in ("PASS", "FAIL")]
    if ran and all(mutant["tests"][i]["status"] in ("ERROR", "NO_RESULT", "NOT_RUN") for i in ran):
        return "PROJECT_DID_NOT_LOAD"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--tests", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--projects", default="")
    args = ap.parse_args()
    inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    manifest = json.loads(Path(args.tests).read_text(encoding="utf-8"))
    if inv.sha(json.dumps(inventory["mutants"], ensure_ascii=False, sort_keys=True)) != inventory["inventory_sha256"]:
        raise SystemExit("mutant envanteri özeti tutmuyor")
    if inv.sha(json.dumps(manifest["tests"], ensure_ascii=False, sort_keys=True)) != manifest["manifest_sha256"]:
        raise SystemExit("test manifestosu özeti tutmuyor")
    selected = [p for p in args.projects.split(",") if p] or sorted({m["project"] for m in inventory["mutants"]})
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    user, _ = get_user_model().objects.get_or_create(username="pdq_mutation")
    client = APIClient()
    client.force_authenticate(user=user)
    results = {"inventory_sha256": inventory["inventory_sha256"], "manifest_sha256": manifest["manifest_sha256"],
               "projects": {}, "mutants": []}
    run_key = 900000
    for project in selected:
        tests = [t for t in manifest["tests"] if t["project"] == project]
        ctx = product_context(client, project)
        modules, index = build_modules(tests)
        methods = sorted({t["method"] for t in tests})
        ids_by_method = {m: [i for i, t in index.items() if t["method"] == m] for m in methods}
        run_key += 1
        baseline = execute(ctx, project, modules, run_key)
        results["projects"][project] = {
            "settings_module": ctx["settings_module"], "fixtures": ctx["fixtures"],
            "baseline": {m: dict(Counter(baseline["tests"][i]["status"] for i in ids)) for m, ids in ids_by_method.items()},
            "baseline_collected": baseline["collected"], "baseline_wall_ms": baseline["wall_ms"]}
        print(project, "temel", results["projects"][project]["baseline"], flush=True)
        for entry in [m for m in inventory["mutants"] if m["project"] == project]:
            mutated = inv.regenerate(entry)
            run_key += 1
            res = execute(ctx, project, modules, run_key, override={entry["file"]: mutated})
            invalid = mutant_invalid(res, baseline)
            row = {"id": entry["id"], "project": project, "operator": entry["operator"], "file": entry["file"],
                   "line": entry["line"], "description": entry["description"], "invalid": invalid,
                   "wall_ms": res["wall_ms"], "methods": {}}
            if invalid:
                row["invalid_evidence"] = res["collect_errors"][:3] or sorted(
                    {r["summary"][:200] for r in res["tests"].values() if r["summary"]})[:3]
            else:
                for m, ids in ids_by_method.items():
                    status, evidence = classify(baseline, res, ids)
                    row["methods"][m] = {"status": status, "evidence": [
                        {**e, "scenario": index[e["test"]]["scenario"], "engine": index[e["test"]]["engine"],
                         "test_name": index[e["test"]]["test_name"]} for e in evidence]}
                statuses = {v["status"] for v in row["methods"].values()}
                # İnsan incelemesi: hiçbir yöntem öldüremediyse eşdeğer aday; yalnızca teknik hata varsa belirsiz.
                row["review"] = (None if "KILLED" in statuses else
                                 "AMBIGUOUS" if statuses & {"AMBIGUOUS", "TIMEOUT"} else "EQUIVALENT_CANDIDATE")
            results["mutants"].append(row)
            print(entry["id"], invalid or {m: v["status"] for m, v in row["methods"].items()}, flush=True)
    (out / "mutation_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n",
                                               encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

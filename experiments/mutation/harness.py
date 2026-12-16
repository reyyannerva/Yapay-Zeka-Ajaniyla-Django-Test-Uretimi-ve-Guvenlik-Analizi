"""Mutasyon harness'ı (mutation_harness_v1). Yalnızca GELİŞTİRME fixture'ları; mühürlü küme okunmaz.

Akış (proje başına, tek üretim yöntemi):

1. Özgün proje ürün yolundan analiz edilir (``audit_llm_diag/diagnose.py``): üretim, doğrulama, Docker sandbox
   yürütmesi. Testler **bir kez** üretilir.
2. ``operators.py`` mutantları üretir (birebir kopyalar ayıklanır).
3. Eşdeğerlik: ``probe.py`` özgün ve mutant projeye referanstaki her isteği her fixture kullanıcısıyla ve anonim
   gönderir. Hiçbir durum kodu değişmezse ``EQUIVALENT_UNDER_PROBE`` (paydadan çıkar; anlamsal eşdeğerlik
   iddiası değildir), proje yüklenemezse ``STILLBORN``. Yoklama üretilen testlere bakmaz.
4. Eşdeğer olmayan her mutant için mutasyonlu arşiv yeni proje olarak yüklenir; özgün çalıştırmanın yürütülebilir
   testleri mutant projeye bağlı yeni bir çalıştırmaya kopyalanır ve ürünün ``prepare_execution``/``execute_run``
   yoluyla aynı sandbox'ta yürütülür.
5. Öldürme: özgün projede PASS olan bir test mutantta FAIL ise mutant öldürülmüştür. ERROR/TIMEOUT öldürme
   sayılmaz (ayrı raporlanır).

Kullanım (backend/ içinden): python ../experiments/mutation/harness.py <çıktı-dizini>
CI: audit-llm-diagnostic.yml, girdi mode=mutation (ayrı iş akışı varsayılan dalda olmadığı için tetiklenemez).
Ortam: DIAG_PROJECTS, DIAG_METHODS (tek yöntem), DIAG_MODEL, LLM_PROMPT_VERSION, MUT_LIMIT (isteğe bağlı).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "audit_llm_diag")]

import diagnose as D  # noqa: E402  (django.setup + LLM istemci kaydı)
import operators as O  # noqa: E402

from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from django.utils import timezone  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from core.models import AnalysisRun, GeneratedTest, SecurityFinding, TestExecution  # noqa: E402
from core.test_execution import eligible_tests, execute_run, prepare_execution  # noqa: E402

HARNESS_VERSION = "mutation_harness_v2"  # v2: v1 + gözlenen durum, güvenlik bulguları, tam yoklama
PROBE = HERE / "probe.py"
LIMIT = int(os.environ.get("MUT_LIMIT") or 0)


#: v2 yoklama kuralı: referans istekleri + referansta geçen HER yol için gövdesiz GET (okuma) isteği.
#: Gerekçe (mut2 incelemesi): yalnızca referans istekleriyle yapılan yoklama, ayrıntı rotasında okuma davranışını
#: değiştiren mutantları (ör. güvenli metotlar için nesne izni) "eşdeğer" sanıyordu. GET yan etkisizdir; yoklama
#: yalnızca eşdeğerlik kahinidir (test referansı değildir, üretim yöntemlerine verilmez).
PROBE_RULE = "reference_requests+get_every_referenced_path"


def probe_requests(ref: Path) -> list[dict]:
    seen, out, paths = set(), [], []
    for r in json.loads(ref.read_text(encoding="utf-8")):
        if r.get("category") != "ACCESS_RULE":
            continue
        s = r["specification"]
        key = (s["method"].upper(), s["endpoint"], json.dumps(s.get("request_body"), sort_keys=True))
        if key not in seen:
            seen.add(key)
            out.append({"method": s["method"].upper(), "path": s["endpoint"], "body": s.get("request_body")})
        if s["endpoint"] not in paths:
            paths.append(s["endpoint"])
    for path in paths:
        key = ("GET", path, json.dumps(None))
        if key not in seen:
            seen.add(key)
            out.append({"method": "GET", "path": path, "body": None})
    return out


def run_probe(project_dir: Path, settings_module: str, requests: list[dict], work: Path, tag: str) -> dict:
    spec, out = work / f"{tag}.spec.json", work / f"{tag}.probe.json"
    spec.write_text(json.dumps({"project_dir": str(project_dir), "settings_module": settings_module,
                                "requests": requests}, ensure_ascii=False), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("POSTGRES_", "DJANGO_SECRET"))}
    p = subprocess.run([sys.executable, str(PROBE), str(spec), str(out)], env=env, cwd=str(work),
                       capture_output=True, text=True, timeout=300)
    if p.returncode or not out.exists():
        return {"status": "STILLBORN", "error": (p.stderr or "")[-300:]}
    return json.loads(out.read_text(encoding="utf-8"))


def materialize(src: Path, m: O.Mutant, work: Path) -> Path:
    d = work / m.mutant_id.replace(":", "__").replace("/", "_")
    shutil.copytree(src, d, ignore=shutil.ignore_patterns("__pycache__", "db.sqlite3"))
    (d / m.file).write_text(m.source, encoding="utf-8")
    return d


def execute_on_mutant(orig: AnalysisRun, mdir: Path, name: str, client: APIClient, label: str) -> dict:
    """Özgün çalıştırmanın yürütülebilir testlerini mutant projede ürün sandbox'ıyla yürütür."""
    archive = SimpleUploadedFile(f"{name}.zip", D.zip_project(mdir, name), content_type="application/zip")
    project = D.ok(client.post("/api/projects/", {"name": label[:100], "archive": archive}, format="multipart"), 201)
    gen = (orig.processing_metadata or {}).get("generation")
    now = timezone.now()  # GENERATED: başlamış ve üretimi bitmiş kayıt (veritabanı kısıtları)
    run = AnalysisRun.objects.create(
        project_id=project["id"], status=AnalysisRun.Status.GENERATED, method=orig.method,
        started_at=now, finished_at=now,
        llm_provider=orig.llm_provider, llm_model=orig.llm_model, fallback_enabled=orig.fallback_enabled,
        requirements_snapshot=orig.requirements_snapshot, ast_results=orig.ast_results,
        processing_metadata={"generation": gen, "mutation": {"source_run": orig.pk, "harness": HARNESS_VERSION}})
    skip = {"id", "analysis_run", "endpoint", "created_at", "updated_at"}
    fields = [f.attname for f in GeneratedTest._meta.concrete_fields if f.name not in skip]
    for t in eligible_tests(orig):
        GeneratedTest.objects.create(analysis_run=run, endpoint=None, **{a: getattr(t, a) for a in fields})
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    execute_run(run.pk, attempt)
    run.refresh_from_db()
    statuses, details = {}, {}
    for ex in TestExecution.objects.filter(generated_test__analysis_run=run, attempt_number=attempt) \
            .select_related("generated_test"):
        code = ex.generated_test.requirement_code
        statuses[code] = ex.status
        details[code] = {"status": ex.status, "observed_status": ex.observed_status,
                         "expected_status": ex.generated_test.expected_status,
                         "error_type": ex.error_type, "error_summary": (ex.error_summary or "")[:300]}
    findings = [{"source": f.source, "rule_id": f.rule_id, "classification": f.classification,
                 "evidence": [e for e in ((f.details or {}).get("evidence") or []) if e.get("source") == "AUTH_TEST"]}
                for f in SecurityFinding.objects.filter(analysis_run=run, source="AUTH_TEST")]
    return {"run_status": run.status, "error_code": run.error_code, "statuses": statuses, "details": details,
            "findings": findings}


def evaluate_project(name: str, method: str, client: APIClient, work: Path) -> dict:
    src, ref = D.PROJECTS[name]
    original = D.diagnose(name, method, client)
    orig_run = AnalysisRun.objects.get(pk=original["run_id"])
    settings_module = ((orig_run.ast_results or {}).get("settings") or {}).get("settings_module") or ""
    orig_status = {t["scenario"]: (t["execution"] or {}).get("status") for t in original["tests"]}
    passing = sorted(s for s, st in orig_status.items() if st == "PASS")

    requests = probe_requests(ref)
    base = run_probe(src, settings_module, requests, work, f"{name}-original")
    mutants, duplicates = O.generate(src, name)
    if LIMIT:
        mutants = mutants[:LIMIT]
    rows = []
    for m in mutants:
        row = m.meta()
        if base.get("status") != "OK":
            row.update(classification="NOT_EVALUATED", reason="original probe failed")
            rows.append(row)
            continue
        mdir = materialize(src, m, work)
        pr = run_probe(mdir, settings_module, requests, work, mdir.name)
        if pr.get("status") != "OK":
            row.update(classification="STILLBORN", reason=pr.get("error", "")[:300])
            rows.append(row)
            continue
        changed = sorted(k for k, v in base["results"].items() if pr["results"].get(k) != v)
        row["probe_changes"] = [{"request": k, "original": base["results"][k], "mutant": pr["results"].get(k)}
                                for k in changed]
        if not changed:
            row["classification"] = "EQUIVALENT_UNDER_PROBE"
            rows.append(row)
            continue
        row["classification"] = "NON_EQUIVALENT"
        if not passing:
            row.update(outcome="SURVIVED", reason="özgün projede PASS olan test yok", killed_by=[], errored=[])
            rows.append(row)
            continue
        try:
            res = execute_on_mutant(orig_run, mdir, name, client, f"mut-{hashlib.sha256(m.mutant_id.encode()).hexdigest()[:10]}-{name}-{m.operator}-{m.site}")
        except Exception as exc:  # noqa: BLE001 — altyapı hatası: mutant puana girmez, ayrı raporlanır
            row.update(classification="HARNESS_ERROR", reason=f"{type(exc).__name__}: {str(exc)[:300]}")
            rows.append(row)
            print(name, m.mutant_id, "HARNESS_ERROR", type(exc).__name__, flush=True)
            continue
        killed_by = sorted(s for s in passing if res["statuses"].get(s) == "FAIL")
        errored = sorted(s for s in passing if res["statuses"].get(s) in ("ERROR", "TIMEOUT"))
        row.update(outcome="KILLED" if killed_by else "SURVIVED", killed_by=killed_by, errored=errored,
                   mutant_run_status=res["run_status"], mutant_run_error=res["error_code"],
                   mutant_statuses=res["statuses"], mutant_tests=res["details"], mutant_findings=res["findings"])
        rows.append(row)
        print(name, m.mutant_id, row["outcome"], len(killed_by), flush=True)

    cls = Counter(r["classification"] for r in rows)
    non_eq = [r for r in rows if r["classification"] == "NON_EQUIVALENT"]
    killed = sum(1 for r in non_eq if r.get("outcome") == "KILLED")
    return {"project": name, "method": method, "original_run_id": orig_run.pk,
            "original_outcomes": dict(Counter(v or "NOT_EXECUTED" for v in orig_status.values())),
            "original_passing_tests": len(passing), "probe_requests": len(requests),
            "probe_actors": base.get("users"), "duplicates": duplicates,
            "original_probe": {"results": base.get("results"), "routes": base.get("routes")},
            "original_tests": [{"scenario": t["scenario"], "engine": t["engine"],
                                "execution": {k: (t["execution"] or {}).get(k) for k in
                                              ("status", "observed_status", "error_type", "error_summary")}
                                if t["execution"] else None} for t in original["tests"]],
            "original_findings": [f for f in original["findings"] if f["source"] == "AUTH_TEST"],
            "planned": original.get("planned"), "reference": original.get("reference"),
            "classification": dict(cls), "killed": killed, "non_equivalent": len(non_eq),
            "mutation_score": round(killed / len(non_eq), 4) if non_eq else None,
            "engines": dict(Counter(t["engine"] for t in original["tests"])), "mutants": rows}


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    method = D.METHODS[0]
    from django.contrib.auth import get_user_model
    user, _ = get_user_model().objects.get_or_create(username="mutasyon_denetim")
    client = APIClient()
    client.force_authenticate(user=user)
    work = Path(tempfile.mkdtemp(prefix="tk-mutation-"))
    projects = [evaluate_project(name, method, client, work) for name in D.SELECTED]
    killed = sum(p["killed"] for p in projects)
    non_eq = sum(p["non_equivalent"] for p in projects)
    data = {"harness": HARNESS_VERSION, "operators": O.OPS_VERSION, "commit": os.environ.get("GITHUB_SHA"),
            "method": method, "model": f"OLLAMA/{D.MODEL}" if method != "RULE_BASED" else None,
            "prompt_version": os.environ.get("LLM_PROMPT_VERSION") or None,
            "variant": os.environ.get("DIAG_VARIANT"),
            "kill_rule": "özgün projede PASS olan en az bir test mutantta FAIL; ERROR/TIMEOUT öldürme sayılmaz",
            "equivalence_rule": "yoklama isteklerinin (referans istekleri + referanstaki her yol için GET) her "
                                "fixture kullanıcısı ve anonimle gönderiminde hiçbir durum kodu değişmiyorsa "
                                "EQUIVALENT_UNDER_PROBE (paydadan çıkar; biçimsel eşdeğerlik iddiası DEĞİLDİR)",
            "probe_rule": PROBE_RULE,
            "totals": {"mutants": sum(len(p["mutants"]) for p in projects), "non_equivalent": non_eq,
                       "killed": killed, "mutation_score": round(killed / non_eq, 4) if non_eq else None,
                       "classification": dict(sum((Counter(p["classification"]) for p in projects), Counter()))},
            "projects": projects}
    text = json.dumps(data, ensure_ascii=False, indent=1, default=str)
    if D.SECRET.search(text):
        raise SystemExit("kanıtta sır benzeri değer var")
    (out / "mutation.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps(data["totals"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))

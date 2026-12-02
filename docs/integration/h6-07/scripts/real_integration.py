"""H6-07 / Issue #76 — gerçek bileşenlerle AST entegrasyon provası.

Bileşenler: Django/DRF (``runserver``), PostgreSQL (backend/.env), gerçek Redis broker, gerçek Celery worker.
Mock/eager yoktur; LLM çağrısı yapılmaz (kural tabanlı yöntem + anahtarsız HYBRID → fallback).

Akış: API'ye ZIP yükleme → ``POST /api/analysis-runs/`` → kuyruk → worker'da ANALYZING aşamasında gerçek
statik AST analizi → H6-02 doğrulaması → H6-01 üretimi → H6-04 doğrulaması → H6-03 kayıtları → ``GENERATED``.

    python docs/integration/h6-07/scripts/real_integration.py

Çıktılar (token/parola/gizli değer içermez):
* ``docs/integration/h6-07/evidence/real_integration_results.json``
* ``docs/integration/h6-07/evidence/sample_app_ast_report.json`` (worker'ın kaydettiği ``ast_results``)
Betik oluşturduğu kullanıcı ve projeleri sonda siler.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
BACKEND = REPO / "backend"
EVIDENCE = REPO / "docs/integration/h6-07/evidence"
SAMPLE_APP = REPO / "benchmarks/drf_fixtures/sample_app"
DEMO_ZIP = REPO / "docs/demo/h5-06/demo-verileri/ornek-proje.zip"


def without_fixtures(data: bytes) -> bytes:
    """H6-06 / #50: demo arşivi artık fixture taşır; A-10 senaryosu (test verisi yok) için fixture'lar bellekte
    çıkarılır. Kaynak arşiv dosyası değiştirilmez."""
    import io
    import zipfile
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            if "/fixtures/" not in info.filename:
                dst.writestr(info, src.read(info))
    return out.getvalue()
REFERENCE = [REPO / "benchmarks/reference_cases/ground_truth.json",
             REPO / "benchmarks/drf_fixtures/scenarios/scenarios.json",
             REPO / "experiments/h3_04_rule_based_baseline/endpoint_summary.json"]
REDIS_PORT = 6392
API = "http://127.0.0.1:8032"
USER = "h607_ast_kullanici"
FIVE = ["DELETE", "GET", "PATCH", "POST", "PUT"]

results: list[dict] = []
procs: dict[str, subprocess.Popen] = {}
ENV: dict = {}


def record(sid, title, ok, **detail):
    results.append({"id": sid, "title": title, "status": "PASS" if ok else "FAIL", "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'} {sid} {title} {json.dumps(detail, ensure_ascii=False)[:240]}")


def sha(paths):
    return {p.relative_to(REPO).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def call(method, path, token=None, body=None, ctype="application/json"):
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = ctype
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    try:
        return status, json.loads(raw or b"{}")
    except ValueError:
        return status, {}


def orm(code: str) -> str:
    out = subprocess.run([sys.executable, "manage.py", "shell", "-c", code], cwd=BACKEND, env=ENV,
                         capture_output=True, text=True, timeout=120)
    return out.stdout.strip().splitlines()[-1] if out.stdout.strip() else out.stderr[-300:]


def start(name, args, cwd, log):
    procs[name] = subprocess.Popen(args, cwd=cwd, env=ENV, stdout=open(log, "w"), stderr=subprocess.STDOUT,
                                   start_new_session=True)


def stop(name):
    p = procs.pop(name, None)
    if p and p.poll() is None:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)


def sample_zip() -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(SAMPLE_APP.rglob("*")):
            rel = p.relative_to(SAMPLE_APP)
            if p.is_file() and not ({"__pycache__", "tests"} & set(rel.parts)) and p.suffix in (".py", ".json"):
                zf.write(p, "sample_app/" + rel.as_posix())
    return buf.getvalue()


def upload(token, name, data):
    b = "----h607"
    body = b"".join([f'--{b}\r\nContent-Disposition: form-data; name="name"\r\n\r\n{name}\r\n'.encode(),
                     f'--{b}\r\nContent-Disposition: form-data; name="archive"; filename="p.zip"\r\n'
                     f"Content-Type: application/zip\r\n\r\n".encode(), data, f"\r\n--{b}--\r\n".encode()])
    return call("POST", "/api/projects/", token, body, f"multipart/form-data; boundary={b}")


def poll(token, rid, seconds=180):
    data = {}
    for _ in range(seconds):
        _s, data = call("GET", f"/api/analysis-runs/{rid}/", token)
        if data.get("status") in ("GENERATED", "FAILED", "COMPLETED", "CANCELLED"):
            return data
        time.sleep(1)
    return data


def db_state(rid) -> dict:
    return json.loads(orm(
        "import json;from core.models import AnalysisRun,Endpoint,GeneratedTest,TestExecution;"
        f"r=AnalysisRun.objects.get(pk={rid});g=GeneratedTest.objects.filter(analysis_run=r);"
        "print(json.dumps({'status':r.status,'error_code':r.error_code,'ast_status':r.ast_results.get('status'),"
        "'ast_stats':r.ast_results.get('stats'),'ast_context':r.ast_results.get('context'),"
        "'endpoint_rows':Endpoint.objects.filter(analysis_run=r).count(),"
        "'endpoint_methods':sorted(set(Endpoint.objects.filter(analysis_run=r).values_list('http_method',flat=True))),"
        "'generated':g.count(),'linked':g.filter(endpoint__isnull=False).count(),"
        "'generated_methods':sorted(set(g.values_list('generation_metadata__http_method',flat=True))),"
        "'valid':g.filter(validation_status='VALID').count(),"
        "'executions':TestExecution.objects.filter(generated_test__analysis_run=r).count(),"
        "'inputs':(r.processing_metadata.get('generation') or {}).get('inputs'),"
        "'generation':{k:(r.processing_metadata.get('generation') or {}).get(k) for k in "
        "('method_requested','method_used','fallback_applied')}}))"))


def cleanup():
    orm("from django.contrib.auth import get_user_model as g;from django.utils import timezone;"
        "from core.models import Project,AnalysisRun;"
        f"AnalysisRun.objects.filter(project__owner__username='{USER}',status__in=AnalysisRun.ACTIVE_STATUSES)"
        ".update(status='CANCELLED',finished_at=timezone.now());"
        f"Project.objects.filter(owner__username='{USER}').delete();g().objects.filter(username='{USER}').delete()")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="h607_"))
    password = secrets.token_urlsafe(16)
    ref_before = sha(REFERENCE)
    src_before = sha(sorted(p for p in SAMPLE_APP.rglob("*.py") if "__pycache__" not in p.parts))
    cleanup()
    try:
        start("redis", ["redis-server", "--port", str(REDIS_PORT), "--save", "", "--appendonly", "no"], work,
              work / "redis.log")
        time.sleep(1)
        start("worker", [sys.executable, "-m", "celery", "-A", "config", "worker", "-l", "info", "-c", "1",
                         "--without-gossip", "--without-mingle"], BACKEND, work / "worker.log")
        start("api", [sys.executable, "manage.py", "runserver", "127.0.0.1:8032", "--noreload"], BACKEND,
              work / "api.log")
        for _ in range(120):
            try:
                if call("GET", "/api/auth/me/")[0] == 401:
                    break
            except OSError:
                pass
            time.sleep(0.5)
        time.sleep(4)
        vendor = orm("from django.db import connection; print(connection.vendor)")
        source = orm("from django.conf import settings; print(settings.GENERATION_INPUT_SOURCE)")
        record("A-00", "PostgreSQL + gerçek Redis + gerçek Celery worker; üretim girdisi kaynağı 'ast'",
               vendor == "postgresql" and source == "ast", vendor=vendor, input_source=source,
               broker=f"redis://127.0.0.1:{REDIS_PORT}/0")

        orm(f"from django.contrib.auth import get_user_model as g;u,_=g().objects.get_or_create(username='{USER}');"
            f"u.set_password('{password}');u.save()")
        token = call("POST", "/api/auth/login/", body={"username": USER, "password": password})[1].get("access")

        s, proj = upload(token, "H6-07 sample_app", sample_zip())
        record("A-01", "Kontrollü fixture ZIP'i API ile yüklendi (H4 arşiv doğrulaması)", s == 201,
               status=s, validation=proj.get("validation_status"))
        s, run = call("POST", "/api/analysis-runs/", token, {"project": proj["id"], "method": "RULE_BASED"})
        rid = run.get("id")
        record("A-02", "Üretim isteği kuyruğa alındı", s == 201 and run.get("status") == "QUEUED", status=s)
        final = poll(token, rid)
        st = db_state(rid)
        record("A-03", "Worker ANALYZING aşamasında gerçek AST analizini çalıştırdı; sonuç GENERATED",
               final.get("status") == "GENERATED" and st["ast_status"] == "complete"
               and st["inputs"]["endpoint_summary"]["source_kind"] == "ast_analysis",
               api_status=final.get("status"), ast_status=st["ast_status"], ast_stats=st["ast_stats"])
        record("A-04", "AST çıktısı Project/AnalysisRun ile ilişkili", st["ast_context"] == {
            "project_id": proj["id"], "analysis_run_id": rid, "source_type": "ARCHIVE"}, context=st["ast_context"])
        record("A-05", "Endpoint kayıtları (yol×metot) ve beş HTTP metodu",
               st["endpoint_rows"] == 12 and st["endpoint_methods"] == FIVE, rows=st["endpoint_rows"],
               methods=st["endpoint_methods"])
        record("A-06", "Kural tabanlı üretim + H6-04 doğrulaması; testler Endpoint kayıtlarına bağlı",
               st["generated"] == 38 and st["generated_methods"] == FIVE and st["linked"] == 36,
               generated=st["generated"], linked=st["linked"], valid=st["valid"],
               note="2 test 405 (metot desteklenmiyor) senaryosu: o metot için Endpoint kaydı yoktur")
        record("A-07", "Üretildi ≠ çalıştırıldı: TestExecution yok", st["executions"] == 0 and st["status"] ==
               "GENERATED", executions=st["executions"])
        report = json.loads(orm("import json;from core.models import AnalysisRun;"
                                f"print(json.dumps(AnalysisRun.objects.get(pk={rid}).ast_results,ensure_ascii=False,"
                                "sort_keys=True))"))
        for k in ("project_id", "analysis_run_id"):  # örnek dosyada çalıştırmaya özgü kimlikler sabitlenir
            report["context"][k] = f"<{k}>"
        (EVIDENCE / "sample_app_ast_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        record("A-08", "Kaydedilen AST raporunda gizli değer yok",
               "dev-insecure-h3-01" not in json.dumps(report), secret_key=report["settings"]["values"]["SECRET_KEY"])

        # İkinci çalıştırma: aynı proje, HYBRID + anahtarsız → kural tabanlı fallback (LLM çağrısı yok).
        s, run2 = call("POST", "/api/analysis-runs/", token, {"project": proj["id"], "method": "HYBRID",
                                                              "llm_provider": "GROQ",
                                                              "llm_model": "openai/gpt-oss-120b"})
        st2 = db_state(run2["id"]) if s == 201 and poll(token, run2["id"]) else {}
        record("A-09", "HYBRID (anahtar yok) → kural tabanlı fallback; AST yine gerçek",
               st2.get("status") == "GENERATED" and st2["generation"]["fallback_applied"] is True
               and st2["inputs"]["input_source"] == "ast_analysis", status=s, generation=st2.get("generation"))

        # Fixture verisi olmayan gerçek proje (H5-06 demo arşivi): uydurma veri yok, kontrollü hata.
        s, demo = upload(token, "H6-07 demo (fixture yok)", without_fixtures(DEMO_ZIP.read_bytes()))
        # Hafta 6 nihai denetimi: referanssız proje API'de reddedilir; fixture eksikliğini ölçmek için demo
        # referansı yüklenir (referans dosyası değiştirilmez).
        for item in json.loads((DEMO_ZIP.parent / "referans-gereksinimler.json").read_text(encoding="utf-8")):
            call("POST", "/api/reference-requirements/", token, {**item, "project": demo["id"], "source": "JSON_UPLOAD"})
        s, run3 = call("POST", "/api/analysis-runs/", token, {"project": demo["id"], "method": "RULE_BASED"})
        f3 = poll(token, run3["id"])
        st3 = db_state(run3["id"])
        record("A-10", "Test verisi olmayan proje: AST çalışır, üretim FIXTURE_DATA_MISSING ile dürüstçe başarısız",
               f3.get("status") == "FAILED" and f3.get("error_code") == "FIXTURE_DATA_MISSING"
               and st3["ast_stats"]["endpoints"] == 3 and st3["generated"] == 0,
               error_code=f3.get("error_code"), ast_stats=st3["ast_stats"], endpoint_rows=st3["endpoint_rows"])

        record("A-11", "Bağımsız referans, senaryolar, elle özet ve kaynak dosyalar değişmedi",
               sha(REFERENCE) == ref_before
               and sha(sorted(p for p in SAMPLE_APP.rglob("*.py") if "__pycache__" not in p.parts)) == src_before,
               reference=sha(REFERENCE))
        log = (work / "worker.log").read_text(encoding="utf-8", errors="replace")
        record("A-12", "Worker logunda gizli değer/parola yok", password not in log and "dev-insecure" not in log)
    finally:
        for name in ("api", "worker", "redis"):
            stop(name)
        cleanup()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "real_integration_results.json").write_text(json.dumps({
        "issue": 76, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "llm_calls": 0, "passed": sum(r["status"] == "PASS" for r in results), "total": len(results),
        "results": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(r["status"] == "PASS" for r in results) else 1


if __name__ == "__main__":
    ENV = dict(os.environ)
    ENV.update({"CELERY_BROKER_URL": f"redis://127.0.0.1:{REDIS_PORT}/0",
                "CELERY_RESULT_BACKEND": f"redis://127.0.0.1:{REDIS_PORT}/0", "CELERY_TASK_ALWAYS_EAGER": "false",
                "GROQ_API_KEY": "", "GEMINI_API_KEY": "", "OLLAMA_BASE_URL": ""})
    sys.exit(main())

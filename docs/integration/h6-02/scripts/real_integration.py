"""H6-02 / Issue #46 — gerçek bileşenlerle entegrasyon provası.

Bileşenler: Django/DRF (``runserver``), PostgreSQL (backend/.env), **gerçek Redis broker**, **gerçek Celery
worker**, H6-01 üretim servisi, H6-04 doğrulama modülü. Mock veya eager kullanılmaz. İsteğe bağlı olarak
gerçek Groq çağrısı yapılır (``--groq``; anahtar süreç ortamından okunur, hiçbir çıktıya yazılmaz).

Senaryolar: iki kullanıcıyla sahiplik, geçersiz istekler (kayıt/görev yok), geçerli istek → kuyruk → worker
→ ``GENERATED``, eş zamanlı iki istek (tek kayıt), broker kapalıyken 503 + ``QUEUE_ERROR``, (``--groq``)
izin listesinde olup sağlayıcıda bulunmayan model → ``LLM_MODEL_NOT_FOUND`` ve sınırlı gerçek LLM üretimi.

Kullanım (depo kökünden; PostgreSQL ayakta, backend/.env hazır):

    python docs/integration/h6-02/scripts/real_integration.py [--groq]

Çıktı: ``docs/integration/h6-02/evidence/real_integration_results.json`` (token/parola içermez).
Betik oluşturduğu test kullanıcılarını ve projelerini sonda siler.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
BACKEND = REPO / "backend"
OUT = REPO / "docs/integration/h6-02/evidence/real_integration_results.json"
REDIS_PORT = 6391
GEMINI_CANARY = "AIzaCANARYworkerLogRedaction0123456789"
API = "http://127.0.0.1:8031"
USERS = ("h602_kullanici_a", "h602_kullanici_b")

results: list[dict] = []
procs: dict[str, subprocess.Popen] = {}


def record(sid: str, title: str, ok: bool, **detail):
    results.append({"id": sid, "title": title, "status": "PASS" if ok else "FAIL", "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'} {sid} {title} {json.dumps(detail, ensure_ascii=False)[:300]}")


def call(method, path, token=None, body=None, ctype="application/json", timeout=60):
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = ctype
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, status, hdrs = r.read(), r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        raw, status, hdrs = e.read(), e.code, dict(e.headers)
    elapsed = round(time.perf_counter() - started, 2)
    try:
        payload = json.loads(raw or b"{}")
    except ValueError:
        payload = {"_raw": raw[:200].decode("utf-8", "replace")}
    return status, payload, hdrs, elapsed


def env(base: dict) -> dict:
    e = dict(os.environ)
    e.update(base)
    return e


def orm(code: str) -> str:
    """Backend ORM'inde kısa bir sorgu çalıştırır (DB doğrulaması için)."""
    out = subprocess.run([sys.executable, "manage.py", "shell", "-c", code], cwd=BACKEND, env=ENV,
                         capture_output=True, text=True, timeout=120)
    return out.stdout.strip().splitlines()[-1] if out.stdout.strip() else out.stderr[-300:]


def start(name, args, cwd, log):
    fh = open(log, "w")
    procs[name] = subprocess.Popen(args, cwd=cwd, env=ENV, stdout=fh, stderr=subprocess.STDOUT,
                                   start_new_session=True)


def stop(name):
    p = procs.pop(name, None)
    if p and p.poll() is None:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)


def wait_http(path, expect, seconds=60):
    for _ in range(seconds * 2):
        try:
            if call("GET", path)[0] == expect:
                return True
        except OSError:
            pass
        time.sleep(0.5)
    return False


def poll_run(token, run_id, seconds=240):
    status, data = None, {}
    for _ in range(seconds):
        status, data, _, _ = call("GET", f"/api/analysis-runs/{run_id}/", token)
        if data.get("status") in ("GENERATED", "FAILED", "COMPLETED", "CANCELLED"):
            return data
        time.sleep(1)
    return data


def cleanup() -> None:
    """Betiğin test kullanıcılarını ve projelerini siler (aktif analizler önce sonlandırılır)."""
    print(orm("from django.contrib.auth import get_user_model as g;from django.utils import timezone;"
              "from core.models import Project,AnalysisRun;"
              f"q=AnalysisRun.objects.filter(project__owner__username__in={list(USERS)!r},status__in=AnalysisRun.ACTIVE_STATUSES);"
              "q.update(status='CANCELLED',finished_at=timezone.now());"
              f"Project.objects.filter(owner__username__in={list(USERS)!r}).delete();"
              f"g().objects.filter(username__in={list(USERS)!r}).delete();print('temizlendi')"))


def main(use_groq: bool) -> int:
    work = Path(tempfile.mkdtemp(prefix="h602_"))
    passwords = {u: secrets.token_urlsafe(16) for u in USERS}
    cleanup()  # önceki yarım kalmış koşunun verisi
    try:
        start("redis", ["redis-server", "--port", str(REDIS_PORT), "--save", "", "--appendonly", "no"], work,
              work / "redis.log")
        time.sleep(1)
        start("worker", [sys.executable, "-m", "celery", "-A", "config", "worker", "-l", "info", "-c", "2",
                         "--without-gossip", "--without-mingle"], BACKEND, work / "worker.log")
        start("api", [sys.executable, "manage.py", "runserver", "127.0.0.1:8031", "--noreload"], BACKEND,
              work / "api.log")
        if not wait_http("/api/auth/me/", 401):
            print("API başlamadı")
            return 2
        time.sleep(4)  # worker hazır olsun

        vendor = orm("from django.db import connection; print(connection.vendor)")
        record("R-00", "Backend gerçek PostgreSQL'e bağlı; broker gerçek Redis", vendor == "postgresql",
               vendor=vendor, broker=f"redis://127.0.0.1:{REDIS_PORT}/0", worker="celery (gerçek süreç)")

        orm("from django.contrib.auth import get_user_model as g;U=g();"
            + "".join(f"u,_=U.objects.get_or_create(username='{u}');u.set_password('{p}');u.save();"
                      for u, p in passwords.items()) + "print('ok')")
        tok = {}
        for u in USERS:
            s, body, _, _ = call("POST", "/api/auth/login/", body={"username": u, "password": passwords[u]})
            tok[u] = body.get("access")
        a, b = tok[USERS[0]], tok[USERS[1]]
        record("R-01", "İki bağımsız kullanıcı JWT ile giriş yaptı", bool(a and b))

        zips = REPO / "docs/demo/h5-06/demo-verileri/ornek-proje.zip"
        boundary = "----h602"
        def multipart(name):
            parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="name"\r\n\r\n{name}\r\n'.encode(),
                     f'--{boundary}\r\nContent-Disposition: form-data; name="archive"; filename="p.zip"\r\n'
                     f"Content-Type: application/zip\r\n\r\n".encode(), zips.read_bytes(), f"\r\n--{boundary}--\r\n".encode()]
            return b"".join(parts)
        created = [call("POST", "/api/projects/", t, multipart(n), f"multipart/form-data; boundary={boundary}")
                   for t, n in ((a, "H6-02 A projesi"), (b, "H6-02 B projesi"))]
        if any(c[0] != 201 for c in created):
            record("R-01b", "Örnek proje yükleme", False, responses=[(c[0], c[1]) for c in created])
            return 1
        pa, pb = created[0][1]["id"], created[1][1]["id"]
        # H6-06 / #50: üretim beklenen sonuçları projenin bağımsız referansından alır (H5-06 demo referansı;
        # arşiv artık gerçek AST için fixture verisi de taşır). Referans, frontend gibi kayıt kayıt yüklenir.
        reference = json.loads((REPO / "docs/demo/h5-06/demo-verileri/referans-gereksinimler.json").read_text("utf-8"))
        uploaded = [call("POST", "/api/reference-requirements/", t, {**item, "project": p, "source": "JSON_UPLOAD"})[0]
                    for t, p in ((a, pa), (b, pb)) for item in reference]
        record("R-01c", "Bağımsız referans JSON'u (5 metot) her iki projeye API ile yüklendi",
               uploaded and all(st == 201 for st in uploaded), uploaded=len(uploaded))

        count = lambda: int(orm("from core.models import AnalysisRun; print(AnalysisRun.objects.count())"))
        before = count()
        s, body, _, _ = call("POST", "/api/analysis-runs/", b, {"project": pa, "method": "RULE_BASED"})
        record("R-02", "B kullanıcısı A'nın projesinde üretim başlatamaz (kayıt/görev yok)",
               s == 400 and "project" in body.get("errors", {}) and count() == before, status=s, code=body.get("code"))

        bad = [({"project": pa, "method": "MAGIC"}, "method"),
               ({"project": pa, "method": "DIRECT_LLM", "llm_provider": "GROQ", "llm_model": "gizli-model"}, "llm_model"),
               ({"project": pa, "method": "RULE_BASED", "api_key": "x"}, "api_key")]
        oks = []
        for payload, field in bad:
            s, body, _, _ = call("POST", "/api/analysis-runs/", a, payload)
            oks.append(s == 400 and field in body.get("errors", {}))
        s, body, _, _ = call("POST", "/api/analysis-runs/", a, b"{bozuk", "application/json")
        oks.append(s == 400 and body.get("code") == "parse_error")
        record("R-03", "Geçersiz istekler 400 + standart gövde; veritabanında kayıt oluşmadı",
               all(oks) and count() == before, cases=len(oks))

        s, body, hdrs, el = call("POST", "/api/analysis-runs/", a, {"project": pa, "method": "RULE_BASED"})
        rid = body.get("id")
        record("R-04", "Geçerli istek 201 (kuyrukta) + celery_task_id + X-Request-ID",
               s == 201 and body.get("status") in ("QUEUED", "ANALYZING", "GENERATING", "GENERATED")
               and bool(body.get("celery_task_id")) and bool(hdrs.get("X-Request-ID")),
               status=s, initial_status=body.get("status"), elapsed_s=el)
        s2, body2, _, _ = call("POST", "/api/analysis-runs/", a, {"project": pa, "method": "RULE_BASED"})
        record("R-05", "Aynı proje için aktif analiz varken ikinci istek 409",
               s2 == 409 and body2.get("code") == "active_run_exists", status=s2)
        final = poll_run(a, rid)
        ref_source = orm("from core.models import AnalysisRun;"
                         f"print(AnalysisRun.objects.get(pk={rid}).processing_metadata['generation']['inputs']"
                         "['reference']['source'])") if final.get("status") == "GENERATED" else ""
        record("R-06", "Gerçek worker görevi işledi: gerçek AST + proje referansı → GENERATED, yürütme durumu yok",
               final.get("status") == "GENERATED" and final.get("generated_test_count", 0) > 0
               and ref_source == "project_reference",
               status=final.get("status"), generated=final.get("generated_test_count"), reference_source=ref_source,
               error_code=final.get("error_code"))

        # eş zamanlı iki istek (B'nin projesi)
        res = []
        barrier = threading.Barrier(2)
        def fire():
            barrier.wait()
            res.append(call("POST", "/api/analysis-runs/", b, {"project": pb, "method": "RULE_BASED"})[0])
        ts = [threading.Thread(target=fire) for _ in range(2)]
        [t.start() for t in ts]
        [t.join(60) for t in ts]
        runs_b = int(orm(f"from core.models import AnalysisRun; print(AnalysisRun.objects.filter(project_id={pb}).count())"))
        record("R-07", "Eş zamanlı iki istek: tam olarak bir kayıt (201 + 409)",
               sorted(res) == [201, 409] and runs_b == 1, statuses=sorted(res), runs=runs_b)
        poll_run(b, int(orm(f"from core.models import AnalysisRun; print(AnalysisRun.objects.get(project_id={pb}).id)")))

        if use_groq:
            s, body, _, _ = call("POST", "/api/analysis-runs/", a, {"project": pa, "method": "DIRECT_LLM",
                                 "llm_provider": "GROQ", "llm_model": "llama-3.3-70b-versatile", "fallback_enabled": False})
            fin = poll_run(a, body.get("id")) if s == 201 else {}
            record("R-08", "Gerçek Groq: yöneticinin izin listesine eklediği (GROQ_ALLOWED_MODELS) ama sağlayıcıda "
                   "olmayan model → LLM_MODEL_NOT_FOUND",
                   fin.get("status") == "FAILED" and fin.get("error_code") == "LLM_MODEL_NOT_FOUND",
                   status=fin.get("status"), error_code=fin.get("error_code"), error_message=fin.get("error_message"))
            run_id = orm("from core.models import AnalysisRun,Project;from core.serializers import "
                         "ReferenceRequirementSerializer as S;"
                         f"snap=list(S(Project.objects.get(pk={pa}).reference_requirements.filter(is_active=True),"
                         "many=True).data);"
                         f"r=AnalysisRun.objects.create(project_id={pa},method='DIRECT_LLM',llm_provider='GROQ',"
                         "llm_model='openai/gpt-oss-120b',fallback_enabled=False,requirements_snapshot=snap);print(r.id)")
            orm("from core.tasks import run_test_generation as t;"
                f"print(t.apply_async(args=[{run_id}], kwargs={{'limit': 3}}).id)")
            fin = poll_run(a, int(run_id))
            meta = orm("import json;from core.models import AnalysisRun;"
                       f"g=AnalysisRun.objects.get(pk={run_id}).processing_metadata.get('generation',{{}});"
                       "print(json.dumps({k:g.get(k) for k in ('method_used','provider_used','model_used','fallback_applied')}))")
            # Not: API yolu bütün senaryoları (38 LLM çağrısı) üretir; kota için bu adım kaydı ORM ile oluşturup
            # görevi gerçek broker/worker üzerinden `limit=3` ile yayınlar (API doğrulaması R-02..R-08'de sınandı).
            record("R-09", "Gerçek Groq ile sınırlı LLM üretimi (3 senaryo; gerçek broker + worker, API dışı tetikleme)",
                   fin.get("status") == "GENERATED" and fin.get("generated_test_count") == 3,
                   status=fin.get("status"), generated=fin.get("generated_test_count"), generation=json.loads(meta))

        # Worker sürecinde gizli değer maskelemesi: Gemini anahtarı olarak sentetik canary verilir; LiteLLM bu
        # anahtarı istek URL'sine koyar (ağ politikası Gemini'yi engellerse hata metni URL'yi içerebilir).
        s, body, _, _ = call("POST", "/api/analysis-runs/", b, {"project": pb, "method": "DIRECT_LLM",
                             "llm_provider": "GEMINI", "llm_model": "gemini-1.5-flash", "fallback_enabled": False})
        gem = poll_run(b, body.get("id")) if s == 201 else {}
        worker_log = (work / "worker.log").read_text(errors="replace")
        meta = orm("import json;from core.models import AnalysisRun;"
                   f"print(json.dumps(AnalysisRun.objects.get(pk={body.get('id')}).processing_metadata.get('failure',{{}})))") \
            if s == 201 else "{}"
        record("R-12", "Worker logunda ve hata kaydında sahte Gemini anahtarı (canary) maskelenmiş",
               s == 201 and gem.get("status") == "FAILED" and GEMINI_CANARY not in worker_log
               and GEMINI_CANARY not in meta and GEMINI_CANARY not in json.dumps(gem),
               error_code=gem.get("error_code"), canary_in_raw_technical_masked=("***" in meta))

        # broker kapalı (son adım)
        stop("redis")
        time.sleep(1)
        s, body, _, el = call("POST", "/api/analysis-runs/", b, {"project": pb, "method": "RULE_BASED"}, timeout=120)
        record("R-10", "Redis kapalı: 503 queue_unavailable, kayıt FAILED/QUEUE_ERROR, yanıltıcı başarı yok",
               s == 503 and body.get("code") == "queue_unavailable"
               and body.get("analysis_run", {}).get("error_code") == "QUEUE_ERROR" and "request_id" in body,
               status=s, elapsed_s=el, run_status=body.get("analysis_run", {}).get("status"))

        logs = "".join((work / f).read_text(errors="replace") for f in ("api.log", "worker.log"))
        leaked = [p for p in [*passwords.values(), *(t for t in tok.values() if t), GEMINI_CANARY] if p in logs]
        record("R-11", "API/worker loglarında parola, JWT veya canary anahtar yok", not leaked,
               checked_logs=["api.log", "worker.log"])
        return 0 if all(r["status"] == "PASS" for r in results) else 1
    finally:
        for name in list(procs):
            stop(name)
        cleanup()
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "components": ["Django/DRF runserver", "PostgreSQL", "Redis (gerçek)", "Celery worker (gerçek)",
                           "H6-01 üretim servisi", "H6-04 doğrulama"] + (["Groq (gerçek)"] if use_groq else []),
            "passed": sum(r["status"] == "PASS" for r in results), "failed": sum(r["status"] == "FAIL" for r in results),
            "results": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--groq", action="store_true", help="sınırlı gerçek Groq çağrıları (anahtar ortamda olmalı)")
    args = ap.parse_args()
    ENV = env({"CELERY_BROKER_URL": f"redis://127.0.0.1:{REDIS_PORT}/0",
               "CELERY_RESULT_BACKEND": f"redis://127.0.0.1:{REDIS_PORT}/0", "CELERY_TASK_ALWAYS_EAGER": "false",
               # R-08: isterlerdeki model yönetici tarafından izin listesine eklenmiş gibi (sağlayıcıda yok).
               "GROQ_ALLOWED_MODELS": "openai/gpt-oss-120b,llama-3.3-70b-versatile",
               "GEMINI_API_KEY": GEMINI_CANARY})
    if args.groq and not ENV.get("GROQ_API_KEY"):
        # Bu ortamda anahtar ağ proxy'si tarafından yalnızca api.groq.com isteklerine eklenir; süreçte gerçek
        # değer bulunmaz. Yer tutucu, LiteLLM'in istemci tarafı "anahtar yok" kontrolünü geçmesi içindir.
        ENV["GROQ_API_KEY"] = "proxy-injected"
    sys.exit(main(args.groq))

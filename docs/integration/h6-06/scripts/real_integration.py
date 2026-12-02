"""H6-06 / Issue #50 — AI servis entegrasyonunun gerçek bileşenlerle uçtan uca provası.

Bileşenler: Django/DRF (``runserver``), PostgreSQL (backend/.env), gerçek Redis broker, gerçek Celery worker,
gerçek AST analizi (H6-07), H6-01 üretimi, H6-04 doğrulaması, H6-03 kayıtları. Mock/eager yoktur. Altyapı
yardımcıları (süreç başlatma, API çağrısı, ZIP yükleme, durum sorgulama) H6-07 provasından içe aktarılır.

İki proje: ``kutuphane_api`` (farklı URL/view/model adları + bağımsız referans JSON'u) ve ``sample_app``
(referanssız → kontrollü H3-03 ground truth). ``--groq`` ile sınırlı gerçek Groq çağrısı yapılır (HYBRID,
``limit=3``); anahtar süreç ortamında yoksa ağ proxy'sinin eklemesi için yer tutucu kullanılır ve hiçbir çıktıya
yazılmaz. Gemini anahtarsız (yapılandırma hatası → fallback) ve Ollama kapalı bir porta yönlendirilir
(bağlantı hatası → ``LLM_CONNECTION``); gerçek kota tüketilerek hata üretilmez.

    python docs/integration/h6-06/scripts/real_integration.py [--groq]

Çıktılar (token/parola/gizli değer içermez): ``docs/integration/h6-06/evidence/real_integration_results.json``,
``kutuphane_ast_report.json``, ``api_examples.json``. Betik oluşturduğu kullanıcı ve projeleri sonda siler.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
import secrets
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("h607", REPO / "docs/integration/h6-07/scripts/real_integration.py")
h7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h7)

BACKEND = REPO / "backend"
EVIDENCE = REPO / "docs/integration/h6-06/evidence"
PROJECTS = BACKEND / "core/tests/ast_projects"
KUTUPHANE = PROJECTS / "kutuphane_api"
KTP_REF = PROJECTS / "references/kutuphane_api.json"
DEMO = REPO / "docs/demo/h5-06/demo-verileri"
REDIS_PORT = 6393
USERS = ("h606_kullanici_a", "h606_kullanici_b")
CANARY_SECRET = "h606-CANARY-secret-key-0123456789abcdef"
CANARY_DB = "h606CanaryDbParola42"
ROLE = {"anonymous": "anonim", "user": "kullanici", "owner": "sahip", "admin": "yonetici"}

h7.API = "http://127.0.0.1:8033"
h7.REDIS_PORT = REDIS_PORT
results = h7.results
record, call, orm, upload, poll, db_state = h7.record, h7.call, h7.orm, h7.upload, h7.poll, h7.db_state


def zip_dir(root: Path, prefix: str, patch: dict | None = None, drop_fixtures: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if not p.is_file() or "__pycache__" in p.parts or (drop_fixtures and "/fixtures/" in f"/{rel}"):
                continue
            data = p.read_bytes() + (patch or {}).get(rel, b"")
            zf.writestr(prefix + rel, data)
    return buf.getvalue()


def upload_refs(token, project_id, items):
    return [call("POST", "/api/reference-requirements/", token, {**i, "project": project_id,
                                                                  "source": "JSON_UPLOAD"})[0] for i in items]


def start_run(token, project_id, method="RULE_BASED", **extra):
    return call("POST", "/api/analysis-runs/", token, {"project": project_id, "method": method, **extra})


def poll_states(token, rid, seconds=240):
    """Durumu sık sorgular; gözlenen ardışık durumları döndürür (hızlı geçişler kaçabilir → DB ile tamamlanır)."""
    seen, data = [], {}
    for _ in range(seconds * 5):
        _s, data = call("GET", f"/api/analysis-runs/{rid}/", token)
        st = data.get("status")
        if st and (not seen or seen[-1] != st):
            seen.append(st)
        if st in ("GENERATED", "FAILED", "COMPLETED", "CANCELLED"):
            break
        time.sleep(0.2)
    return seen, data


def tests_of(rid) -> list[dict]:
    return json.loads(orm(
        "import json;from core.models import GeneratedTest as G;"
        f"print(json.dumps(list(G.objects.filter(analysis_run_id={rid}).values('requirement_code','role',"
        "'expected_status','generation_method','validation_status','repair_count','endpoint__path',"
        "'endpoint__view_name','generation_metadata__http_method'))))"))


def llm_calls(rid) -> list[dict]:
    return json.loads(orm(
        "import json;from core.models import LlmCall as L;"
        f"print(json.dumps(list(L.objects.filter(analysis_run_id={rid}).values('provider','model','status',"
        "'prompt_tokens','completion_tokens','generated_test_id'))))"))


def cleanup():
    names = ",".join(f"'{u}'" for u in USERS)
    orm("from django.contrib.auth import get_user_model as g;from django.utils import timezone;"
        "from core.models import Project,AnalysisRun;"
        f"AnalysisRun.objects.filter(project__owner__username__in=[{names}],status__in=AnalysisRun.ACTIVE_STATUSES)"
        ".update(status='CANCELLED',finished_at=timezone.now());"
        f"Project.objects.filter(owner__username__in=[{names}]).delete();"
        f"g().objects.filter(username__in=[{names}]).delete()")


def normalize(report: dict, ids: dict) -> dict:
    text = json.dumps(report, ensure_ascii=False)
    for key, value in ids.items():
        text = text.replace(f'"{key}": {value}', f'"{key}": "<{key}>"')
    return json.loads(text)


def main(use_groq: bool) -> int:
    work = Path(tempfile.mkdtemp(prefix="h606_"))
    passwords = {u: secrets.token_urlsafe(16) for u in USERS}
    watched = sorted(p for p in KUTUPHANE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    watched += [KTP_REF, DEMO / "referans-gereksinimler.json", DEMO / "ornek-proje.zip",
                REPO / "benchmarks/reference_cases/ground_truth.json"]
    before = h7.sha(watched)
    examples: dict = {}
    cleanup()
    try:
        h7.start("redis", ["redis-server", "--port", str(REDIS_PORT), "--save", "", "--appendonly", "no"], work,
                 work / "redis.log")
        time.sleep(1)
        h7.start("worker", [sys.executable, "-m", "celery", "-A", "config", "worker", "-l", "info", "-c", "2",
                            "--without-gossip", "--without-mingle"], BACKEND, work / "worker.log")
        h7.start("api", [sys.executable, "manage.py", "runserver", "127.0.0.1:8033", "--noreload"], BACKEND,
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
        record("E-00", "PostgreSQL + gerçek Redis + gerçek Celery worker; üretim girdisi 'ast'",
               vendor == "postgresql" and source == "ast", vendor=vendor, input_source=source,
               groq="gerçek (proxy anahtar ekler)" if use_groq else "kapalı")

        orm("from django.contrib.auth import get_user_model as g;U=g();"
            + "".join(f"u,_=U.objects.get_or_create(username='{u}');u.set_password('{p}');u.save();"
                      for u, p in passwords.items()) + "print('ok')")
        tok = {u: call("POST", "/api/auth/login/", body={"username": u, "password": passwords[u]})[1].get("access")
               for u in USERS}
        a, b = tok[USERS[0]], tok[USERS[1]]
        record("E-01", "İki bağımsız kullanıcı JWT ile giriş yaptı", bool(a and b))

        s1, pa = upload(a, "H6-06 kütüphane", zip_dir(KUTUPHANE, "kutuphane_api/"))
        s2, pb = upload(b, "H6-06 sample_app", h7.sample_zip())
        record("E-02", "İki farklı Django/DRF projesi ZIP olarak API ile yüklendi", s1 == s2 == 201,
               projects=["kutuphane_api", "sample_app"])

        refs = json.loads(KTP_REF.read_text("utf-8"))
        codes = upload_refs(a, pa["id"], refs)
        count_refs = lambda: int(orm("from core.models import ReferenceRequirement as R;"
                                     f"print(R.objects.filter(project_id={pa['id']}).count())"))
        bad_status, bad_body = call("POST", "/api/reference-requirements/", a, {
            "project": pa["id"], "requirement_code": "KTP-HATA", "category": "ACCESS_RULE", "title": "x",
            "expected_result": "x", "specification": {"schema_version": 1, "endpoint": "/api/kitaplar/",
                                                      "method": "TRACE", "expected_status_by_role": {"anonim": 401}}})
        examples["reference_invalid_400"] = bad_body
        record("E-03", "Bağımsız referans JSON'u (11 kayıt) yüklendi; geçersiz kayıt 400 ve veritabanına yazılmadı",
               all(c == 201 for c in codes) and bad_status == 400 and count_refs() == len(refs),
               uploaded=len(codes), invalid_status=bad_status, invalid_code=bad_body.get("code"))

        s, run = start_run(a, pa["id"])
        task_db = orm(f"from core.models import AnalysisRun as R;print(R.objects.get(pk={run.get('id')}).celery_task_id)")
        examples["create_run_201"] = {k: run.get(k) for k in ("id", "status", "method", "celery_task_id")}
        record("E-04", "Üretim isteği 201 QUEUED; celery_task_id API ve PostgreSQL'de aynı",
               s == 201 and run.get("status") == "QUEUED" and run.get("celery_task_id") == task_db,
               status=run.get("status"))
        states, final = poll_states(a, run["id"])
        st = db_state(run["id"])
        tests = tests_of(run["id"])
        spec = {i["requirement_code"]: i["specification"]["expected_status_by_role"] for i in refs
                if i["category"] == "ACCESS_RULE"}
        expected_ok = all(t["expected_status"] == spec["-".join(t["requirement_code"].split("-")[:2])][ROLE[t["role"]]]
                          for t in tests)
        timing = json.loads(orm("import json;from core.models import AnalysisRun as R;"
                                f"r=R.objects.get(pk={run['id']});print(json.dumps([r.created_at<=r.started_at<="
                                "r.finished_at]))"))
        examples["run_generated_200"] = {k: final.get(k) for k in ("id", "status", "method", "error_code",
                                                                   "generated_test_count", "started_at", "finished_at")}
        record("E-05", "Worker: QUEUED→ANALYZING→(GENERATING)→GENERATED; gerçek AST + proje referansı; testler referans "
               "değerleriyle", final.get("status") == "GENERATED" and st["inputs"]["reference"]["source"] ==
               "project_reference" and st["ast_stats"]["endpoints"] == 4 and st["endpoint_rows"] == 8
               and set(st["generated_methods"]) == set(h7.FIVE) and st["linked"] == st["generated"] > 0
               and expected_ok and st["executions"] == 0 and timing == [True],
               observed_states=states, generated=st["generated"], linked=st["linked"], executions=st["executions"],
               reference=st["inputs"]["reference"]["source"], skipped=st["inputs"]["reference"]["skipped"])
        report = json.loads(orm("import json;from core.models import AnalysisRun as R;"
                                f"print(json.dumps(R.objects.get(pk={run['id']}).ast_results))"))
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        (EVIDENCE / "kutuphane_ast_report.json").write_text(json.dumps(
            normalize(report, {"project_id": pa["id"], "analysis_run_id": run["id"]}), ensure_ascii=False,
            indent=2) + "\n", encoding="utf-8")
        examples["generated_tests_sample"] = tests[:3]

        tid = orm(f"from core.models import GeneratedTest as G;print(G.objects.filter(analysis_run_id={run['id']})"
                  ".first().pk)")
        rid_ref = orm(f"from core.models import ReferenceRequirement as R;print(R.objects.filter(project_id={pa['id']})"
                      ".first().pk)")
        n_runs = lambda: int(orm("from core.models import AnalysisRun as R;print(R.objects.count())"))
        before_runs = n_runs()
        denied = [call("GET", p, b)[0] for p in (f"/api/analysis-runs/{run['id']}/", f"/api/generated-tests/{tid}/",
                                                 f"/api/reference-requirements/{rid_ref}/", f"/api/projects/{pa['id']}/")]
        s_cross, cross_body = start_run(b, pa["id"])
        examples["cross_user_400"] = cross_body
        record("E-06", "B kullanıcısı A'nın analiz/test/referans/projesine erişemez (404); üretim başlatamaz (400)",
               denied == [404, 404, 404, 404] and s_cross == 400 and n_runs() == before_runs,
               statuses=denied, start_status=s_cross)

        s, runb = start_run(b, pb["id"])
        _states, finb = poll_states(b, runb["id"])
        stb = db_state(runb["id"])
        record("E-07", "Referanssız sample_app: kontrollü H3-03 ground truth (yalnızca içerik özeti eşleşirse)",
               finb.get("status") == "GENERATED" and stb["inputs"]["reference"]["source"] == "benchmark_ground_truth"
               and stb["generated"] == 38 and stb["executions"] == 0, generated=stb["generated"])

        if use_groq:
            rid = orm("from core.models import AnalysisRun,Project;from core.serializers import "
                      "ReferenceRequirementSerializer as S;"
                      f"snap=list(S(Project.objects.get(pk={pa['id']}).reference_requirements.filter(is_active=True),"
                      "many=True).data);"
                      f"r=AnalysisRun.objects.create(project_id={pa['id']},method='HYBRID',llm_provider='GROQ',"
                      "llm_model='openai/gpt-oss-120b',fallback_enabled=False,requirements_snapshot=snap);print(r.id)")
            orm(f"from core.tasks import run_test_generation as t;print(t.apply_async(args=[{rid}], "
                "kwargs={'limit': 3}).id)")
            _st, fin = poll_states(a, int(rid))
            stg, calls, tg = db_state(int(rid)), llm_calls(int(rid)), tests_of(int(rid))
            gen = json.loads(orm("import json;from core.models import AnalysisRun as R;"
                                 f"g=R.objects.get(pk={rid}).processing_metadata.get('generation',{{}});"
                                 "print(json.dumps({k:g.get(k) for k in ('method_requested','method_used',"
                                 "'provider_used','model_used','fallback_applied','diagnostics')}))"))
            ok_calls = [c for c in calls if c["status"] == "SUCCESS"]
            record("E-08", "Gerçek Groq (HYBRID, 3 senaryo): gerçek AST → LLM → H6-04 → PostgreSQL; LlmCall token ile",
                   fin.get("status") == "GENERATED" and gen["method_used"] == "HYBRID" and len(ok_calls) == 3
                   and all(c["provider"] == "GROQ" and c["prompt_tokens"] and c["completion_tokens"] for c in ok_calls)
                   and len(tg) == 3 and stg["inputs"]["reference"]["source"] == "project_reference",
                   generation=gen, llm_calls=len(calls),
                   tests=[{k: t[k] for k in ("requirement_code", "generation_method", "validation_status",
                                             "repair_count")} for t in tg])
            examples["groq_hybrid_llm_calls"] = calls
        else:
            record("E-08", "Gerçek Groq çağrısı (--groq verilmedi; çalıştırılmadı)", True, skipped=True)

        s, rg = start_run(a, pa["id"], "DIRECT_LLM", llm_provider="GEMINI",
                          llm_model=orm("from django.conf import settings;print(settings.LLM_PROVIDERS['gemini']['model'])"))
        _st, fg = poll_states(a, rg.get("id"))
        gen = json.loads(orm("import json;from core.models import AnalysisRun as R;"
                             f"g=R.objects.get(pk={rg.get('id')}).processing_metadata.get('generation',{{}});"
                             "print(json.dumps({k:g.get(k) for k in ('method_requested','method_used',"
                             "'fallback_applied','error_kind')}))"))
        cg = llm_calls(rg.get("id"))
        record("E-09", "Gemini yapılandırılmamış: kontrollü fallback (istenen/neden/kullanılan kayıtlı); başarılı "
               "LlmCall uydurulmadı", fg.get("status") == "GENERATED" and gen["fallback_applied"] is True
               and gen["method_requested"] == "DIRECT_LLM" and gen["method_used"] == "RULE_BASED"
               and [c["status"] for c in cg] == ["ERROR"], generation=gen, llm_calls=[c["status"] for c in cg])

        model_o = orm("from django.conf import settings;print(settings.LLM_PROVIDERS['ollama']['model'])")
        s, ro = start_run(a, pa["id"], "DIRECT_LLM", llm_provider="OLLAMA", llm_model=model_o, fallback_enabled=False)
        _st, fo = poll_states(a, ro.get("id"))
        co = llm_calls(ro.get("id"))
        examples["run_failed_llm_connection"] = {k: fo.get(k) for k in ("id", "status", "error_code", "error_message")}
        record("E-10", "Ollama erişilemez (kapalı port), fallback kapalı: FAILED + güvenli mesaj; test yok",
               s == 201 and fo.get("status") == "FAILED" and fo.get("error_code") in ("LLM_CONNECTION",
                                                                                     "LLM_UNAVAILABLE", "LLM_TIMEOUT")
               and not tests_of(ro.get("id")) and [c["status"] for c in co] in (["ERROR"], ["TIMEOUT"]),
               error_code=fo.get("error_code"), message=fo.get("error_message"))

        counts = lambda r: orm(f"from core.models import GeneratedTest as G,Endpoint as E;"
                               f"print(G.objects.filter(analysis_run_id={r}).count(),"
                               f"E.objects.filter(analysis_run_id={r}).count())")
        c_before = counts(run["id"])
        orm(f"from core.tasks import run_test_generation as t;print(t.apply_async(args=[{run['id']}]).id)")
        time.sleep(6)
        record("E-11", "Görev yeniden teslimi (aynı GENERATED kayıt): çoğaltma yok, durum değişmedi",
               counts(run["id"]) == c_before and db_state(run["id"])["status"] == "GENERATED", counts=c_before)

        # Hafta 6 nihai denetimi: referanssız proje API'de 400 `reference_missing` alır; kayıt/görev oluşmaz.
        s, p_noref = upload(a, "H6-06 kütüphane referanssız", zip_dir(KUTUPHANE, ""))
        runs_before = orm("from core.models import AnalysisRun as R;print(R.objects.count())")
        s1, r1 = start_run(a, p_noref["id"])
        runs_after = orm("from core.models import AnalysisRun as R;print(R.objects.count())")
        early_ok = (s1 == 400 and "ACCESS_RULE" in json.dumps(r1, ensure_ascii=False)
                    and runs_before == runs_after)
        s, p_nofx = upload(a, "H6-06 fixture yok", zip_dir(KUTUPHANE, "", drop_fixtures=True))
        upload_refs(a, p_nofx["id"], refs)
        s, r2 = start_run(a, p_nofx["id"])
        _st, f2 = poll_states(a, r2["id"])
        s, p_mis = upload(a, "H6-06 eşleşmeyen referans", zip_dir(KUTUPHANE, ""))
        upload_refs(a, p_mis["id"], [{"requirement_code": "SIP-01", "category": "ACCESS_RULE", "title": "Sipariş",
                                      "expected_result": "401", "specification": {
                                          "schema_version": 1, "endpoint": "/api/siparisler/", "method": "GET",
                                          "expected_status_by_role": {"anonim": 401}}}])
        s, r3 = start_run(a, p_mis["id"])
        _st, f3 = poll_states(a, r3["id"])
        examples["run_refused_reference_missing"] = {"status_code": s1, "body": r1}
        got = ["REFERENCE_MISSING(400)" if early_ok else f"{s1}", f2.get("error_code"), f3.get("error_code")]
        none_generated = all(db_state(r)["generated"] == 0 for r in (r2["id"], r3["id"]))
        record("E-12", "Referans yok (API 400, kayıt yok) / fixture yok / referans eşleşmiyor → dürüst FAILED",
               got == ["REFERENCE_MISSING(400)", "FIXTURE_DATA_MISSING", "REFERENCE_INVALID"] and none_generated,
               error_codes=got)

        patch = {"kutuphane_projesi/settings.py": (f'\nSECRET_KEY = "{CANARY_SECRET}"\n'
                                                   f'DATABASE_URL = "postgres://u:{CANARY_DB}@db:5432/x"\n').encode()}
        s, p_can = upload(a, "H6-06 canary", zip_dir(KUTUPHANE, "", patch=patch))
        upload_refs(a, p_can["id"], refs)
        s, r4 = start_run(a, p_can["id"])
        _st, f4 = poll_states(a, r4["id"])
        blobs = [json.dumps(call("GET", f"/api/analysis-runs/{r4['id']}/", a)[1]),
                 json.dumps(call("GET", f"/api/generated-tests/?analysis_run={r4['id']}", a)[1]),
                 orm(f"import json;from core.models import AnalysisRun as R;r=R.objects.get(pk={r4['id']});"
                     "print(json.dumps([r.ast_results,r.processing_metadata]))"),
                 (work / "worker.log").read_text(errors="replace"), (work / "api.log").read_text(errors="replace")]
        leaked = [i for i, blob in enumerate(blobs) if CANARY_SECRET in blob or CANARY_DB in blob]
        record("E-13", "Projedeki sentetik gizli değerler API yanıtı, PostgreSQL kaydı ve loglarda yok",
               f4.get("status") == "GENERATED" and not leaked, leaked_in=leaked)

        logs = "".join((work / f).read_text(errors="replace") for f in ("api.log", "worker.log"))
        secrets_seen = [u for u, p in passwords.items() if p in logs] + [u for u, t in tok.items() if t and t in logs]
        record("E-14", "API/worker loglarında parola ve JWT yok", not secrets_seen)
        record("E-15", "Kaynak proje, referans JSON'ları, demo arşivi ve ground truth değişmedi (SHA-256)",
               h7.sha(watched) == before)
    finally:
        for name in ("api", "worker", "redis"):
            h7.stop(name)
        cleanup()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "api_examples.json").write_text(json.dumps(examples, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    (EVIDENCE / "real_integration_results.json").write_text(json.dumps({
        "issue": 50, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "real_llm": "groq (HYBRID, limit=3)" if use_groq else "yok",
        "passed": sum(r["status"] == "PASS" for r in results), "total": len(results), "results": results},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(r["status"] == "PASS" for r in results) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--groq", action="store_true", help="sınırlı gerçek Groq çağrısı (HYBRID, 3 senaryo)")
    args = ap.parse_args()
    ENV = dict(os.environ)
    ENV.update({"CELERY_BROKER_URL": f"redis://127.0.0.1:{REDIS_PORT}/0",
                "CELERY_RESULT_BACKEND": f"redis://127.0.0.1:{REDIS_PORT}/0", "CELERY_TASK_ALWAYS_EAGER": "false",
                "GEMINI_API_KEY": "", "OLLAMA_BASE_URL": "http://127.0.0.1:9"})
    if not args.groq:
        ENV["GROQ_API_KEY"] = ""
    elif not ENV.get("GROQ_API_KEY"):
        ENV["GROQ_API_KEY"] = "proxy-injected"  # gerçek değer yalnızca proxy'de; süreçte bulunmaz
    h7.ENV = ENV
    sys.exit(main(args.groq))

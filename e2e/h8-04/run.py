#!/usr/bin/env python3
"""H8-04 / #61 — Docker dağıtım ortamında uygulama loglarının ve hata izlemenin doğrulanması.

Çalışan bir Compose yığınına (frontend vekili üzerinden API) karşı gerçek senaryolar koşar ve backend/worker
container loglarını ``docker compose logs`` ile toplayıp denetler:

* LOG  — ortak JSON biçimi ve servis adları; log seviyesinin ortam değişkeniyle yönetimi; Docker log rotasyonu.
* AUTH — başarılı/başarısız giriş, hesap kilitleme, şifre sıfırlama isteği (kimlik bilgisi/e-posta/token yazılmadan).
* SCN  — başarılı analiz, geçersiz girdi, model hatası, fallback, sandbox zaman aşımı ve başarısız Celery görevi;
         her biri istek, AnalysisRun ve Celery görev kimlikleri üzerinden ilişkilendirilir.
* SEC  — gizli değerler (.env), kullanıcı parolaları, JWT'ler ve şifre sıfırlama token'ı toplanan loglarda yok.

Ortam geçersiz kılmaları yalnızca bu Compose projesinin worker container'ını geçici olarak yeniden oluşturur ve adım
sonunda ``.env`` ile özgün hâline döndürür. Örnek loglar (hesap kimlikleri maskelenmiş) kanıt dizinine yazılır.

Kullanım (depo kökünden, yığın ayaktayken):
    python e2e/h8-04/run.py --base http://127.0.0.1:18080 --mailpit http://127.0.0.1:18025 --out <dizin>
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)

REQUIRED_KEYS = {"ts", "level", "service", "logger", "event", "message", "request_id", "analysis_run_id", "task_id",
                 "fields"}
_ACCOUNT_ID_RE = re.compile(r"\borg_[A-Za-z0-9]{8,}|\bprojects/\d{6,}")
_OVERRIDABLE = {"SANDBOX_TOTAL_TIMEOUT_S", "CORE_LOG_LEVEL"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def scrub(text: str) -> str:
    return _ACCOUNT_ID_RE.sub("***", text)


class Report:
    def __init__(self):
        self.steps: list[dict] = []

    def step(self, sid: str, title: str, ok: bool, observed) -> bool:
        self.steps.append({"id": sid, "title": title, "result": "PASS" if ok else "FAIL", "observed": observed,
                           "utc": now()})
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}", flush=True)
        return ok


# ------------------------------------------------------------------------------------------ loglar
class Logs:
    """backend + worker loglarını toplar; worker yeniden oluşturulmadan önce anlık görüntü alınır."""

    def __init__(self, since: str):
        self.since = since
        self.saved: list[str] = []

    def _fetch(self, services: tuple[str, ...]) -> list[str]:
        res = vc.compose("logs", "--no-color", "--no-log-prefix", "--since", self.since, *services)
        return res.stdout.splitlines()

    def snapshot_worker(self) -> None:
        self.saved.extend(self._fetch(("worker",)))

    def lines(self) -> list[str]:
        seen, out = set(), []
        for ln in self.saved + self._fetch(("backend", "worker")):
            if ln not in seen:
                seen.add(ln)
                out.append(ln)
        return out

    def records(self) -> tuple[list[dict], list[str]]:
        recs, other = [], []
        for ln in self.lines():
            try:
                rec = json.loads(ln)
            except ValueError:
                if ln.strip():
                    other.append(ln)
                continue
            if isinstance(rec, dict):
                recs.append(rec)
        return recs, other


def by_run(records: list[dict], run_id: int) -> list[dict]:
    return [r for r in records if r.get("analysis_run_id") == run_id]


def events(records: list[dict], name: str) -> list[dict]:
    return [r for r in records if r.get("event") == name]


def recreate_worker(logs: Logs, overrides: dict | None = None) -> int:
    logs.snapshot_worker()
    env = {k: v for k, v in os.environ.items() if k not in _OVERRIDABLE}
    env.update(overrides or {})
    res = subprocess.run(["docker", "compose", "up", "-d", "--no-deps", "--force-recreate", "--wait", "worker"],
                         cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    return res.returncode


# ------------------------------------------------------------------------------------------ API
def call(api, method, path, token=None, body=None, headers=None, raw=None, content_type=None, timeout=60):
    hdrs = {"Accept": "application/json", **(headers or {})}
    data = raw
    if body is not None:
        data, content_type = json.dumps(body).encode(), "application/json"
    if content_type:
        hdrs["Content-Type"] = content_type
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(api.base + path, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, payload, rid = r.status, r.read(), r.headers.get("X-Request-ID")
    except urllib.error.HTTPError as e:
        status, payload, rid = e.code, e.read(), e.headers.get("X-Request-ID")
    try:
        return status, json.loads(payload or b"null"), rid
    except ValueError:
        return status, None, rid


def follow(api, token, run_id: int, timeout: float = 900) -> dict:
    end, run = time.time() + timeout, {}
    while time.time() < end:
        s, run, _ = call(api, "GET", f"/api/analysis-runs/{run_id}/", token)
        if s == 200:
            state = (run.get("execution") or {}).get("state")
            if run["status"] in ("COMPLETED", "FAILED") or (run["status"] == "GENERATED" and state
                                                            and state not in ("QUEUED", "RUNNING", "SCANNING")):
                return run
        time.sleep(1)
    return run


def upload(api, token, name: str, data: bytes):
    body, ctype = vc.multipart({"name": name, "description": "H8-04 log doğrulaması"}, "archive", "proje.zip", data)
    return call(api, "POST", "/api/projects/", token, raw=body, content_type=ctype, timeout=120)


def _patched_fixture(name_suffix: str, patch) -> bytes:
    src = zipfile.ZipFile(io.BytesIO(vc.zip_fixture()))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as out:
        for item in src.infolist():
            data = src.read(item)
            if item.filename.endswith(name_suffix):
                data = patch(data)
            out.writestr(item, data)
    return buf.getvalue()


def no_endpoint_fixture() -> bytes:
    """destek_api, URL yapılandırması boş: geçerli Django projesi ama statik analiz uç nokta bulamaz."""
    return _patched_fixture("destek_projesi/urls.py", lambda _: b"urlpatterns = []\n")


def slow_fixture() -> bytes:
    """destek_api + ayar modülünde 25 sn bekleme: sandbox'ta pytest toplaması süre sınırını aşar (gerçek zaman aşımı).
    Statik AST analizi kodu içe aktarmadığı için analiz/üretim etkilenmez."""
    return _patched_fixture("destek_projesi/settings.py", lambda data: data + (
        b"\nimport time as _h804_time  # H8-04: sandbox zaman asimi senaryosu\n_h804_time.sleep(25)\n"))


def start(api, token, project_id, method="RULE_BASED", provider=None, model=None, fallback=False, rid=None):
    body = {"project": project_id, "method": method, "fallback_enabled": fallback}
    if provider:
        body.update(llm_provider=provider, llm_model=model)
    return call(api, "POST", "/api/analysis-runs/", token, body=body, headers={"X-Request-ID": rid} if rid else None)


def add_references(api, token, project_id) -> int:
    refs = json.loads(vc.REFERENCE.read_text(encoding="utf-8"))
    return sum(call(api, "POST", "/api/reference-requirements/", token, body={**r, "project": project_id})[0] == 201
               for r in refs)


def chain(records: list[dict], run_id: int) -> dict:
    """Bir AnalysisRun'ın olay zinciri: durum geçişleri, görev kimlikleri, servisler, olay adları."""
    mine = by_run(records, run_id)
    return {
        "events": sorted({r["event"] for r in mine}),
        "transitions": [f'{r["fields"].get("from_status")}->{r["fields"].get("to_status")}'
                        for r in events(mine, "analysis.status_changed")],
        "task_ids": sorted({r["task_id"] for r in mine if r.get("task_id")}),
        "services": sorted({r["service"] for r in mine}),
        "levels": sorted({r["level"] for r in mine}),
    }


def write_sample(out: Path, name: str, recs: list[dict]) -> None:
    (out / "ornek-loglar").mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
    (out / "ornek-loglar" / f"{name}.jsonl").write_text(scrub(text), encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------------------ ana akış
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--mailpit", default="http://127.0.0.1:8025")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    since = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    logs, rep = Logs(since), Report()
    report: dict = {"report": "H8-04 / #61 dağıtım ortamında loglama ve hata izleme doğrulaması",
                    "started_utc": now(), "base": args.base}
    api = vc.Api(args.base)
    stamp = secrets.token_hex(3)
    secrets_seen: list[str] = []

    # ---------------------------------------------------------------- hazırlık
    user = {"username": f"h804_{stamp}", "password": secrets.token_urlsafe(18)}
    victim = {"username": f"h804_kilit_{stamp}", "password": secrets.token_urlsafe(18)}
    for u in (user, victim):
        vc.create_user(u["username"], u["password"])
        secrets_seen += [u["username"], u["password"]]
    s, body, login_rid = call(api, "POST", "/api/auth/login/", body=user)
    if s == 429:
        # Önceki bir paket (ör. H8-02 RATE-01) IP başına giriş sınırını doldurmuş olabilir. Sınır penceresi tamamen
        # boşalmadan devam edilirse aşağıdaki kilitleme denemeleri 401 yerine 429 alır ve AUTH adımı anlamsızlaşır.
        print("Giriş sınırı dolu (429); sınır penceresinin boşalması için 61 sn bekleniyor", flush=True)
        time.sleep(61)
        s, body, login_rid = call(api, "POST", "/api/auth/login/", body=user)
    if s != 200:
        raise SystemExit(f"Hazırlık girişi başarısız: HTTP {s}")
    token = body["access"]
    secrets_seen += [body["access"], body["refresh"]]
    s, proj, _ = upload(api, token, f"H8-04 destek_api {stamp}", vc.zip_fixture())
    refs = add_references(api, token, proj["id"])

    # ---------------------------------------------------------------- AUTH
    wrong = "Yanlis-" + secrets.token_urlsafe(10)
    secrets_seen.append(wrong)
    for _ in range(3):
        call(api, "POST", "/api/auth/login/", body={"username": victim["username"], "password": wrong})
    victim_email = victim["username"] + "@example.test"
    call(api, "POST", "/api/auth/password-reset/", body={"email": victim_email})
    reset_token = None
    try:
        with urllib.request.urlopen(args.mailpit.rstrip("/") + "/api/v1/messages?limit=20", timeout=10) as r:
            msgs = json.load(r).get("messages") or []
        mid = next(m["ID"] for m in msgs if any(t.get("Address") == victim_email for t in m.get("To") or []))
        with urllib.request.urlopen(args.mailpit.rstrip("/") + f"/api/v1/message/{mid}", timeout=10) as r:
            text = json.load(r).get("Text") or ""
        reset_token = re.search(r"token=([A-Za-z0-9\-_:]+)", text).group(1)
        secrets_seen.append(reset_token)
    except Exception as exc:  # noqa: BLE001 — token alınamazsa SEC adımında belirtilir
        report["mailpit_error"] = type(exc).__name__
    time.sleep(2)
    recs, _ = logs.records()
    ok_login = [r for r in events(recs, "auth.login.succeeded") if r.get("request_id") == login_rid]
    failed = events(recs, "auth.login.failed")
    locked = events(recs, "auth.account.locked")
    reset = events(recs, "auth.password_reset.requested")
    rep.step("AUTH-01", "Başarılı giriş istek kimliğiyle; başarısız denemeler, kilit ve şifre sıfırlama isteği loglanır",
             bool(ok_login) and len(failed) >= 3 and bool(locked) and bool(reset)
             and reset[-1]["fields"].get("emails_sent") == 1
             and len({r["fields"]["username_hash"] for r in failed[-3:]}) == 1,
             {"login_succeeded": len(ok_login), "login_failed": len(failed), "account_locked": len(locked),
              "password_reset_requested": [r["fields"] for r in reset][-1:], "reset_token_captured": bool(reset_token)})
    write_sample(out, "01-kimlik-dogrulama", ok_login + failed[-3:] + locked + reset[-1:])

    # ---------------------------------------------------------------- SCN-01 başarılı analiz
    rid = f"h804-basarili-{stamp}"
    s, run, got_rid = start(api, token, proj["id"], rid=rid)
    ok_run = follow(api, token, run["id"])
    time.sleep(2)
    recs, _ = logs.records()
    c = chain(recs, run["id"])
    mine = by_run(recs, run["id"])
    started_ev = events(mine, "analysis.started")
    done = events(mine, "execution.completed")
    gen = events(mine, "generation.completed")
    expected = ["QUEUED->ANALYZING", "ANALYZING->GENERATING", "GENERATING->GENERATED", "GENERATED->EXECUTING",
                "EXECUTING->SCANNING", "SCANNING->COMPLETED"]
    rep.step("SCN-01", "Başarılı analiz: istek → görev → durum geçişleri → üretim → sandbox → güvenlik zinciri",
             ok_run.get("status") == "COMPLETED" and got_rid == rid and bool(started_ev)
             and started_ev[0]["request_id"] == rid and c["transitions"] == expected and len(c["task_ids"]) == 2
             and c["services"] == ["backend", "worker"] and bool(gen) and bool(done)
             and done[0]["fields"]["system_errors"] == 0 and "DEBUG" not in c["levels"]
             and {"sandbox.container.started", "sandbox.container.finished", "sandbox.container.removed",
                  "security.scan.started", "security.findings.recorded", "celery.task.started",
                  "celery.task.completed", "ast.analysis.completed"} <= set(c["events"]),
             {"run_id": run["id"], "request_id": rid, **c,
              "generation": gen[0]["fields"] if gen else None,
              "execution": done[0]["fields"] if done else None})
    write_sample(out, "02-basarili-analiz", mine)

    # ---------------------------------------------------------------- SCN-02 geçersiz girdi
    s_bad, body_bad, rid_bad = upload(api, token, f"H8-04 gecersiz {stamp}", b"PK\x03\x04bozuk-zip")
    s_inv, body_inv, rid_inv = start(api, token, proj["id"], method="DIRECT_LLM", provider="GROQ",
                                     model="olmayan-model-h804")
    s_np, noref, _ = upload(api, token, f"H8-04 referanssiz {stamp}", vc.zip_fixture())
    s_nr, body_nr, rid_nr = start(api, token, noref["id"])
    s_ne, noep, _ = upload(api, token, f"H8-04 uc-noktasiz {stamp}", no_endpoint_fixture())
    add_references(api, token, noep["id"])
    s_r, run_ne, _ = start(api, token, noep["id"])
    fin_ne = follow(api, token, run_ne["id"]) if s_r == 201 else {}
    time.sleep(2)
    recs, _ = logs.records()
    rejected = [r for r in events(recs, "project.upload_rejected") if r.get("request_id") == rid_bad]
    http400 = [r for r in events(recs, "http.request") if r.get("request_id") in (rid_bad, rid_inv, rid_nr)]
    mine_ne = by_run(recs, run_ne.get("id")) if s_r == 201 else []
    inval = events(mine_ne, "generation.input_invalid")
    rep.step("SCN-02", "Geçersiz girdi: bozuk arşiv, izinli olmayan model, referanssız proje (400) ve uç noktası "
             "olmayan proje (worker'da endpoint çıkarımı hatası)",
             s_bad == 400 and bool(rejected) and s_inv == 400 and s_nr == 400 and len(http400) == 3
             and all(r["level"] == "WARNING" for r in http400) and fin_ne.get("error_code") == "AST_NO_ENDPOINTS"
             and bool(inval) and inval[0]["fields"]["stage"] == "endpoint_extraction",
             {"upload_status": s_bad, "upload_rejected": [r["fields"] for r in rejected],
              "invalid_model_status": s_inv, "no_reference_status": s_nr,
              "no_reference_code": (body_nr or {}).get("code"), "http_400_events": [r["fields"] for r in http400],
              "no_endpoint_run": run_ne.get("id"), "no_endpoint_error": fin_ne.get("error_code"),
              "input_invalid": [r["fields"] for r in inval]})
    write_sample(out, "03-gecersiz-girdi", rejected + http400 + mine_ne)

    # ---------------------------------------------------------------- SCN-03/04 model hatası ve fallback (Ollama durdu)
    vc.compose("stop", "ollama")
    s, run_e, _ = start(api, token, proj["id"], method="DIRECT_LLM", provider="OLLAMA", model="qwen2.5-coder:1.5b")
    fin_e = follow(api, token, run_e["id"])
    s, run_f, _ = start(api, token, proj["id"], method="DIRECT_LLM", provider="OLLAMA", model="qwen2.5-coder:1.5b",
                        fallback=True)
    fin_f = follow(api, token, run_f["id"])
    vc.compose("start", "ollama")
    time.sleep(2)
    recs, _ = logs.records()
    me, mf = by_run(recs, run_e["id"]), by_run(recs, run_f["id"])
    err_e, gen_fail = events(me, "llm.error"), events(me, "generation.failed")
    rep.step("SCN-03", "Model hatası (Ollama erişilemez, fallback kapalı): kategori, yeniden denemeler, ERROR",
             fin_e.get("error_code") == "LLM_CONNECTION" and bool(err_e)
             and err_e[0]["fields"]["category"] == "connection" and err_e[0]["fields"]["decision"] == "fail"
             and len(events(me, "llm.retry")) == 2 and bool(gen_fail) and gen_fail[0]["level"] == "ERROR",
             {"run_id": run_e["id"], "error_code": fin_e.get("error_code"),
              "llm_error": err_e[0]["fields"] if err_e else None, "retries": len(events(me, "llm.retry")),
              **chain(recs, run_e["id"])})
    fb, err_f = events(mf, "generation.fallback_applied"), events(mf, "llm.error")
    rep.step("SCN-04", "Kontrollü fallback: neden kategorisi ve son üretim yöntemi loglanır; analiz tamamlanır",
             fin_f.get("status") == "COMPLETED" and bool(fb) and fb[0]["fields"]["reason_category"] == "connection"
             and fb[0]["fields"]["method_used"] == "RULE_BASED" and bool(err_f)
             and err_f[0]["fields"]["decision"] == "fallback_rule_based",
             {"run_id": run_f["id"], "status": fin_f.get("status"), "fallback": fb[0]["fields"] if fb else None,
              **chain(recs, run_f["id"])})
    write_sample(out, "04-model-hatasi", me)
    write_sample(out, "05-fallback", mf)

    # ---------------------------------------------------------------- SCN-05 sandbox zaman aşımı (+ DEBUG seviyesi)
    rc = recreate_worker(logs, {"SANDBOX_TOTAL_TIMEOUT_S": "10", "CORE_LOG_LEVEL": "DEBUG"})
    s, slow, _ = upload(api, token, f"H8-04 yavas {stamp}", slow_fixture())
    add_references(api, token, slow["id"])
    s, run_t, _ = start(api, token, slow["id"])
    fin_t = follow(api, token, run_t["id"])
    time.sleep(2)
    recs, _ = logs.records()
    mt = by_run(recs, run_t["id"])
    to, fl = events(mt, "sandbox.timeout"), events(mt, "execution.failed")
    rep.step("SCN-05", "Sandbox zaman aşımı: timeout, kaynak temizliği ve sınıflandırılmış başarısızlık loglanır",
             rc == 0 and fin_t.get("error_code") == "EXECUTION_TIMEOUT" and bool(to)
             and bool(events(mt, "sandbox.container.removed")) and bool(fl)
             and fl[0]["fields"]["category"] == "sandbox_timeout",
             {"run_id": run_t["id"], "error_code": fin_t.get("error_code"),
              "timeout": to[0]["fields"] if to else None, "failed": fl[0]["fields"] if fl else None,
              **chain(recs, run_t["id"])})
    dbg = [r for r in mt if r["level"] == "DEBUG"]
    rep.step("LOG-02", "Log seviyesi ortam değişkeniyle yönetilir (CORE_LOG_LEVEL=DEBUG: DEBUG olaylar görünür; "
             "varsayılan INFO'da görünmez)", bool(dbg) and "DEBUG" not in chain(recs, run["id"])["levels"],
             {"debug_events_with_override": sorted({r["event"] for r in dbg}),
              "debug_events_default_run": [r["event"] for r in by_run(recs, run["id"]) if r["level"] == "DEBUG"]})
    write_sample(out, "06-sandbox-zaman-asimi", mt)
    rc_restore = recreate_worker(logs, None)

    # ---------------------------------------------------------------- SCN-06 başarısız Celery görevi
    task_id = f"h804-hatali-gorev-{stamp}"
    vc.compose("exec", "-T", "backend", "python", "manage.py", "shell", "-c",
               "from core.tasks import run_test_generation as t; "
               f"t.apply_async(args=['gecersiz-kimlik'], task_id='{task_id}')")
    time.sleep(8)
    recs, _ = logs.records()
    tf = [r for r in recs if r.get("task_id") == task_id]
    failed_ev = events(tf, "celery.task.failed")
    rep.step("SCN-06", "Başarısız Celery görevi görev kimliğiyle ERROR olarak loglanır",
             rc_restore == 0 and bool(failed_ev) and failed_ev[0]["level"] == "ERROR"
             and failed_ev[0]["fields"]["task"] == "core.tasks.run_test_generation",
             {"task_id": task_id, "events": [r["event"] for r in tf],
              "failed": failed_ev[0]["fields"] if failed_ev else None})
    write_sample(out, "07-basarisiz-celery-gorevi", tf)

    # ---------------------------------------------------------------- LOG-01 biçim, LOG-03 rotasyon
    recs, other = logs.records()
    bad = [r for r in recs if not REQUIRED_KEYS <= set(r)]
    rep.step("LOG-01", "backend ve worker uygulama logları ortak JSON şemasında; servis adları doğru",
             not bad and {r["service"] for r in recs} == {"backend", "worker"} and len(recs) > 50,
             {"json_records": len(recs), "missing_keys": len(bad), "services": sorted({r["service"] for r in recs}),
              "non_json_lines": len(other), "non_json_examples": other[:3],
              "events": len({r["event"] for r in recs})})
    # Beklenen ERROR kayıtları yalnızca kasıtlı tetiklenen hatalardır: SCN-03 üretim hatası ve SCN-06 görev hatası
    # (Celery'nin kendi izleme kaydı dahil). Başka bir ERROR, hata izlemeyi yanıltan sahte/beklenmeyen kayıttır.
    errs = [r for r in recs if r["level"] in ("ERROR", "CRITICAL")]
    unexpected = [r for r in errs if not (
        (r["event"] == "generation.failed" and r.get("analysis_run_id") == run_e["id"])
        or (r.get("task_id") == task_id and (r["event"] == "celery.task.failed" or r["logger"] == "celery.app.trace")))]
    rep.step("LOG-04", "ERROR kayıtları yalnızca gerçek hatalardan gelir (beklenmeyen/sahte ERROR yok)",
             bool(errs) and not unexpected,
             {"error_records": [(r["event"], r["logger"]) for r in errs],
              "unexpected": [(r["event"], r["logger"], r["message"][:120]) for r in unexpected]})
    rot = {}
    for svc in ("backend", "worker", "frontend", "postgres", "redis", "ollama", "socket-proxy", "sandbox-gate", "mailpit"):
        cid = vc.compose("ps", "-q", svc).stdout.strip()
        cfg = json.loads(subprocess.run(["docker", "inspect", "--format", "{{json .HostConfig.LogConfig}}", cid],
                                        capture_output=True, text=True).stdout or "{}") if cid else {}
        rot[svc] = cfg
    rep.step("LOG-03", "Docker log sürücüsü json-file; boyut ve dosya sayısı sınırlı (rotasyon)",
             all(v.get("Type") == "json-file" and v.get("Config", {}).get("max-size") == "10m"
                 and v.get("Config", {}).get("max-file") == "3" for v in rot.values()), rot)

    # ---------------------------------------------------------------- SEC-01 gizli değer taraması
    env_secrets = [v for k, v in _dotenv().items()
                   if v and len(v) >= 8 and re.search(r"KEY|SECRET|PASSWORD|TOKEN", k)]
    text = "\n".join(logs.lines())
    leaked_env = sum(v in text for v in env_secrets)
    leaked_user = [i for i, v in enumerate(secrets_seen) if v and v in text]
    rep.step("SEC-01", "Toplanan loglarda .env sırları, parolalar, kullanıcı adları, JWT ve sıfırlama token'ı yok",
             leaked_env == 0 and not leaked_user and not _ACCOUNT_ID_RE.search(text) and reset_token is not None,
             {"env_secrets_checked": len(env_secrets), "env_secret_hits": leaked_env,
              "session_values_checked": len(secrets_seen), "session_value_hits": len(leaked_user),
              "account_identifier_hits": len(_ACCOUNT_ID_RE.findall(text)), "reset_token_checked": bool(reset_token)})

    # Satır sonu boşlukları (Celery başlangıç bandı) kırpılır; kayıt içerikleri değişmez.
    (out / "tum-loglar.jsonl").write_text(scrub("\n".join(ln.rstrip() for ln in logs.lines()) + "\n"),
                                          encoding="utf-8", newline="\n")
    report["steps"] = rep.steps
    report["finished_utc"] = now()
    report["summary"] = {"total": len(rep.steps), "passed": sum(s["result"] == "PASS" for s in rep.steps)}
    (out / "h8-04-dogrulama.json").write_text(scrub(json.dumps(report, ensure_ascii=False, indent=2)) + "\n",
                                              encoding="utf-8", newline="\n")
    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0 if report["summary"]["passed"] == report["summary"]["total"] else 1


def _dotenv() -> dict:
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip("'\"")
    return values


if __name__ == "__main__":
    sys.exit(main())

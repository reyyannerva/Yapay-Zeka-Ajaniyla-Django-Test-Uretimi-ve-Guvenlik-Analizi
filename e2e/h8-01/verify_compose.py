#!/usr/bin/env python3
"""H8-01 / #58 — Docker Compose dağıtımının gerçek doğrulaması (yalnızca standart kütüphane).

Çalışan bir ``docker compose`` yığınına karşı, gerçek API ve gerçek container'larla şu adımları koşar:

  analyze  sağlık uçları → iki kullanıcı (rastgele parola, hiçbir yere yazılmaz) → JWT giriş → kontrollü
           ``destek_api`` projesinin arşivle yüklenmesi → bağımsız referans JSON → RULE_BASED analiz (Celery+Redis)
           → durum geçişleri → AST/üretim → socket proxy üzerinden gerçek Docker sandbox yürütmesi → güvenlik
           bulguları → sahiplik (B: 404, anonim: 401) → Ollama erişimi (backend ve worker'dan) → kalıcı arşiv
           dosyasının özet değeri. Sonraki faz için durum dosyası yazar.
  persist  (servisler ``docker compose down`` + ``up`` ile yeniden başlatıldıktan sonra) aynı kullanıcıyla
           giriş, proje/analiz/test/bulgu sayılarının ve arşiv dosyası özetinin korunduğunu doğrular.

Hiçbir sonuç uydurulmaz: her adım gözlenen değeri kaydeder; beklenti karşılanmazsa adım FAIL olur ve betik
sıfırdan farklı kodla çıkar. Kanıt dosyalarında parola, token veya gizli değer bulunmaz.

Kullanım (depo kökünde, yığın ayaktayken):
  python e2e/h8-01/verify_compose.py analyze --out docs/deployment/h8-01/evidence/e2e-analyze.json
  docker compose down && docker compose up -d --wait
  python e2e/h8-01/verify_compose.py persist --out docs/deployment/h8-01/evidence/e2e-persist.json
"""
from __future__ import annotations

import argparse
import io
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "experiments/h7_03_surprise_inputs/fixtures/destek_api"
REFERENCE = ROOT / "experiments/h7_03_surprise_inputs/references/destek_api.json"
TERMINAL = {"COMPLETED", "FAILED", "GENERATED", "CANCELLED"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Report:
    def __init__(self, phase: str):
        self.data = {"report": f"H8-01 Docker Compose doğrulaması ({phase})", "issue": "#58", "phase": phase,
                     "started_utc": now(), "steps": []}

    def step(self, sid: str, title: str, ok: bool, observed) -> bool:
        self.data["steps"].append({"id": sid, "title": title, "result": "PASS" if ok else "FAIL",
                                   "observed": observed, "utc": now()})
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}: {json.dumps(observed, ensure_ascii=False)[:300]}")
        return ok

    def finish(self, out: Path) -> int:
        steps = self.data["steps"]
        self.data["finished_utc"] = now()
        self.data["summary"] = {"total": len(steps), "passed": sum(s["result"] == "PASS" for s in steps)}
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{self.data['summary']['passed']}/{len(steps)} PASS -> {out}")
        return 0 if self.data["summary"]["passed"] == len(steps) else 1


class Api:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def call(self, method: str, path: str, token: str | None = None, body=None, *, raw: bytes | None = None,
             content_type: str | None = None, timeout: float = 60):
        headers = {"Accept": "application/json"}
        data = raw
        if body is not None:
            data, content_type = json.dumps(body).encode(), "application/json"
        if content_type:
            headers["Content-Type"] = content_type
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, payload = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, payload = e.code, e.read()
        try:
            return status, json.loads(payload or b"null")
        except ValueError:
            return status, None

    def login(self, username: str, password: str) -> str:
        status, body = self.call("POST", "/api/auth/login/", body={"username": username, "password": password})
        if status != 200:
            raise SystemExit(f"Giriş başarısız ({username}): HTTP {status}")
        return body["access"]


def compose(*args: str, stdin: str | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", *args], input=stdin, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=ROOT, env={**os.environ, **(env or {})}, timeout=300)


def create_user(username: str, password: str) -> None:
    code = ("import os; from django.contrib.auth import get_user_model; U=get_user_model(); "
            "u,_=U.objects.get_or_create(username=os.environ['TK_U']); u.set_password(os.environ['TK_P']); "
            "u.email=os.environ['TK_U']+'@example.test'; u.save(); print('ok')")
    res = compose("exec", "-T", "-e", "TK_U", "-e", "TK_P", "backend", "python", "manage.py", "shell", "-c", code,
                  env={"TK_U": username, "TK_P": password})
    if res.returncode != 0 or "ok" not in res.stdout:
        raise SystemExit(f"Kullanıcı oluşturulamadı: {res.stderr.strip()[-300:]}")


def archive_sha_in_volume(project_id: int) -> dict:
    """Arşiv dosyasının volume'daki gerçek baytlarından SHA-256 (worker container'ından okunur)."""
    code = ("import hashlib; from core.models import Project; p=Project.objects.get(pk=%d); "
            "f=p.source_archive; f.open('rb'); h=hashlib.sha256(f.read()).hexdigest(); f.close(); "
            "print(h, p.archive_sha256, f.name)" % project_id)
    res = compose("exec", "-T", "worker", "python", "manage.py", "shell", "-c", code)
    # Django 5.2 shell, otomatik içe aktarma bilgisini de stdout'a yazar; sonuç son satırdadır.
    lines = [ln for ln in res.stdout.strip().splitlines() if ln.strip()]
    parts = lines[-1].split() if lines else []
    if res.returncode != 0 or len(parts) != 3:
        return {"error": res.stderr.strip()[-300:]}
    return {"file_sha256": parts[0], "db_archive_sha256": parts[1], "storage_name": parts[2]}


def ollama_tags(service: str) -> dict:
    code = ("import json,os,urllib.request; r=urllib.request.urlopen(os.environ['OLLAMA_BASE_URL']+'/api/tags',"
            "timeout=10); print(json.dumps([m['name'] for m in json.load(r).get('models',[])]))")
    res = compose("exec", "-T", service, "python", "-c", code)
    try:
        return {"models": json.loads(res.stdout.strip().splitlines()[-1])}
    except (ValueError, IndexError):
        return {"error": (res.stderr or res.stdout).strip()[-300:]}


def zip_fixture() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(FIXTURE.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                z.write(p, "destek_api/" + p.relative_to(FIXTURE).as_posix())
    return buf.getvalue()


def multipart(fields: dict, file_field: str, filename: str, data: bytes) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
              f"Content-Type: application/zip\r\n\r\n".encode() + data + b"\r\n")
    out.write(f"--{boundary}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={boundary}"


def counts(api: Api, token: str, run_id: int, project_id: int) -> dict:
    def total(path):
        status, body = api.call("GET", path, token)
        if status != 200:
            return f"HTTP {status}"
        return body.get("count", len(body.get("results", []))) if isinstance(body, dict) else len(body)
    return {"generated_tests": total(f"/api/generated-tests/?analysis_run={run_id}"),
            "executions": total(f"/api/analysis-runs/{run_id}/executions/"),
            "findings": total(f"/api/analysis-runs/{run_id}/findings/"),
            "reference_requirements": total(f"/api/reference-requirements/?project={project_id}")}


def analyze(args) -> int:
    rep, api = Report("analyze"), Api(args.base)
    s, live = api.call("GET", "/api/health/live/")
    s2, ready = api.call("GET", "/api/health/ready/")
    rep.step("H8-E2E-01", "Sağlık uçları (live/ready)", s == 200 and s2 == 200 and ready.get("status") == "ok",
             {"live": [s, live], "ready": [s2, ready]})

    stamp = secrets.token_hex(3)
    users = {k: (f"h801_{k}_{stamp}", secrets.token_urlsafe(18)) for k in ("a", "b")}
    for name, pw in users.values():
        create_user(name, pw)
    token_a, token_b = (api.login(*users[k]) for k in ("a", "b"))
    rep.step("H8-E2E-02", "İki kullanıcı oluşturuldu ve JWT ile giriş yaptı (parolalar kaydedilmez)", True,
             {"users": [users["a"][0], users["b"][0]]})

    data = zip_fixture()
    body, ctype = multipart({"name": f"H8-01 destek_api {stamp}", "description": "H8-01 Compose doğrulaması"},
                            "archive", "destek_api.zip", data)
    s, proj = api.call("POST", "/api/projects/", token_a, raw=body, content_type=ctype, timeout=120)
    ok = s == 201 and proj.get("validation_status") == "VALID"
    rep.step("H8-E2E-03", "Kontrollü destek_api arşivi yüklendi (backend → archives volume)", ok,
             {"http": s, "project_id": (proj or {}).get("id"), "validation_status": (proj or {}).get("validation_status"),
              "archive_bytes": len(data)})
    if not ok:
        return rep.finish(args.out)
    pid = proj["id"]

    refs = json.loads(REFERENCE.read_text(encoding="utf-8"))
    created = []
    for r in refs:
        s, b = api.call("POST", "/api/reference-requirements/", token_a, body={**r, "project": pid})
        created.append(s)
    rep.step("H8-E2E-04", "Bağımsız referans JSON kuralları kaydedildi", all(c == 201 for c in created),
             {"posted": len(created), "http_201": created.count(201)})

    s, run = api.call("POST", "/api/analysis-runs/", token_a,
                      body={"project": pid, "method": "RULE_BASED", "fallback_enabled": True})
    ok = s == 201 and run.get("status") == "QUEUED"
    rep.step("H8-E2E-05", "RULE_BASED analiz kuyruğa alındı (API → Redis)", ok, {"http": s, "run": run})
    if not ok:
        return rep.finish(args.out)
    rid = run["id"]

    transitions, last, detail = [], None, {}
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        s, detail = api.call("GET", f"/api/analysis-runs/{rid}/", token_a)
        st = (detail or {}).get("status")
        if st != last:
            transitions.append({"status": st, "utc": now()})
            last = st
        if st in TERMINAL and not (st == "GENERATED" and (detail.get("execution") or {}).get("state") not in
                                   (None, "UNAVAILABLE", "FAILED", "SKIPPED")):
            break
        time.sleep(0.5)
    statuses = [t["status"] for t in transitions]
    # SCANNING bir saniyeden kısa sürebilir (CI); örneklemede görülmezse taramanın gerçekleştiği çalışma kaydındaki
    # güvenlik araç durumlarından doğrulanır, görülürse EXECUTING'den sonra gelmelidir.
    tools = ((detail or {}).get("security") or {}).get("tools") or {}
    scanned = ("SCANNING" in statuses and statuses.index("EXECUTING") < statuses.index("SCANNING")
               if "SCANNING" in statuses and "EXECUTING" in statuses else bool(tools))
    rep.step("H8-E2E-06", "Celery worker görevi Redis'ten aldı; durum geçişleri gözlendi",
             last == "COMPLETED" and "EXECUTING" in statuses and scanned,
             {"transitions": transitions, "final": last, "security_tools": {k: (v or {}).get("status")
                                                                              for k, v in tools.items()}})

    gen = (detail or {}).get("generation") or {}
    ex = (detail or {}).get("execution") or {}
    iso = ex.get("isolation") or {}
    rep.step("H8-E2E-07", "Testler gerçek Docker sandbox'ta (socket proxy üzerinden) yürütüldü",
             ex.get("outcome") == "COMPLETED" and bool(ex.get("counts")) and iso.get("network_mode") == "none"
             and iso.get("docker_socket_mounted") is False,
             {"generation": {k: gen.get(k) for k in ("method_requested", "method_used", "fallback_applied")},
              "execution": {k: ex.get(k) for k in ("state", "outcome", "counts", "percent", "eta_seconds")},
              "isolation": iso})

    c = counts(api, token_a, rid, pid)
    s, findings = api.call("GET", f"/api/analysis-runs/{rid}/findings/", token_a)
    rows = findings.get("results", findings) if isinstance(findings, dict) else (findings or [])
    summary = sorted({(f.get("owasp_category") or "-", f.get("classification") or "?") for f in rows})
    rep.step("H8-E2E-08", "Üretilen testler, yürütme kayıtları ve güvenlik bulguları PostgreSQL'de",
             all(isinstance(v, int) and v > 0 for v in c.values()), {**c, "finding_kinds": summary})

    own = {p: api.call("GET", p, token_b)[0] for p in (f"/api/projects/{pid}/", f"/api/analysis-runs/{rid}/",
                                                         f"/api/analysis-runs/{rid}/findings/")}
    anon = api.call("GET", f"/api/analysis-runs/{rid}/")[0]
    rep.step("H8-E2E-09", "Sahiplik dağıtımda korunuyor (B: 404, anonim: 401)",
             all(v == 404 for v in own.values()) and anon == 401, {"user_b": own, "anonymous": anon})

    # H8-05 / #62: Ollama yalnızca worker ile paylaşılan "llm" ağındadır (LLM çağrılarını yalnızca worker yapar);
    # kimlik doğrulamasız Ollama API'sine backend'den erişilememesi beklenir.
    tags = {svc: ollama_tags(svc) for svc in ("worker", "backend")}
    model = args.ollama_model
    rep.step("H8-E2E-10", f"Ollama servisine worker'dan erişiliyor ({model} indirilmiş); backend'den erişilemiyor",
             model in tags["worker"].get("models", []) and "error" in tags["backend"], tags)

    arc = archive_sha_in_volume(pid)
    rep.step("H8-E2E-11", "Arşiv dosyası volume'da; içerik özeti veritabanı kaydıyla aynı",
             arc.get("file_sha256") and arc.get("file_sha256") == arc.get("db_archive_sha256"), arc)

    state = {"users": {"a": users["a"][0]}, "project_id": pid, "run_id": rid, "counts": c, "archive": arc,
             "final_status": last}
    rep.data["state_for_persist"] = state
    # Parola yalnızca yerel, git-ignored durum dosyasına (persist fazı için) yazılır; kanıt dosyasına yazılmaz.
    args.state.parent.mkdir(parents=True, exist_ok=True)
    args.state.write_text(json.dumps({**state, "password_a": users["a"][1]}), encoding="utf-8")
    return rep.finish(args.out)


def persist(args) -> int:
    rep, api = Report("persist"), Api(args.base)
    state = json.loads(args.state.read_text(encoding="utf-8"))
    s, ready = api.call("GET", "/api/health/ready/")
    rep.step("H8-P-01", "Yeniden başlatma sonrası backend hazır", s == 200, {"ready": [s, ready]})
    token = api.login(state["users"]["a"], state["password_a"])
    rep.step("H8-P-02", "Aynı kullanıcı yeniden giriş yaptı (kullanıcı kaydı korundu)", True,
             {"user": state["users"]["a"]})
    s, run = api.call("GET", f"/api/analysis-runs/{state['run_id']}/", token)
    rep.step("H8-P-03", "Analiz kaydı ve durumu korundu", s == 200 and run.get("status") == state["final_status"],
             {"http": s, "status": (run or {}).get("status"), "expected": state["final_status"]})
    c = counts(api, token, state["run_id"], state["project_id"])
    rep.step("H8-P-04", "Test, yürütme, bulgu ve referans sayıları aynı", c == state["counts"],
             {"before": state["counts"], "after": c})
    arc = archive_sha_in_volume(state["project_id"])
    rep.step("H8-P-05", "Arşiv dosyası volume'da korunmuş (aynı SHA-256)",
             arc.get("file_sha256") == state["archive"]["file_sha256"],
             {"before": state["archive"].get("file_sha256"), "after": arc.get("file_sha256")})
    return rep.finish(args.out)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):  # Windows konsolunda (cp1254) Türkçe/simge karakterleri için
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["analyze", "persist"])
    ap.add_argument("--base", default=os.environ.get("TK_BASE_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--state", type=Path, default=ROOT / ".tk-e2e-state.json",
                    help="Fazlar arası yerel durum dosyası (git-ignored; parola içerir, paylaşmayın).")
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--ollama-model", default=os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:1.5b"))
    args = ap.parse_args()
    return analyze(args) if args.phase == "analyze" else persist(args)


if __name__ == "__main__":
    sys.exit(main())

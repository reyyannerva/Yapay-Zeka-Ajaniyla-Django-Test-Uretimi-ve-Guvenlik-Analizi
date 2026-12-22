#!/usr/bin/env python3
"""H8-02 / #59 — Compose'daki production frontend'in (nginx) uçtan uca doğrulaması ve kanıt üretimi.

Aşamalar (hepsi frontend kökeni üzerinden; /api/ nginx tarafından backend'e iletilir):
  1. HTTP: sağlık ucu, React Router derin bağlantıları, eksik asset 404, güvenlik başlıkları, API vekili (JSON),
     yükleme sınırları (backend 413 ve vekil 413 JSON), sıfırlama token'ının erişim günlüğüne girmemesi.
  2. Derleme çıktısı sır taraması (scan_build.py).
  3. Gerçek tarayıcı (verify_frontend.cjs): giriş/JWT/yenileme, proje CRUD + ZIP + referans JSON, AST (5 metot),
     model seçimi, gerçek sandbox yürütmesi + bulgular, (isteğe bağlı) Ollama, rapor, yetkisiz erişim, DEMO ayrımı,
     backend kesintisi, oturum süresi, çıkış, hesap kilitleme, SMTP şifre sıfırlama, silme, aynı köken + CSP.
  4. İstek sınırı: sahte X-Forwarded-For giriş sınırını atlatamaz (vekil ve doğrudan backend portu).

Kullanıcılar rastgele parolalarla oluşturulur; parolalar 0600 izinli geçici dosyada tutulur ve koşu sonunda silinir.
Kullanım (depo kökü; yığın `--profile mail` ile ayakta, EMAIL_BACKEND=smtp; Playwright NODE_PATH'te):
  python e2e/h8-02/run.py --front http://127.0.0.1:8080 --backend http://127.0.0.1:8000 \
      --mailpit http://127.0.0.1:8025 --out docs/deployment/h8-02/evidence [--ollama]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)


def http(method: str, url: str, *, body: bytes | None = None, headers: dict | None = None, timeout: float = 60):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def http_checks(front: str, backend: str, token: str) -> list[dict]:
    out: list[dict] = []

    def step(sid, title, ok, observed):
        out.append({"id": sid, "title": title, "ok": bool(ok), "observed": observed})
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}")

    s, h, b = http("GET", f"{front}/healthz")
    step("HTTP-01", "Frontend sağlık ucu", s == 200 and b.strip() == b"ok", {"status": s})

    _, _, index = http("GET", f"{front}/")
    deep = {}
    for p in ("/dashboard", "/projects/123", "/projects/123/edit", "/analyses/45/summary", "/analyses/45/report",
              "/forgot-password", "/reset-password?uid=x&token=y"):
        s, h, b = http("GET", f"{front}{p}")
        deep[p] = [s, h.get("Content-Type", ""), b == index]
    step("HTTP-02", "React Router derin bağlantıları index.html ile 200 döner (doğrudan erişim/yenileme)",
         all(v[0] == 200 and v[2] for v in deep.values()), deep)

    s, h, b = http("GET", f"{front}/assets/olmayan-dosya.js")
    step("HTTP-03", "Eksik asset 404 döner (index.html'e düşmez)", s == 404 and b != index, {"status": s})

    s, h, _ = http("GET", f"{front}/")
    want = ["Content-Security-Policy", "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy",
            "Permissions-Policy"]
    present = {k: h.get(k) for k in want}
    step("HTTP-04", "Statik yanıtlarda güvenlik başlıkları var; sunucu sürümü gizli",
         all(present.values()) and h.get("Server") == "nginx", {**present, "Server": h.get("Server")})

    s1, h1, b1 = http("GET", f"{front}/api/health/ready/")
    s2, h2, b2 = http("GET", f"{front}/api/projects/")
    step("HTTP-05", "API aynı kökenden nginx vekiliyle backend'e gider (JSON; anonim 401)",
         s1 == 200 and json.loads(b1).get("status") == "ok" and s2 == 401 and "json" in h2.get("Content-Type", ""),
         {"ready": s1, "projects_anonymous": s2})

    data = vc.zip_fixture() + b"\0" * (51 * 1024 * 1024)
    body, ctype = vc.multipart({"name": "h8-02-buyuk"}, "archive", "buyuk.zip", data)
    s, h, b = http("POST", f"{front}/api/projects/", body=body, timeout=180,
                   headers={"Content-Type": ctype, "Authorization": f"Bearer {token}"})
    backend_413 = [s, (json.loads(b) if b else {}).get("code")]
    big = b"\0" * (61 * 1024 * 1024)
    s, h, b = http("POST", f"{front}/api/projects/", body=big, timeout=180,
                   headers={"Content-Type": "application/octet-stream", "Authorization": f"Bearer {token}"})
    proxy_413 = [s, h.get("Content-Type", ""), (json.loads(b) if b and "json" in h.get("Content-Type", "") else {}).get("code")]
    step("HTTP-06", "Yükleme sınırı: 51 MiB backend'in standart 413'ü; 61 MiB vekilin JSON 413'ü",
         backend_413 == [413, "payload_too_large"] and proxy_413[0] == 413 and proxy_413[2] == "payload_too_large",
         {"51MiB": backend_413, "61MiB": proxy_413})

    marker = secrets.token_hex(8)
    http("GET", f"{front}/reset-password?uid=u&token={marker}")
    logs = vc.compose("logs", "--no-color", "--since", "2m", "frontend").stdout
    step("HTTP-07", "Erişim günlüğü sorgu dizesini yazmaz (sıfırlama token'ı günlüğe girmez)",
         marker not in logs and "/reset-password" in logs, {"token_in_log": marker in logs})
    return out


def throttle_check(front: str, backend: str) -> dict:
    """Her istekte farklı sahte X-Forwarded-For ile 12 başarısız giriş: sınır (10/dk) atlatılamamalı."""
    result = {}
    for name, base in (("frontend_vekili", front), ("dogrudan_backend", backend)):
        codes = []
        for i in range(12):
            s, _, _ = http("POST", f"{base}/api/auth/login/",
                           body=json.dumps({"username": f"yok{i}", "password": "x"}).encode(),
                           headers={"Content-Type": "application/json", "X-Forwarded-For": f"203.0.113.{i}"})
            codes.append(s)
        result[name] = codes
    ok = all(c[-2:] == [429, 429] and c.count(401) <= 10 for c in result.values())
    print(f"[{'PASS' if ok else 'FAIL'}] RATE-01 Sahte X-Forwarded-For giriş sınırını atlatamaz")
    return {"id": "RATE-01", "title": "Sahte X-Forwarded-For giriş sınırını atlatamaz (vekil ve doğrudan port)",
            "ok": ok, "observed": result}


def empty_django_zip() -> bytes:
    """Geçerli ama hiç endpoint'i olmayan Django projesi: analiz gerçek bir hatayla (AST_NO_ENDPOINTS) başarısız olur."""
    import io
    import zipfile
    files = {
        "bos_api/manage.py": "import os, sys\nos.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bos_api.settings')\n"
                             "from django.core.management import execute_from_command_line\n"
                             "execute_from_command_line(sys.argv)\n",
        "bos_api/bos_api/__init__.py": "",
        "bos_api/bos_api/settings.py": "SECRET_KEY = 'yalnizca-test'\nINSTALLED_APPS = ['django.contrib.contenttypes']\n"
                                       "ROOT_URLCONF = 'bos_api.urls'\n",
        "bos_api/bos_api/urls.py": "urlpatterns = []\n",
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


def cors_check(front: str, backend: str) -> dict:
    """Dağıtımda çapraz köken izni verilmez: yabancı (ve arayüzün kendi) kökeninden preflight izin başlığı almaz."""
    observed = {}
    for label, origin in (("yabanci_koken", "http://evil.example"), ("arayuz_koken", front)):
        s, h, _ = http("OPTIONS", f"{backend}/api/auth/login/", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type"})
        hl = {k.lower(): v for k, v in h.items()}
        observed[label] = {"status": s, "allow_origin": hl.get("access-control-allow-origin"),
                           "allow_credentials": hl.get("access-control-allow-credentials")}
    s, h, _ = http("GET", f"{front}/api/health/ready/", headers={"Origin": front})
    observed["ayni_koken_vekil"] = {"status": s}
    ok = (all(v.get("allow_origin") is None and v.get("allow_credentials") is None
              for k, v in observed.items() if k != "ayni_koken_vekil") and s == 200)
    print(f"[{'PASS' if ok else 'FAIL'}] HTTP-08 Çapraz köken (CORS) izni verilmez; aynı köken çalışır")
    return {"id": "HTTP-08", "title": "Çapraz köken (CORS) izni verilmez; aynı kökenden vekil çalışır",
            "ok": ok, "observed": observed}


def _container(service: str) -> str:
    return vc.compose("ps", "-q", service).stdout.strip()


def _inspect(cid: str, fmt: str) -> str:
    res = subprocess.run(["docker", "inspect", "-f", fmt, cid], capture_output=True, text=True, timeout=30)
    return res.stdout.strip()


def _wait_healthy(service: str, timeout: float = 120) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        cid = _container(service)
        if cid and _inspect(cid, "{{.State.Health.Status}}") == "healthy":
            return True
        time.sleep(1)
    return False


def _proxy_ready(front: str, timeout: float = 60) -> tuple[bool, float]:
    """Vekil üzerinden backend hazır mı (HTTP 200 + JSON) — geçen süreyle döner."""
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        try:
            s, h, b = http("GET", f"{front}/api/health/ready/", timeout=10)
            if s == 200 and json.loads(b).get("status") == "ok":
                return True, round(time.monotonic() - start, 1)
        except (OSError, ValueError):
            pass
        time.sleep(1)
    return False, round(time.monotonic() - start, 1)


def restart_checks(front: str) -> list[dict]:
    """Yeniden başlatma davranışı: frontend yeniden başlar; backend yeni IP ile yeniden oluşturulur."""
    out: list[dict] = []

    def step(sid, title, ok, observed):
        out.append({"id": sid, "title": title, "ok": bool(ok), "observed": observed})
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}")

    before = _inspect(_container("frontend"), "{{.State.StartedAt}}")
    res = vc.compose("restart", "frontend")
    healthy = res.returncode == 0 and _wait_healthy("frontend")
    after = _inspect(_container("frontend"), "{{.State.StartedAt}}")
    s1, _, _ = http("GET", f"{front}/healthz")
    s2, h2, _ = http("GET", f"{front}/projects/1/edit")
    ready, waited = _proxy_ready(front)
    step("REST-01", "Frontend yeniden başlatılınca sağlıklı döner; SPA ve API vekili çalışır",
         healthy and after != before and s1 == 200 and s2 == 200 and ready,
         {"healthy": healthy, "restarted": after != before, "healthz": s1, "deep_link": s2,
          "api_ready_after_s": waited})

    # Vekilin backend'i her istekte yeniden çözdüğünü kanıtlamak için backend'in "edge" ağındaki IP'si değişmelidir.
    # Docker boşalan adresi aynı servise geri verebilir; bu yüzden eski adres, yeni backend oluşturulmadan önce
    # geçici yer tutucu container'larla doldurulur (adres Compose ağında elle seçilemez) ve sonra hepsi silinir.
    edge_fmt = "{{range $k, $v := .NetworkSettings.Networks}}{{$k}}={{$v.IPAddress}} {{end}}"

    def edge_ip(cid: str) -> tuple[str, str]:
        for item in _inspect(cid, edge_fmt).split():
            name, _, ip = item.partition("=")
            if name.endswith("_edge"):
                return name, ip
        return "", ""

    front_started = _inspect(_container("frontend"), "{{.State.StartedAt}}")
    network, ip_before = edge_ip(_container("backend"))
    image = _inspect(_container("frontend"), "{{.Config.Image}}")
    placeholders: list[str] = []
    held = False
    try:
        vc.compose("rm", "-sf", "backend")
        for _ in range(8):
            name = f"h802-ip-yer-tutucu-{secrets.token_hex(3)}"
            subprocess.run(["docker", "run", "-d", "--rm", "--name", name, "--network", network,
                            "--entrypoint", "sleep", image, "300"],
                           capture_output=True, text=True, timeout=60, check=True)
            placeholders.append(name)
            if edge_ip(name)[1] == ip_before:
                held = True
                break
        res = vc.compose("up", "-d", "--no-deps", "backend")
        healthy = res.returncode == 0 and _wait_healthy("backend", 180)
    finally:
        for name in placeholders:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, text=True, timeout=60)
    _, ip_after = edge_ip(_container("backend"))
    ready, waited = _proxy_ready(front)
    front_same = _inspect(_container("frontend"), "{{.State.StartedAt}}") == front_started
    step("REST-02", "Backend yeni IP ile yeniden oluşturulunca vekil yeni adresi çözer; frontend yeniden başlatılmaz",
         healthy and ready and front_same and bool(ip_before) and bool(ip_after) and ip_before != ip_after,
         {"healthy": healthy, "network": network, "edge_ip_before": ip_before, "edge_ip_after": ip_after,
          "old_ip_held_by_placeholder": held, "placeholders": len(placeholders),
          "frontend_restarted": not front_same, "api_ready_after_s": waited})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--front", default="http://127.0.0.1:8080")
    ap.add_argument("--backend", default="http://127.0.0.1:8000")
    ap.add_argument("--mailpit", default="http://127.0.0.1:8025")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ollama", action="store_true", help="HYBRID + gerçek Ollama adımını da koş")
    args = ap.parse_args()
    front, backend = args.front.rstrip("/"), args.backend.rstrip("/")
    args.out.mkdir(parents=True, exist_ok=True)
    shots = args.out / "ekran-goruntuleri"
    shots.mkdir(exist_ok=True)
    started = datetime.now(timezone.utc)

    stamp = secrets.token_hex(3)
    users = {k: {"username": f"h802_{k}_{stamp}", "password": secrets.token_urlsafe(18)} for k in ("a", "b", "l", "r")}
    for u in users.values():
        vc.create_user(u["username"], u["password"])
        u["email"] = f"{u['username']}@example.test"
    api = vc.Api(front)
    token_a = api.login(users["a"]["username"], users["a"]["password"])

    data = vc.zip_fixture()
    body, ctype = vc.multipart({"name": f"H8-02 destek_api {stamp}", "description": "H8-02 frontend doğrulaması"},
                               "archive", "destek_api.zip", data)
    s, proj = api.call("POST", "/api/projects/", token_a, raw=body, content_type=ctype, timeout=120)
    if s != 201:
        raise SystemExit(f"kontrollü proje oluşturulamadı: {s}")
    for r in json.loads(vc.REFERENCE.read_text(encoding="utf-8")):
        api.call("POST", "/api/reference-requirements/", token_a, body={**r, "project": proj["id"]})

    body, ctype = vc.multipart({"name": f"H8-02 endpointsiz {stamp}", "description": "Başarısız analiz senaryosu"},
                               "archive", "bos_api.zip", empty_django_zip())
    s, proj_empty = api.call("POST", "/api/projects/", token_a, raw=body, content_type=ctype, timeout=120)
    if s != 201:
        raise SystemExit(f"endpointsiz proje oluşturulamadı: {s} {proj_empty}")
    # Analiz başlatılabilsin diye bağımsız referanslar (rol + etkin erişim kuralı); kodda karşılık gelen endpoint yoktur.
    for r in ({"requirement_code": "ROL-ANONIM", "category": "ROLE", "title": "Anonim ziyaretçi",
               "specification": {"schema_version": 1, "role": "anonim"}},
              {"requirement_code": "BOS-01", "category": "ACCESS_RULE", "title": "Örnek liste girişi zorunlu",
               "expected_result": "Anonim 401.",
               "specification": {"schema_version": 1, "endpoint": "/api/ornek/", "method": "GET",
                                 "expected_status_by_role": {"anonim": 401}}}):
        s, body_r = api.call("POST", "/api/reference-requirements/", token_a, body={**r, "project": proj_empty["id"]})
        if s != 201:
            raise SystemExit(f"endpointsiz proje referansı eklenemedi: {s} {body_r}")

    report = {"started_utc": started.isoformat(timespec="seconds"), "front": front,
              "users": [u["username"] for u in users.values()]}
    report["http"] = http_checks(front, backend, token_a) + [cors_check(front, backend)]

    scan_out = args.out / "derleme-sir-taramasi.json"
    scan = subprocess.run([sys.executable, str(ROOT / "e2e/h8-02/scan_build.py"), "--out", str(scan_out)], cwd=ROOT)
    report["build_scan"] = {"ok": scan.returncode == 0, "file": scan_out.name}

    fd, creds_path = tempfile.mkstemp(prefix="h802-", suffix=".json")
    try:
        os.chmod(creds_path, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({k.upper(): v for k, v in users.items()}, fh)
        browser_out = args.out / "tarayici-sonuclari.json"
        env = {**os.environ, "H802_FRONT": front, "H802_CREDS": creds_path, "H802_OUT": str(browser_out),
               "H802_SHOTS": str(shots), "H802_PROJECT2": str(proj["id"]), "H802_PROJECT_EMPTY": str(proj_empty["id"]), "H802_MAILPIT": args.mailpit,
               "H802_OLLAMA": "1" if args.ollama else "0"}
        rc = subprocess.run(["node", str(ROOT / "e2e/h8-02/verify_frontend.cjs")], cwd=ROOT, env=env).returncode
        browser = json.loads(browser_out.read_text(encoding="utf-8")) if browser_out.exists() else {"steps": []}
        report["browser"] = {"exit": rc, "file": browser_out.name, "passed": browser.get("passed"),
                             "total": browser.get("total")}
    finally:
        os.remove(creds_path)

    time.sleep(61)  # tarayıcı girişlerinin sayacı boşalsın; sınır kendi başına ölçülür
    report["rate_limit"] = throttle_check(front, backend)
    report["restart"] = restart_checks(front)

    checks = report["http"] + [report["rate_limit"]] + report["restart"]
    report["summary"] = {
        "http_passed": sum(c["ok"] for c in report["http"]), "http_total": len(report["http"]),
        "build_scan_ok": report["build_scan"]["ok"],
        "browser_passed": report["browser"]["passed"], "browser_total": report["browser"]["total"],
        "rate_limit_ok": report["rate_limit"]["ok"],
        "restart_passed": sum(c["ok"] for c in report["restart"]), "restart_total": len(report["restart"]),
    }
    all_ok = all(c["ok"] for c in checks) and report["build_scan"]["ok"] and report["browser"]["exit"] == 0
    report["ok"] = all_ok
    report["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (args.out / "h8-02-dogrulama.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8", newline="\n")
    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())

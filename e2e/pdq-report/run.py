#!/usr/bin/env python3
"""PDQ-REPORT — raporlamanın gerçek uçtan uca doğrulaması (Compose yığını + Vite + Chromium).

Çalışan ``docker compose`` yığınına (bu dal) karşı:
  1. iki kullanıcı (rastgele parola; hiçbir yere yazılmaz), kontrollü ``destek_api`` projesi, bağımsız referans,
     gerçek RULE_BASED analiz (Celery + Docker sandbox) → COMPLETED;
  2. ``browser.cjs``: arayüzden giriş, PDF (4 bölüm) ve JSON (2 bölüm) raporu oluşturma ve tarayıcı indirmesi,
     "Raporlar" sayfası, onaylı silme; ekran görüntüleri;
  3. indirilen dosyaların içeriği API'deki gerçek kayıtlarla karşılaştırılır (proje adı, test/bulgu sayısı,
     yalnızca seçilen bölümler); sahiplik (B → 404, anonim → 401), indirme başlıkları, silinen raporun dosyasının
     volume'dan kalktığı ve dosya izinleri container içinde doğrulanır.

Kullanım (depo kökünde, yığın ayaktayken; Playwright paketi NODE_PATH'te):
  python e2e/pdq-report/run.py --base http://127.0.0.1:18100 --front-port 5174 \
      --out docs/integration/pdq-report/evidence
Hiçbir sonuç uydurulmaz: beklenti karşılanmazsa adım FAIL olur ve betik sıfırdan farklı kodla çıkar.
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)

TITLES = {"ANALYSIS_SUMMARY": "Analiz özeti", "GENERATED_TESTS": "Üretilen testler",
          "EXECUTION_RESULTS": "Test yürütme sonuçları", "SECURITY_FINDINGS": "Güvenlik bulguları"}


def download(base: str, path: str, token: str | None):
    req = urllib.request.Request(base + path, headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def wait_http(url: str, timeout: float = 90) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            with urllib.request.urlopen(url, timeout=3):
                return True
        except Exception:  # noqa: BLE001 — açılıyor
            time.sleep(0.5)
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:18100")
    ap.add_argument("--front-port", type=int, default=5174)
    ap.add_argument("--front", default="",
                    help="Hazır frontend adresi (ör. Compose nginx); verilirse Vite başlatılmaz (H9-02 / #65, CI)")
    ap.add_argument("--out", type=Path, default=ROOT / "docs/integration/pdq-report/evidence")
    ap.add_argument("--timeout", type=float, default=600)
    args = ap.parse_args()
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    rep, api = vc.Report("pdq-report"), vc.Api(args.base)
    rep.data.update({"report": "PDQ-REPORT gerçek tarayıcı uçtan uca doğrulaması", "issue": "deploy öncesi kalite (İST-09)"})

    # ------------------------------------------------------------------ 1. gerçek analiz
    stamp = secrets.token_hex(3)
    users = {k: (f"pdqrep_{k}_{stamp}", secrets.token_urlsafe(18)) for k in ("a", "b")}
    for name, pw in users.values():
        vc.create_user(name, pw)
    token_a, token_b = (api.login(*users[k]) for k in ("a", "b"))
    project_name = f"Rapor E2E destek_api Şçğıİöü {stamp}"
    body, ctype = vc.multipart({"name": project_name, "description": "PDQ-REPORT E2E"}, "archive", "destek_api.zip",
                               vc.zip_fixture())
    s, proj = api.call("POST", "/api/projects/", token_a, raw=body, content_type=ctype, timeout=120)
    pid = proj["id"]
    for r in json.loads(vc.REFERENCE.read_text(encoding="utf-8")):
        api.call("POST", "/api/reference-requirements/", token_a, body={**r, "project": pid})
    s, run = api.call("POST", "/api/analysis-runs/", token_a, body={"project": pid, "method": "RULE_BASED",
                                                                    "fallback_enabled": True})
    rid = run["id"]
    deadline, detail = time.monotonic() + args.timeout, {}
    while time.monotonic() < deadline:
        _s, detail = api.call("GET", f"/api/analysis-runs/{rid}/", token_a)
        if detail.get("status") in ("COMPLETED", "FAILED", "CANCELLED"):
            break
        time.sleep(2)
    truth = vc.counts(api, token_a, rid, pid)
    _s, findings = api.call("GET", f"/api/analysis-runs/{rid}/findings/", token_a)
    _s, tests = api.call("GET", f"/api/generated-tests/?analysis_run={rid}", token_a)
    rep.step("R-01", "Gerçek RULE_BASED analiz (Celery + Docker sandbox) tamamlandı", detail.get("status") == "COMPLETED",
             {"run": rid, "status": detail.get("status"), "api_counts": truth})

    # ------------------------------------------------------------------ 2. tarayıcı
    vite = None
    if args.front:
        front = args.front.rstrip("/")
    else:
        env = {**os.environ, "VITE_API_BASE_URL": args.base}
        npx = shutil.which("npx") or "npx"
        vite = subprocess.Popen([npx, "vite", "--port", str(args.front_port), "--strictPort"], cwd=ROOT / "frontend",
                                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        front = f"http://localhost:{args.front_port}"
    try:
        if not wait_http(f"{front}/login"):
            rep.step("R-02", "Frontend erişilebilir", False, {"url": front})
            return rep.finish(out / "e2e-report.json")
        downloads_dir = out / "indirilenler"
        res = subprocess.run(["node", str(ROOT / "e2e/pdq-report/browser.cjs")], capture_output=True, text=True,
                             encoding="utf-8", timeout=600,
                             env={**os.environ, "E2E_FRONT": front, "E2E_RUN": str(rid), "E2E_OUT": str(downloads_dir),
                                  "E2E_USER": users["a"][0], "E2E_PASS": users["a"][1]})
    finally:
        if vite is None:
            pass
        elif os.name == "nt":  # npx.cmd → node alt süreci: ağacıyla birlikte kapatılır
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(vite.pid)], capture_output=True)
        else:
            vite.terminate()
    lines = [ln for ln in res.stdout.splitlines() if ln.startswith("{")]
    browser = json.loads(lines[-1]) if lines else {"fatal": res.stderr[-500:], "steps": []}
    for st in browser.get("steps", []):
        rep.step(st["id"], st["title"], st["result"] == "PASS", st["detail"])
    rep.step("R-UI-99", "Tarayıcı konsolunda hata yok", not browser.get("consoleIssues") and not browser.get("fatal"),
             {"console": browser.get("consoleIssues"), "fatal": browser.get("fatal")})

    # ------------------------------------------------------------------ 3. içerik ve güvenlik doğrulaması
    dl = browser.get("downloads", {})
    if "pdf" in dl:
        data = Path(dl["pdf"]["file"]).read_bytes()
        text = pdf_text(data)
        checks = {
            "pdf_imzasi": data.startswith(b"%PDF-"),
            "proje_adi_turkce": project_name in text.replace("\n", " "),
            "bolum_basliklari": all(t in text for t in TITLES.values()),
            "test_sayisi": f"Toplam {truth['generated_tests']} test." in text,
            "kapsam_ve_sinirliliklar": "Kapsam ve sınırlılıklar" in text,
            "dosya_adi": dl["pdf"]["suggested"].startswith(f"testkalkan-analiz-{rid}-rapor-"),
        }
        rep.step("R-03", "İndirilen PDF gerçek kayıtlarla tutarlı (Türkçe metin, bölümler, test sayısı)",
                 all(checks.values()), {"checks": checks, "bytes": len(data), "pages_text_chars": len(text)})
    if "json" in dl:
        doc = json.loads(Path(dl["json"]["file"]).read_text(encoding="utf-8"))
        checks = {
            "yalnizca_secilen_bolumler": doc.get("sections") == ["ANALYSIS_SUMMARY", "SECURITY_FINDINGS"],
            "secilmeyen_bolum_icerigi_yok": "tests" not in doc and "executions" not in doc,
            "proje_adi": doc.get("project", {}).get("name") == project_name,
            "analiz": doc.get("analysis", {}).get("id") == rid and doc.get("scope") == "FULL",
            "bulgu_sayisi_api_ile_ayni": len(doc.get("findings", [])) == truth["findings"],
            "bulgu_kimlikleri_api_ile_ayni": sorted(f["id"] for f in doc.get("findings", []))
            == sorted(f["id"] for f in (findings if isinstance(findings, list) else findings.get("results", []))),
            # Bulgu "file_path" alanı analiz edilen projedeki kaynak dosyadır (meşru kanıt); sızmaması gereken,
            # sunucunun iç kimlikleri ve rapor depolama yoludur.
            "ic_kimlik_ve_depolama_yolu_yok": not any(s in json.dumps(doc) for s in
                                                      ("celery_task_id", "/var/lib/testkalkan", "private_reports")),
        }
        rep.step("R-04", "İndirilen JSON yalnızca seçilen bölümleri ve API ile aynı kayıtları içerir", all(checks.values()),
                 {"checks": checks, "findings": len(doc.get("findings", [])), "api_tests": len(tests)})

    _s, mine = api.call("GET", "/api/reports/", token_a)
    remaining = mine if isinstance(mine, list) else []
    deleted_id = next((st["detail"]["deletedId"] for st in browser.get("steps", [])
                       if st["id"] == "R-UI-06" and st["result"] == "PASS"), None)
    if remaining:
        keep = remaining[0]
        s_ok, h, body_bytes = download(args.base, keep["download_url"], token_a)
        s_b, _h, _b = download(args.base, keep["download_url"], token_b)
        s_anon, _h2, _b2 = download(args.base, keep["download_url"], None)
        s_meta_b, _ = api.call("GET", f"/api/reports/{keep['id']}/", token_b)
        s_list_b, list_b = api.call("GET", "/api/reports/", token_b)
        s_del_b, _ = api.call("DELETE", f"/api/reports/{keep['id']}/", token_b)
        hl = {k.lower(): v for k, v in h.items()}
        ok = (s_ok == 200 and s_b == 404 and s_anon == 401 and s_meta_b == 404 and list_b == [] and s_del_b == 404
              and "attachment" in hl.get("content-disposition", "") and hl.get("x-content-type-options") == "nosniff"
              and "no-store" in hl.get("cache-control", ""))
        rep.step("R-05", "Sahiplik ve indirme başlıkları (B: 404, anonim: 401, B silemez)", ok,
                 {"owner": s_ok, "other_user": s_b, "anonymous": s_anon, "other_meta": s_meta_b, "other_list": list_b,
                  "other_delete": s_del_b, "content_type": hl.get("content-type"),
                  "content_disposition": hl.get("content-disposition"), "cache_control": hl.get("cache-control")})
    if deleted_id is not None:
        s_gone, _h, _b = download(args.base, f"/api/reports/{deleted_id}/download/", token_a)
        listing = vc.compose("exec", "-T", "backend", "sh", "-c",
                             f"find /var/lib/testkalkan/reports/{rid} -type f -printf '%m %s %f\\n' 2>/dev/null; "
                             f"stat -c '%a' /var/lib/testkalkan/reports/{rid}")
        files = [ln.split() for ln in listing.stdout.strip().splitlines()]
        file_rows = [f for f in files if len(f) == 3]
        dir_mode = next((f[0] for f in files if len(f) == 1), None)
        ok = (s_gone == 404 and len(file_rows) == len(remaining) and all(f[0] == "600" for f in file_rows)
              and dir_mode == "700")
        rep.step("R-06", "Silinen raporun dosyası volume'dan kalktı; kalan dosya 0600, dizin 0700", ok,
                 {"deleted_report_download": s_gone, "files_in_volume": file_rows, "dir_mode": dir_mode,
                  "reports_in_api": len(remaining)})
    rep.data["browser_raw_stderr_tail"] = (res.stderr or "")[-300:] if res.returncode else ""
    return rep.finish(out / "e2e-report.json")


if __name__ == "__main__":
    sys.exit(main())

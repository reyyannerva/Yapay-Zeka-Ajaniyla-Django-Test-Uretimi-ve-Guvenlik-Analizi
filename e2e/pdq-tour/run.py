#!/usr/bin/env python3
"""PDQ-TOUR — çalışan Compose yığınına karşı gerçek tarayıcı turu (ölçüm, düzeltme değil).

Kurulum (gerçek API): iki kullanıcı (rastgele parola, hiçbir yere yazılmaz) — A: kontrollü ``destek_api`` projesi,
bağımsız referanslar ve tamamlanmış bir RULE_BASED analiz; C: verisiz (boş durumlar). Ardından Vite geliştirme
sunucusu ve ``tour.cjs`` (Chromium) koşulur. Çıktı ham gözlemlerdir (axe ihlalleri, konsol/ağ hataları, yükleme
süresi, boşta istekler, mobil taşma, klavye odağı, boş/hata durumları, canlı analiz yoklaması); yargı belgelerde.

Kullanım (depo kökünde; yığın ayakta; Playwright ve axe-core paketleri NODE_PATH'te):
  python e2e/pdq-tour/run.py --stack-dir <compose dizini> --project-name <compose -p> \
      --frontend-dir <frontend dizini> --out docs/audit/pre-deployment-merve/kanit/tarayici-turu
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)


def compose(stack: Path, project: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", "--env-file", ".env", "-p", project, *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", cwd=stack, env={**os.environ, **(env or {})},
                          timeout=300)


def create_user(stack: Path, project: str, username: str, password: str) -> None:
    code = ("import os; from django.contrib.auth import get_user_model; U=get_user_model(); "
            "u,_=U.objects.get_or_create(username=os.environ['TK_U']); u.set_password(os.environ['TK_P']); "
            "u.email=os.environ['TK_U']+'@example.test'; u.save(); print('ok')")
    res = compose(stack, project, "exec", "-T", "-e", "TK_U", "-e", "TK_P", "backend", "python", "manage.py", "shell",
                  "-c", code, env={"TK_U": username, "TK_P": password})
    if res.returncode != 0 or "ok" not in res.stdout:
        raise SystemExit(f"Kullanıcı oluşturulamadı: {res.stderr.strip()[-300:]}")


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
    ap.add_argument("--stack-dir", type=Path, required=True)
    ap.add_argument("--project-name", required=True)
    ap.add_argument("--frontend-dir", type=Path, required=True)
    ap.add_argument("--front-port", type=int, default=5174)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--timeout", type=float, default=600)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    api = vc.Api(args.base)

    stamp = secrets.token_hex(3)
    users = {k: (f"pdqtour_{k}_{stamp}", secrets.token_urlsafe(18)) for k in ("a", "c")}
    for name, pw in users.values():
        create_user(args.stack_dir, args.project_name, name, pw)
    token = api.login(*users["a"])
    body, ctype = vc.multipart({"name": f"Tur destek_api {stamp}", "description": "PDQ-TOUR"}, "archive",
                               "destek_api.zip", vc.zip_fixture())
    _s, proj = api.call("POST", "/api/projects/", token, raw=body, content_type=ctype, timeout=120)
    pid = proj["id"]
    for r in json.loads(vc.REFERENCE.read_text(encoding="utf-8")):
        api.call("POST", "/api/reference-requirements/", token, body={**r, "project": pid})
    _s, run = api.call("POST", "/api/analysis-runs/", token, body={"project": pid, "method": "RULE_BASED",
                                                                   "fallback_enabled": True})
    rid, detail = run["id"], {}
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        _s, detail = api.call("GET", f"/api/analysis-runs/{rid}/", token)
        if detail.get("status") in ("COMPLETED", "FAILED", "CANCELLED"):
            break
        time.sleep(2)
    setup = {"project": pid, "run": rid, "run_status": detail.get("status"),
             "counts": vc.counts(api, token, rid, pid)}
    print("kurulum:", json.dumps(setup, ensure_ascii=False))

    env = {**os.environ, "VITE_API_BASE_URL": args.base}
    vite = subprocess.Popen([shutil.which("npx") or "npx", "vite", "--port", str(args.front_port), "--strictPort"],
                            cwd=args.frontend_dir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    front = f"http://localhost:{args.front_port}"
    try:
        if not wait_http(f"{front}/login"):
            raise SystemExit(f"Vite açılmadı: {front}")
        res = subprocess.run(["node", str(ROOT / "e2e/pdq-tour/tour.cjs")], capture_output=True, text=True,
                             encoding="utf-8", timeout=1800,
                             env={**os.environ, "TOUR_FRONT": front, "TOUR_API": args.base, "TOUR_OUT": str(args.out),
                                  "TOUR_RUN": str(rid), "TOUR_PROJECT": str(pid),
                                  "TOUR_USER_A": users["a"][0], "TOUR_PASS_A": users["a"][1],
                                  "TOUR_USER_C": users["c"][0], "TOUR_PASS_C": users["c"][1]})
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(vite.pid)], capture_output=True)
        else:
            vite.terminate()
    lines = [ln for ln in res.stdout.splitlines() if ln.startswith("{")]
    tour = json.loads(lines[-1]) if lines else {"fatal": (res.stderr or "")[-800:]}
    data = {"tour": "PDQ-TOUR gerçek tarayıcı turu", "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "setup": setup, **tour}
    text = json.dumps(data, ensure_ascii=False, indent=1)
    for _name, pw in users.values():  # parola kanıta sızmaz
        assert pw not in text
    (args.out / "tur.json").write_text(text + "\n", encoding="utf-8")
    pages = tour.get("pages", [])
    print(f"sayfa ölçümü: {len(pages)}; axe ihlali olan: {sum(1 for p in pages if p['axe'])}; "
          f"konsol hatası olan: {sum(1 for p in pages if p['console'] or p['pageErrors'])}; hatalar: {tour.get('errors')}")
    return 0 if lines and not tour.get("errors") else 1


if __name__ == "__main__":
    sys.exit(main())

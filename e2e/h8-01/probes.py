#!/usr/bin/env python3
"""H8-01 / #58 — Compose yığını için güvenlik/izolasyon, sağlık kesintisi ve SMTP probları (standart kütüphane).

  python e2e/h8-01/probes.py --out <json>                  güvenlik ve izolasyon probları
  python e2e/h8-01/probes.py --health-outage --out <json>  Redis durdurulur → ready 503 → Redis başlatılır → 200
  python e2e/h8-01/probes.py --smtp --out <json>           Mailpit üzerinden gerçek şifre sıfırlama e-postası

Her prob gözlenen değeri kaydeder; beklenti karşılanmazsa FAIL olur (sonuç uydurulmaz). Kanıtta gizli değer,
token veya sıfırlama bağlantısının gizli kısmı bulunmaz.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_compose import Api, Report, compose, create_user  # noqa: E402

# H8-05 / #62: worker'ın Docker'a tek yolu politika kapısıdır (sandbox-gate → socket-proxy); worker proxy'ye doğrudan
# ulaşamaz. Reddedilen istekler kapıda "sandbox-gate: politika ihlali", proxy'de "Forbidden" ile döner.
PROXY = "tcp://sandbox-gate:2375"
DENIED_MARKERS = ("Forbidden", "sandbox-gate: politika ihlali")


def out_of(res) -> str:
    return (res.stdout + res.stderr).strip()[-400:]


def worker_docker(*args: str):
    return compose("exec", "-T", "worker", "docker", "-H", PROXY, *args)


def py_in(service: str, code: str, *, run: bool = False):
    if run:  # durmuş tek seferlik servis: yalnızca kendi ağlarıyla geçici container
        return compose("run", "--rm", "--no-deps", "-T", "--entrypoint", "python", service, "-c", code)
    return compose("exec", "-T", service, "python", "-c", code)


def inspect(container: str) -> dict:
    import subprocess
    res = subprocess.run(["docker", "inspect", container], capture_output=True, text=True, encoding="utf-8")
    return json.loads(res.stdout)[0] if res.returncode == 0 else {}


def container_id(service: str) -> str:
    return compose("ps", "-q", service).stdout.strip()


def security(rep: Report) -> None:
    res = compose("ps", "--format", "json")
    raw = res.stdout.strip()  # Compose sürümüne göre JSON dizi veya satır başına bir nesne
    services = json.loads(raw) if raw.startswith("[") else [json.loads(ln) for ln in raw.splitlines() if ln.strip()]
    published = {s["Service"]: [f"{p.get('URL')}:{p.get('PublishedPort')}" for p in s.get("Publishers") or []
                                if p.get("PublishedPort")] for s in services}
    published = {k: v for k, v in published.items() if v}
    rep.step("SEC-01", "Host'a yalnızca frontend/backend 127.0.0.1 üzerinden açık (PostgreSQL/Redis/Ollama/proxy kapalı)",
             set(published) <= {"frontend", "backend", "mailpit"} and all(u.startswith("127.0.0.1:") for v in published.values()
                                                                for u in v), published)

    allowed = {"version": worker_docker("version", "--format", "{{.Server.Version}}"),
               "ps (sandbox etiketi)": worker_docker("ps", "-a", "--filter", "label=testkalkan.role=sandbox",
                                                     "--format", "{{.Names}}")}
    rep.step("SEC-02", "Worker, kapı ve proxy üzerinden yalnızca izinli uçları kullanabiliyor (sürüm, sandbox listesi)",
             all(r.returncode == 0 for r in allowed.values()),
             {k: {"exit": r.returncode, "output": out_of(r)} for k, r in allowed.items()})

    denied = {
        "image listesi": worker_docker("images"),
        "image çekme": worker_docker("pull", "alpine:3"),
        "ağ listesi": worker_docker("network", "ls"),
        "volume listesi": worker_docker("volume", "ls"),
        "başka container'da exec": worker_docker("exec", "testkalkan-postgres-1", "id"),
        "host kökünü bağlama": worker_docker("run", "--rm", "--name", "testkalkan-run-9-deadbeef",
                                             "--mount", "type=bind,source=/,target=/host", "testkalkan-sandbox:h7-02",
                                             "-c", "print(1)"),
        "docker.sock bağlama": worker_docker("run", "--rm", "--name", "testkalkan-run-9-deadbee0", "--mount",
                                             "type=bind,source=/var/run/docker.sock,target=/s",
                                             "testkalkan-sandbox:h7-02", "-c", "print(1)"),
        "sistem bilgisi": worker_docker("info"),
    }
    rep.step("SEC-03", "İzin listesi dışındaki Docker işlemleri reddediliyor (kapı veya proxy: 403)",
             all(r.returncode != 0 and any(m in out_of(r) for m in DENIED_MARKERS) for r in denied.values()),
             {k: {"exit": r.returncode, "output": out_of(r)[-160:]} for k, r in denied.items()})

    backend_docker = compose("exec", "-T", "backend", "sh", "-c", "command -v docker || echo yok")
    backend_proxy = py_in("backend", "import socket\ntry:\n socket.create_connection(('socket-proxy',2375),3); "
                                     "print('ERISILDI')\nexcept OSError as e: print('erisilemez', type(e).__name__)")
    rep.step("SEC-04", "Backend (web) container'ında Docker CLI yok ve socket proxy'ye ağ erişimi yok",
             out_of(backend_docker).endswith("yok") and "erisilemez" in out_of(backend_proxy),
             {"docker_cli": out_of(backend_docker), "socket_proxy": out_of(backend_proxy)})

    redis_noauth = py_in("worker", "import redis\ntry:\n redis.Redis(host='redis', socket_timeout=3).ping(); "
                                   "print('PAROLASIZ ERISIM')\nexcept Exception as e: print('reddedildi', type(e).__name__)")
    rep.step("SEC-05", "Redis parolasız erişimi reddediyor", "reddedildi" in out_of(redis_noauth),
             {"output": out_of(redis_noauth)})

    internal = py_in("migrate", "import socket\ntry:\n socket.create_connection(('1.1.1.1',53),3); print('INTERNET VAR')\n"
                                "except OSError as e: print('internet yok', type(e).__name__)", run=True)
    rep.step("SEC-06", "Yalnızca 'data' ağındaki servisin internete çıkışı yok (internal ağ)",
             "internet yok" in internal.stdout, {"output": internal.stdout.strip()})

    hardening = {}
    for svc in ("backend", "worker", "socket-proxy"):
        info = inspect(container_id(svc))
        hc, cfg = info.get("HostConfig", {}), info.get("Config", {})
        hardening[svc] = {"user": cfg.get("User"), "read_only_rootfs": hc.get("ReadonlyRootfs"),
                          "cap_drop": hc.get("CapDrop"), "cap_add": hc.get("CapAdd"),
                          "security_opt": hc.get("SecurityOpt"), "privileged": hc.get("Privileged"),
                          "mounts": sorted(f"{m.get('Type')}:{m.get('Destination')}:{'rw' if m.get('RW') else 'ro'}"
                                           for m in info.get("Mounts", []))}
    sock = {s: any("docker.sock" in m for m in h["mounts"]) for s, h in hardening.items()}
    ok = (all(h["read_only_rootfs"] and h["cap_drop"] == ["ALL"] and not h["privileged"]
              and "no-new-privileges:true" in (h["security_opt"] or []) for h in hardening.values())
          and hardening["backend"]["user"] == hardening["worker"]["user"] == "10002:10002"
          and sock == {"backend": False, "worker": False, "socket-proxy": True}
          and "bind:/var/run/docker.sock:ro" in hardening["socket-proxy"]["mounts"])
    rep.step("SEC-07", "Uygulama container'ları ayrıcalıksız, salt okunur ve socket'siz; socket yalnızca proxy'de (ro)",
             ok, hardening)

    leftovers = compose("exec", "-T", "worker", "sh", "-c", 'ls -A "$SANDBOX_WORK_ROOT" | wc -l')
    names = out_of(allowed["ps (sandbox etiketi)"])
    rep.step("SEC-08", "Yürütmelerden sonra sandbox container'ı ve çalışma alanı kalmadı",
             names == "" and out_of(leftovers).strip() == "0",
             {"sandbox_containers": names.split(), "workspace_entries": out_of(leftovers)})

    logs = compose("logs", "--no-color", "socket-proxy").stdout
    blocked = [ln.split("reason=", 1)[1][:90] for ln in logs.splitlines() if "blocked request" in ln]
    gate = [json.loads(ln.split("| ", 1)[1]) for ln in compose("logs", "--no-color", "sandbox-gate").stdout.splitlines()
            if "sandbox.gate.denied" in ln and "| {" in ln]
    gate_reasons = [",".join(r["fields"].get("reasons") or []) for r in gate]
    rep.step("SEC-09", "Reddedilen istekler gerekçesiyle loglanıyor (kapı ve proxy)",
             len(blocked) + len(gate) >= len(denied),
             {"blocked_by_proxy": len(blocked), "denied_by_gate": len(gate),
              "reasons": sorted(set(blocked) | set(gate_reasons))})


def health_outage(rep: Report, base: str) -> None:
    api = Api(base)
    before = api.call("GET", "/api/health/ready/")
    compose("stop", "redis")
    try:
        during = api.call("GET", "/api/health/ready/", timeout=15)
        live = api.call("GET", "/api/health/live/")
        rep.step("HO-01", "Redis durunca ready 503 (broker: unavailable), live 200 (süreç ayakta)",
                 during[0] == 503 and during[1]["checks"]["broker"] == "unavailable" and live[0] == 200,
                 {"before": before, "during": during, "live": live})
        deadline, status = time.monotonic() + 150, None
        while time.monotonic() < deadline:
            status = inspect(container_id("backend")).get("State", {}).get("Health", {}).get("Status")
            if status == "unhealthy":
                break
            time.sleep(5)
        rep.step("HO-02", "Docker healthcheck backend'i 'unhealthy' olarak işaretledi", status == "unhealthy",
                 {"docker_health": status})
    finally:
        compose("start", "redis")
    deadline, status = time.monotonic() + 150, None
    while time.monotonic() < deadline:
        status = inspect(container_id("backend")).get("State", {}).get("Health", {}).get("Status")
        if status == "healthy" and api.call("GET", "/api/health/ready/")[0] == 200:
            break
        time.sleep(5)
    rep.step("HO-03", "Redis geri gelince backend kendiliğinden yeniden 'healthy' (container yeniden başlatılmadan)",
             status == "healthy", {"docker_health": status, "ready": api.call("GET", "/api/health/ready/")})


def smtp(rep: Report, base: str, ui: str) -> None:
    api = Api(base)
    env = compose("exec", "-T", "backend", "python", "-c", "import os;print(os.environ['EMAIL_BACKEND'])")
    rep.step("SMTP-01", "Backend SMTP e-posta backend'iyle çalışıyor", "smtp.EmailBackend" in out_of(env),
             {"EMAIL_BACKEND": out_of(env)})
    user = f"h801_mail_{secrets.token_hex(3)}"
    create_user(user, secrets.token_urlsafe(18))
    email = f"{user}@example.test"
    s, body = api.call("POST", "/api/auth/password-reset/", body={"email": email})
    rep.step("SMTP-02", "Şifre sıfırlama isteği kabul edildi (genel yanıt; hesap varlığı ifşa edilmez)", s == 200,
             {"http": s, "body": body})
    msg, deadline = None, time.monotonic() + 30
    while time.monotonic() < deadline and msg is None:
        with urllib.request.urlopen(f"{ui}/api/v1/messages", timeout=10) as r:
            msgs = json.load(r).get("messages", [])
        msg = next((m for m in msgs if any(t.get("Address") == email for t in m.get("To", []))), None)
        time.sleep(1)
    detail = {}
    if msg:
        with urllib.request.urlopen(f"{ui}/api/v1/message/{msg['ID']}", timeout=10) as r:
            full = json.load(r)
        text = full.get("Text", "")
        detail = {"subject": full.get("Subject"), "from": (full.get("From") or {}).get("Address"),
                  "to": [t.get("Address") for t in full.get("To", [])],
                  "contains_reset_link": "/reset-password" in text,
                  "note": "Bağlantıdaki uid/token kanıta yazılmadı."}
        req = urllib.request.Request(f"{ui}/api/v1/messages", method="DELETE")
        urllib.request.urlopen(req, timeout=10)
    rep.step("SMTP-03", "E-posta SMTP ile Mailpit'e ulaştı ve sıfırlama bağlantısı içeriyor",
             bool(msg) and detail.get("contains_reset_link"), detail or {"message": "bulunamadı"})


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    # H8-06 / #63: run.sh bu betiğe port geçirmez; ikinci kurulumda (farklı portlar) yoklamalar başka bir yığına
    # gitmesin diye adresler verify_compose.py ile aynı ortam değişkenlerinden okunur.
    ap.add_argument("--base", default=os.environ.get("TK_BASE_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--mailpit", default=os.environ.get("TK_MAILPIT_URL", "http://127.0.0.1:8025"))
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--health-outage", action="store_true")
    g.add_argument("--smtp", action="store_true")
    args = ap.parse_args()
    if args.health_outage:
        rep = Report("health-outage")
        health_outage(rep, args.base)
    elif args.smtp:
        rep = Report("smtp")
        smtp(rep, args.base, args.mailpit)
    else:
        rep = Report("security")
        security(rep)
    return rep.finish(args.out)


if __name__ == "__main__":
    sys.exit(main())

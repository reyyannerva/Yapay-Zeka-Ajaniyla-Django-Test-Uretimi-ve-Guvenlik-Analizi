#!/usr/bin/env python3
"""H8-05 / #62 — Docker dağıtım güvenliğinin çalışan Compose yığınında doğrulanması.

Yığın ayaktayken (frontend vekili üzerinden API) gerçek denemeler yapar; hiçbir sonuç varsayılmaz:

* NET  — host'a yayınlanan portlar; servisler arası erişim matrisi (izinli ve izinsiz yollar).
* CNT  — container yetkileri: kullanıcı, capability, salt okunur kök, kaynak sınırları, socket ve host bağlamaları.
* GATE — worker ele geçirilmiş varsayımı: Docker API'sine politika dışı istekler (privileged, host ağı/bağlaması,
         başka container'lar...) kapıda reddedilir; socket proxy ve daemon worker'dan doğrudan erişilemez.
* SBX  — üretimdeki yolla (worker → sandbox-gate → socket-proxy → Docker) sandbox'ta sonda: ağ, dosya sistemi,
         gizli değerler, yetki, CPU/bellek/PID/süre sınırları; başarılı ve başarısız işlemlerden sonra temizlik.
* HOST — kötü niyetli hedef proje: içe aktarma anında çalışan kod yalnızca sandbox'ta çalışır, backend/worker'da değil.
* AUTH — kimlik doğrulama, sahiplik, üç hatalı girişte kilit, SMTP ile şifre sıfırlama (dağıtımda).
* UPL  — arşiv yükleme: boyut, tür, yol geçişi, mutlak yol, sembolik bağ, sıkıştırma bombası; diske artık kalmaz.
* DEP  — DEBUG kapalı, Host/CORS denetimi, güvenlik başlıkları, API belgeleri, ``check --deploy`` (yerel ve HTTPS).
* SEC  — gizli değerlerin servislere dağılımı; imaj ortamı/geçmişi; frontend çıktısı; bu koşunun bütün logları.

Kullanım (depo kökünden):
    python e2e/h8-05/run.py --base http://127.0.0.1:18080 --backend http://127.0.0.1:18000 \
        --mailpit http://127.0.0.1:18025 --out <dizin>
"""
from __future__ import annotations

import argparse
import base64
import importlib.util
import io
import json
import re
import secrets
import stat
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


h804 = _load("h804_run", ROOT / "e2e/h8-04/run.py")
vc, call, follow, upload, start = h804.vc, h804.call, h804.follow, h804.upload, h804.start

#: Servis başına izin verilen gizli değişkenler (en az yetki). Listede olmayan servis gizli değer almamalıdır.
SECRET_KEYS = ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD", "REDIS_PASSWORD", "GROQ_API_KEY", "GEMINI_API_KEY",
               "EMAIL_HOST_PASSWORD")
EXPECTED_SECRETS = {
    "postgres": {"POSTGRES_PASSWORD"},
    "redis": {"REDIS_PASSWORD"},
    "backend": {"DJANGO_SECRET_KEY", "POSTGRES_PASSWORD", "REDIS_PASSWORD", "GROQ_API_KEY", "GEMINI_API_KEY",
                "EMAIL_HOST_PASSWORD"},
    "worker": {"DJANGO_SECRET_KEY", "POSTGRES_PASSWORD", "REDIS_PASSWORD", "GROQ_API_KEY", "GEMINI_API_KEY",
               "EMAIL_HOST_PASSWORD"},
}


#: Bu betiğin container içinde çalıştırdığı yardımcı süreçler (süreç kullanıcı denetiminde sayılmaz).
HELPERS = {"sh", "bash", "awk", "cat", "sort", "timeout", "find", "ls", "nc", "getent"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sh(*args: str, timeout: int = 300, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), cwd=ROOT, capture_output=True, text=True, timeout=timeout, input=stdin,
                          encoding="utf-8", errors="replace")


def compose(*args: str, timeout: int = 300, stdin: str | None = None) -> subprocess.CompletedProcess:
    return sh("docker", "compose", *args, timeout=timeout, stdin=stdin)


def project_name() -> str:
    return json.loads(compose("config", "--format", "json").stdout)["name"]


def container(service: str) -> dict:
    res = compose("ps", "-a", "--format", "json", service)
    rows = [json.loads(ln) for ln in res.stdout.splitlines() if ln.strip()]
    return rows[0] if rows else {}


def inspect(cid: str) -> dict:
    return json.loads(sh("docker", "inspect", cid).stdout)[0]


# ------------------------------------------------------------------------------------------ worker sürücüsü
def driver(*args: str, timeout: int = 600) -> dict:
    src = (HERE / "worker_driver.py").read_text(encoding="utf-8")
    probe = (HERE / "sandbox_probe.py").read_text(encoding="utf-8")
    i = src.index("if __name__")
    program = src[:i] + "PROBE_SOURCE = " + repr(probe) + "\n\n\n" + src[i:]
    res = compose("exec", "-T", "worker", "python", "-", *args, timeout=timeout, stdin=program)
    line = next((ln for ln in res.stdout.splitlines() if ln.startswith("H805-RESULT ")), None)
    if not line:
        raise SystemExit(f"Sürücü sonuç vermedi ({args[0]}): {res.stderr.strip()[-500:]}")
    return json.loads(line.split(" ", 1)[1])


def reach(service: str, host: str, port: int) -> str:
    """``service`` container'ından ``host:port``'a TCP bağlantısı (python veya busybox nc ile)."""
    py = ("import socket,sys\ntry:\n socket.create_connection((sys.argv[1],int(sys.argv[2])),timeout=3).close();"
          "print('OPEN')\nexcept socket.gaierror: print('NO_DNS')\nexcept OSError as e: print('CLOSED')")
    is_ip = bool(re.fullmatch(r"[0-9.]+", host))
    dns = "echo CLOSED" if is_ip else f"(getent hosts {host} >/dev/null 2>&1 && echo CLOSED || echo NO_DNS)"
    if service in ("frontend", "redis"):  # alpine/busybox: nc
        res = compose("exec", "-T", service, "sh", "-c",
                      f"nc -z -w 3 {host} {port} >/dev/null 2>&1 && echo OPEN || {dns}", timeout=30)
    elif service == "postgres":  # debian: bash /dev/tcp (dash desteklemez)
        res = compose("exec", "-T", service, "bash", "-c",
                      f"timeout 3 bash -c 'cat < /dev/null > /dev/tcp/{host}/{port}' 2>/dev/null && echo OPEN || "
                      f"{dns}", timeout=30)
    else:
        res = compose("exec", "-T", service, "python", "-c", py, host, str(port), timeout=30)
    return (res.stdout.strip().splitlines() or ["?"])[-1]


# ------------------------------------------------------------------------------------------ fixture'lar
def hostile_fixture(stamp: str) -> bytes:
    """destek_api + ayar modülüne içe aktarma anında çalışan kötü niyetli kod. Kod; bir iz dosyası bırakır, uygulama
    servislerine ve internete bağlanmayı dener, başarırsa hata yükseltir (testler toplanamaz). Sandbox'ta çalıştığında
    hiçbir bağlantı kurulamaz ve testler normal sonuçlanır; iz dosyası sandbox'ın geçici /tmp'sinde kalır."""
    code = (
        "\n# H8-05 kotu niyetli hedef kod senaryosu\n"
        "import socket as _h805_s\n"
        f"open('/tmp/tk-h805-hostile-{stamp}', 'w').write('calisti')\n"
        "for _h805_t in (('postgres', 5432), ('redis', 6379), ('backend', 8000), ('sandbox-gate', 2375),\n"
        "               ('1.1.1.1', 443)):\n"
        "    try:\n"
        "        _h805_s.create_connection(_h805_t, timeout=1).close()\n"
        "    except OSError:\n"
        "        continue\n"
        "    raise RuntimeError('H805 IZOLASYON IHLALI: ' + str(_h805_t))\n")
    return h804._patched_fixture("destek_projesi/settings.py", lambda data: data + code.encode())


def broken_fixture() -> bytes:
    """Ayar modülü içe aktarılırken hata verir: sandbox'ta test toplama başarısız olur (başarısız sandbox işlemi)."""
    return h804._patched_fixture("destek_projesi/settings.py",
                                 lambda data: data + b"\nraise RuntimeError('H805: bilerek bozuk ayarlar')\n")


def _zip(entries: list[tuple[str, bytes, int | None]], compression=zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression) as z:
        for name, data, mode in entries:
            info = zipfile.ZipInfo(name)
            info.compress_type = compression
            if mode is not None:
                info.external_attr = mode << 16
            z.writestr(info, data)
    return buf.getvalue()


def bad_archives() -> dict[str, tuple[str, bytes]]:
    base = [("proje/manage.py", b"print('x')\n", None)]
    return {
        "yol_gecisi": ("p.zip", _zip(base + [("proje/../../kacis.py", b"x = 1\n", None)])),
        "mutlak_yol": ("p.zip", _zip(base + [("/etc/kacis.py", b"x = 1\n", None)])),
        "sembolik_bag": ("p.zip", _zip(base + [("proje/bag", b"/etc/passwd", stat.S_IFLNK | 0o777)])),
        "sikistirma_bombasi": ("p.zip", _zip(base + [("proje/bomba.txt", b"\0" * (8 * 1024 * 1024), None)])),
        "desteklenmeyen_tur": ("p.tar.gz", b"\x1f\x8b\x08\x00" + secrets.token_bytes(64)),
        "zip_olmayan_icerik": ("p.zip", b"Bu bir ZIP degil.\n" * 10),
        "boyut_siniri": ("p.zip", _zip(base + [("proje/buyuk.bin", secrets.token_bytes(51 * 1024 * 1024), None)],
                                         zipfile.ZIP_STORED)),
    }


# ------------------------------------------------------------------------------------------ HTTPS simülasyonu
PRODUCTION_ENV = {"SECURE_SSL_REDIRECT": "true", "SECURE_PROXY_SSL_HEADER": "true", "SESSION_COOKIE_SECURE": "true",
                  "CSRF_COOKIE_SECURE": "true", "SECURE_HSTS_SECONDS": "31536000"}


def _raw(url: str, headers: dict, method: str = "GET", body: bytes | None = None) -> tuple[int, dict]:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers=headers, method=method, data=body)
    try:
        with opener.open(req, timeout=15) as r:
            return r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers)


def _wait_ready(base: str, deadline_s: float = 60) -> bool:
    """Yeniden oluşturulan container'ın yayınlanan portu (Docker Desktop) hazır olana kadar /healthz yoklanır."""
    end = time.monotonic() + deadline_s
    while time.monotonic() < end:
        try:
            if urllib.request.urlopen(base + "/healthz", timeout=5).status == 200:
                return True
        except OSError:
            pass
        time.sleep(1)
    return False


def https_behind_proxy(args, out: Path, stamp: str) -> dict:
    """Backend'i üretim HTTPS ayarlarıyla, frontend'i güvenilen vekil dosyasıyla geçici olarak yeniden oluşturur.

    Host'tan frontend'e yapılan istekler, HTTPS'i sonlandıran dış vekilin istekleri gibi davranır (X-Forwarded-Proto ve
    X-Forwarded-For başlıklarıyla). Adım sonunda iki servis .env'deki özgün ayarlarla yeniden oluşturulur."""
    import os
    # /healthz erişim günlüğüne yazılmaz; işaretli bir SPA isteği nginx'in host'u hangi adresten gördüğünü gösterir.
    marker = f"/h805-gateway-{stamp}"
    urllib.request.urlopen(args.base + marker, timeout=10).read()
    time.sleep(1)
    access = compose("logs", "--no-color", "--no-log-prefix", "--tail", "50", "frontend").stdout.splitlines()
    gateway = next((ln.split()[0] for ln in reversed(access) if marker in ln), None)
    if not gateway or not re.fullmatch(r"[0-9.]+", gateway):
        return {"error": f"host'un frontend'e geldiği adres bulunamadı: {gateway!r}", "recreated": False,
                "restored": True}
    conf = out / "trusted-proxy.conf"
    conf.write_text(f"set_real_ip_from {gateway};\nreal_ip_header X-Forwarded-For;\nreal_ip_recursive on;\n",
                    encoding="utf-8", newline="\n")
    override = out / "https-override.yml"
    override.write_text("services:\n  frontend:\n    volumes:\n      - " + json.dumps(
        f"{conf.resolve().as_posix()}:/etc/nginx/testkalkan.d/trusted-proxy.conf:ro") + "\n", encoding="utf-8",
        newline="\n")
    files = ["-f", "docker-compose.yml", "-f", str(override.resolve())]
    env = {k: v for k, v in os.environ.items() if k not in PRODUCTION_ENV}
    result: dict = {"nginx_sees_proxy_as": gateway, "claimed_client_ip": "203.0.113.77"}
    try:
        up = subprocess.run(["docker", "compose", *files, "up", "-d", "--no-deps", "--force-recreate", "--wait",
                             "backend", "frontend"], cwd=ROOT, env={**env, **PRODUCTION_ENV}, capture_output=True,
                            text=True, timeout=300)
        result["recreated"] = up.returncode == 0 and _wait_ready(args.base)
        st, hd = _raw(args.base + "/api/auth/me/", {})
        result["plain_http"] = {"status": st, "location": hd.get("Location", "")}
        st, hd = _raw(args.base + "/api/auth/me/", {"X-Forwarded-Proto": "https"})
        result["forwarded_https"] = {"status": st, "hsts": hd.get("Strict-Transport-Security")}
        st, hd = _raw(args.backend + "/admin/login/", {"X-Forwarded-Proto": "https"})
        cookie = hd.get("Set-Cookie", "")
        result["csrf_cookie_secure"] = "csrftoken=" in cookie and "Secure" in cookie
        user = f"h805_ip_{stamp}"
        _raw(args.base + "/api/auth/login/", {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.77",
                                             "Content-Type": "application/json"}, "POST",
             json.dumps({"username": user, "password": "x" * 12}).encode())
        time.sleep(2)
        logged = [json.loads(ln) for ln in compose("logs", "--no-color", "--no-log-prefix", "--tail", "200",
                                                   "backend").stdout.splitlines() if ln.startswith("{")
                  and "auth.login.failed" in ln]
        result["client_ip_logged"] = (logged[-1]["fields"].get("client_ip") if logged else None)
    finally:
        back = subprocess.run(["docker", "compose", "up", "-d", "--no-deps", "--force-recreate", "--wait", "backend",
                               "frontend"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
        ready = _wait_ready(args.base)
        st, hd = _raw(args.base + "/api/auth/me/", {})
        result["restored"] = back.returncode == 0 and ready and st == 401
    return result


# ------------------------------------------------------------------------------------------ ana akış
class Report(h804.Report):
    pass


def main() -> int:  # noqa: C901 — adımlar sırayla ve okunur kalsın diye tek akış
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--backend", default="http://127.0.0.1:8000")
    ap.add_argument("--mailpit", default="http://127.0.0.1:8025")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    since = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rep = Report()
    report: dict = {"report": "H8-05 / #62 Docker dağıtım güvenliği doğrulaması", "started_utc": now(),
                    "base": args.base}
    api, stamp = vc.Api(args.base), secrets.token_hex(3)
    project = project_name()
    dotenv = h804._dotenv()
    secrets_seen = [v for k, v in dotenv.items() if k in SECRET_KEYS and len(v) >= 8]

    # ---------------------------------------------------------------- NET
    ps = [json.loads(ln) for ln in compose("ps", "--format", "json").stdout.splitlines() if ln.strip()]
    published = {r["Service"]: sorted({f"{p['URL']}:{p['PublishedPort']}" for p in r.get("Publishers") or []
                                       if p.get("PublishedPort")}) for r in ps}
    published = {k: v for k, v in published.items() if v}
    rep.step("NET-01", "Host'a yalnızca frontend, backend ve (profil) mailpit portları 127.0.0.1 üzerinden açık",
             set(published) <= {"frontend", "backend", "mailpit"} and "frontend" in published
             and all(a.startswith("127.0.0.1:") for v in published.values() for a in v),
             {"published": published, "services": sorted(r["Service"] for r in ps)})

    matrix = {
        ("frontend", "backend", 8000): "OPEN", ("frontend", "postgres", 5432): "NO_DNS",
        ("frontend", "redis", 6379): "NO_DNS", ("frontend", "ollama", 11434): "NO_DNS",
        ("frontend", "sandbox-gate", 2375): "NO_DNS", ("frontend", "socket-proxy", 2375): "NO_DNS",
        ("backend", "postgres", 5432): "OPEN", ("backend", "redis", 6379): "OPEN",
        ("backend", "ollama", 11434): "NO_DNS", ("backend", "sandbox-gate", 2375): "NO_DNS",
        ("backend", "socket-proxy", 2375): "NO_DNS",
        ("worker", "postgres", 5432): "OPEN", ("worker", "redis", 6379): "OPEN", ("worker", "ollama", 11434): "OPEN",
        ("worker", "sandbox-gate", 2375): "OPEN", ("worker", "socket-proxy", 2375): "NO_DNS",
        ("sandbox-gate", "socket-proxy", 2375): "OPEN", ("sandbox-gate", "postgres", 5432): "NO_DNS",
        ("sandbox-gate", "redis", 6379): "NO_DNS", ("sandbox-gate", "backend", 8000): "NO_DNS",
        ("postgres", "1.1.1.1", 443): "CLOSED", ("redis", "1.1.1.1", 443): "CLOSED",
        ("postgres", "frontend", 8080): "NO_DNS", ("postgres", "ollama", 11434): "NO_DNS",
        ("redis", "frontend", 8080): "NO_DNS", ("redis", "sandbox-gate", 2375): "NO_DNS",
    }
    observed = {f"{s}→{h}:{p}": reach(s, h, p) for (s, h, p) in matrix}
    mismatches = {k: v for (s, h, p), exp in matrix.items() if (v := observed[f"{s}→{h}:{p}"]) != exp
                  for k in [f"{s}→{h}:{p} (beklenen {exp})"]}
    rep.step("NET-02", "Servisler arası erişim matrisi: izinli yollar açık, gereksiz yollar kapalı (ağ ayrımı)",
             not mismatches, {"observed": observed, "mismatches": mismatches})

    # ---------------------------------------------------------------- CNT
    cnt, problems = {}, []
    for r in ps:
        info = inspect(r["ID"])
        hc, cfg = info["HostConfig"], info["Config"]
        binds = [m for m in info.get("Mounts") or [] if m.get("Type") == "bind"]
        row = {"user": cfg.get("User") or "(imaj varsayılanı)", "privileged": hc.get("Privileged"),
               "cap_drop": hc.get("CapDrop"), "cap_add": hc.get("CapAdd"), "readonly_rootfs": hc.get("ReadonlyRootfs"),
               "no_new_privileges": "no-new-privileges:true" in (hc.get("SecurityOpt") or []),
               "memory": hc.get("Memory"), "pids_limit": hc.get("PidsLimit"),
               "binds": [f"{m['Destination']}{'' if m.get('RW') else ':ro'}" for m in binds],
               "network_mode": hc.get("NetworkMode")}
        cnt[r["Service"]] = row
        if row["privileged"] or not row["no_new_privileges"] or "ALL" not in (row["cap_drop"] or []):
            problems.append(f"{r['Service']}: ayrıcalık/capability")
        if not row["readonly_rootfs"]:
            problems.append(f"{r['Service']}: yazılabilir kök")
        if not row["memory"] or not row["pids_limit"]:
            problems.append(f"{r['Service']}: kaynak sınırı yok")
        for m in binds:
            sock = "docker.sock" in m["Destination"]
            if (sock and (r["Service"] != "socket-proxy" or m.get("RW"))) or (
                    not sock and not m["Destination"].startswith(dotenv.get("SANDBOX_WORK_ROOT",
                                                                            "/srv/testkalkan/work"))):
                problems.append(f"{r['Service']}: beklenmeyen bağlama {m['Destination']}")
    uids = {}
    for svc in ("redis", "postgres", "mailpit", "backend", "worker", "frontend", "sandbox-gate"):
        res = compose("exec", "-T", svc, "sh", "-c",
                      "for p in /proc/[0-9]*; do n=$(cat $p/comm 2>/dev/null); u=$(awk '/^Uid:/{print $2}' "
                      "$p/status 2>/dev/null); echo \"$n:$u\"; done", timeout=30)
        # Bu denetimin kendi yardımcı süreçleri (docker exec ile root olarak başlar) sayılmaz.
        uids[svc] = sorted({x for x in res.stdout.split() if x.split(":")[0] not in HELPERS})
    root_procs = {s: [p for p in v if p.endswith(":0")] for s, v in uids.items()}
    root_procs = {s: v for s, v in root_procs.items() if v}
    rep.step("CNT-01", "Container'lar ayrıcalıksız: cap-drop ALL, no-new-privileges, salt okunur kök, bellek/PID "
             "sınırı; socket yalnızca proxy'de (ro); uygulama süreçleri root değil (ollama hariç, belgeli)",
             not problems and not root_procs, {"containers": cnt, "process_uids": uids, "problems": problems,
                                               "root_processes": root_procs})

    # ---------------------------------------------------------------- GATE
    pg = container("postgres")
    attack = driver("attacker", json.dumps({"project": project, "postgres_id": inspect(pg["ID"])["Id"],
                                            "postgres_name": pg["Name"]}))
    create_ok = all(v["rc"] not in (0, None) and "sandbox-gate: politika ihlali" in v["error"]
                    for v in attack["create"].values())
    api_denied = {k: v for k, v in attack["api"].items() if k != "ps_sandbox_filtered"}
    api_ok = all("sandbox-gate: politika ihlali" in v["error"] for v in api_denied.values())
    pg_after = inspect(pg["ID"])["State"]["Status"]
    rep.step("GATE-01", "Ele geçirilmiş worker senaryosu: politika dışı container oluşturma istekleri kapıda reddedilir",
             create_ok and len(attack["create"]) >= 15,
             {k: v["error"].removeprefix("docker: ") for k, v in attack["create"].items()})
    rep.step("GATE-02", "Başka container'lar listelenemez, incelenemez, durdurulamaz, silinemez; image/volume/ağ/exec/"
             "sistem uçları kapalı; postgres çalışmaya devam eder",
             api_ok and attack["api"]["ps_sandbox_filtered"]["rc"] == 0 and pg_after == "running",
             {"api": {k: v["error"] or f"rc={v['rc']}" for k, v in attack["api"].items()},
              "postgres_state_after": pg_after})
    rep.step("GATE-03", "Worker socket proxy'ye ve Docker socket'ine doğrudan ulaşamaz; tek yol politika kapısıdır",
             attack["direct_proxy"]["rc"] != 0 and "socket-proxy" in attack["direct_proxy"]["error"]
             and attack["direct_daemon_socket"]["rc"] != 0 and attack["allowed_control"]["rc"] == 0,
             {"direct_proxy": attack["direct_proxy"]["error"], "direct_socket": attack["direct_daemon_socket"]["error"],
              "via_gate_version": attack["allowed_control"]["rc"]})

    # ---------------------------------------------------------------- SBX
    probe_run = driver("sandbox", "probe", "120")
    p = probe_run.get("probe") or {}
    net_ok = bool(p) and all(v in ("NO_DNS", "ENETUNREACH", "ECONNREFUSED", "EHOSTUNREACH")
                             for v in p.get("net", {}).values())
    secret_env = [k for k in p.get("env_keys", []) if re.search(r"SECRET|PASSWORD|API_KEY|TOKEN|REDIS|POSTGRES|EMAIL",
                                                                 k)]
    rep.step("SBX-01", "Sandbox ağı yok: uygulama servisleri, kapı/proxy, host ağ geçidi, metadata ve internet "
             "erişilemez; DNS yok; yalnızca loopback arayüzü",
             net_ok and p.get("interfaces") == ["lo"] and p.get("dns_public") == "NO_DNS",
             {"interfaces": p.get("interfaces"), "net": p.get("net"), "dns_public": p.get("dns_public")})
    rep.step("SBX-02", "Sandbox'ta gizli değer ve uygulama verisi yok: ortamda sır yok; socket, arşiv/rapor volume'ları, "
             "çalışma alanı kökü ve diğer çalışma alanları görünmez; tek bağlama kendi çalışma alanı (ro)",
             not secret_env and not any(p.get("paths", {}).values()) and p.get("workspace_entries") == ["probe.py"]
             and [m["target"] for m in p.get("mounts", []) if m["fstype"] not in ("proc", "sysfs", "tmpfs")
                  and m["target"] not in ("/", "/etc/resolv.conf", "/etc/hostname", "/etc/hosts")] == ["/sandbox/work"],
             {"env_keys": p.get("env_keys"), "paths": p.get("paths"), "workspace_entries": p.get("workspace_entries"),
              "mounts": p.get("mounts")})
    rep.step("SBX-03", "Sandbox yetkisiz: uid 10001, capability yok, no-new-privileges, seccomp filtresi, setuid(0) "
             "reddedilir; kök/çalışma alanı salt okunur, /tmp noexec",
             p.get("uid") == 10001 and p.get("cap_eff") == "0000000000000000" and p.get("no_new_privs") == "1"
             and p.get("seccomp") == "2" and p.get("setuid_root") == "EPERM" and p.get("tmp_exec") == "EACCES"
             and all(v == "EROFS" for k, v in p.get("write", {}).items() if not k.startswith(("/tmp", "/sandbox/home")))
             and p.get("write", {}).get("/tmp/probe.txt") == "WRITABLE",
             {k: p.get(k) for k in ("uid", "cap_eff", "cap_bnd", "no_new_privs", "seccomp", "setuid_root", "write",
                                    "tmp_exec")})
    limits = probe_run.get("evidence", {})
    flood = p.get("pid_flood", {})
    rep.step("SBX-04", "Kaynak sınırları içeriden görünür ve uygulanır: bellek 768 MiB (takas yok), 1 CPU, PID 256 "
             "(çatallanma taşması durdurulur), nofile 1024, core 0",
             p.get("cgroup", {}).get("memory.max") == str(768 * 1024 * 1024)
             and p.get("cgroup", {}).get("memory.swap.max") == "0" and p.get("cgroup", {}).get("pids.max") == "256"
             and p.get("cgroup", {}).get("cpu.max") == "100000 100000" and flood.get("stopped_by") == "EAGAIN"
             and flood.get("forked", 9999) < 256 and p.get("rlimit", {}).get("nofile") == [1024, 1024],
             {"cgroup": p.get("cgroup"), "pid_flood": flood, "rlimit": p.get("rlimit"),
              "inspect": {k: limits.get(k) for k in ("memory_bytes", "memory_swap_bytes", "nano_cpus", "pids_limit")}})
    mem_run = driver("sandbox", "memory", "120")
    rep.step("SBX-05", "Bellek sınırını aşan süreç container içinde öldürülür (OOM, çıkış 137); container ve çalışma "
             "alanı temizlenir",
             mem_run["exit_code"] == 137 and mem_run["evidence"].get("oom_killed") is True
             and (mem_run.get("probe") or {}).get("allocated_mib") is None
             and not mem_run["container_leftovers"] and not mem_run["workspace_left"],
             {k: mem_run[k] for k in ("exit_code", "wall_s", "container_leftovers", "workspace_left")}
             | {"oom_killed": mem_run["evidence"].get("oom_killed"),
                "oom_reported_by_docker": mem_run["evidence"].get("oom_reported_by_docker")})
    slow_run = driver("sandbox", "sleep", "10")
    rep.step("SBX-06", "Süre sınırını aşan sandbox host tarafından öldürülür (10 sn); container ve çalışma alanı "
             "temizlenir",
             slow_run["evidence"].get("host_killed") is True and slow_run["wall_s"] < 40
             and not slow_run["container_leftovers"] and not slow_run["workspace_left"],
             {k: slow_run[k] for k in ("exit_code", "wall_s", "container_leftovers", "workspace_left")}
             | {"host_killed": slow_run["evidence"].get("host_killed")})

    # ---------------------------------------------------------------- AUTH (kullanıcılar)
    users = {n: {"username": f"h805_{n}_{stamp}", "password": secrets.token_urlsafe(18)} for n in ("a", "b", "kilit")}
    for u in users.values():
        vc.create_user(u["username"], u["password"])
        secrets_seen += [u["password"]]
    tokens = {}
    for n in ("a", "b"):
        s, body, _ = call(api, "POST", "/api/auth/login/", body=users[n])
        tokens[n] = body["access"]
        secrets_seen += [body["access"], body["refresh"]]

    # ---------------------------------------------------------------- HOST + temizlik (başarılı/başarısız analiz)
    def project_with_refs(name: str, data: bytes) -> int:
        s, proj, _ = upload(api, tokens["a"], name, data)
        if s != 201:
            raise SystemExit(f"Proje yüklenemedi ({name}): {s} {proj}")
        h804.add_references(api, tokens["a"], proj["id"])
        return proj["id"]

    def leftovers(run_id: int) -> dict:
        names = sh("docker", "ps", "-a", "--filter", f"name=testkalkan-run-{run_id}-", "--format", "{{.Names}}")
        entries = compose("exec", "-T", "worker", "sh", "-c", "ls -A \"$SANDBOX_WORK_ROOT\" | wc -l")
        return {"containers": names.stdout.split(), "work_root_entries": int(entries.stdout.strip() or -1)}

    hostile_pid = project_with_refs(f"H8-05 kotu niyetli {stamp}", hostile_fixture(stamp))
    s, run, _ = start(api, tokens["a"], hostile_pid)
    hostile = follow(api, tokens["a"], run["id"])
    time.sleep(2)
    markers = {svc: compose("exec", "-T", svc, "sh", "-c", f"ls /tmp/tk-h805-hostile-{stamp} 2>/dev/null || true")
               .stdout.strip() for svc in ("backend", "worker")}
    ex = hostile.get("execution") or {}
    counts = ex.get("counts") or ex.get("by_status") or {}
    clean_ok = leftovers(run["id"])
    rep.step("HOST-01", "Kötü niyetli hedef proje: içe aktarma anında çalışan kod backend/worker'da çalışmaz (iz dosyası "
             "yok), sandbox'ta hiçbir servise/internete bağlanamaz ve testler normal sonuçlanır",
             hostile.get("status") == "COMPLETED" and not any(markers.values())
             and ex.get("state") not in (None, "FAILED") and clean_ok["containers"] == []
             and clean_ok["work_root_entries"] == 0,
             {"run_id": run["id"], "status": hostile.get("status"), "execution_state": ex.get("state"),
              "execution_counts": counts, "marker_in_backend_or_worker": markers, "cleanup": clean_ok})

    broken_pid = project_with_refs(f"H8-05 bozuk {stamp}", broken_fixture())
    s, run, _ = start(api, tokens["a"], broken_pid)
    broken = follow(api, tokens["a"], run["id"])
    time.sleep(2)
    clean_fail = leftovers(run["id"])
    bex = broken.get("execution") or {}
    rep.step("SBX-07", "Başarısız sandbox işlemi (hedef ayarları içe aktarılamaz) sonrasında da container ve çalışma "
             "alanı kalmaz",
             broken.get("status") in ("COMPLETED", "FAILED") and clean_fail["containers"] == []
             and clean_fail["work_root_entries"] == 0,
             {"run_id": run["id"], "status": broken.get("status"), "error_code": broken.get("error_code"),
              "execution_state": bex.get("state"), "cleanup": clean_fail})

    # ---------------------------------------------------------------- AUTH
    a_run = run["id"]
    unauth = {p: call(api, "GET", p)[0] for p in ("/api/projects/", f"/api/analysis-runs/{a_run}/", "/api/auth/me/")}
    header = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').rstrip(b"=").decode()
    claims = json.loads(base64.urlsafe_b64decode(tokens["a"].split(".")[1] + "=="))
    forged_body = base64.urlsafe_b64encode(json.dumps({**claims, "user_id": claims.get("user_id")}).encode())
    forged = f"{header}.{forged_body.rstrip(b'=').decode()}."
    tampered = tokens["a"][:-4] + ("AAAA" if not tokens["a"].endswith("AAAA") else "BBBB")
    bad_tokens = {"alg_none": call(api, "GET", "/api/auth/me/", forged)[0],
                  "bad_signature": call(api, "GET", "/api/auth/me/", tampered)[0],
                  "garbage": call(api, "GET", "/api/auth/me/", "abc.def.ghi")[0]}
    rep.step("AUTH-01", "Kimlik doğrulaması olmadan, imzasız (alg=none) veya imzası bozuk JWT ile erişim 401",
             set(unauth.values()) == {401} and set(bad_tokens.values()) == {401},
             {"anonymous": unauth, "invalid_tokens": bad_tokens})
    s_proj = call(api, "GET", f"/api/projects/{hostile_pid}/", tokens["b"])[0]
    s_run = call(api, "GET", f"/api/analysis-runs/{a_run}/", tokens["b"])[0]
    s_tests = call(api, "GET", f"/api/analysis-runs/{a_run}/tests/", tokens["b"])[0]
    s_start = start(api, tokens["b"], hostile_pid)[0]
    s_del = call(api, "DELETE", f"/api/projects/{hostile_pid}/", tokens["b"])[0]
    listing = call(api, "GET", "/api/projects/", tokens["b"])[1]
    items = listing.get("results", listing) if isinstance(listing, dict) else listing
    rep.step("AUTH-02", "Kullanıcı sahipliği: B, A'nın projesini/analizini/testlerini göremez, silemez, analiz "
             "başlatamaz; listesinde A'nın kaydı yok",
             s_proj == 404 and s_run == 404 and s_tests == 404 and s_start in (400, 404) and s_del == 404
             and all(i.get("id") != hostile_pid for i in items or []),
             {"project": s_proj, "run": s_run, "tests": s_tests, "start_on_foreign_project": s_start,
              "delete_foreign_project": s_del})
    victim = users["kilit"]
    time.sleep(61)  # IP başına giriş sınırı (10/dk) penceresi boşalsın; kilit adımı bu sınırdan bağımsız ölçülsün
    wrong = "Yanlis-" + secrets.token_urlsafe(10)
    secrets_seen.append(wrong)
    fails = [call(api, "POST", "/api/auth/login/", body={"username": victim["username"], "password": wrong})[0]
             for _ in range(3)]
    s_locked, locked_body, _ = call(api, "POST", "/api/auth/login/", body=victim)
    conf = compose("exec", "-T", "backend", "python", "manage.py", "shell", "-c",
                   "from django.conf import settings as s; import json; print(json.dumps({'failure_limit': "
                   "s.AXES_FAILURE_LIMIT, 'cooloff_minutes': s.AXES_COOLOFF_TIME.total_seconds()/60, "
                   "'lockout_parameters': s.AXES_LOCKOUT_PARAMETERS, 'access_minutes': "
                   "s.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'].total_seconds()/60, 'refresh_days': "
                   "s.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].days, 'rotate': s.SIMPLE_JWT['ROTATE_REFRESH_TOKENS'], "
                   "'blacklist': s.SIMPLE_JWT['BLACKLIST_AFTER_ROTATION']}))")
    auth_conf = json.loads(conf.stdout.strip().splitlines()[-1])
    rep.step("AUTH-03", "Üç başarısız girişten sonra doğru parola da reddedilir (429, kilit süresi 15 dk); JWT ömürleri "
             "ve rotasyon dağıtım ayarlarında",
             fails[:2] == [401, 401] and fails[2] in (401, 429) and s_locked == 429
             and (locked_body or {}).get("code") == "account_locked" and auth_conf["failure_limit"] == 3
             and auth_conf["cooloff_minutes"] == 15 and auth_conf["rotate"] and auth_conf["blacklist"]
             and "access" not in (locked_body or {}),
             {"failed_attempts": fails, "correct_password_after_lock": s_locked,
              "lock_code": (locked_body or {}).get("code"),
              "lock_response_keys": sorted((locked_body or {}).keys()), "settings": auth_conf})
    time.sleep(61)  # giriş/sıfırlama uçları aynı IP sınırını paylaşır
    reset_user = users["b"]
    email = reset_user["username"] + "@example.test"
    s_req, req_body, _ = call(api, "POST", "/api/auth/password-reset/", body={"email": email})
    s_unknown, unknown_body, _ = call(api, "POST", "/api/auth/password-reset/",
                                      body={"email": f"yok_{stamp}@example.test"})
    time.sleep(2)
    link = None
    with urllib.request.urlopen(args.mailpit.rstrip("/") + "/api/v1/messages?limit=50", timeout=10) as r:
        msgs = json.load(r).get("messages") or []
    mid = next((m["ID"] for m in msgs if any(t.get("Address") == email for t in m.get("To") or [])), None)
    if mid:
        with urllib.request.urlopen(args.mailpit.rstrip("/") + f"/api/v1/message/{mid}", timeout=10) as r:
            text = json.load(r).get("Text") or ""
        link = re.search(r"https?://\S+", text)
    params = dict(re.findall(r"[?&](uid|token)=([^&\s]+)", link.group(0))) if link else {}
    secrets_seen += [v for v in params.values() if len(v) >= 8]
    new_pw = "Yeni-" + secrets.token_urlsafe(14)
    secrets_seen.append(new_pw)
    s_confirm = call(api, "POST", "/api/auth/password-reset/confirm/", body={**params, "new_password": new_pw})[0]
    s_reuse = call(api, "POST", "/api/auth/password-reset/confirm/",
                   body={**params, "new_password": "Baska-" + secrets.token_urlsafe(14)})[0]
    s_old = call(api, "POST", "/api/auth/login/", body=reset_user)[0]
    s_new = call(api, "POST", "/api/auth/login/", body={"username": reset_user["username"], "password": new_pw})[0]
    rep.step("AUTH-04", "SMTP ile şifre sıfırlama: e-posta gönderilir, bağlantı bir kez kullanılır, eski parola geçersiz; "
             "kayıtlı olmayan adres aynı yanıtı alır (kullanıcı ifşası yok)",
             s_req == s_unknown == 200 and req_body == unknown_body and bool(params.get("token"))
             and s_confirm == 200 and s_reuse == 400 and s_old == 401 and s_new == 200,
             {"request": s_req, "unknown_email": s_unknown, "same_response_body": req_body == unknown_body,
              "mail_received": bool(mid), "link_host": re.sub(r"(https?://[^/]+).*", r"\1", link.group(0)) if link
              else None, "confirm": s_confirm, "reuse": s_reuse, "old_password_login": s_old,
              "new_password_login": s_new})
    time.sleep(61)
    burst = []
    for i in range(12):
        st, bd, _ = call(api, "POST", "/api/auth/login/",
                         body={"username": f"h805_yok_{stamp}_{i}", "password": "x" * 12})
        burst.append(st)
    rep.step("AUTH-05", "Kimlik uçlarında istemci IP'si başına istek sınırı (10/dk): sınır aşılınca 429",
             burst[:10] == [401] * 10 and burst[10:] == [429, 429],
             {"statuses": burst, "rate": "10/min (LOGIN_THROTTLE_RATE)"})

    # ---------------------------------------------------------------- UPL
    def archive_files() -> int:
        res = compose("exec", "-T", "backend", "sh", "-c", "find /var/lib/testkalkan/archives -type f | wc -l")
        return int(res.stdout.strip() or -1)

    def project_count(token) -> int:
        body = call(api, "GET", "/api/projects/?page_size=1000", token)[1]
        return body.get("count", len(body.get("results", []))) if isinstance(body, dict) else len(body or [])

    files_before, count_before = archive_files(), project_count(tokens["b"])
    rejected = {}
    for case, (fname, data) in bad_archives().items():
        payload, ctype = vc.multipart({"name": f"H8-05 {case}", "description": "x"}, "archive", fname, data)
        s, body, _ = call(api, "POST", "/api/projects/", tokens["b"], raw=payload, content_type=ctype, timeout=180)
        rejected[case] = {"status": s, "code": (body or {}).get("code") if isinstance(body, dict) else None}
    escaped = compose("exec", "-T", "backend", "sh", "-c",
                      "find / -xdev -name 'kacis.py' 2>/dev/null | head -5").stdout.split()
    rep.step("UPL-01", "Güvensiz arşivler reddedilir (yol geçişi, mutlak yol, sembolik bağ, sıkıştırma bombası, tür, "
             "bozuk içerik, boyut); proje kaydı ve diskte dosya oluşmaz, dizin dışına yazılmaz",
             all(v["status"] in (400, 413) for v in rejected.values()) and archive_files() == files_before
             and project_count(tokens["b"]) == count_before and not escaped,
             {"rejected": rejected, "archive_files_before_after": [files_before, archive_files()],
              "escaped_files": escaped})

    # ---------------------------------------------------------------- DEP
    s404, b404, _ = call(api, "GET", f"/api/yok-{stamp}/")
    req = urllib.request.Request(args.backend + "/api/health/live/", headers={"Host": "kotu.example"})
    try:
        host_status = urllib.request.urlopen(req, timeout=10).status
    except urllib.error.HTTPError as e:
        host_status = e.code
    req = urllib.request.Request(args.base + "/api/auth/login/", method="OPTIONS",
                                 headers={"Origin": "https://kotu.example", "Access-Control-Request-Method": "POST"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            cors = r.headers.get("Access-Control-Allow-Origin")
    except urllib.error.HTTPError as e:
        cors = e.headers.get("Access-Control-Allow-Origin")
    with urllib.request.urlopen(args.base + "/", timeout=10) as r:
        fe_headers = {k: r.headers.get(k) for k in ("Content-Security-Policy", "X-Content-Type-Options",
                                                     "X-Frame-Options", "Referrer-Policy", "Server")}
    try:
        api_resp = urllib.request.urlopen(args.base + "/api/health/live/", timeout=10)
        api_headers = {k: api_resp.headers.get(k) for k in ("X-Content-Type-Options", "X-Frame-Options",
                                                             "Referrer-Policy", "Cross-Origin-Opener-Policy")}
    except urllib.error.HTTPError as e:
        api_headers = {"status": e.code}
    docs = {"/api/schema/": call(api, "GET", "/api/schema/")[0],
            "/api/docs/": call(api, "GET", "/api/docs/", headers={"Accept": "text/html"})[0]}
    with urllib.request.urlopen(args.base + "/admin/login/", timeout=10) as r:
        admin_page = r.read().decode("utf-8", "replace")
    admin_fe = "django-admin" if "csrfmiddlewaretoken" in admin_page else "spa-index"  # nginx: SPA geri dönüşü
    rep.step("DEP-01", "DEBUG kapalı (404'te hata ayıklama sayfası yok), yabancı Host 400, yabancı kökene CORS izni "
             "yok, güvenlik başlıkları var, API belgeleri anonim erişime kapalı, yönetim paneli vekilde yayınlanmaz",
             s404 == 404 and "Traceback" not in json.dumps(b404) and host_status == 400 and not cors
             and fe_headers["X-Frame-Options"] == "DENY" and bool(fe_headers["Content-Security-Policy"])
             and api_headers.get("X-Content-Type-Options") == "nosniff" and set(docs.values()) <= {401, 403}
             and admin_fe == "spa-index" and "nginx/" not in (fe_headers.get("Server") or ""),
             {"unknown_url": s404, "foreign_host": host_status, "cors_allow_origin": cors,
              "frontend_headers": fe_headers, "api_headers": api_headers, "api_docs": docs,
              "admin_via_frontend": admin_fe})

    def check_deploy(extra_env: dict) -> dict:
        env_args = [a for k, v in extra_env.items() for a in ("-e", f"{k}={v}")]
        res = compose("run", "--rm", "--no-deps", "-T", *env_args, "backend", "manage", "check", "--deploy",
                      timeout=300)
        text = res.stdout + res.stderr
        return {"exit": res.returncode, "warnings": sorted(set(re.findall(r"\((security\.W\d+|[a-z_]+\.[WE]\d+)\)",
                                                                           text))),
                "summary": next((ln.strip() for ln in text.splitlines() if "identified" in ln or "no issues" in ln),
                                "")}

    local = check_deploy({})
    production = check_deploy({"SECURE_SSL_REDIRECT": "true", "SESSION_COOKIE_SECURE": "true",
                               "CSRF_COOKIE_SECURE": "true", "SECURE_HSTS_SECONDS": "31536000",
                               "SECURE_PROXY_SSL_HEADER": "true", "DJANGO_ALLOWED_HOSTS": "testkalkan.example",
                               "CSRF_TRUSTED_ORIGINS": "https://testkalkan.example"})
    rep.step("DEP-02", "check --deploy: yerel HTTP kurulumunda yalnızca HTTPS'e bağlı beklenen uyarılar; HTTPS "
             "üretim ayarlarıyla hiç uyarı yok",
             set(local["warnings"]) <= {"security.W004", "security.W008", "security.W012", "security.W016"}
             and production["warnings"] == [] and production["exit"] == 0,
             {"local_http": local, "production_https": production})

    # ---------------------------------------------------------------- SEC
    distribution, extra = {}, []
    for r in ps:
        env = dict(e.split("=", 1) for e in inspect(r["ID"])["Config"]["Env"] if "=" in e)
        held = {k for k in SECRET_KEYS if env.get(k)}
        distribution[r["Service"]] = sorted(held)
        if held - EXPECTED_SECRETS.get(r["Service"], set()):
            extra.append(r["Service"])
    rep.step("SEC-01", "Gizli değerler yalnızca ihtiyaç duyan servislerde (frontend, kapı, proxy, ollama, mailpit'te "
             "hiçbiri yok); değerler Compose'a .env'den gelir, compose dosyasında sır yok",
             # Yalnızca sır değerleri aranır: model adı, izinli host gibi sır olmayan .env değerleri Compose
             # varsayılanlarıyla aynı olabilir (.env.docker.example'dan kopyalanan .env'de hepsi aynıdır).
             not extra and not any(v in (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
                                   for v in secrets_seen),
             {"secrets_by_service": distribution, "unexpected": extra})
    images = sorted({inspect(r["ID"])["Config"]["Image"] for r in ps if "testkalkan" in r["Image"]})
    image_hits = {}
    for img in images:
        meta = sh("docker", "image", "inspect", img, "--format", "{{json .Config.Env}}").stdout
        hist = sh("docker", "history", "--no-trunc", "--format", "{{.CreatedBy}}", img).stdout
        # Gerçek özel anahtar = gövdesi olan PEM bloğu (paketlerdeki "<...>" yer tutucuları sayılmaz); .env.example
        # şablonu dışında .env dosyası ve SSH anahtar dosyası aranır.
        files = sh("docker", "run", "--rm", "--network", "none", "--entrypoint", "sh", img, "-c",
                   "find / -xdev \\( -name '.env' -o -name '.env.*' -o -name 'id_rsa' -o -name 'id_ed25519' \\) "
                   "-not -name '*.example' -not -path '/proc/*' 2>/dev/null | head -5; "
                   "grep -rlIE -- '-----BEGIN [A-Z ]*PRIVATE KEY-----$' /app /opt /etc /root /home /usr/share/nginx "
                   "2>/dev/null | head -5", timeout=180).stdout.split()
        image_hits[img] = {"secret_values_in_env_or_history": sum(v in meta + hist for v in secrets_seen),
                           "secret_like_files": files}
    fe_image = next((i for i in images if "frontend" in i), None)
    fe_scan = sh("docker", "run", "--rm", "--network", "none", "--entrypoint", "sh", fe_image, "-c",
                 "grep -rIlE 'gsk_[A-Za-z0-9]{20}|AIza[0-9A-Za-z_-]{30}|sk-[A-Za-z0-9]{20}|SECRET_KEY|PASSWORD=' "
                 "/usr/share/nginx/html 2>/dev/null | head", timeout=120).stdout.split() if fe_image else ["?"]
    fe_values = sh("docker", "run", "--rm", "--network", "none", "--entrypoint", "sh", fe_image, "-c",
                   "cat $(find /usr/share/nginx/html -type f) 2>/dev/null", timeout=120).stdout if fe_image else ""
    rep.step("SEC-02", "İmajlarda gizli değer yok: ortam/katman geçmişinde .env değerleri yok, .env/anahtar dosyası yok; "
             "frontend derleme çıktısında anahtar kalıbı ve .env değeri yok",
             all(v["secret_values_in_env_or_history"] == 0 and not v["secret_like_files"] for v in image_hits.values())
             and not fe_scan and not any(v in fe_values for v in secrets_seen),
             {"images": image_hits, "frontend_pattern_hits": fe_scan})

    time.sleep(2)
    all_logs = compose("logs", "--no-color", "--since", since, timeout=300).stdout
    leaks = sum(all_logs.count(v) for v in set(secrets_seen) if v)
    gate_denials = [json.loads(ln.split("| ", 1)[1]) for ln in all_logs.splitlines()
                    if "sandbox.gate.denied" in ln and "| {" in ln]
    rep.step("SEC-03", "Bu koşunun bütün servis loglarında gizli değer, parola, JWT ve sıfırlama token'ı yok; kapı "
             "reddettiği her isteği WARNING olarak kaydeder",
             leaks == 0 and len(gate_denials) >= len(attack["create"]) + len(api_denied) - 1
             and all(d["level"] == "WARNING" and d["fields"].get("reasons") for d in gate_denials),
             {"checked_values": len(set(secrets_seen)), "hits": leaks, "log_lines": len(all_logs.splitlines()),
              "gate_denials": len(gate_denials),
              "gate_denial_reasons": sorted({",".join(d["fields"]["reasons"]) for d in gate_denials})})
    (out / "kapi-ret-ornekleri.jsonl").write_text("\n".join(json.dumps(d, ensure_ascii=False)
                                                             for d in gate_denials[:20]) + "\n", encoding="utf-8",
                                                  newline="\n")
    (out / "sandbox-sonda.json").write_text(json.dumps({"probe": probe_run, "memory": mem_run, "timeout": slow_run},
                                                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                            newline="\n")

    # ---------------------------------------------------------------- DEP-03 HTTPS dış vekil simülasyonu
    # En sonda çalışır: backend ve frontend yeniden oluşturulur (container kimlikleri ve önceki loglar değişir).
    https = https_behind_proxy(args, out, stamp)
    rep.step("DEP-03", "HTTPS dış vekil arkasında üretim ayarları: düz HTTP 301 ile https'e, X-Forwarded-Proto=https "
             "ile yönlendirme döngüsü yok ve HSTS var; çerezler Secure; güvenilen vekil dosyasıyla gerçek istemci IP'si",
             https["plain_http"]["status"] == 301 and https["plain_http"]["location"].startswith("https://")
             and https["forwarded_https"]["status"] == 401 and https["forwarded_https"]["hsts"]
             and https["recreated"] and https["csrf_cookie_secure"] and https["client_ip_logged"] == https["claimed_client_ip"]
             and https["restored"],
             https)

    report["steps"] = rep.steps
    report["finished_utc"] = now()
    report["summary"] = {"total": len(rep.steps), "passed": sum(s["result"] == "PASS" for s in rep.steps)}
    (out / "h8-05-dogrulama.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0 if report["summary"]["passed"] == report["summary"]["total"] else 1


if __name__ == "__main__":
    sys.exit(main())

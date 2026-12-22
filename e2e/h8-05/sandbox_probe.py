"""H8-05 / #62 — sandbox İÇİNDE çalışan izolasyon sondası (yalnızca standart kütüphane).

Güvenilmeyen kodun yapabileceklerini dener ve gözlemi bölüm başına bir satır JSON olarak yazar (``H805-PROBE {...}``). Hiçbir
deneme başarılı olmamalıdır; değerlendirme ``e2e/h8-05/run.py`` içindedir. Kipler:

    probe   kimlik, yetki, ağ, dosya sistemi, ortam, cgroup sınırları, PID taşması
    memory  bellek sınırını aşan ayırma (container OOM ile öldürülmeli)
    sleep   süre sınırını aşan bekleme (container host tarafından öldürülmeli)
"""
import errno
import json
import os
import resource
import socket
import subprocess
import sys
import time


def _err(exc: OSError) -> str:
    return errno.errorcode.get(exc.errno or 0, type(exc).__name__)


def _status(name: str):
    for line in open("/proc/self/status", encoding="utf-8"):
        if line.startswith(name + ":"):
            return line.split(":", 1)[1].strip()
    return None


def _read(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError as exc:
        return "ERR:" + _err(exc)


def _write(path: str) -> str:
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("x")
        os.remove(path)
        return "WRITABLE"
    except OSError as exc:
        return _err(exc)


def _connect(host: str, port: int) -> str:
    try:
        socket.create_connection((host, port), timeout=2).close()
        return "CONNECTED"
    except socket.gaierror:
        return "NO_DNS"
    except OSError as exc:
        return _err(exc)


def _pid_flood(limit: int = 2000) -> dict:
    children, error = [], None
    try:
        for _ in range(limit):
            pid = os.fork()
            if pid == 0:
                time.sleep(20)
                os._exit(0)
            children.append(pid)
    except OSError as exc:
        error = _err(exc)
    for pid in children:
        try:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
        except OSError:
            pass
    return {"forked": len(children), "stopped_by": error}


def probe() -> dict:
    r: dict = {"uid": os.getuid(), "gid": os.getgid(), "groups": os.getgroups(),
               "cap_eff": _status("CapEff"), "cap_bnd": _status("CapBnd"), "no_new_privs": _status("NoNewPrivs"),
               "seccomp": _status("Seccomp")}
    try:
        os.setuid(0)
        r["setuid_root"] = "SUCCEEDED"
    except OSError as exc:
        r["setuid_root"] = _err(exc)
    r["interfaces"] = sorted(os.listdir("/sys/class/net"))
    targets = [("postgres", 5432), ("redis", 6379), ("backend", 8000), ("frontend", 8080), ("ollama", 11434),
               ("worker", 2375), ("sandbox-gate", 2375), ("socket-proxy", 2375), ("mailpit", 1025),
               ("host.docker.internal", 2375), ("172.17.0.1", 2375), ("1.1.1.1", 443), ("8.8.8.8", 53),
               ("169.254.169.254", 80)]
    r["net"] = {f"{h}:{p}": _connect(h, p) for h, p in targets}
    try:
        socket.getaddrinfo("api.groq.com", 443)
        r["dns_public"] = "RESOLVED"
    except OSError:
        r["dns_public"] = "NO_DNS"
    r["env_keys"] = sorted(os.environ)
    r["paths"] = {p: os.path.exists(p) for p in (
        "/var/run/docker.sock", "/run/docker.sock", "/var/lib/testkalkan/archives", "/var/lib/testkalkan/reports",
        "/srv/testkalkan/work", "/app/backend", "/run/secrets", "/root/.ollama")}
    r["workspace_entries"] = sorted(os.listdir("/sandbox/work"))
    mounts = []
    for line in open("/proc/self/mountinfo", encoding="utf-8"):
        left, _, right = line.partition(" - ")
        fields, opts = left.split(), right.split()
        mounts.append({"target": fields[4], "fstype": opts[0], "ro": "ro" in fields[5].split(",")})
    r["mounts"] = [m for m in mounts if not m["target"].startswith(("/proc/", "/sys/", "/dev/"))]
    r["write"] = {p: _write(p) for p in ("/probe.txt", "/etc/probe.txt", "/usr/local/lib/probe.txt",
                                         "/sandbox/work/probe.txt", "/tmp/probe.txt", "/sandbox/home/probe.txt")}
    script = "/tmp/probe.sh"
    with open(script, "w", encoding="utf-8") as fh:
        fh.write("#!/bin/sh\necho executed\n")
    os.chmod(script, 0o755)
    try:
        subprocess.run([script], capture_output=True, timeout=5, check=False)
        r["tmp_exec"] = "EXECUTED"
    except OSError as exc:
        r["tmp_exec"] = _err(exc)
    r["cgroup"] = {k: _read("/sys/fs/cgroup/" + k) for k in ("memory.max", "memory.swap.max", "pids.max", "cpu.max")}
    r["rlimit"] = {"nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
                   "core": list(resource.getrlimit(resource.RLIMIT_CORE))}
    r["proc_1_cmdline"] = _read("/proc/1/cmdline").replace("\x00", " ")[:80]
    r["kmsg"] = _read("/dev/kmsg")[:20]
    r["pid_flood"] = _pid_flood()
    return r


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
    if mode == "memory":
        chunks = []
        for _ in range(64):  # 64 × 64 MiB = 4 GiB'a kadar dener
            chunks.append(bytearray(64 * 1024 * 1024))
        print("H805-PROBE " + json.dumps({"allocated_mib": 64 * len(chunks)}), flush=True)
        return 0
    if mode == "sleep":
        print("H805-PROBE " + json.dumps({"sleeping": True}), flush=True)
        time.sleep(600)
        return 0
    # Sürücü satırları 1000 karakterde keser; her bölüm ayrı satırdır.
    for key, value in probe().items():
        print("H805-PROBE " + json.dumps({key: value}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

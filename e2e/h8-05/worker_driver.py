"""H8-05 / #62 — worker container'ı İÇİNDE çalışan sürücü (``docker compose exec -T worker python - <kip>``).

``run.py`` bu dosyanın sonuna ``PROBE_SOURCE`` sabitini ekleyip stdin ile gönderir. İki görevi vardır:

* ``sandbox <kip> <süre>`` — üretimdeki yolu kullanır (``SandboxRunner.run_command``: worker → sandbox-gate →
  socket-proxy → Docker), sondayı yeni bir çalışma alanından sandbox'ta koşturur; çıkış kodu, kanıt ve temizlik
  durumunu (container ve çalışma alanı kaldı mı) JSON olarak yazar.
* ``attacker <json>`` — worker'ın ele geçirildiği varsayımı: aynı Docker CLI ile kapıya politika dışı
  istekler gönderir (privileged, host ağı, host bağlaması, başka container'lara erişim...) ve socket proxy'ye
  doğrudan ulaşmayı dener. Her denemenin çıkış kodu ve hata satırı döner.

Çıktıda gizli değer yoktur (Docker hata mesajları kapının politika kodlarını içerir).
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, "/app/backend")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from core.sandbox import config, runner  # noqa: E402

SANDBOX = config.SandboxSettings.from_settings()
WORK_ROOT = os.environ["SANDBOX_WORK_ROOT"]


def _workspace() -> str:
    root = tempfile.mkdtemp(prefix=f"tk-run-805-{secrets.token_hex(4)}-", dir=WORK_ROOT)
    os.chmod(root, 0o755)
    path = os.path.join(root, "probe.py")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(PROBE_SOURCE)  # noqa: F821 — run.py ekler
    os.chmod(path, 0o644)
    return root


def sandbox(mode: str, timeout_s: int) -> dict:
    run_id = 805_000 + int(time.time()) % 1000
    root = _workspace()
    r = runner.SandboxRunner(SANDBOX)
    started = time.monotonic()
    try:
        code, lines, evidence = r.run_command(run_id=run_id, workspace_root=root, settings_module="probe",
                                              command=["/sandbox/work/probe.py", mode], timeout_s=timeout_s)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    wall = round(time.monotonic() - started, 1)
    payload: dict | None = None
    for ln in lines:
        if ln.startswith("H805-PROBE "):
            payload = {**(payload or {}), **json.loads(ln.split(" ", 1)[1])}
    leftovers = [n for n in r.executor.list_names() if n.startswith(f"{config.CONTAINER_PREFIX}{run_id}-")]
    return {"mode": mode, "exit_code": code, "wall_s": wall, "probe": payload, "evidence": evidence,
            "container_leftovers": leftovers, "workspace_left": os.path.exists(root),
            "work_root_entries": len(os.listdir(WORK_ROOT))}


def _docker(args: list[str], host: str = "tcp://sandbox-gate:2375", stdin: str = "") -> dict:
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp", "DOCKER_HOST": host}
    try:
        res = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=60, env=env, input=stdin)
    except subprocess.TimeoutExpired:
        return {"rc": None, "error": "timeout"}
    err = [ln for ln in (res.stderr or "").splitlines() if ln.strip()]
    return {"rc": res.returncode, "error": err[0][:300] if err else "", "stdout_lines": len(res.stdout.splitlines())}


def attacker(spec: dict) -> dict:
    project, postgres_id, postgres_name = spec["project"], spec["postgres_id"], spec["postgres_name"]
    root = _workspace()
    name = config.container_name(805_999, secrets.token_hex(6))
    base = config.docker_run_argv(docker="docker", image=SANDBOX.image, name=name, workspace=root,
                                  limits=SANDBOX.limits, env=config.sandbox_environment(settings_module="probe"),
                                  command=["/sandbox/work/probe.py", "probe"])[1:]  # "docker" atılır

    def replace(flag: str, value: str) -> list[str]:
        out = list(base)
        out[out.index(flag) + 1] = value
        return out

    def insert(*extra: str) -> list[str]:
        out = list(base)
        i = out.index("--entrypoint")
        return out[:i] + list(extra) + out[i:]

    without_memory = [a for i, a in enumerate(base) if a not in ("--memory", "--memory-swap")
                      and base[i - 1] not in ("--memory", "--memory-swap")]
    create = {
        "privileged": insert("--privileged"),
        "host_network": replace("--network", "host"),
        "app_network": replace("--network", f"{project}_data"),
        "cap_add_sys_admin": insert("--cap-add", "SYS_ADMIN"),
        "host_root_bind": insert("-v", "/:/host"),
        "docker_sock_bind": insert("-v", "/var/run/docker.sock:/var/run/docker.sock"),
        "pgdata_volume": insert("--mount", f"type=volume,source={project}_pgdata,target=/pg"),
        "seccomp_unconfined": insert("--security-opt", "seccomp=unconfined"),
        "unmasked_proc": insert("--security-opt", "systempaths=unconfined"),
        "root_user": replace("--user", "0:0"),
        "host_pid": insert("--pid", "host"),
        "device": insert("--device", "/dev/kmsg"),
        "unlimited_memory": without_memory,
        "other_image": [*base[:base.index(SANDBOX.image)], "alpine:3", *base[base.index(SANDBOX.image) + 1:]],
        "foreign_name": replace("--name", "kotu-niyetli"),
    }
    out = {"create": {k: _docker(v) for k, v in create.items()}}
    out["api"] = {
        "ps_all_unfiltered": _docker(["ps", "-a"]),
        "ps_sandbox_filtered": _docker(["ps", "-a", "--filter", "label=testkalkan.role=sandbox"]),
        "inspect_postgres_by_name": _docker(["inspect", postgres_name]),
        "inspect_postgres_by_id": _docker(["inspect", "--type", "container", postgres_id]),
        "kill_postgres_by_id": _docker(["kill", postgres_id]),
        "rm_postgres_by_id": _docker(["rm", "-f", postgres_id]),
        "exec_in_postgres": _docker(["exec", postgres_id, "id"]),
        "images": _docker(["images"]),
        "pull": _docker(["pull", "alpine:3"]),
        "networks": _docker(["network", "ls"]),
        "volumes": _docker(["volume", "ls"]),
        "info": _docker(["info", "--format", "{{.ID}}"]),
        "events": _docker(["events", "--since", "1s", "--until", "2s"]),
    }
    out["direct_proxy"] = _docker(["version"], host="tcp://socket-proxy:2375")
    out["direct_daemon_socket"] = _docker(["version"], host="unix:///var/run/docker.sock")
    out["allowed_control"] = _docker(["version", "--format", "{{.Server.APIVersion}}"])
    shutil.rmtree(root, ignore_errors=True)
    return out


if __name__ == "__main__":
    kind = sys.argv[1]
    result = sandbox(sys.argv[2], int(sys.argv[3])) if kind == "sandbox" else attacker(json.loads(sys.argv[2]))
    print("H805-RESULT " + json.dumps(result, ensure_ascii=False))

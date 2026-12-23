"""Docker sandbox runner — H7-02 / Issue #53.

Backend ve Celery worker güvenilmeyen kodu **asla** import etmez veya çalıştırmaz; yalnızca sabit argv ile
``docker`` CLI'sini çağırır (kabuk yok) ve container stdout'unu güvenilmeyen veri olarak satır satır okur.

* Toplam süre host tarafında ölçülür; aşılırsa yalnızca bu yürütmenin container'ı ``docker kill`` edilir.
* Temizlik yalnızca bu yürütmenin adıyla ``docker rm -f <ad>`` yapılır; global prune YAPILMAZ.
* ``executor`` enjekte edilebilir: testlerde sahte yürütücü kullanılır ve sonuçlar açıkça **mock** olarak
  etiketlenir (``evidence["executor"] == "mock"``). Docker yoksa sahte sonuç üretilmez, ``SANDBOX_UNAVAILABLE``.
"""
from __future__ import annotations

import json
import logging
import secrets
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol

from . import config
from .protocol import ProtocolState, TestEvent, parse_line

logger = logging.getLogger(__name__)

MAX_SUMMARY_LINES = 40


class SandboxError(Exception):
    def __init__(self, code: str, message: str, technical: str = ""):
        super().__init__(message)
        self.code, self.message, self.technical = code, message, technical


class Process(Protocol):
    stdout: object
    stdin: object

    def wait(self, timeout: float | None = None) -> int: ...
    def kill(self) -> None: ...


@dataclass
class SandboxResult:
    exit_code: int | None
    timed_out: bool
    oom_killed: bool
    output_truncated: bool
    wall_ms: int
    protocol: ProtocolState
    output_tail: list[str] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)


class Executor(Protocol):
    name: str

    def available(self) -> tuple[bool, str]: ...
    def start(self, argv: list[str]) -> Process: ...
    def kill(self, name: str) -> None: ...
    def inspect(self, name: str) -> dict | None: ...
    def remove(self, name: str) -> None: ...


def _stamped_lines(stream):
    """``(monotonic geliş zamanı, satır)`` üretir; okuma ayrı iş parçacığında yapılır, tüketici yavaşlasa da damga
    satırın akıştan okunduğu anı gösterir. Akış sonu (veya okuma hatası) yinelemeyi bitirir."""
    import queue

    lines: queue.Queue = queue.Queue()

    def _read():
        try:
            for raw in iter(stream.readline, b""):
                lines.put((time.monotonic(), raw))
        except (OSError, ValueError):
            pass
        finally:
            lines.put((time.monotonic(), None))

    threading.Thread(target=_read, name="sandbox-stdout", daemon=True).start()
    while True:
        received_at, raw = lines.get()
        if raw is None:
            return
        yield received_at, raw


def _flush(stream) -> None:
    flush = getattr(stream, "flush", None)
    if flush:
        flush()


def _close_quietly(stream) -> None:
    try:
        stream.close()
    except (OSError, ValueError):
        pass


def _redact(line: str) -> str:
    from ..security.redaction import redact
    return redact(line)[:300]


class DockerExecutor:
    """Gerçek Docker CLI yürütücüsü. Kabuk kullanılmaz; ortam değişkenleri yalnızca PATH/HOME ile sınırlıdır.

    H8-01 / #58: ``docker_host`` verilirse CLI'ya yalnızca ``DOCKER_HOST`` eklenir (doğrulanmış adres; ör. Compose
    içindeki erişimi kısıtlı socket proxy'si). Backend ortamının geri kalanı CLI'ya yine aktarılmaz."""
    name = "docker"

    def __init__(self, binary: str = "docker", docker_host: str = ""):
        self.binary = binary
        self._env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp"}
        if docker_host:
            self._env["DOCKER_HOST"] = config.validate_docker_host(docker_host)

    def _run(self, args: list[str], timeout: float = 30) -> subprocess.CompletedProcess:
        return subprocess.run([self.binary, *args], capture_output=True, timeout=timeout, env=self._env,
                              check=False, shell=False)

    def available(self) -> tuple[bool, str]:
        if not shutil.which(self.binary):
            return False, "Docker CLI bulunamadı."
        try:
            res = self._run(["version", "--format", "{{.Server.Version}}"], timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            return False, "Docker daemon yanıt vermedi."
        if res.returncode != 0:
            return False, "Docker daemon erişilemez."
        return True, res.stdout.decode(errors="replace").strip()[:40]

    def start(self, argv: list[str]) -> subprocess.Popen:
        return subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env=self._env, shell=False)

    def kill(self, name: str) -> None:
        try:
            self._run(["kill", name], timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            pass

    def inspect(self, name: str) -> dict | None:
        try:
            res = self._run(["inspect", "--type", "container", name], timeout=20)
            data = json.loads(res.stdout or b"[]")
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return None
        return data[0] if data else None

    def remove(self, name: str) -> bool:
        """Container'ı kaldırır; başarıyı döndürür (H8-04 / #61: temizlik başarısızlığı izlenebilir)."""
        try:
            return self._run(["rm", "-f", "--volumes", name], timeout=30).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def list_names(self) -> list[str]:
        """Yalnızca TestKalkan sandbox etiketli container adları (yetim temizliği için)."""
        try:
            res = self._run(["ps", "-a", "--filter", "label=testkalkan.role=sandbox", "--format", "{{.Names}}"])
        except (OSError, subprocess.TimeoutExpired):
            return []
        return [n for n in res.stdout.decode(errors="replace").split() if config._NAME_RX.match(n)]


def isolation_evidence(info: dict | None) -> dict:
    """``docker inspect`` çıktısından güvenlik kanıtı özeti (host yolları yazılmaz)."""
    if not info:
        return {"available": False}
    hc = info.get("HostConfig") or {}
    cfg = info.get("Config") or {}
    state = info.get("State") or {}
    mounts = info.get("Mounts") or []
    return {
        "available": True,
        "user": cfg.get("User"),
        "network_mode": hc.get("NetworkMode"),
        "privileged": hc.get("Privileged"),
        "readonly_rootfs": hc.get("ReadonlyRootfs"),
        "cap_drop": hc.get("CapDrop"),
        "cap_add": hc.get("CapAdd"),
        "security_opt": hc.get("SecurityOpt"),
        "pid_mode": hc.get("PidMode") or "private",
        "ipc_mode": hc.get("IpcMode"),
        "pids_limit": hc.get("PidsLimit"),
        "memory_bytes": hc.get("Memory"),
        "memory_swap_bytes": hc.get("MemorySwap"),
        "nano_cpus": hc.get("NanoCpus"),
        "tmpfs": sorted((hc.get("Tmpfs") or {}).keys()),
        "mounts": [{"destination": m.get("Destination"), "rw": m.get("RW"), "type": m.get("Type")} for m in mounts],
        "docker_socket_mounted": any("docker.sock" in str(m.get("Source", "")) + str(m.get("Destination", ""))
                                     for m in mounts),
        "oom_killed": bool(state.get("OOMKilled")),
        "exit_code": state.get("ExitCode"),
    }


def _resource_kill(evidence: dict, exit_code: int | None, host_killed: bool) -> None:
    """Kaynak sınırı sonlandırmasını işaretler.

    cgroup v2'de Docker, container içindeki süreç çekirdek OOM katili tarafından öldürüldüğünde ``OOMKilled``
    alanını çoğu zaman ``false`` bırakır (gerçek Docker koşusunda gözlendi). Bu yüzden host container'ı
    kendisi öldürmediyse (süre/çıktı sınırı) 137 (SIGKILL) çıkışı da kaynak sınırı sonlandırması sayılır;
    teste veya hedefe ait PASS/FAIL olarak yorumlanmaz."""
    inferred = exit_code == 137 and not host_killed
    evidence["host_killed"] = host_killed
    evidence["oom_reported_by_docker"] = bool(evidence.get("oom_killed"))
    evidence["oom_killed"] = bool(evidence.get("oom_killed")) or inferred
    evidence["oom_inferred_from_exit_137"] = inferred and not evidence["oom_reported_by_docker"]


def _log(level: int, event: str, message: str, run_id: int, **fields) -> None:
    from ..observability import log_event
    log_event(logger, level, event, message, analysis_run_id=run_id, **fields)


def _log_finished(run_id: int, name: str, *, exit_code, wall_ms, timed_out: bool, truncated: bool, evidence: dict,
                  **extra) -> None:
    """Container bitişi, zaman aşımı/kaynak sınırı ve temizlik olayları (çıktı satırları loga yazılmaz)."""
    oom = bool(evidence.get("oom_killed"))
    if timed_out:
        _log(logging.WARNING, "sandbox.timeout", "Sandbox süre sınırına ulaştı; container durduruldu.", run_id,
             container=name, wall_ms=wall_ms, **{k: v for k, v in extra.items() if k == "total_timeout_s"})
    if oom:
        _log(logging.WARNING, "sandbox.resource_limit", "Sandbox bellek sınırı aşıldı (OOM).", run_id,
             container=name, oom_reported_by_docker=evidence.get("oom_reported_by_docker"),
             oom_inferred_from_exit_137=evidence.get("oom_inferred_from_exit_137"))
    if truncated:
        _log(logging.WARNING, "sandbox.resource_limit", "Sandbox çıktı boyutu sınırı aşıldı; container durduruldu.",
             run_id, container=name, limit="output_bytes", **{k: v for k, v in extra.items() if k == "output_bytes"})
    _log(logging.INFO, "sandbox.container.finished", "Sandbox container'ı sonlandı.", run_id, container=name,
         exit_code=exit_code, wall_ms=wall_ms, timed_out=timed_out, oom_killed=oom, output_truncated=truncated,
         **{k: v for k, v in extra.items() if k == "command"})
    if evidence.get("container_removed"):
        _log(logging.INFO, "sandbox.container.removed", "Sandbox container'ı kaldırıldı.", run_id, container=name)
    else:
        _log(logging.ERROR, "sandbox.cleanup_failed",
             "Sandbox container'ı kaldırılamadı; sandbox_cleanup komutuyla temizleyin.", run_id, container=name)


class SandboxRunner:
    def __init__(self, sandbox: config.SandboxSettings, executor: Executor | None = None):
        self.sandbox = sandbox
        self.executor = executor or DockerExecutor(sandbox.docker_binary, sandbox.docker_host)
        self._host_killed: set[str] = set()

    def _kill(self, name: str) -> None:
        self._host_killed.add(name)
        self.executor.kill(name)

    def ensure_available(self) -> str:
        if not self.sandbox.enabled:
            raise SandboxError("SANDBOX_UNAVAILABLE", "Test yürütme sandbox'ı bu ortamda etkin değil.")
        if not self.sandbox.image:
            raise SandboxError("SANDBOX_UNAVAILABLE", "Sandbox image'ı yapılandırılmamış.")
        ok, detail = self.executor.available()
        if not ok:
            raise SandboxError("SANDBOX_UNAVAILABLE", "Docker sandbox erişilemiyor.", detail)
        return detail

    def run(self, *, run_id: int, workspace_root: str, settings_module: str, expected: set[str],
            command: list[str] | None = None, on_event: Callable[[TestEvent], None] | None = None,
            on_collected: Callable[[list[str]], None] | None = None) -> SandboxResult:
        limits = self.sandbox.limits
        nonce = secrets.token_hex(16)
        name = config.container_name(run_id, secrets.token_hex(6))
        command = command or ["-m", "pytest", "-p", "tk_pytest_plugin", "-q", "-o", "console_output_style=classic",
                              "--tk-per-test-timeout", str(limits.per_test_timeout_s), "--no-header", "-rN",
                              # Bir modülün toplama hatası diğer modüllerin yürütülmesini engellemesin;
                              # toplanamayan testler NOT_RUN/COLLECTION olarak ayrıca işaretlenir.
                              "--continue-on-collection-errors"]
        argv = config.docker_run_argv(
            docker=getattr(self.executor, "binary", "docker"), image=self.sandbox.image, name=name,
            workspace=workspace_root, limits=limits,
            env=config.sandbox_environment(settings_module=settings_module), command=command)
        state = ProtocolState(nonce=nonce, expected=frozenset(expected), max_duration_ms=limits.total_timeout_s * 1000)
        tail: list[str] = []
        read_bytes = 0
        truncated = timed_out = False
        started = time.monotonic()
        proc = self.executor.start(argv)
        _log(logging.INFO, "sandbox.container.started", "Sandbox container'ı başlatıldı.", run_id, container=name,
             image=self.sandbox.image, expected_tests=len(expected), limits=limits.as_dict())
        timer = threading.Timer(limits.total_timeout_s, lambda: self._kill(name))
        timer.daemon = True
        timer.start()
        try:
            try:
                proc.stdin.write((nonce + "\n").encode())
                _flush(proc.stdin)
            except (OSError, ValueError):
                pass
            # H9-03 / #66 (Q-10): stdin container çalışırken KAPATILMAZ (yarı kapatma yapılmaz). Attach akışı
            # worker → sandbox-gate → socket-proxy zincirinden geçer; socket-proxy'nin (Go ReverseProxy) yükseltilmiş
            # bağlantıda bir yön bitince iki yönü birden kapattığı ölçüldü: stdin EOF'u container'ın ilk çıktısından
            # önce ulaşırsa stdout kaybolur (eşzamanlı başlangıçta olay akışı yok → EXECUTION_COLLECTION_FAILED).
            # Eklenti nonce'u satır sonuna kadar okur ve fd 0'ı /dev/null'a çevirir; EOF'a ihtiyaç yoktur. stdin
            # stdout bitince (aşağıdaki finally) kapatılır.
            collected_seen = False
            # H9-04 / #67: satırlar ayrı bir okuyucu iş parçacığında, geldikleri anda monotonic zamanla damgalanır.
            # Olay işleme (DB yazımı, ilerleme) senkron okumada sonraki satırı bekletiyordu; host tarafı süre üst
            # sınırı (``received_at`` farkı) bu gecikme kadar kısalıp test süresini olduğundan düşük gösteriyordu.
            for received_at, raw in _stamped_lines(proc.stdout):
                read_bytes += len(raw)
                if read_bytes > limits.output_bytes:
                    truncated = True
                    self._kill(name)
                    break
                events = parse_line(raw, state)
                if events is None:
                    text = raw.decode("utf-8", errors="replace").rstrip()
                    if text:
                        tail.append(_redact(text))
                        del tail[:-MAX_SUMMARY_LINES]
                    continue
                if not collected_seen and state.collected is not None:
                    collected_seen = True
                    if on_collected:
                        on_collected(list(state.collected))
                for ev in events:
                    ev.received_at = received_at
                    if on_event:
                        on_event(ev)
            try:
                exit_code = proc.wait(timeout=max(1.0, limits.total_timeout_s - (time.monotonic() - started)) + 10)
            except subprocess.TimeoutExpired:
                self._kill(name)
                proc.kill()
                exit_code = None
        finally:
            timer.cancel()
            _close_quietly(proc.stdin)
            wall_ms = int((time.monotonic() - started) * 1000)
            timed_out = wall_ms >= limits.total_timeout_s * 1000
            info = self.executor.inspect(name)
            removed = self.executor.remove(name)
        evidence = isolation_evidence(info)
        evidence["executor"] = self.executor.name
        evidence["container_removed"] = removed is not False
        _resource_kill(evidence, exit_code, name in self._host_killed or timed_out)
        _log_finished(run_id, name, exit_code=exit_code, wall_ms=wall_ms, timed_out=timed_out,
                      truncated=truncated, evidence=evidence, total_timeout_s=limits.total_timeout_s,
                      output_bytes=limits.output_bytes)
        return SandboxResult(exit_code=exit_code, timed_out=timed_out, oom_killed=bool(evidence.get("oom_killed")),
                             output_truncated=truncated, wall_ms=wall_ms, protocol=state, output_tail=tail,
                             evidence=evidence)

    def run_command(self, *, run_id: int, workspace_root: str, settings_module: str, command: list[str],
                    timeout_s: int = 120) -> tuple[int | None, list[str], dict]:
        """Protokolsüz kısa komut (ör. ``manage.py check --deploy``); çıktı maskelenmiş satırlar olarak döner."""
        limits = self.sandbox.limits
        name = config.container_name(run_id, secrets.token_hex(6))
        argv = config.docker_run_argv(
            docker=getattr(self.executor, "binary", "docker"), image=self.sandbox.image, name=name,
            workspace=workspace_root, limits=limits,
            env=config.sandbox_environment(settings_module=settings_module), command=command)
        proc = self.executor.start(argv)
        timer = threading.Timer(min(timeout_s, limits.total_timeout_s), lambda: self._kill(name))
        timer.daemon = True
        timer.start()
        lines: list[str] = []
        read_bytes = 0
        try:
            # H9-03 / #66 (Q-10): stdin yarı kapatılmaz (bkz. ``run``); komut bitince kapatılır.
            for raw in iter(proc.stdout.readline, b""):
                read_bytes += len(raw)
                if read_bytes > 256 * 1024:
                    self._kill(name)
                    break
                if len(lines) < 400:
                    lines.append(raw.decode("utf-8", errors="replace").rstrip()[:1000])
            try:
                code = proc.wait(timeout=timeout_s + 10)
            except subprocess.TimeoutExpired:
                self._kill(name)
                proc.kill()
                code = None
        finally:
            timer.cancel()
            _close_quietly(proc.stdin)
            info = self.executor.inspect(name)
            removed = self.executor.remove(name)
        evidence = isolation_evidence(info)
        evidence["executor"] = self.executor.name
        evidence["container_removed"] = removed is not False
        _resource_kill(evidence, code, name in self._host_killed)
        truncated = read_bytes > 256 * 1024
        _log_finished(run_id, name, exit_code=code, wall_ms=None, timed_out=name in self._host_killed and not truncated,
                      truncated=truncated, evidence=evidence, command=command[:3])
        return code, lines, evidence

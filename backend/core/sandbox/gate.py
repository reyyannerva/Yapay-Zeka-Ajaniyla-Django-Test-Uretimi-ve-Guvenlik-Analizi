"""Sandbox Docker API kapısı (sandbox gate) — H8-05 / Issue #62.

Worker'ın Docker daemon'a giden tek yolu ``worker → sandbox-gate → socket-proxy → docker.sock`` zinciridir.
Socket proxy (H8-01) yalnızca **uç noktayı** (yöntem + yol) ve bind mount kaynağını denetler; ``create``
gövdesindeki ``Privileged``, ``CapAdd``, ağ kipi, aygıt, adlandırılmış volume, ``MaskedPaths`` gibi alanları
denetlemez. Bu kapı aradaki boşluğu kapatır: container ancak TestKalkan sandbox politikasına **birebir** uyuyorsa
oluşturulur (ağ yok, uid 10001, salt okunur kök, ``cap-drop ALL``, no-new-privileges, CPU/RAM/PID sınırı, yalnızca
çalışma alanı kökünden salt okunur tek bind, noexec tmpfs). Böylece worker ele geçirilse bile Docker API'si
üzerinden ayrıcalıklı container, host bağlaması ya da başka container'lara erişim elde edilemez.

Ek kurallar:
- Kimliğe (64 hex) dayalı işlemler yalnızca bu kapıdan oluşturulmuş container'lar için; ada dayalı işlemler yalnızca
  ``testkalkan-run-<id>-<token>`` adları için geçerlidir (başka container'lar incelenemez, durdurulamaz, silinemez).
- Container listesi yalnızca sandbox etiketi ya da ad önekiyle süzülerek istenebilir.
- ``start`` gövdesi boş olmalıdır (eski API'lerdeki HostConfig ile kısıt atlatmayı engeller).
- Bağlantı yalnızca izin verilen istemci adından (``worker``) kabul edilir.

Yalnızca standart kütüphane kullanır ve Django yüklemez (``python -m core.sandbox.gate``).
"""
from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import os
import re
import signal
import socket
import sys
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit

from ..observability import LOG_FORMATS, build_logging_config, log_event
from . import config

logger = logging.getLogger("core.sandbox.gate")

MAX_HEAD_BYTES = 16 * 1024
MAX_BODY_BYTES = 256 * 1024
MAX_CREATE_RESPONSE_BYTES = 64 * 1024
HEAD_TIMEOUT_S = 10
CONNECT_TIMEOUT_S = 5
KNOWN_ID_LIMIT = 4096

_API = r"(?:/v1\.[0-9]{1,3})?"
_HEX_ID = r"[a-f0-9]{64}"
_NAME = r"testkalkan-run-[0-9]{1,18}-[a-f0-9]{8,32}"
#: Socket proxy'deki izin listesiyle aynı uçlar (derinlemesine savunma: kapı da yolu denetler).
ROUTES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("HEAD", re.compile(rf"^{_API}/_ping$"), "ping"),
    ("GET", re.compile(rf"^{_API}/_ping$"), "ping"),
    ("GET", re.compile(rf"^{_API}/version$"), "version"),
    ("GET", re.compile(rf"^{_API}/containers/json$"), "list"),
    ("GET", re.compile(rf"^{_API}/containers/(?P<ref>{_HEX_ID}|{_NAME})/json$"), "inspect"),
    ("POST", re.compile(rf"^{_API}/containers/create$"), "create"),
    ("POST", re.compile(rf"^{_API}/containers/(?P<ref>{_HEX_ID}|{_NAME})/start$"), "start"),
    ("POST", re.compile(rf"^{_API}/containers/(?P<ref>{_HEX_ID}|{_NAME})/(attach|wait|kill|resize)$"), "control"),
    ("DELETE", re.compile(rf"^{_API}/containers/(?P<ref>{_HEX_ID}|{_NAME})$"), "remove"),
)
_HEX_ID_RX = re.compile(rf"^{_HEX_ID}$")
_HOP_BY_HOP = {"connection", "keep-alive", "proxy-connection", "proxy-authorization", "te", "trailer",
               "transfer-encoding", "upgrade", "content-length"}

#: ``HostConfig`` içinde değeri politika tarafından AYRICA denetlenen alanlar.
_CHECKED_HOST_KEYS = {"Privileged", "NetworkMode", "CapAdd", "CapDrop", "SecurityOpt", "ReadonlyRootfs", "IpcMode",
                      "Memory", "MemorySwap", "NanoCpus", "PidsLimit", "Mounts", "Tmpfs", "LogConfig",
                      "RestartPolicy", "CgroupnsMode", "MaskedPaths", "ReadonlyPaths", "OomScoreAdj", "Ulimits"}
#: Güvenlik açısından nötr olduğu bilinen alanlar (kaynak ağırlıkları, ulimit, konsol boyutu vb.).
#: Gerçek zamanlı CPU zamanlaması, aygıtlar, sysctl, ad alanları vb. bu listede DEĞİLDİR: boş olmak zorundadır.
_NEUTRAL_HOST_KEYS = {"ContainerIDFile", "AutoRemove", "ConsoleSize", "ShmSize", "CpuShares", "BlkioWeight",
                      "BlkioWeightDevice", "BlkioDeviceReadBps", "BlkioDeviceWriteBps", "BlkioDeviceReadIOps",
                      "BlkioDeviceWriteIOps", "CpuPeriod", "CpuQuota", "CpusetCpus", "CpusetMems",
                      "MemoryReservation", "MemorySwappiness", "CpuCount", "CpuPercent", "IOMaximumIOps",
                      "IOMaximumBandwidth", "Init"}
_ULIMITS = {"core": 0, "nofile": 4096}
#: Üst düzey ``Config`` alanları: denetlenen + nötr. Bilinmeyen alanlar yalnızca BOŞ değerle kabul edilir.
_CHECKED_TOP_KEYS = {"User", "Image", "Env", "Entrypoint", "Labels", "Volumes", "ExposedPorts", "HostConfig",
                     "NetworkingConfig", "WorkingDir"}
_NEUTRAL_TOP_KEYS = {"Hostname", "Domainname", "AttachStdin", "AttachStdout", "AttachStderr", "Tty", "OpenStdin",
                     "StdinOnce", "Cmd", "OnBuild", "StopSignal", "StopTimeout"}


def _empty(value: Any) -> bool:
    return value in (None, False, "", 0) or value == [] or value == {}


@dataclass(frozen=True)
class Policy:
    """Sandbox container'ı için izin verilen tek biçim. Değerler ``core.sandbox.config`` sabitlerinden gelir."""
    image: str
    work_root: str
    user: str = f"{config.SANDBOX_UID}:{config.SANDBOX_GID}"
    workdir: str = config.CONTAINER_WORKDIR
    tmpfs_targets: frozenset[str] = frozenset({config.CONTAINER_TMP, config.CONTAINER_HOME})
    env_keys: frozenset[str] = field(default_factory=lambda: frozenset(
        config.sandbox_environment(settings_module="x").keys()))
    max_memory: int = config.HARD_CAPS.memory_mb * 1024 * 1024
    max_nano_cpus: int = int(config.HARD_CAPS.cpus * 1e9)
    max_pids: int = config.HARD_CAPS.pids

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> "Policy":
        env = os.environ if environ is None else environ
        image = env.get("SANDBOX_IMAGE", "")
        root = env.get("SANDBOX_WORK_ROOT", "").rstrip("/")
        if not image or not config._IMAGE_RX.match(image):
            raise ValueError("SANDBOX_IMAGE tanımlı ve geçerli biçimde olmalı.")
        if not root.startswith("/") or ".." in root.split("/") or "," in root:
            raise ValueError("SANDBOX_WORK_ROOT mutlak ve güvenli bir yol olmalı.")
        return cls(image=image, work_root=root)


def check_create(body: Any, query: dict[str, list[str]], policy: Policy) -> list[str]:
    """``POST /containers/create`` isteğini politikaya göre denetler; ihlal kodlarının listesini döndürür."""
    v: list[str] = []
    names = query.get("name") or []
    if len(names) != 1 or not config._NAME_RX.match(names[0]):
        v.append("name")
    if set(query) - {"name"}:
        v.append("query")
    if not isinstance(body, dict):
        return v + ["body"]
    host = body.get("HostConfig")
    if not isinstance(host, dict):
        return v + ["host_config"]
    for key, value in body.items():
        if key not in _CHECKED_TOP_KEYS | _NEUTRAL_TOP_KEYS and not _empty(value):
            v.append(f"unknown:{key}")
    for key, value in host.items():
        if key not in _CHECKED_HOST_KEYS | _NEUTRAL_HOST_KEYS and not _empty(value):
            v.append(f"host:{key}")
    if body.get("Image") != policy.image:
        v.append("image")
    if body.get("User") != policy.user:
        v.append("user")
    if body.get("Entrypoint") != ["python"]:
        v.append("entrypoint")
    if body.get("WorkingDir") != policy.workdir:
        v.append("workdir")
    if body.get("Labels") != {"testkalkan.role": "sandbox"}:
        v.append("labels")
    env = body.get("Env") or []
    if not isinstance(env, list) or any(not isinstance(e, str) or e.split("=", 1)[0] not in policy.env_keys
                                        for e in env):
        v.append("env")
    for key in ("Volumes", "ExposedPorts"):
        if not _empty(body.get(key)):
            v.append(key.lower())
    endpoints = (body.get("NetworkingConfig") or {}).get("EndpointsConfig")
    if not _empty(endpoints):
        v.append("networking")

    if host.get("Privileged") not in (None, False):
        v.append("privileged")
    if host.get("NetworkMode") != "none":
        v.append("network")
    if not _empty(host.get("CapAdd")):
        v.append("cap_add")
    if [c.upper() for c in (host.get("CapDrop") or []) if isinstance(c, str)] != ["ALL"]:
        v.append("cap_drop")
    sec = host.get("SecurityOpt") or []
    if not sec or any(s not in ("no-new-privileges", "no-new-privileges:true") for s in sec):
        v.append("security_opt")
    if host.get("ReadonlyRootfs") is not True:
        v.append("readonly_rootfs")
    if host.get("IpcMode") not in ("private", "none"):
        v.append("ipc")
    if host.get("CgroupnsMode") not in (None, "", "private"):
        v.append("cgroupns")
    # Boş liste maskelemeyi kaldırır (/proc, /sys yolları açılır); yalnızca varsayılan (null) kabul edilir.
    for key in ("MaskedPaths", "ReadonlyPaths"):
        if host.get(key) is not None:
            v.append(key.lower())
    # Negatif değer süreci OOM öldürücüsünden korur (bellek sınırı aşılınca container takılı kalır).
    oom = host.get("OomScoreAdj")
    if oom not in (None, 0) and not (isinstance(oom, int) and oom > 0):
        v.append("oom_score_adj")
    ulimits = host.get("Ulimits") or []
    if not isinstance(ulimits, list) or any(
            not isinstance(u, dict) or u.get("Name") not in _ULIMITS
            or not all(isinstance(u.get(k), int) and 0 <= u[k] <= _ULIMITS[u["Name"]] for k in ("Soft", "Hard"))
            for u in ulimits):
        v.append("ulimits")
    restart = host.get("RestartPolicy") or {}
    if restart.get("Name") not in (None, "", "no"):
        v.append("restart")
    if (host.get("LogConfig") or {}).get("Type") != "json-file":
        v.append("log_driver")
    memory, swap = host.get("Memory"), host.get("MemorySwap")
    if not isinstance(memory, int) or not 0 < memory <= policy.max_memory or swap != memory:
        v.append("memory")
    cpus = host.get("NanoCpus")
    if not isinstance(cpus, int) or not 0 < cpus <= policy.max_nano_cpus:
        v.append("cpus")
    pids = host.get("PidsLimit")
    if not isinstance(pids, int) or not 0 < pids <= policy.max_pids:
        v.append("pids")
    tmpfs = host.get("Tmpfs") or {}
    if not isinstance(tmpfs, dict) or set(tmpfs) - policy.tmpfs_targets or any(
            not isinstance(o, str) or not {"noexec", "nosuid", "nodev"} <= set(o.split(",")) for o in tmpfs.values()):
        v.append("tmpfs")
    if not _mounts_ok(host.get("Mounts"), policy):
        v.append("mounts")
    return v


def _mounts_ok(mounts: Any, policy: Policy) -> bool:
    if not isinstance(mounts, list) or len(mounts) != 1 or not isinstance(mounts[0], dict):
        return False
    m = mounts[0]
    if set(m) - {"Type", "Source", "Target", "ReadOnly", "Consistency"}:
        return False  # BindOptions (yayılım), VolumeOptions, TmpfsOptions vb. kabul edilmez
    source = m.get("Source")
    if m.get("Type") != "bind" or m.get("Target") != policy.workdir or m.get("ReadOnly") is not True:
        return False
    if not isinstance(source, str) or ".." in source.split("/") or "," in source:
        return False
    return source.startswith(policy.work_root + "/") and len(source) > len(policy.work_root) + 1


def check_list(query: dict[str, list[str]]) -> list[str]:
    """Container listesi yalnızca sandbox etiketi veya ad önekiyle süzülerek istenebilir."""
    raw = query.get("filters") or []
    try:
        filters = json.loads(raw[0]) if len(raw) == 1 else None
    except ValueError:
        filters = None
    if not isinstance(filters, dict):
        return ["list_filter"]
    labels = filters.get("label") or {}
    names = filters.get("name") or {}
    if isinstance(labels, dict) and "testkalkan.role=sandbox" in labels:
        return []
    if isinstance(names, dict) and names and all(str(n).startswith(config.CONTAINER_PREFIX) for n in names):
        return []
    return ["list_filter"]


@dataclass
class Request:
    method: str
    target: str
    version: str
    headers: list[tuple[str, str]]
    body: bytes = b""

    def header(self, name: str) -> str:
        lname = name.lower()
        return next((v for k, v in self.headers if k.lower() == lname), "")

    @property
    def upgrade(self) -> bool:
        return "upgrade" in self.header("Connection").lower() and bool(self.header("Upgrade"))


class Denied(Exception):
    def __init__(self, status: int, reasons: list[str]):
        super().__init__(",".join(reasons))
        self.status = status
        self.reasons = reasons


class Gate:
    def __init__(self, policy: Policy, upstream: tuple[str, int], allow_from: tuple[str, ...]):
        self.policy = policy
        self.upstream = upstream
        self.allow_from = allow_from
        self.known_ids: OrderedDict[str, float] = OrderedDict()

    # ------------------------------------------------------------------ yetkilendirme
    async def _client_role(self, peer_ip: str) -> str:
        """``client`` (izinli istemci adı), ``loopback`` (yalnızca kapının sağlık denetimi) ya da boş."""
        try:
            ip = ipaddress.ip_address(peer_ip)
        except ValueError:
            return ""
        loop = asyncio.get_running_loop()
        for name in self.allow_from:
            try:
                infos = await loop.getaddrinfo(name, None, type=socket.SOCK_STREAM)
            except OSError:
                continue
            if any(ipaddress.ip_address(i[4][0]) == ip for i in infos):
                return "client"
        return "loopback" if ip.is_loopback else ""

    def authorize(self, req: Request) -> str:
        """İsteği politikaya göre denetler; uç noktanın türünü döndürür ya da ``Denied`` yükseltir."""
        parts = urlsplit(req.target)
        path, query = parts.path, parse_qs(parts.query, keep_blank_values=True)
        for method, rx, kind in ROUTES:
            match = rx.match(path) if method == req.method else None
            if match:
                break
        else:
            raise Denied(403, ["endpoint"])
        ref = match.groupdict().get("ref")
        if req.upgrade and not path.endswith("/attach"):
            raise Denied(403, ["upgrade"])
        if ref and _HEX_ID_RX.match(ref) and ref not in self.known_ids:
            raise Denied(403, ["unknown_container"])
        if kind == "list":
            reasons = check_list(query)
        elif kind == "create":
            try:
                body = json.loads(req.body or b"null")
            except ValueError:
                body = None
            reasons = check_create(body, query, self.policy)
        elif kind == "start":
            reasons = [] if req.body.strip() in (b"", b"null", b"{}") else ["start_body"]
        else:
            reasons = [] if not req.body.strip() or kind == "control" else ["body"]
        if reasons:
            raise Denied(403, reasons)
        return kind

    def remember(self, container_id: str) -> None:
        if _HEX_ID_RX.match(container_id):
            self.known_ids[container_id] = time.monotonic()
            self.known_ids.move_to_end(container_id)
            while len(self.known_ids) > KNOWN_ID_LIMIT:
                self.known_ids.popitem(last=False)

    # ------------------------------------------------------------------ bağlantı
    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername") or ("?", 0)
        try:
            role = await self._client_role(str(peer[0]))
            if not role:
                _log(logging.WARNING, "sandbox.gate.client_denied", "İzin verilmeyen istemci reddedildi.",
                     client_ip=str(peer[0]))
                return
            try:
                req = await asyncio.wait_for(read_request(reader), HEAD_TIMEOUT_S)
            except (asyncio.TimeoutError, asyncio.IncompleteReadError, ValueError, asyncio.LimitOverrunError):
                await _respond(writer, 400, "sandbox-gate: geçersiz istek")
                return
            if role == "loopback":
                ok = req.method == "GET" and req.target == "/_gate/health"
                await _respond(writer, 200 if ok else 403, "ok" if ok else "sandbox-gate: yalnızca sağlık denetimi")
                return
            try:
                kind = self.authorize(req)
            except Denied as exc:
                _log(logging.WARNING, "sandbox.gate.denied", "Docker API isteği sandbox politikasına uymuyor.",
                     method=req.method, path=urlsplit(req.target).path, reasons=exc.reasons)
                await _respond(writer, exc.status, "sandbox-gate: politika ihlali (" + ",".join(exc.reasons) + ")")
                return
            await self._forward(req, kind, reader, writer)
        except (ConnectionError, OSError) as exc:
            _log(logging.WARNING, "sandbox.gate.connection_error", "Kapı bağlantısı beklenmedik biçimde kapandı.",
                 exception_type=type(exc).__name__)
        finally:
            _close(writer)

    async def _forward(self, req: Request, kind: str, reader: asyncio.StreamReader,
                       writer: asyncio.StreamWriter) -> None:
        try:
            up_reader, up_writer = await asyncio.wait_for(asyncio.open_connection(*self.upstream), CONNECT_TIMEOUT_S)
        except (OSError, asyncio.TimeoutError):
            _log(logging.ERROR, "sandbox.gate.upstream_unavailable", "Socket proxy'ye bağlanılamadı.")
            await _respond(writer, 502, "sandbox-gate: docker api erişilemez")
            return
        try:
            up_writer.write(serialize(req))
            await up_writer.drain()
            if kind == "create":
                raw = await _read_all(up_reader, MAX_CREATE_RESPONSE_BYTES)
                container_id = _created_id(raw)
                if container_id:
                    self.remember(container_id)
                    _log(logging.INFO, "sandbox.gate.created", "Sandbox container'ı politikaya uygun oluşturuldu.",
                         container=parse_qs(urlsplit(req.target).query).get("name", ["?"])[0])
                writer.write(raw)
                await writer.drain()
            elif req.upgrade:
                # Önce yanıt başı okunur: yalnızca 101 (ham akışa geçiş) sonrasında istemciden yukarı akışa bayt
                # aktarılır. Aksi hâlde bağlantı HTTP olarak kalır ve istemcinin sonraki baytları kapıdan geçmemiş
                # yeni bir istek olarak yorumlanabilirdi (istek kaçakçılığı).
                head = await up_reader.readuntil(b"\r\n\r\n")
                writer.write(head)
                await writer.drain()
                if head.split(b" ", 2)[1:2] == [b"101"]:
                    await asyncio.gather(_pipe(reader, up_writer), _pipe(up_reader, writer))
                else:
                    await _pipe(up_reader, writer)
            else:
                await _pipe(up_reader, writer)
        finally:
            _close(up_writer)


async def read_request(reader: asyncio.StreamReader) -> Request:
    head = await reader.readuntil(b"\r\n\r\n")
    if len(head) > MAX_HEAD_BYTES:
        raise ValueError("head")
    lines = head.decode("latin-1").split("\r\n")
    method, target, version = lines[0].split(" ", 2)
    if not version.startswith("HTTP/1.") or not target.startswith("/"):
        raise ValueError("request line")
    headers = []
    for line in lines[1:]:
        if not line:
            continue
        name, sep, value = line.partition(":")
        if not sep or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", name):
            raise ValueError("header")
        headers.append((name, value.strip()))
    req = Request(method=method.upper(), target=target, version=version, headers=headers)
    if "chunked" in req.header("Transfer-Encoding").lower():
        req.body = await _read_chunked(reader)
    elif req.header("Content-Length"):
        length = int(req.header("Content-Length"))
        if not 0 <= length <= MAX_BODY_BYTES:
            raise ValueError("length")
        req.body = await reader.readexactly(length)
    return req


async def _read_chunked(reader: asyncio.StreamReader) -> bytes:
    body = bytearray()
    while True:
        size_line = await reader.readuntil(b"\r\n")
        size = int(size_line.split(b";", 1)[0].strip() or b"0", 16)
        if size == 0:
            while (await reader.readuntil(b"\r\n")) != b"\r\n":
                pass
            return bytes(body)
        if len(body) + size > MAX_BODY_BYTES:
            raise ValueError("length")
        body += await reader.readexactly(size)
        await reader.readexactly(2)


def serialize(req: Request) -> bytes:
    """İsteği yukarı akışa yazılacak biçime getirir: hop-by-hop başlıklar atılır, gövde Content-Length ile gider."""
    lines = [f"{req.method} {req.target} HTTP/1.1"]
    lines += [f"{k}: {v}" for k, v in req.headers if k.lower() not in _HOP_BY_HOP]
    if req.upgrade:
        lines += ["Connection: Upgrade", f"Upgrade: {req.header('Upgrade')}"]
    else:
        lines.append("Connection: close")
    if req.body or req.method in ("POST", "PUT"):
        lines.append(f"Content-Length: {len(req.body)}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + req.body


def _created_id(raw: bytes) -> str:
    head, _, body = raw.partition(b"\r\n\r\n")
    status = head.split(b"\r\n", 1)[0].split(b" ")
    if len(status) < 2 or status[1] != b"201":
        return ""
    if b"chunked" in head.lower():
        decoded, rest = bytearray(), body
        while rest:
            size_line, _, rest = rest.partition(b"\r\n")
            size = int(size_line.split(b";")[0] or b"0", 16)
            if size == 0:
                break
            decoded += rest[:size]
            rest = rest[size + 2:]
        body = bytes(decoded)
    try:
        return str(json.loads(body).get("Id") or "")
    except (ValueError, AttributeError):
        return ""


async def _read_all(reader: asyncio.StreamReader, limit: int) -> bytes:
    data = bytearray()
    while chunk := await reader.read(65536):
        data += chunk
        if len(data) > limit:
            raise ConnectionError("create yanıtı çok büyük")
    return bytes(data)


async def _pipe(src: asyncio.StreamReader, dst: asyncio.StreamWriter) -> None:
    """Bir yöndeki baytları aktarır; kaynak kapanınca hedefin yazma yönünü kapatır (yarı kapatma: stdin EOF)."""
    try:
        while chunk := await src.read(65536):
            dst.write(chunk)
            await dst.drain()
    except (ConnectionError, OSError):
        pass
    finally:
        try:
            if dst.can_write_eof():
                dst.write_eof()
        except (OSError, RuntimeError):
            pass


async def _respond(writer: asyncio.StreamWriter, status: int, message: str) -> None:
    reason = {200: "OK", 400: "Bad Request", 403: "Forbidden", 502: "Bad Gateway"}.get(status, "Error")
    body = json.dumps({"message": message}, ensure_ascii=False).encode()
    writer.write(f"HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n"
                 "Connection: close\r\n\r\n".encode() + body)
    try:
        await writer.drain()
    except (ConnectionError, OSError):
        pass


def _close(writer: asyncio.StreamWriter) -> None:
    try:
        writer.close()
    except (OSError, RuntimeError):
        pass


def _log(level: int, event: str, message: str, **fields: Any) -> None:
    log_event(logger, level, event, message, **fields)


def _configure_logging() -> None:
    """H8-04 ortak log biçimi. Django yüklenmediği için yalnızca bağlam filtresi kullanılır: kapının kayıtları
    kullanıcı verisi, kimlik bilgisi veya gizli değer içermez (yol, ihlal kodu, container adı)."""
    import logging.config

    fmt = os.environ.get("LOG_FORMAT", "json").lower()
    level = os.environ.get("CORE_LOG_LEVEL", "INFO").upper()
    cfg = build_logging_config(log_format=fmt if fmt in LOG_FORMATS else "json", root_level="WARNING",
                               core_level=level if level in logging.getLevelNamesMapping() else "INFO")
    cfg["filters"].pop("redact", None)
    cfg["handlers"]["console"]["filters"] = ["context"]
    logging.config.dictConfig(cfg)


async def serve(gate: Gate, host: str, port: int) -> None:
    server = await asyncio.start_server(gate.handle, host, port, limit=MAX_HEAD_BYTES)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):
            pass
    _log(logging.INFO, "sandbox.gate.started", "Sandbox Docker API kapısı dinlemede.", port=port,
         upstream=f"{gate.upstream[0]}:{gate.upstream[1]}", image=gate.policy.image)
    async with server:
        await stop.wait()


def main() -> int:
    _configure_logging()
    try:
        policy = Policy.from_env()
        up_host, _, up_port = os.environ.get("SANDBOX_GATE_UPSTREAM", "socket-proxy:2375").rpartition(":")
        upstream = (up_host, int(up_port))
        allow = tuple(n.strip() for n in os.environ.get("SANDBOX_GATE_ALLOW_FROM", "worker").split(",") if n.strip())
        port = int(os.environ.get("SANDBOX_GATE_PORT", "2375"))
    except ValueError as exc:
        _log(logging.CRITICAL, "sandbox.gate.config_invalid", f"Kapı yapılandırması geçersiz: {exc}")
        return 78
    asyncio.run(serve(Gate(policy, upstream, allow), "0.0.0.0", port))
    return 0


if __name__ == "__main__":
    sys.exit(main())

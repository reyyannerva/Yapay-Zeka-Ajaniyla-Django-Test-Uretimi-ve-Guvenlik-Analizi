"""H8-05 / #62: sandbox Docker API kapısı (``core.sandbox.gate``).

Politika testleri, worker imajındaki gerçek Docker CLI'nin (28.5.2) ``docker_run_argv`` argv'sinden ürettiği
``POST /containers/create`` gövdesiyle yapılır (``fixtures/h8_05/docker_create_body.json``). Gövdenin her bir
kaçış yolu (privileged, host ağı, capability, aygıt, host bağlaması, adlandırılmış volume, maskesiz /proc, sınırsız
kaynak...) ayrı ayrı denenir. Ağ testleri gerçek soketlerle çalışır: sahte bir Docker API sunucusu (yukarı akış)
ve önünde kapı; istemci ham HTTP gönderir.
"""
from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path

import pytest

from core.sandbox import config, gate

CAPTURES = json.loads((Path(__file__).parent / "fixtures" / "h8_05" / "docker_create_body.json").read_text("utf-8"))
FIXTURE = {"body": CAPTURES["captures"][CAPTURES["default"]]}
QUERY = {"name": ["testkalkan-run-42-0123456789ab"]}
POLICY = gate.Policy(image="testkalkan-sandbox:h7-02", work_root="/srv/testkalkan/work")
CID = "a" * 64


def body(**host_changes) -> dict:
    b = copy.deepcopy(FIXTURE["body"])
    b["HostConfig"].update(host_changes)
    return b


def top(**changes) -> dict:
    b = copy.deepcopy(FIXTURE["body"])
    b.update(changes)
    return b


# ---------------------------------------------------------------------------------------------- create politikası
@pytest.mark.parametrize("cli", sorted(CAPTURES["captures"]))
def test_real_cli_body_from_sandbox_argv_is_allowed(cli):
    """İmajdaki sabit CLI (29.10.2) ve önceki sürüm (28.5.2) gövdeleri: politika iki sürümde de birebir uyar."""
    assert gate.check_create(CAPTURES["captures"][cli], QUERY, POLICY) == []


def test_fixture_cli_version_matches_worker_image():
    dockerfile = (Path(__file__).resolve().parents[3] / "backend" / "Dockerfile").read_text("utf-8")
    assert f"docker:{CAPTURES['default']}-cli@sha256:" in dockerfile


def test_fixture_matches_current_sandbox_argv():
    """Yakalanan gövde bugünkü argv ile tutarlı (argv değişirse fixture yeniden yakalanmalı)."""
    argv = config.docker_run_argv(docker="docker", image=POLICY.image, name=QUERY["name"][0],
                                  workspace="/srv/testkalkan/work/run-42-abc", limits=config.clamp_limits(None),
                                  env=config.sandbox_environment(settings_module="config.settings"),
                                  command=["-m", "tk_runner"])
    b = FIXTURE["body"]
    assert sorted(b["Env"]) == sorted(argv[i + 1] for i, a in enumerate(argv) if a == "--env")
    assert b["HostConfig"]["PidsLimit"] == int(argv[argv.index("--pids-limit") + 1])
    assert b["HostConfig"]["Memory"] == int(argv[argv.index("--memory") + 1].rstrip("m")) * 1024 * 1024
    assert b["HostConfig"]["NetworkMode"] == argv[argv.index("--network") + 1] == "none"
    assert b["User"] == argv[argv.index("--user") + 1]


ESCAPES = [
    ("privileged", body(Privileged=True), "privileged"),
    ("host ağı", body(NetworkMode="host"), "network"),
    ("bridge ağı", body(NetworkMode="bridge"), "network"),
    ("başka container ağı", body(NetworkMode="container:postgres"), "network"),
    ("capability ekleme", body(CapAdd=["SYS_ADMIN"]), "cap_add"),
    ("capability düşürmeme", body(CapDrop=[]), "cap_drop"),
    ("seccomp kapatma", body(SecurityOpt=["no-new-privileges", "seccomp=unconfined"]), "security_opt"),
    ("apparmor kapatma", body(SecurityOpt=["apparmor=unconfined"]), "security_opt"),
    ("no-new-privileges yok", body(SecurityOpt=[]), "security_opt"),
    ("yazılabilir kök", body(ReadonlyRootfs=False), "readonly_rootfs"),
    ("host IPC", body(IpcMode="host"), "ipc"),
    ("host PID", body(PidMode="host"), "host:PidMode"),
    ("host UTS", body(UTSMode="host"), "host:UTSMode"),
    ("host userns", body(UsernsMode="host"), "host:UsernsMode"),
    ("host cgroupns", body(CgroupnsMode="host"), "cgroupns"),
    ("aygıt", body(Devices=[{"PathOnHost": "/dev/sda", "PathInContainer": "/dev/sda",
                             "CgroupPermissions": "rwm"}]), "host:Devices"),
    ("GPU isteği", body(DeviceRequests=[{"Driver": "nvidia", "Count": -1}]), "host:DeviceRequests"),
    ("aygıt cgroup kuralı", body(DeviceCgroupRules=["a *:* rwm"]), "host:DeviceCgroupRules"),
    ("host bind (Binds)", body(Binds=["/:/host"]), "host:Binds"),
    ("docker.sock bind", body(Binds=["/var/run/docker.sock:/var/run/docker.sock"]), "host:Binds"),
    ("başka container volume'ları", body(VolumesFrom=["postgres"]), "host:VolumesFrom"),
    ("sysctl", body(Sysctls={"kernel.core_pattern": "|/x"}), "host:Sysctls"),
    ("cgroup üst dizini", body(CgroupParent="/"), "host:CgroupParent"),
    ("başka çalışma zamanı", body(Runtime="runc-unsafe"), "host:Runtime"),
    ("gerçek zamanlı CPU", body(CpuRealtimeRuntime=950000), "host:CpuRealtimeRuntime"),
    ("port yayınlama", body(PortBindings={"80/tcp": [{"HostPort": "80"}]}), "host:PortBindings"),
    ("ek host adı", body(ExtraHosts=["metadata:169.254.169.254"]), "host:ExtraHosts"),
    ("grup ekleme", body(GroupAdd=["0"]), "host:GroupAdd"),
    ("OOM öldürücüyü kapatma", body(OomKillDisable=True), "host:OomKillDisable"),
    ("OOM'dan muafiyet", body(OomScoreAdj=-1000), "oom_score_adj"),
    ("/proc maskesini kaldırma", body(MaskedPaths=[]), "maskedpaths"),
    ("salt okunur /proc yollarını açma", body(ReadonlyPaths=[]), "readonlypaths"),
    ("bellek sınırı yok", body(Memory=0, MemorySwap=0), "memory"),
    ("bellek üst sınırı aşımı", body(Memory=64 * 1024 ** 3, MemorySwap=64 * 1024 ** 3), "memory"),
    ("sınırsız takas", body(MemorySwap=-1), "memory"),
    ("CPU sınırı yok", body(NanoCpus=0), "cpus"),
    ("CPU üst sınırı aşımı", body(NanoCpus=64 * 10 ** 9), "cpus"),
    ("PID sınırı yok", body(PidsLimit=-1), "pids"),
    ("PID üst sınırı aşımı", body(PidsLimit=100000), "pids"),
    ("noexec olmayan tmpfs", body(Tmpfs={"/tmp": "rw,size=1g"}), "tmpfs"),
    ("beklenmeyen tmpfs hedefi", body(Tmpfs={"/etc": "rw,noexec,nosuid,nodev"}), "tmpfs"),
    ("yüksek ulimit", body(Ulimits=[{"Name": "nofile", "Soft": 10 ** 6, "Hard": 10 ** 6}]), "ulimits"),
    ("izin listesi dışı ulimit", body(Ulimits=[{"Name": "memlock", "Soft": -1, "Hard": -1}]), "ulimits"),
    ("yeniden başlatma politikası", body(RestartPolicy={"Name": "always", "MaximumRetryCount": 0}), "restart"),
    ("log sürücüsü", body(LogConfig={"Type": "syslog", "Config": {}}), "log_driver"),
    ("kök dizin bağlama", body(Mounts=[{"Type": "bind", "Source": "/", "Target": "/sandbox/work",
                                         "ReadOnly": True}]), "mounts"),
    ("çalışma alanı kökünün kendisi", body(Mounts=[{"Type": "bind", "Source": "/srv/testkalkan/work",
                                                   "Target": "/sandbox/work", "ReadOnly": True}]), "mounts"),
    ("yol geçişi", body(Mounts=[{"Type": "bind", "Source": "/srv/testkalkan/work/../../../etc",
                                 "Target": "/sandbox/work", "ReadOnly": True}]), "mounts"),
    ("yazılabilir bağlama", body(Mounts=[{"Type": "bind", "Source": "/srv/testkalkan/work/r",
                                          "Target": "/sandbox/work", "ReadOnly": False}]), "mounts"),
    ("adlandırılmış volume (pgdata)", body(Mounts=[{"Type": "volume", "Source": "testkalkan_pgdata",
                                                    "Target": "/sandbox/work", "ReadOnly": True}]), "mounts"),
    ("ikinci bağlama", body(Mounts=[FIXTURE["body"]["HostConfig"]["Mounts"][0],
                                    {"Type": "bind", "Source": "/srv/testkalkan/work/other", "Target": "/o",
                                     "ReadOnly": True}]), "mounts"),
    ("bağlama yayılımı", body(Mounts=[{**FIXTURE["body"]["HostConfig"]["Mounts"][0],
                                       "BindOptions": {"Propagation": "rshared"}}]), "mounts"),
    ("başka imaj", top(Image="alpine:3"), "image"),
    ("root kullanıcı", top(User="0:0"), "user"),
    ("kullanıcı belirtilmemiş", top(User=""), "user"),
    ("kabuk giriş noktası", top(Entrypoint=["/bin/sh", "-c"]), "entrypoint"),
    ("sandbox etiketi yok", top(Labels={}), "labels"),
    ("gizli ortam değişkeni", top(Env=[*FIXTURE["body"]["Env"], "DJANGO_SECRET_KEY=x"]), "env"),
    ("anonim volume", top(Volumes={"/data": {}}), "volumes"),
    ("açık port", top(ExposedPorts={"80/tcp": {}}), "exposedports"),
    ("ağa bağlama", top(NetworkingConfig={"EndpointsConfig": {"testkalkan_data": {}}}), "networking"),
    ("bilinmeyen üst alan", top(Healthcheck={"Test": ["CMD", "sh"]}), "unknown:Healthcheck"),
]


@pytest.mark.parametrize("case, payload, code", ESCAPES, ids=[c[0] for c in ESCAPES])
def test_each_escape_route_in_create_body_is_denied(case, payload, code):
    violations = gate.check_create(payload, QUERY, POLICY)
    assert code in violations, (case, violations)


@pytest.mark.parametrize("query, code", [({}, "name"), ({"name": ["postgres"]}, "name"),
                                         ({"name": ["a", "b"]}, "name"),
                                         ({**QUERY, "platform": ["linux/amd64"]}, "query")])
def test_create_query_must_carry_only_a_sandbox_name(query, code):
    assert code in gate.check_create(FIXTURE["body"], query, POLICY)


@pytest.mark.parametrize("payload", [None, [], "x", {"Image": "testkalkan-sandbox:h7-02"}])
def test_malformed_create_body_is_denied(payload):
    assert gate.check_create(payload, QUERY, POLICY)


@pytest.mark.parametrize("env, ok", [
    ({"SANDBOX_IMAGE": "testkalkan-sandbox:h7-02", "SANDBOX_WORK_ROOT": "/srv/testkalkan/work/"}, True),
    ({"SANDBOX_IMAGE": "", "SANDBOX_WORK_ROOT": "/srv/w"}, False),
    ({"SANDBOX_IMAGE": "Bad Image", "SANDBOX_WORK_ROOT": "/srv/w"}, False),
    ({"SANDBOX_IMAGE": "img:1", "SANDBOX_WORK_ROOT": "relative"}, False),
    ({"SANDBOX_IMAGE": "img:1", "SANDBOX_WORK_ROOT": "/srv/../etc"}, False),
])
def test_policy_from_env_validates_image_and_work_root(env, ok):
    if ok:
        p = gate.Policy.from_env(env)
        assert p.work_root == "/srv/testkalkan/work" and p.image == "testkalkan-sandbox:h7-02"
    else:
        with pytest.raises(ValueError):
            gate.Policy.from_env(env)


# ---------------------------------------------------------------------------------------------- uç nokta politikası
def req(method, target, body=b"", headers=()) -> gate.Request:
    return gate.Request(method=method, target=target, version="HTTP/1.1", headers=list(headers), body=body)


def make_gate(**kw) -> gate.Gate:
    return gate.Gate(POLICY, kw.get("upstream", ("127.0.0.1", 9)), kw.get("allow_from", ("localhost",)))


@pytest.mark.parametrize("method, target", [
    ("POST", "/v1.51/containers/testkalkan-run-1-0123456789ab/exec"),
    ("POST", "/v1.51/exec/abc/start"),
    ("GET", "/v1.51/images/json"),
    ("POST", "/v1.51/images/create?fromImage=alpine"),
    ("POST", "/v1.51/build"),
    ("GET", "/v1.51/info"),
    ("GET", "/v1.51/networks"),
    ("POST", "/v1.51/volumes/create"),
    ("GET", "/v1.51/containers/postgres/json"),
    ("DELETE", "/v1.51/containers/testkalkan_postgres_1"),
    ("POST", "/v1.51/containers/%63reate"),
    ("GET", "/v1.51/events"),
])
def test_endpoints_outside_the_sandbox_lifecycle_are_denied(method, target):
    with pytest.raises(gate.Denied) as exc:
        make_gate().authorize(req(method, target))
    assert exc.value.reasons == ["endpoint"]


def test_id_based_operations_only_for_containers_created_through_the_gate():
    g = make_gate()
    for method, target in [("GET", f"/v1.51/containers/{CID}/json"), ("POST", f"/v1.51/containers/{CID}/kill"),
                           ("DELETE", f"/v1.51/containers/{CID}?force=1"), ("POST", f"/v1.51/containers/{CID}/start")]:
        with pytest.raises(gate.Denied) as exc:
            g.authorize(req(method, target))
        assert exc.value.reasons == ["unknown_container"]
    g.remember(CID)
    assert g.authorize(req("GET", f"/v1.51/containers/{CID}/json")) == "inspect"
    assert g.authorize(req("POST", f"/v1.51/containers/{CID}/wait?condition=next-exit")) == "control"


def test_name_based_lifecycle_operations_are_allowed():
    g, name = make_gate(), "testkalkan-run-7-0123456789ab"
    assert g.authorize(req("GET", f"/v1.51/containers/{name}/json")) == "inspect"
    assert g.authorize(req("POST", f"/v1.51/containers/{name}/kill")) == "control"
    assert g.authorize(req("DELETE", f"/v1.51/containers/{name}?force=1&v=1")) == "remove"
    assert g.authorize(req("HEAD", "/_ping")) == "ping"
    assert g.authorize(req("GET", "/v1.51/version")) == "version"


def test_start_with_host_config_body_is_denied():
    g = make_gate()
    g.remember(CID)
    assert g.authorize(req("POST", f"/v1.51/containers/{CID}/start", b"")) == "start"
    with pytest.raises(gate.Denied) as exc:
        g.authorize(req("POST", f"/v1.51/containers/{CID}/start", b'{"Privileged": true, "Binds": ["/:/h"]}'))
    assert exc.value.reasons == ["start_body"]


def test_connection_upgrade_only_for_attach():
    g, name = make_gate(), "testkalkan-run-7-0123456789ab"
    up = [("Connection", "Upgrade"), ("Upgrade", "tcp")]
    assert g.authorize(req("POST", f"/v1.51/containers/{name}/attach?stream=1&stdin=1", headers=up)) == "control"
    with pytest.raises(gate.Denied) as exc:
        g.authorize(req("POST", f"/v1.51/containers/{name}/kill", headers=up))
    assert exc.value.reasons == ["upgrade"]


@pytest.mark.parametrize("filters, ok", [
    ('{"label":{"testkalkan.role=sandbox":true}}', True),
    ('{"name":{"testkalkan-run-12-":true}}', True),
    (None, False),
    ('{"name":{"postgres":true}}', False),
    ('{"label":{"com.docker.compose.project=testkalkan":true}}', False),
    ("not json", False),
])
def test_container_list_must_be_filtered_to_sandboxes(filters, ok):
    from urllib.parse import quote
    target = "/v1.51/containers/json?all=1" + (f"&filters={quote(filters)}" if filters else "")
    if ok:
        assert make_gate().authorize(req("GET", target)) == "list"
    else:
        with pytest.raises(gate.Denied):
            make_gate().authorize(req("GET", target))


# ---------------------------------------------------------------------------------------------- gerçek soketler
class FakeDocker:
    """Yukarı akış (socket proxy yerine): gelen ham istekleri kaydeder, senaryoya göre yanıt verir."""

    def __init__(self, mode="ok"):
        self.mode = mode
        self.requests: list[bytes] = []
        self.after_upgrade = bytearray()

    async def handle(self, reader, writer):
        head = await reader.readuntil(b"\r\n\r\n")
        length = next((int(line.split(b":")[1]) for line in head.split(b"\r\n")
                       if line.lower().startswith(b"content-length:")), 0)
        body = await reader.readexactly(length) if length else b""
        self.requests.append(head + body)
        first = head.split(b"\r\n", 1)[0]
        if b"/attach" in first and self.mode == "ok":
            writer.write(b"HTTP/1.1 101 UPGRADED\r\nConnection: Upgrade\r\nUpgrade: tcp\r\n\r\n")
            while chunk := await reader.read(1024):
                self.after_upgrade += chunk
                writer.write(b"echo:" + chunk)
            writer.write_eof()
        elif b"/attach" in first:
            # Yükseltme reddedildi ama bağlantı HTTP olarak açık kalır: sonraki baytlar yeni istek sayılabilirdi.
            writer.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 2\r\n\r\nno")
            await writer.drain()
            try:
                self.after_upgrade += await asyncio.wait_for(reader.read(1024), 0.6)
            except asyncio.TimeoutError:
                pass
        elif b"/containers/create" in first:
            payload = json.dumps({"Id": CID, "Warnings": []}).encode()
            writer.write(b"HTTP/1.1 201 Created\r\nContent-Type: application/json\r\nContent-Length: %d\r\n"
                         b"Connection: close\r\n\r\n" % len(payload) + payload)
        else:
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nOK")
        await writer.drain()
        writer.close()


async def _exchange(gate_port: int, raw: bytes, *, then: bytes = b"", half_close=False) -> bytes:
    reader, writer = await asyncio.open_connection("127.0.0.1", gate_port)
    writer.write(raw)
    await writer.drain()
    if then:
        await asyncio.sleep(0.1)
        writer.write(then)
        await writer.drain()
    if half_close:
        writer.write_eof()
    data = await asyncio.wait_for(reader.read(-1), 5)
    writer.close()
    return data


def run_with_gate(scenario, mode="ok", allow_from=("localhost",), upstream_up=True):
    async def main():
        fake = FakeDocker(mode)
        up = await asyncio.start_server(fake.handle, "127.0.0.1", 0)
        up_port = up.sockets[0].getsockname()[1]
        if not upstream_up:
            up.close()
            await up.wait_closed()
        g = gate.Gate(POLICY, ("127.0.0.1", up_port), allow_from)
        srv = await asyncio.start_server(g.handle, "127.0.0.1", 0, limit=gate.MAX_HEAD_BYTES)
        try:
            return await scenario(srv.sockets[0].getsockname()[1], fake, g)
        finally:
            srv.close()
            if upstream_up:
                up.close()
    return asyncio.run(main())


def http(method, target, body=b"", extra=b"") -> bytes:
    return (f"{method} {target} HTTP/1.1\r\nHost: docker\r\nUser-Agent: Docker-Client/28.5.2 (linux)\r\n"
            f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n").encode() + extra + b"\r\n" + body


CREATE = "/v1.51/containers/create?name=testkalkan-run-42-0123456789ab"


def test_allowed_create_is_forwarded_verbatim_and_container_id_is_learned():
    payload = json.dumps(FIXTURE["body"]).encode()

    async def scenario(port, fake, g):
        resp = await _exchange(port, http("POST", CREATE, payload))
        inspect = await _exchange(port, http("GET", f"/v1.51/containers/{CID}/json"))
        return resp, inspect, fake.requests

    resp, inspect, seen = run_with_gate(scenario)
    assert resp.startswith(b"HTTP/1.1 201") and CID.encode() in resp
    assert seen[0].endswith(payload) and b"Connection: close" in seen[0]
    assert inspect.startswith(b"HTTP/1.1 200") and len(seen) == 2


def test_denied_create_never_reaches_docker_and_reports_reasons():
    payload = json.dumps(body(Privileged=True, NetworkMode="host")).encode()

    async def scenario(port, fake, g):
        return await _exchange(port, http("POST", CREATE, payload)), fake.requests

    resp, seen = run_with_gate(scenario)
    assert resp.startswith(b"HTTP/1.1 403")
    message = json.loads(resp.split(b"\r\n\r\n", 1)[1])["message"]
    assert "privileged" in message and "network" in message and seen == []


def test_chunked_create_body_is_decoded_validated_and_forwarded_with_length():
    payload = json.dumps(FIXTURE["body"]).encode()
    chunked = b"%x\r\n%s\r\n0\r\n\r\n" % (len(payload), payload)
    raw = (f"POST {CREATE} HTTP/1.1\r\nHost: docker\r\nTransfer-Encoding: chunked\r\n"
           "Content-Type: application/json\r\n\r\n").encode() + chunked

    async def scenario(port, fake, g):
        return await _exchange(port, raw), fake.requests

    resp, seen = run_with_gate(scenario)
    assert resp.startswith(b"HTTP/1.1 201")
    assert f"Content-Length: {len(payload)}".encode() in seen[0] and b"chunked" not in seen[0].lower()


def test_attach_upgrade_streams_both_ways_and_propagates_stdin_eof():
    name = "testkalkan-run-42-0123456789ab"
    raw = http("POST", f"/v1.51/containers/{name}/attach?stream=1&stdin=1&stdout=1",
               extra=b"Connection: Upgrade\r\nUpgrade: tcp\r\n")

    async def scenario(port, fake, g):
        return await _exchange(port, raw, then=b"nonce-123\n", half_close=True), bytes(fake.after_upgrade)

    resp, stdin_seen = run_with_gate(scenario)
    assert resp.startswith(b"HTTP/1.1 101") and resp.endswith(b"echo:nonce-123\n")
    assert stdin_seen == b"nonce-123\n"


def test_failed_upgrade_does_not_smuggle_following_bytes_to_docker():
    name = "testkalkan-run-42-0123456789ab"
    raw = http("POST", f"/v1.51/containers/{name}/attach?stream=1", extra=b"Connection: Upgrade\r\nUpgrade: tcp\r\n")
    smuggled = b"POST /v1.51/containers/create HTTP/1.1\r\nContent-Length: 2\r\n\r\n{}"

    async def scenario(port, fake, g):
        return await _exchange(port, raw, then=smuggled), bytes(fake.after_upgrade), len(fake.requests)

    resp, after, count = run_with_gate(scenario, mode="no-upgrade")
    assert resp.startswith(b"HTTP/1.1 404") and after == b"" and count == 1


def test_loopback_peer_gets_only_the_health_endpoint():
    async def scenario(port, fake, g):
        health = await _exchange(port, b"GET /_gate/health HTTP/1.1\r\nHost: x\r\n\r\n")
        other = await _exchange(port, http("GET", "/v1.51/version"))
        return health, other, fake.requests

    health, other, seen = run_with_gate(scenario, allow_from=("nonexistent.invalid",))
    assert health.startswith(b"HTTP/1.1 200") and other.startswith(b"HTTP/1.1 403") and seen == []


def test_unlisted_client_address_is_rejected():
    async def role():
        return await make_gate(allow_from=("localhost",))._client_role("10.20.30.40")
    assert asyncio.run(role()) == ""


@pytest.mark.parametrize("raw", [b"GARBAGE\r\n\r\n", b"GET http://evil/ HTTP/1.1\r\n\r\n",
                                 b"POST /_ping HTTP/1.1\r\nContent-Length: 99999999\r\n\r\n"])
def test_malformed_requests_get_400(raw):
    async def scenario(port, fake, g):
        return await _exchange(port, raw), fake.requests

    resp, seen = run_with_gate(scenario)
    assert resp.startswith(b"HTTP/1.1 400") and seen == []


def test_unreachable_docker_api_gives_502():
    async def scenario(port, fake, g):
        return await _exchange(port, http("GET", "/v1.51/version"))

    assert run_with_gate(scenario, upstream_up=False).startswith(b"HTTP/1.1 502")


def test_gate_process_logs_in_the_common_json_format_without_django():
    """Kapı ayrı süreçte Django yüklemeden başlar ve H8-04 ortak JSON biçiminde log yazar."""
    import os
    import subprocess
    import sys
    code = ("import sys; from core.sandbox import gate; gate._configure_logging(); "
            "gate._log(30, 'sandbox.gate.denied', 'x', reasons=['privileged']); "
            "print('django' in sys.modules)")
    env = {k: v for k, v in os.environ.items() if not k.startswith("DJANGO_")}
    env.update(LOG_FORMAT="json", SERVICE_NAME="sandbox-gate")
    proc = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[2], env=env,
                          capture_output=True, text=True, timeout=60, check=True)
    record = json.loads(proc.stderr.strip().splitlines()[-1])
    assert proc.stdout.strip() == "False"
    assert record["service"] == "sandbox-gate" and record["event"] == "sandbox.gate.denied"
    assert record["level"] == "WARNING" and record["fields"] == {"reasons": ["privileged"]}


def test_main_refuses_to_start_with_invalid_configuration(monkeypatch):
    monkeypatch.setenv("SANDBOX_IMAGE", "")
    monkeypatch.setenv("SANDBOX_WORK_ROOT", "/srv/w")
    monkeypatch.setattr(gate, "_configure_logging", lambda: None)
    assert gate.main() == 78

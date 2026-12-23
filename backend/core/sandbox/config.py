"""Docker sandbox yapılandırması — H7-02 / Issue #53.

Güvenlik sınırı: yüklenen proje, bağımlılıkları ve üretilen Pytest kodu **güvenilmeyen koddur**. Bu modül
``docker run`` argümanlarını yalnızca sunucu tarafı sabitlerden üretir; API veya kullanıcı girdisi image,
mount, ortam değişkeni, komut ya da kabuk argümanı belirleyemez. Sınırlar ``settings.SANDBOX`` ile
daraltılabilir ama ``HARD_CAPS`` üst sınırlarının üstüne çıkarılamaz.

Önemli: Docker daemon erişimi host üzerinde root eşdeğeri yetkidir. Bu modülü çağıran orkestrasyon katmanı
(Celery worker) daemon'a erişir; container'a **asla** Docker socket'i bağlanmaz. Docker izolasyonu mutlak
güvenlik garantisi değildir (çekirdek paylaşılır); üretimde güvenilmeyen projeler ayrı bir VM/host üzerinde,
gVisor/Kata gibi ek izolasyonla çalıştırılmalıdır (docs/integration/h7-02/README.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, fields, replace

#: Container içi sabit yollar. Workspace salt okunur bağlanır; yazma yalnızca tmpfs alanlarındadır.
CONTAINER_WORKDIR = "/sandbox/work"
CONTAINER_TMP = "/tmp"
CONTAINER_HOME = "/sandbox/home"
#: Ayrıcalıksız kullanıcı (image içinde de aynı UID/GID ile oluşturulur).
SANDBOX_UID = 10001
SANDBOX_GID = 10001
#: Container adları bu önekle başlar; temizlik yalnızca bu önek + run kimliğiyle eşleşen container'lara yapılır.
CONTAINER_PREFIX = "testkalkan-run-"

_IMAGE_RX = re.compile(r"^[a-z0-9][a-z0-9._/-]{0,127}(:[A-Za-z0-9._-]{1,64})?(@sha256:[a-f0-9]{64})?$")
_NAME_RX = re.compile(r"^testkalkan-run-\d{1,18}-[a-f0-9]{8,32}$")
#: H8-01 / #58: Docker CLI'nin bağlanacağı daemon adresi. Yalnızca TCP (ör. Compose içindeki erişimi kısıtlı socket
#: proxy'si) veya yerel unix socket kabul edilir; kimlik bilgisi, sorgu dizesi veya ssh:// gibi şemalar reddedilir.
_DOCKER_HOST_RX = re.compile(r"^(tcp://[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?:\d{1,5}|unix:///[A-Za-z0-9._/-]{1,200})$")


@dataclass(frozen=True)
class SandboxLimits:
    """Bir yürütmenin kaynak sınırları. Varsayılanlar MVP fixture'larına (≈ 20–60 test) göre seçilmiştir."""
    cpus: float = 1.0                 # --cpus
    memory_mb: int = 768              # --memory (swap ile eşit: takas yok)
    pids: int = 256                   # --pids-limit (fork bombasına karşı)
    total_timeout_s: int = 300        # host tarafı duvar saati sınırı (container öldürülür)
    per_test_timeout_s: int = 30      # container içi test başına sınır (SIGALRM)
    tmpfs_mb: int = 128               # /tmp yazma alanı
    home_tmpfs_mb: int = 16           # $HOME yazma alanı
    output_bytes: int = 2 * 1024 * 1024   # host'un okuyacağı en fazla stdout baytı
    log_max_size_mb: int = 5          # json-file log sürücüsü sınırı
    max_tests: int = 500              # tek yürütmedeki en fazla test

    def as_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


#: Hiçbir yapılandırmanın aşamayacağı üst sınırlar (yanlış ayarla sandbox'ın sınırsız hâle gelmesini önler).
HARD_CAPS = SandboxLimits(cpus=2.0, memory_mb=2048, pids=512, total_timeout_s=1800, per_test_timeout_s=120,
                          tmpfs_mb=512, home_tmpfs_mb=64, output_bytes=8 * 1024 * 1024, log_max_size_mb=20,
                          max_tests=2000)
_MINIMUMS = SandboxLimits(cpus=0.1, memory_mb=128, pids=32, total_timeout_s=10, per_test_timeout_s=1,
                          tmpfs_mb=16, home_tmpfs_mb=4, output_bytes=64 * 1024, log_max_size_mb=1, max_tests=1)


def clamp_limits(overrides: dict | None) -> SandboxLimits:
    """Varsayılanlara ``overrides`` uygulanır; her değer [minimum, HARD_CAPS] aralığına çekilir.

    Bilinmeyen anahtar veya sayı olmayan değer yok sayılmaz, hata verir (sessiz yanlış yapılandırma olmaz)."""
    base = SandboxLimits()
    values = {}
    for key, raw in (overrides or {}).items():
        if key not in base.as_dict():
            raise ValueError(f"Bilinmeyen sandbox sınırı: {key}")
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"Sandbox sınırı sayı olmalı: {key}")
        values[key] = raw
    limits = replace(base, **values)
    clamped = {}
    for f in fields(SandboxLimits):
        lo, hi, v = getattr(_MINIMUMS, f.name), getattr(HARD_CAPS, f.name), getattr(limits, f.name)
        clamped[f.name] = type(getattr(base, f.name))(min(max(v, lo), hi))
    return SandboxLimits(**clamped)


@dataclass(frozen=True)
class SandboxSettings:
    enabled: bool
    image: str
    docker_binary: str
    limits: SandboxLimits
    #: Boşsa Docker CLI varsayılan daemon'u kullanır (geliştirme makinesi). Compose dağıtımında worker'ın daemon'a
    #: tek erişim yolu sandbox-gate → socket proxy zinciridir (tcp://sandbox-gate:2375); container'a socket
    #: bağlanmaz (H8-01 / #58, H8-05 / #62).
    docker_host: str = ""

    @classmethod
    def from_settings(cls) -> "SandboxSettings":
        from django.conf import settings
        conf = dict(getattr(settings, "SANDBOX", {}) or {})
        image = str(conf.get("IMAGE") or "")
        if image and not _IMAGE_RX.match(image):
            raise ValueError("SANDBOX.IMAGE geçersiz biçimde.")
        return cls(enabled=bool(conf.get("ENABLED", False)), image=image,
                   docker_binary=str(conf.get("DOCKER_BINARY") or "docker"),
                   limits=clamp_limits(conf.get("LIMITS")),
                   docker_host=validate_docker_host(str(conf.get("DOCKER_HOST") or "")))


def validate_docker_host(value: str) -> str:
    """Boş değer veya güvenli biçimdeki daemon adresi; aksi hâlde ``ValueError`` (değer mesaja yazılmaz)."""
    if value and (not _DOCKER_HOST_RX.fullmatch(value) or ".." in value.split("/")
                  or (value.startswith("tcp://") and not 1 <= int(value.rsplit(":", 1)[1]) <= 65535)):
        raise ValueError("SANDBOX.DOCKER_HOST geçersiz biçimde (tcp://<ad>:<port> veya unix:///<yol> olmalı).")
    return value


def container_name(run_id: int, token: str) -> str:
    name = f"{CONTAINER_PREFIX}{int(run_id)}-{token}"
    if not _NAME_RX.match(name):
        raise ValueError("Geçersiz container adı.")
    return name


#: Container'a aktarılan ortam değişkenleri: yalnızca bu sabit liste (backend ortamı ASLA aktarılmaz).
#: Nonce ortam değişkeniyle değil stdin ile verilir (test kodu /proc/self/environ'dan okuyamasın).
def sandbox_environment(*, settings_module: str) -> dict[str, str]:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,200}", settings_module):
        raise ValueError("Geçersiz ayar modülü.")
    return {
        "HOME": CONTAINER_HOME,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONUNBUFFERED": "1",
        "TMPDIR": CONTAINER_TMP,
        "DJANGO_SETTINGS_MODULE": settings_module,
        "PYTHONPATH": f"{CONTAINER_WORKDIR}/project:{CONTAINER_WORKDIR}/tk_runner:{CONTAINER_WORKDIR}/tk_tests",
        "PATH": "/usr/local/bin:/usr/bin:/bin",
    }


def docker_run_argv(*, docker: str, image: str, name: str, workspace: str, limits: SandboxLimits,
                    env: dict[str, str], command: list[str]) -> list[str]:
    """Güvenli ``docker run`` argv'si. Kabuk kullanılmaz; her değer ayrı argümandır.

    Uygulanan kısıtlar: ağ yok, ayrıcalıksız kullanıcı, tüm capability'ler düşürülmüş, no-new-privileges,
    varsayılan seccomp (``--security-opt seccomp=unconfined`` verilmez), salt okunur kök dosya sistemi,
    workspace salt okunur bind, yazma yalnızca boyutu sınırlı noexec tmpfs'lerde, CPU/RAM/PID sınırı,
    takas yok, host PID/IPC/ağ ad alanı paylaşılmaz, privileged yok, log boyutu sınırlı."""
    if not _IMAGE_RX.match(image):
        raise ValueError("Geçersiz sandbox image adı.")
    if not _NAME_RX.match(name):
        raise ValueError("Geçersiz container adı.")
    if not workspace.startswith("/") or "," in workspace or ".." in workspace.split("/"):
        raise ValueError("Workspace yolu mutlak ve güvenli olmalı.")
    argv = [
        docker, "run",
        "--interactive",                    # nonce yalnızca stdin ile (ortam değişkeni değil)
        "--name", name,
        "--rm=false",                       # host temizliği açıkça yapar (inspect kanıtı + kesin silme)
        "--network", "none",
        "--user", f"{SANDBOX_UID}:{SANDBOX_GID}",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--read-only",
        "--ipc", "private",
        "--pids-limit", str(limits.pids),
        "--cpus", f"{limits.cpus:g}",
        "--memory", f"{limits.memory_mb}m",
        "--memory-swap", f"{limits.memory_mb}m",
        "--ulimit", "nofile=1024:1024",
        "--ulimit", "core=0:0",
        "--log-driver", "json-file",
        "--log-opt", f"max-size={limits.log_max_size_mb}m",
        "--log-opt", "max-file=1",
        "--tmpfs", f"{CONTAINER_TMP}:rw,noexec,nosuid,nodev,size={limits.tmpfs_mb}m",
        "--tmpfs", f"{CONTAINER_HOME}:rw,noexec,nosuid,nodev,size={limits.home_tmpfs_mb}m,uid={SANDBOX_UID},gid={SANDBOX_GID}",
        "--mount", f"type=bind,source={workspace},target={CONTAINER_WORKDIR},readonly",
        "--workdir", CONTAINER_WORKDIR,
        "--label", "testkalkan.role=sandbox",
    ]
    for key, value in sorted(env.items()):
        if not re.fullmatch(r"[A-Z_][A-Z0-9_]{0,63}", key) or "\n" in value:
            raise ValueError("Geçersiz sandbox ortam değişkeni.")
        argv += ["--env", f"{key}={value}"]
    argv += ["--entrypoint", "python", image, *command]
    return argv


#: argv'de bulunmaması gereken tehlikeli seçenekler (testler ve öz denetim için).
FORBIDDEN_DOCKER_OPTIONS = ("--privileged", "--pid=host", "--ipc=host", "--network=host", "--net=host",
                            "/var/run/docker.sock", "seccomp=unconfined", "--cap-add", "apparmor=unconfined",
                            "--device", "--userns=host", "--uts=host")

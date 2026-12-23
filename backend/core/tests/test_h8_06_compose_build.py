"""H8-06 / #63: README'deki ``docker compose build`` temiz bir makinede başarılı olmalı.

Aynı imaj etiketini birden fazla servis ``build:`` ile tanımlarsa Compose (BuildKit/containerd) bu etiketi paralel
derleyip dışa aktarır ve önbelleksiz derlemede ikinci dışa aktarma "image ... already exists" ile başarısız olur
(temiz kurulum doğrulamasında gözlendi). Her yerel imajı tek bir servis derler; aynı imajı kullanan diğer servisler
derleme tanımlamaz ve imajı kayıt defterinden çekmeye çalışmaz.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def _services() -> dict:
    import yaml
    return yaml.safe_load((REPO / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def test_each_locally_built_image_is_built_by_exactly_one_service():
    builders: dict[str, list[str]] = defaultdict(list)
    for name, svc in _services().items():
        if svc.get("build"):
            builders[svc["image"]].append(name)
    assert builders and {image: names for image, names in builders.items() if len(names) != 1} == {}


def test_services_reusing_a_local_image_never_pull_it():
    services = _services()
    built = {svc["image"] for svc in services.values() if svc.get("build")}
    reusers = {name: svc for name, svc in services.items() if not svc.get("build") and svc.get("image") in built}
    assert set(reusers) == {"migrate", "sandbox-gate", "sandbox-workdir"}
    assert {name: svc.get("pull_policy") for name, svc in reusers.items()} == dict.fromkeys(reusers, "never")


def _dockerfile_dirs() -> set[str]:
    """backend/Dockerfile'da ``install -d`` ile imaja önceden oluşturulan dizinler."""
    import re
    text = (REPO / "backend" / "Dockerfile").read_text(encoding="utf-8").replace("\\\n", " ")
    dirs: set[str] = set()
    for cmd in re.findall(r"install -d[^&\n]*", text):
        dirs.update(tok for tok in cmd.split() if tok.startswith("/"))
    return dirs


def _named_mounts(svc: dict) -> dict[str, str]:
    out = {}
    for m in svc.get("volumes", []):
        src, _, target = str(m).partition(":")
        if not src.startswith(("/", ".", "$")):
            out[src] = target.split(":")[0]
    return out


def test_shared_volume_with_image_subdirectories_is_seeded_by_migrate_first():
    """Docker, imajdaki içeriği boş named volume'a ilk bağlamada kopyalar. Alt dizin içeren bir yolu (ör. cache/tiktoken)
    backend ve worker aynı anda ilk kez bağlarsa kopyalama yarışır ve kurulum "mkdir ...: file exists" ile düşer (CI
    temiz kurulumunda gözlendi). Böyle bir volume'u önce tek başına çalışan migrate bağlamalıdır."""
    services, dirs = _services(), _dockerfile_dirs()
    backend, worker, migrate = (_named_mounts(services[n]) for n in ("backend", "worker", "migrate"))
    shared = {v: t for v, t in backend.items() if worker.get(v) == t}
    needs_seed = {v: t for v, t in shared.items() if any(d.startswith(t.rstrip("/") + "/") for d in dirs)}
    assert "appcache" in needs_seed
    assert {v: migrate.get(v) for v in needs_seed} == needs_seed
    for name in ("backend", "worker"):
        assert services[name]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"

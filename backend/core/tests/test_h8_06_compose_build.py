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

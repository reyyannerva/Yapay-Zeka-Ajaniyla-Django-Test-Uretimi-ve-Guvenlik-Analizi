"""Sandbox çalışma alanı kökünün Docker yeniden başlatmasından sonra da hazır olması (H8-01 / #58 takibi).

Kök neden (Docker Desktop, 2026-12-22 yeniden üretildi): bind kaynağı ``/srv/testkalkan/work`` VM'in geçici kök
dosya sisteminde (``/run/rootfs.upper`` overlay) durur ve daemon yeniden başlayınca silinir. Daemon,
``restart: unless-stopped`` olan worker'ı Compose olmadan yeniden başlatır ve eksik kaynağı ``root:root 0755``
oluşturur; tek seferlik ``sandbox-workdir`` yeniden çalışmadığından worker (uid 10002) yazamaz ve analiz
``WORKSPACE_ERROR`` ile düşer.

Korumalar: (1) ``sandbox-workdir`` her başlatmada ve periyodik olarak kökü yeniden hazırlayan, sağlık denetimli
uzun süreli bir servistir; (2) worker giriş noktası, sandbox etkinse kök yazılabilir olmadan Celery'yi başlatmaz
(sınırlı bekleme, sonra sıfır olmayan çıkış → restart politikası yeniden dener).
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
ENTRYPOINT = REPO / "backend" / "docker" / "entrypoint.sh"
COMPOSE = REPO / "docker-compose.yml"

posix_only = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None,
                                reason="Giriş noktası POSIX sh betiğidir (Linux container/CI).")
non_root_only = pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0,
                                   reason="root her dizine yazabildiği için izin denetimi sınanamaz.")


def _fake_celery(bin_dir: Path, marker: Path) -> None:
    """Gerçek Celery yerine argümanlarını işaretçi dosyaya yazan sahte komut."""
    bin_dir.mkdir()
    script = bin_dir / "celery"
    script.write_text(f'#!/bin/sh\nprintf "%s " "$@" > "{marker}"\n', encoding="utf-8", newline="\n")
    script.chmod(0o755)


def _run_worker(tmp_path: Path, work_root: Path | None, *, enabled: str = "true", wait: str = "2",
                timeout: float = 20) -> tuple[subprocess.CompletedProcess, Path]:
    marker = tmp_path / "celery-called"
    _fake_celery(tmp_path / "bin", marker)
    env = {"PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin", "SANDBOX_ENABLED": enabled,
           "SANDBOX_WORK_ROOT_WAIT_SECONDS": wait}
    if work_root is not None:
        env["SANDBOX_WORK_ROOT"] = str(work_root)
    proc = subprocess.run(["sh", str(ENTRYPOINT), "worker"], env=env, capture_output=True, text=True,
                          timeout=timeout, check=False)
    return proc, marker


@posix_only
def test_worker_starts_celery_when_work_root_is_writable(tmp_path):
    root = tmp_path / "work"
    root.mkdir(mode=0o700)
    proc, marker = _run_worker(tmp_path, root)
    assert proc.returncode == 0, proc.stderr
    assert marker.read_text(encoding="utf-8").startswith("-A config worker")


@posix_only
@non_root_only
def test_worker_refuses_to_start_when_work_root_is_not_writable(tmp_path):
    root = tmp_path / "work"
    root.mkdir()
    root.chmod(stat.S_IRUSR | stat.S_IXUSR)  # daemon'un oluşturduğu root:root 0755 kökün eşdeğeri
    try:
        started = time.monotonic()
        proc, marker = _run_worker(tmp_path, root, wait="1")
        elapsed = time.monotonic() - started
    finally:
        root.chmod(0o700)
    assert proc.returncode == 75
    assert not marker.exists(), "kök yazılamazken Celery başlatılmamalı"
    assert "yazılabilir değil" in proc.stderr and "sandbox-workdir" in proc.stderr
    assert elapsed < 10, "bekleme süresi sınırlı olmalı"


@posix_only
def test_worker_refuses_to_start_when_work_root_is_missing(tmp_path):
    proc, marker = _run_worker(tmp_path, tmp_path / "yok", wait="1")
    assert proc.returncode == 75
    assert not marker.exists()


@posix_only
def test_worker_waits_until_work_root_becomes_writable(tmp_path):
    root = tmp_path / "work"
    timer = threading.Timer(1.5, lambda: root.mkdir(mode=0o700))
    timer.start()
    try:
        proc, marker = _run_worker(tmp_path, root, wait="15")
    finally:
        timer.cancel()
    assert proc.returncode == 0, proc.stderr
    assert marker.exists()


@posix_only
@pytest.mark.parametrize("enabled", ["false", "0", "hayır"])
def test_worker_does_not_wait_when_sandbox_is_disabled(tmp_path, enabled):
    proc, marker = _run_worker(tmp_path, tmp_path / "yok", enabled=enabled, wait="30", timeout=10)
    assert proc.returncode == 0, proc.stderr
    assert marker.exists()


def _compose() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))


def test_compose_work_root_guard_survives_daemon_restarts():
    services = _compose()["services"]
    guard = services["sandbox-workdir"]
    # Daemon başlangıcında restart politikasıyla yeniden çalışır (tek seferlik "no" değil).
    assert guard["restart"] == "unless-stopped"
    assert guard.get("init") is True
    entry = " ".join(guard["entrypoint"])
    assert "install -d -o 10002 -g 10002 -m 0700" in entry and "while" in entry
    assert "10002:10002:700" in " ".join(guard["healthcheck"]["test"])
    # En az ayrıcalık korunur: ağ yok, salt okunur, yalnızca sahiplik için gereken yetenekler.
    assert guard["network_mode"] == "none" and guard["read_only"] is True
    assert guard["cap_drop"] == ["ALL"] and sorted(guard["cap_add"]) == ["CHOWN", "FOWNER"]
    assert services["worker"]["depends_on"]["sandbox-workdir"]["condition"] == "service_healthy"

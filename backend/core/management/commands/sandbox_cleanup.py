"""Yetim sandbox container'larını ve çalışma alanlarını bulur; ``--delete`` ile yalnızca onları siler — H7-02 / #53.

Kapsam bilinçli olarak dardır: yalnızca ``testkalkan.role=sandbox`` etiketli **ve** adı
``testkalkan-run-<run_id>-<token>`` biçimindeki container'lar ile ``SANDBOX.WORK_ROOT`` altındaki ``tk-run-*``
dizinleri ele alınır. Bağlı çalıştırma hâlâ EXECUTING/SCANNING ise dokunulmaz. ``docker system/container prune``
veya başka ekip üyelerinin container/volume'leri ASLA hedeflenmez.
"""
import re
import time
from pathlib import Path

from django.core.management.base import BaseCommand

from core.models import AnalysisRun
from core.sandbox.config import SandboxSettings
from core.sandbox.runner import DockerExecutor

_RUN_RX = re.compile(r"^testkalkan-run-(\d+)-[a-f0-9]+$")
_DIR_RX = re.compile(r"^tk-run-(\d+)-")
_LIVE = {AnalysisRun.Status.EXECUTING, AnalysisRun.Status.SCANNING}


class Command(BaseCommand):
    help = "Yetim TestKalkan sandbox container'larını/çalışma alanlarını listeler; --delete ile siler."

    def add_arguments(self, parser):
        parser.add_argument("--delete", action="store_true", help="Yetimleri sil (varsayılan: yalnızca listele).")
        parser.add_argument("--min-age", type=int, default=600, help="Çalışma alanı için en az yaş (sn).")

    def handle(self, *args, **opts):
        live = set(AnalysisRun.objects.filter(status__in=_LIVE).values_list("id", flat=True))
        sandbox = SandboxSettings.from_settings()
        executor = DockerExecutor(sandbox.docker_binary, sandbox.docker_host)
        ok, _detail = executor.available()
        orphans = []
        if ok:
            for name in executor.list_names():
                m = _RUN_RX.match(name)
                if m and int(m.group(1)) not in live:
                    orphans.append(name)
        else:
            self.stdout.write("Docker erişilemiyor; container denetimi atlandı.")
        for name in orphans:
            self.stdout.write(f"{'siliniyor' if opts['delete'] else 'yetim'} container: {name}")
            if opts["delete"]:
                executor.remove(name)

        from core.sandbox.workspace import _work_root, remove_workspace
        root = _work_root()
        dirs = []
        for d in sorted(Path(root).glob("tk-run-*")):
            m = _DIR_RX.match(d.name)
            if m and d.is_dir() and not d.is_symlink() and int(m.group(1)) not in live \
                    and time.time() - d.stat().st_mtime >= opts["min_age"]:
                dirs.append(d)
        for d in dirs:
            self.stdout.write(f"{'siliniyor' if opts['delete'] else 'yetim'} çalışma alanı: {d.name}")
            if opts["delete"]:
                remove_workspace(d)
        self.stdout.write(f"Toplam: {len(orphans)} container, {len(dirs)} çalışma alanı.")

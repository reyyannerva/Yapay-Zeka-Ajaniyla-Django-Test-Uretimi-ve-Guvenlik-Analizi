"""H6-07 / Issue #76 test yardımcıları: gerçek kaynak dosyalı fixture projeleri ve küçük bellek-içi projeler."""
from __future__ import annotations

import functools
import io
import zipfile
from pathlib import Path

from core.ast_analysis import analyze_files, analyze_source
from core.ast_analysis.source import read_directory

AST_PROJECTS = Path(__file__).resolve().parent / "ast_projects"
REPO_ROOT = Path(__file__).resolve().parents[3]
DRF_FIXTURES = REPO_ROOT / "benchmarks" / "drf_fixtures"
SAMPLE_APP = DRF_FIXTURES / "sample_app"


@functools.lru_cache(maxsize=None)
def lab(name: str) -> dict:
    """``ast_projects/<name>`` (drf_lab, django_lab) veya ``sample_app`` için analiz raporu (önbellekli)."""
    if name == "sample_app":
        return analyze_source(read_directory(DRF_FIXTURES, "sample_app"), {"project_id": 1})
    return analyze_source(read_directory(AST_PROJECTS, name))


def ep(report: dict, path: str) -> dict:
    found = [e for e in report["endpoints"] if e["path"] == path]
    assert len(found) == 1, f"{path} bulunamadı: {[e['path'] for e in report['endpoints']]}"
    return found[0]


def issue_codes(report: dict) -> set[str]:
    return {i["code"] for i in report["issues"]}


SETTINGS = 'ROOT_URLCONF = "proj.urls"\n'
BASE = {"manage.py": 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "proj.settings")\n',
        "proj/__init__.py": "", "proj/settings.py": SETTINGS, "app/__init__.py": ""}


def mini(urls: str, views: str = "", extra: dict | None = None, settings: str = SETTINGS) -> dict:
    """Küçük bellek-içi Django projesi: ``proj/urls.py`` + ``app/views.py``."""
    files = {**BASE, "proj/settings.py": settings, "proj/urls.py": urls, "app/views.py": views, **(extra or {})}
    return analyze_files(files)


def zip_dir(root: Path, prefix: str = "") -> bytes:
    """Gerçek bir fixture dizinini (önbellek/derleme dosyaları hariç) bellekte ZIP'ler."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc" and p.name != "db.sqlite3":
                zf.write(p, prefix + p.relative_to(root).as_posix())
    return buf.getvalue()

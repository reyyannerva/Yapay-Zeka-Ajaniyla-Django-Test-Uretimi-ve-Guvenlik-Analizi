"""Sandbox çalışma alanı — H7-02 / Issue #53.

Her yürütme için benzersiz bir geçici dizin oluşturulur; yüklenen orijinal arşiv/dizin **değiştirilmez**,
yalnızca güvenli bir kopyası yazılır. ZIP girdileri H4 yükleme doğrulamasının yol normalizasyonu ve girdi
türü denetiminden (``core.projects.archive``) geçer: mutlak yol, ``..``, ters bölü, sembolik/sabit bağ ve
özel dosyalar yazılmaz. Dosya sayısı, tek dosya ve toplam boyut sınırlıdır; beyan edilen boyuta güvenilmez
(aşırı sıkıştırılmış arşivler sınırda kesilir). Bu modül hiçbir hedef dosyayı import etmez veya çalıştırmaz.

Workspace düzeni (container'a salt okunur bağlanır)::

    project/      hedef proje kökü (manage.py'nin bulunduğu dizin)
    tk_tests/     yürütmeye uygun üretilmiş test modülleri + conftest.py + h304_support.py
    tk_runner/    eklenti ve sandbox ayar katmanı (sunucu sabitleri)
    pytest.ini
"""
from __future__ import annotations

import hashlib
import os
import re
import secrets
import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..projects.archive import _entry_kind, normalize_member_path

PLUGIN_DIR = Path(__file__).resolve().parent / "plugin"
_SKIP_DIRS = frozenset({".git", ".hg", ".svn", "__pycache__", ".venv", "venv", "env", ".env", "virtualenv",
                        "node_modules", "site-packages", "dist-packages", ".tox", ".nox", ".mypy_cache",
                        ".pytest_cache", ".ruff_cache", "media", "staticfiles"})
_SKIP_FILES = frozenset({"pytest.ini", "conftest.py", "setup.cfg", "tox.ini", "pyproject.toml", ".bandit",
                         "sitecustomize.py", "usercustomize.py"})
_ALLOWED_SUFFIXES = (".py", ".json", ".txt", ".html", ".cfg", ".ini", ".yaml", ".yml", ".csv", ".md", ".toml")
_MODULE_RX = re.compile(r"^test_[a-z0-9_]{1,120}\.py$")
_TEST_NAME_RX = re.compile(r"^test_[A-Za-z0-9_]{1,200}$")
_SETTINGS_RX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,8}$")
_FIXTURE_RX = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


class WorkspaceError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass(frozen=True)
class WorkspaceLimits:
    max_files: int = 4000
    max_file_bytes: int = 2 * 1024 * 1024
    max_total_bytes: int = 60 * 1024 * 1024


@dataclass
class TestModule:
    module: str
    code: str
    tests: list[tuple[int, str]]      # (GeneratedTest id, test adı)


@dataclass
class Workspace:
    root: Path
    settings_module: str
    nodeids: dict[str, int] = field(default_factory=dict)   # node id → GeneratedTest id
    skipped_entries: list[dict] = field(default_factory=list)
    file_count: int = 0
    total_bytes: int = 0

    def cleanup(self) -> None:
        remove_workspace(self.root)


def _work_root() -> Path:
    from django.conf import settings
    base = Path((getattr(settings, "SANDBOX", {}) or {}).get("WORK_ROOT") or tempfile.gettempdir())
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    return base


def _write(root: Path, rel: str, data: bytes) -> None:
    target = (root / rel)
    resolved_parent = target.parent.resolve() if target.parent.exists() else None
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    if not target.parent.resolve().is_relative_to(root.resolve()) or (resolved_parent and target.is_symlink()):
        raise WorkspaceError("WORKSPACE_PATH", "Güvensiz çalışma alanı yolu.")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)


def _skip(parts: list[str]) -> bool:
    return any(p in _SKIP_DIRS for p in parts[:-1]) or parts[-1] in _SKIP_FILES


def copy_archive(fileobj, dest: Path, project_root: str, limits: WorkspaceLimits, ws: Workspace) -> None:
    """ZIP'ten yalnızca ``project_root`` altındaki güvenli normal dosyaları ``dest``'e yazar."""
    prefix = f"{project_root.strip('/')}/" if project_root.strip("/") else ""
    try:
        zf = zipfile.ZipFile(fileobj)
    except (zipfile.BadZipFile, OSError, ValueError):
        raise WorkspaceError("ARCHIVE_UNREADABLE", "Proje arşivi okunamadı.") from None
    with zf:
        for info in zf.infolist():
            path, reason = normalize_member_path(info.filename)
            if reason:
                ws.skipped_entries.append({"path": "<güvensiz girdi>", "reason": reason})
                continue
            kind = _entry_kind(info)
            if kind != "file":
                if kind in ("symlink", "special"):
                    ws.skipped_entries.append({"path": path, "reason": kind.upper()})
                continue
            if not path.startswith(prefix):
                continue
            rel = path[len(prefix):]
            parts = rel.split("/")
            if not rel or _skip(parts) or not rel.endswith(_ALLOWED_SUFFIXES):
                continue
            if info.file_size > limits.max_file_bytes:
                ws.skipped_entries.append({"path": rel, "reason": "FILE_TOO_LARGE"})
                continue
            with zf.open(info) as fh:   # beyan edilen boyuta güvenilmez
                data = fh.read(limits.max_file_bytes + 1)
            if len(data) > limits.max_file_bytes:
                ws.skipped_entries.append({"path": rel, "reason": "FILE_TOO_LARGE"})
                continue
            ws.file_count += 1
            ws.total_bytes += len(data)
            if ws.file_count > limits.max_files or ws.total_bytes > limits.max_total_bytes:
                raise WorkspaceError("RESOURCE_LIMIT", "Proje dosya sayısı veya boyutu sandbox sınırını aşıyor.")
            _write(dest, rel, data)


def copy_directory(src: Path, dest: Path, limits: WorkspaceLimits, ws: Workspace) -> None:
    """İzinli kök altındaki dizini kopyalar; sembolik bağlar izlenmez, sabit bağlar (nlink>1) atlanır."""
    base = src.resolve()
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        cur = Path(dirpath)
        dirnames[:] = [d for d in sorted(dirnames) if not (cur / d).is_symlink() and d not in _SKIP_DIRS]
        for name in sorted(filenames):
            full = cur / name
            rel = full.relative_to(base).as_posix()
            st = full.lstat()
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
                ws.skipped_entries.append({"path": rel, "reason": "LINK_OR_SPECIAL"})
                continue
            if _skip(rel.split("/")) or not rel.endswith(_ALLOWED_SUFFIXES):
                continue
            if st.st_size > limits.max_file_bytes:
                ws.skipped_entries.append({"path": rel, "reason": "FILE_TOO_LARGE"})
                continue
            ws.file_count += 1
            ws.total_bytes += st.st_size
            if ws.file_count > limits.max_files or ws.total_bytes > limits.max_total_bytes:
                raise WorkspaceError("RESOURCE_LIMIT", "Proje dosya sayısı veya boyutu sandbox sınırını aşıyor.")
            _write(dest, rel, full.read_bytes())


def group_modules(tests) -> tuple[list[TestModule], list[dict]]:
    """Yürütmeye uygun ``GeneratedTest`` satırlarını modüllere toplar.

    Aynı modül adında farklı kod (tutarsız kayıt) veya güvensiz ad varsa o modülün testleri yürütülmez ve
    ``rejected`` listesine nedeniyle eklenir (sessizce atlanmaz)."""
    by_module: dict[str, TestModule] = {}
    rejected: list[dict] = []
    conflicts: set[str] = set()
    for t in tests:
        if not _MODULE_RX.match(t.test_module or "") or not _TEST_NAME_RX.match(t.test_name or ""):
            rejected.append({"generated_test": t.pk, "reason": "UNSAFE_NAME"})
            continue
        mod = by_module.get(t.test_module)
        if mod is None:
            by_module[t.test_module] = TestModule(t.test_module, t.source_code, [(t.pk, t.test_name)])
        elif hashlib.sha256(mod.code.encode()).digest() != hashlib.sha256(t.source_code.encode()).digest():
            conflicts.add(t.test_module)
            mod.tests.append((t.pk, t.test_name))
        else:
            mod.tests.append((t.pk, t.test_name))
    for name in sorted(conflicts):
        for pk, _ in by_module.pop(name).tests:
            rejected.append({"generated_test": pk, "reason": "MODULE_CONFLICT"})
    return sorted(by_module.values(), key=lambda m: m.module), rejected


def sandbox_settings_source(settings_module: str) -> str:
    """Hedef ayarlarını container içinde yükleyip test veritabanını izole SQLite'a çeviren katman.

    Ana PostgreSQL bilgileri aktarılmaz; container ağsızdır. Yalnızca test süreci için geçerlidir."""
    if not _SETTINGS_RX.match(settings_module):
        raise WorkspaceError("UNSUPPORTED_PROJECT", "Django ayar modülü güvenli biçimde belirlenemedi.")
    return (
        '"""TestKalkan sandbox ayar katmanı (otomatik üretilir; yalnızca container içinde)."""\n'
        f"from {settings_module} import *  # noqa: F401,F403\n\n"
        "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': '/tmp/tk-sandbox.sqlite3',\n"
        "                         'TEST': {'NAME': '/tmp/tk-sandbox-test.sqlite3'}}}\n"
        "CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}\n"
        "EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'\n"
        "PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']\n"
    )


def build_workspace(*, run_id: int, project, project_root: str, settings_module: str, modules: list[TestModule],
                    fixtures: list[str], support_source: str, conftest_source: str,
                    limits: WorkspaceLimits | None = None) -> Workspace:
    limits = limits or WorkspaceLimits()
    if not _SETTINGS_RX.match(settings_module or ""):
        raise WorkspaceError("UNSUPPORTED_PROJECT", "Django ayar modülü güvenli biçimde belirlenemedi.")
    if not all(_FIXTURE_RX.match(f) for f in fixtures):
        raise WorkspaceError("UNSUPPORTED_PROJECT", "Fixture adları güvenli biçimde belirlenemedi.")
    root = Path(tempfile.mkdtemp(prefix=f"tk-run-{int(run_id)}-{secrets.token_hex(4)}-", dir=_work_root()))
    os.chmod(root, 0o755)  # container'daki ayrıcalıksız kullanıcı okuyabilmeli (salt okunur bağlanır)
    ws = Workspace(root=root, settings_module="tk_sandbox_settings")
    try:
        project_dir = root / "project"
        project_dir.mkdir(mode=0o755)
        if project.source_type == "ARCHIVE":
            if not project.source_archive:
                raise WorkspaceError("ARCHIVE_MISSING", "Proje arşivi bulunamadı.")
            with project.source_archive.open("rb") as fh:
                copy_archive(fh, project_dir, project_root, limits, ws)
        else:
            from django.conf import settings
            base = getattr(settings, "PROJECT_SOURCE_DIRECTORY_ROOT", None)
            if not base or not project.source_directory:
                raise WorkspaceError("UNSUPPORTED_PROJECT", "Sunucu tarafı proje dizini kaynağı yapılandırılmamış.")
            src = (Path(base).resolve() / project.source_directory / project_root).resolve()
            if not src.is_relative_to(Path(base).resolve()) or not src.is_dir():
                raise WorkspaceError("UNSUPPORTED_PROJECT", "Proje kaynak dizini izinli kök altında değil.")
            copy_directory(src, project_dir, limits, ws)
        if not (project_dir / "manage.py").is_file():
            raise WorkspaceError("UNSUPPORTED_PROJECT", "Proje kökünde manage.py bulunamadı.")
        tests_dir = root / "tk_tests"
        tests_dir.mkdir(mode=0o755)
        _write(tests_dir, "conftest.py", conftest_source.encode())
        _write(tests_dir, "h304_support.py", support_source.encode())
        for mod in modules:
            _write(tests_dir, mod.module, mod.code.encode())
            for pk, name in mod.tests:
                ws.nodeids[f"tk_tests/{mod.module}::{name}"] = pk
        runner_dir = root / "tk_runner"
        runner_dir.mkdir(mode=0o755)
        _write(runner_dir, "tk_pytest_plugin.py", (PLUGIN_DIR / "tk_pytest_plugin.py").read_bytes())
        _write(runner_dir, "tk_sandbox_settings.py", sandbox_settings_source(settings_module).encode())
        _write(root, "pytest.ini", b"[pytest]\ntestpaths = tk_tests\npython_files = test_*.py\n"
                                   b"addopts = -p no:cacheprovider\n")
        return ws
    except BaseException:
        remove_workspace(root)
        raise


def remove_workspace(root: Path) -> None:
    """Yalnızca bu yürütmenin dizinini siler (önek + çalışma kökü denetimiyle)."""
    root = Path(root)
    if not root.name.startswith("tk-run-") or not root.parent.resolve() == _work_root().resolve():
        raise WorkspaceError("WORKSPACE_PATH", "Silinmek istenen dizin bir sandbox çalışma alanı değil.")
    shutil.rmtree(root, ignore_errors=True)

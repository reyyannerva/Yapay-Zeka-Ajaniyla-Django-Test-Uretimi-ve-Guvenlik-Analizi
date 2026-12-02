"""Güvenli kaynak erişimi — H6-07 / Issue #76.

Hedef proje **güvenilmeyen girdidir**: dosyalar yalnızca bayt olarak okunur; hiçbir dosya import edilmez,
çalıştırılmaz veya diske çıkarılmaz. ZIP arşivi, H4 yükleme doğrulamasının yol normalizasyonu ve girdi türü
denetimi (``core.projects.archive``) yeniden kullanılarak bellekten okunur. Sunucu tarafı izinli dizin
kaynağında yalnızca ``PROJECT_SOURCE_DIRECTORY_ROOT`` altı okunur; sembolik bağlar izlenmez.
"""
from __future__ import annotations

import hashlib
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..projects.archive import _entry_kind, normalize_member_path

#: Analize hiç girmeyen dizinler (VCS, sanal ortam, bağımlılık, önbellek, test ve migration kodu).
EXCLUDED_DIRS = frozenset({
    ".git", ".hg", ".svn", "__pycache__", ".venv", "venv", "env", ".env", "virtualenv", "node_modules",
    "site-packages", "dist-packages", ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "build", "dist", "migrations", "tests", "test", "static", "media", "staticfiles",
})


@dataclass(frozen=True)
class AstLimits:
    """Analiz kaynak sınırları (yükleme sınırlarından ayrı, daha dar)."""
    max_python_files: int = 3000
    max_file_bytes: int = 1024 * 1024
    max_total_bytes: int = 30 * 1024 * 1024
    max_fixture_bytes: int = 2 * 1024 * 1024
    max_include_depth: int = 12
    max_resolve_depth: int = 25

    @classmethod
    def from_settings(cls) -> "AstLimits":
        from django.conf import settings
        return cls(**getattr(settings, "AST_ANALYSIS_LIMITS", {}))


class SourceError(Exception):
    """Kaynak okunamıyor; ``code`` H6-02 AST hata kodudur, ``reason`` makine-okunur ayrıntıdır."""

    def __init__(self, code: str, reason: str, message: str):
        super().__init__(message)
        self.code, self.reason, self.message = code, reason, message


@dataclass
class SourceTree:
    """Projeye göre göreli POSIX yol → bayt. ``kind``: ``archive`` | ``directory`` | ``memory``."""
    kind: str
    python: dict[str, bytes] = field(default_factory=dict)
    fixtures: dict[str, bytes] = field(default_factory=dict)
    skipped: list[dict] = field(default_factory=list)

    def digest(self) -> str:
        """Okunan dosyaların sıralı içerik özeti (analizin kaynağı değiştirmediğini doğrulamak için)."""
        h = hashlib.sha256()
        for path in sorted({**self.python, **self.fixtures}):
            data = self.python.get(path, self.fixtures.get(path, b""))
            h.update(path.encode() + b"\0" + hashlib.sha256(data).digest())
        return h.hexdigest()


def _excluded(parts: list[str]) -> bool:
    return any(p in EXCLUDED_DIRS or p.endswith(".egg-info") for p in parts[:-1])


def _is_fixture(path: str) -> bool:
    parts = path.split("/")
    return len(parts) >= 2 and parts[-2] == "fixtures" and path.endswith(".json")


def _is_test_module(name: str) -> bool:
    return name == "conftest.py" or name.startswith("test_") or name.endswith("_test.py")


class _Collector:
    def __init__(self, kind: str, limits: AstLimits):
        self.tree = SourceTree(kind=kind)
        self.limits = limits
        self.total = 0

    def wants(self, path: str) -> str | None:
        parts = path.split("/")
        if _excluded(parts):
            # Fixture JSON'ları "fixtures/" altındadır; dışlanan üst dizinler yine de geçerlidir.
            return None
        if path.endswith(".py") and not _is_test_module(parts[-1]):
            return "python"
        if _is_fixture(path):
            return "fixture"
        return None

    def add(self, path: str, kind: str, data: bytes | None, size_hint: int) -> None:
        cap = self.limits.max_file_bytes if kind == "python" else self.limits.max_fixture_bytes
        if size_hint > cap or (data is not None and len(data) > cap):
            self.tree.skipped.append({"path": path, "reason": "FILE_TOO_LARGE"})
            return
        if data is None:
            return
        self.total += len(data)
        if self.total > self.limits.max_total_bytes:
            raise SourceError("AST_NOT_AVAILABLE", "LIMIT_TOTAL_BYTES",
                              "Analiz edilecek kaynak boyutu sınırı aşıldı.")
        if kind == "python":
            if len(self.tree.python) >= self.limits.max_python_files:
                raise SourceError("AST_NOT_AVAILABLE", "LIMIT_FILE_COUNT",
                                  "Analiz edilecek Python dosyası sayısı sınırı aşıldı.")
            self.tree.python[path] = data
        else:
            self.tree.fixtures[path] = data


def read_archive(fileobj, limits: AstLimits | None = None) -> SourceTree:
    """ZIP'i diske çıkarmadan okur. Güvensiz girdiler (yol aşımı, mutlak yol, sembolik bağ) atlanır."""
    col = _Collector("archive", limits or AstLimits())
    try:
        zf = zipfile.ZipFile(fileobj)
    except (zipfile.BadZipFile, OSError, ValueError):
        raise SourceError("AST_NOT_AVAILABLE", "ARCHIVE_UNREADABLE", "Proje arşivi okunamadı.") from None
    with zf:
        for info in zf.infolist():
            path, reason = normalize_member_path(info.filename)
            if reason:
                col.tree.skipped.append({"path": "<güvensiz girdi>", "reason": reason})
                continue
            entry = _entry_kind(info)
            if entry != "file":
                if entry in ("symlink", "special"):
                    col.tree.skipped.append({"path": path, "reason": entry.upper()})
                continue
            kind = col.wants(path)
            if kind is None:
                continue
            cap = col.limits.max_file_bytes if kind == "python" else col.limits.max_fixture_bytes
            if info.file_size > cap:
                col.add(path, kind, None, info.file_size)
                continue
            with zf.open(info) as fh:  # beyan edilen boyuta güvenilmez: en fazla cap+1 bayt okunur
                data = fh.read(cap + 1)
            col.add(path, kind, data, info.file_size)
    return col.tree


def read_directory(root: Path, relative: str, limits: AstLimits | None = None) -> SourceTree:
    """İzinli kök altındaki dizini okur; kök dışına çıkan yol ve sembolik bağlar reddedilir/atlanır."""
    col = _Collector("directory", limits or AstLimits())
    base = root.resolve()
    target = (base / relative).resolve()
    if not target.is_relative_to(base) or not target.is_dir():
        raise SourceError("AST_NOT_AVAILABLE", "PATH_OUTSIDE_ROOT", "Proje kaynak dizini izinli kök altında değil.")
    for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
        current = Path(dirpath)
        keep = []
        for d in sorted(dirnames):
            if (current / d).is_symlink():
                col.tree.skipped.append({"path": (current / d).relative_to(target).as_posix(), "reason": "SYMLINK"})
            else:
                keep.append(d)
        dirnames[:] = keep
        for name in sorted(filenames):
            full = current / name
            rel = full.relative_to(target).as_posix()
            if full.is_symlink() or not full.resolve().is_relative_to(target):
                col.tree.skipped.append({"path": rel, "reason": "SYMLINK"})
                continue
            kind = col.wants(rel)
            if kind is None:
                continue
            size = full.stat().st_size
            cap = col.limits.max_file_bytes if kind == "python" else col.limits.max_fixture_bytes
            data = None if size > cap else full.read_bytes()
            col.add(rel, kind, data, size)
    return col.tree


def read_memory(files: dict[str, bytes | str], limits: AstLimits | None = None) -> SourceTree:
    """Testler ve araçlar için: verilen yol→içerik eşlemesini aynı güvenlik kurallarıyla süzer."""
    col = _Collector("memory", limits or AstLimits())
    for raw, content in sorted(files.items()):
        path, reason = normalize_member_path(raw)
        if reason:
            col.tree.skipped.append({"path": "<güvensiz girdi>", "reason": reason})
            continue
        kind = col.wants(path)
        if kind is None:
            continue
        data = content.encode("utf-8") if isinstance(content, str) else content
        col.add(path, kind, data, len(data))
    return col.tree


def read_project(project, limits: AstLimits | None = None) -> SourceTree:
    """Project kaydının kaynağını (ZIP veya izinli dizin) güvenli biçimde okur."""
    from django.conf import settings

    limits = limits or AstLimits.from_settings()
    if project.source_type == "ARCHIVE":
        if not project.source_archive:
            raise SourceError("AST_NOT_AVAILABLE", "ARCHIVE_MISSING", "Proje arşivi bulunamadı.")
        try:
            with project.source_archive.open("rb") as fh:
                return read_archive(fh, limits)
        except FileNotFoundError:
            raise SourceError("AST_NOT_AVAILABLE", "ARCHIVE_MISSING", "Proje arşivi bulunamadı.") from None
    root = getattr(settings, "PROJECT_SOURCE_DIRECTORY_ROOT", None)
    if not root or not project.source_directory:
        raise SourceError("AST_NOT_AVAILABLE", "DIRECTORY_SOURCE_DISABLED",
                          "Sunucu tarafı proje dizini kaynağı yapılandırılmamış.")
    return read_directory(Path(root), project.source_directory, limits)

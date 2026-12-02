"""Temel Pytest yapı kontrolü — H6-04 / Issue #48.

Statik: en az bir ``test_`` fonksiyonu (modül düzeyinde) veya ``Test*`` sınıfı içinde ``test_`` metodu
bulunmalı. Sözdizimi geçerli olan kod beklenir (çağırandan önce ``check_syntax`` geçmiş olmalı)."""
from __future__ import annotations

import ast
import re

from .contracts import IssueType, ValidationIssue

_MODULE_NAME_RE = re.compile(r"^test_[A-Za-z0-9_]+\.py$")


def _collect_test_callables(tree: ast.AST) -> list[str]:
    names: list[str] = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            names.append(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    names.append(f"{node.name}.{item.name}")
    return names


def check_structure(code: str) -> list[ValidationIssue]:
    """En az bir toplanabilir Pytest testi olup olmadığını denetler."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        # Çağrı sırası korunmazsa yine de güvenli davran.
        location = f"satır {exc.lineno}" if exc.lineno else None
        return [ValidationIssue(IssueType.SYNTAX_ERROR, f"Sözdizimi hatası: {exc.msg}", location)]

    test_callables = _collect_test_callables(tree)
    if not test_callables:
        return [ValidationIssue(
            IssueType.MISSING_TEST_FUNCTION,
            "Toplanabilir test yok: modül düzeyinde `test_` fonksiyonu veya `Test*` sınıfında `test_` metodu bulunamadı.",
        )]
    return []


def check_module_name(module_name: str | None) -> list[ValidationIssue]:
    """Verildiyse test dosyası adının ``test_*.py`` kuralına uyduğunu denetler (beklenen dosya yapısı)."""
    if not module_name:
        return []
    if not _MODULE_NAME_RE.match(module_name):
        return [ValidationIssue(
            IssueType.STRUCTURAL_ERROR,
            f"Test dosyası adı 'test_*.py' kuralına uymuyor: {module_name}",
        )]
    return []


def _decorator_name(node: ast.AST) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    parts: list[str] = []
    while isinstance(target, ast.Attribute):
        parts.append(target.attr)
        target = target.value
    if isinstance(target, ast.Name):
        parts.append(target.id)
    return ".".join(reversed(parts))


def collect_structure_info(code: str) -> dict:
    """Temel fixture kullanımını ve test yapısını STATİK olarak inceler (engelleyici değil).

    ``@pytest.fixture`` ile tanımlı fixture'ları, test fonksiyonlarının istediği fixture parametrelerini
    ve toplanabilir testleri raporlar. Fixture çözümlemesi (conftest vb.) çalışma zamanı işidir."""
    tree = ast.parse(code)
    defined_fixtures: set[str] = set()
    requested: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if any(_decorator_name(d) in {"pytest.fixture", "fixture"} for d in node.decorator_list):
                defined_fixtures.add(node.name)
            if node.name.startswith("test_"):
                for arg in node.args.args:
                    if arg.arg != "self":
                        requested.add(arg.arg)
    return {
        "test_callables": _collect_test_callables(tree),
        "defined_fixtures": sorted(defined_fixtures),
        "requested_fixtures": sorted(requested),
    }

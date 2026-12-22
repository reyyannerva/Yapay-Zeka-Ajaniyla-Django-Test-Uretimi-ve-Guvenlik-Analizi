"""Tanımsız ad denetimi ve bilinen içe aktarımların eklenmesi — F-024 / Issue #48.

Statik ve akışa duyarsız (tutucu): modülün HERHANGİ bir yerinde bağlanan (atama, parametre, import, def/class, for/
with/except hedefi, global/nonlocal, eşleme deseni) her ad tanımlı sayılır; yalnızca HİÇBİR yerde bağlanmayan ve
yerleşik olmayan okunan adlar raporlanır. Bu yüzden yanlış pozitif üretmez ama her NameError'ı da yakalamaz (ör.
yanlış kapsamda tanımlı ad). ``from x import *`` varsa denetim yapılmaz.

Düzeltme yalnızca aşağıdaki sabit eşlemeden import satırı ekler (ürünün kural tabanlı üreticisiyle aynı içe aktarım
biçimi); assert'lere, isteklere, rollere dokunmaz. Eşlemede olmayan tanımsız ad düzeltilmez."""
from __future__ import annotations

import ast
import builtins

from .contracts import IssueType, ValidationIssue

_MODULE_DUNDERS = frozenset({"__file__", "__name__", "__doc__", "__spec__", "__loader__", "__package__",
                             "__builtins__", "__annotations__", "__dict__"})
_BUILTINS = frozenset(dir(builtins)) | _MODULE_DUNDERS

#: Tanımsız ad → eklenecek import satırı (yalnızca politika izinli, yan etkisiz modüller).
KNOWN_IMPORTS: dict[str, str] = {
    "pytest": "import pytest",
    "json": "import json",
    "User": "from django.contrib.auth.models import User",
    "get_user_model": "from django.contrib.auth import get_user_model",
    "reverse": "from django.urls import reverse",
    "APIClient": "from rest_framework.test import APIClient",
    "status": "from rest_framework import status",
    "HTTPStatus": "from http import HTTPStatus",
}


def _bound_names(tree: ast.AST) -> set[str] | None:
    bound: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
        elif isinstance(node, ast.arg):
            bound.add(node.arg)
        elif isinstance(node, ast.Import):
            for a in node.names:
                bound.add(a.asname or a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.name == "*":
                    return None
                bound.add(a.asname or a.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            bound.update(node.names)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            bound.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bound.add(node.rest)
    return bound


def undefined_names(code: str) -> list[str]:
    """Hiçbir yerde bağlanmayan, yerleşik olmayan okunan adlar (sıralı). Sözdizimi bozuksa boş liste."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    bound = _bound_names(tree)
    if bound is None:
        return []
    loaded = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    return sorted(loaded - bound - _BUILTINS)


def check_names(code: str) -> list[ValidationIssue]:
    missing = undefined_names(code)
    if not missing:
        return []
    return [ValidationIssue(IssueType.UNDEFINED_NAME, "Tanımsız ad(lar) (yürütmede NameError): " + ", ".join(missing))]


def add_known_imports(code: str) -> tuple[str, list[str]] | None:
    """Eşlemedeki tanımsız adlar için import satırlarını başa ekler. (yeni_kod, eklenen_adlar) veya ``None``."""
    fixable = [n for n in undefined_names(code) if n in KNOWN_IMPORTS]
    if not fixable:
        return None
    lines = code.splitlines()
    insert_at = 0
    # Modül docstring'i ve __future__ importları başta kalmalı.
    try:
        tree = ast.parse(code)
        for node in tree.body:
            if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)) \
                    or (isinstance(node, ast.ImportFrom) and node.module == "__future__"):
                insert_at = node.end_lineno or insert_at
                continue
            break
    except SyntaxError:
        return None
    new_lines = lines[:insert_at] + [KNOWN_IMPORTS[n] for n in fixable] + lines[insert_at:]
    result = "\n".join(new_lines)
    if code.endswith("\n"):
        result += "\n"
    return result, fixable

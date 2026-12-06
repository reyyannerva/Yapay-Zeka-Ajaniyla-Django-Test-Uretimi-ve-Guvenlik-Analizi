"""Statik tanımsız ad denetimi — deploy öncesi kalite çalışması (PDQ-AI).

Üretilen test, yürütmeden önce yüklenen (okunan) her adın modülde bir yerde bağlandığı ya da yerleşik olduğu
açısından denetlenir. Amaç ``NameError`` ile sonuçlanacak adayı (ör. import başlığı atlanmış ``User``/``reverse``,
atanmamış ``response``) sandbox'a göndermeden yakalamaktır.

Bilinçli olarak **muhafazakâr**: bir ad modülün HERHANGİ bir kapsamında bağlanıyorsa tanımlı sayılır (yanlış pozitif
yerine yanlış negatif tercih edilir); ``from x import *`` varsa denetim yapılmaz. Bu nedenle yalnızca kesin tanımsız
adlar raporlanır.
"""
from __future__ import annotations

import ast
import builtins

_BUILTINS = frozenset(dir(builtins)) | {"__file__", "__name__", "__doc__", "__builtins__", "__spec__"}

#: Üretim istemlerinde ortam sözleşmesi olarak verilen standart importlar (``llm/prompt.py``). Yalnızca bunlar eksikse
#: teknik düzeltme yapılabilir; başka bir adın importu tahmin edilmez.
CONTRACT_IMPORTS: dict[str, str] = {
    "pytest": "import pytest",
    "User": "from django.contrib.auth.models import User",
    "reverse": "from django.urls import reverse",
}


def _bound_names(tree: ast.AST) -> set[str] | None:
    bound: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, ast.arg):
            bound.add(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                bound.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    return None
                bound.add(alias.asname or alias.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            bound.update(node.names)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            bound.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bound.add(node.rest)
    return bound


def undefined_names(code: str) -> set[str]:
    """Kesin tanımsız (hiçbir yerde bağlanmayan, yerleşik olmayan) okunan adlar. Sözdizimi bozuksa boş küme."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return set()
    bound = _bound_names(tree)
    if bound is None:
        return set()
    loaded = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    return loaded - bound - _BUILTINS


def add_missing_contract_imports(code: str) -> tuple[str, list[str]] | None:
    """Tanımsız adların TAMAMI ortam sözleşmesindeki importlarla karşılanabiliyorsa onları ekler.

    Importlar modül belgesi ve ``from __future__`` satırlarından sonra, mevcut sırayla eklenir; geri kalan kod
    birebir korunur. Karşılanamayan başka bir tanımsız ad varsa ya da eksik yoksa ``None`` (kısmi düzeltme yapılmaz)."""
    missing = undefined_names(code)
    if not missing or not missing <= CONTRACT_IMPORTS.keys():
        return None
    tree = ast.parse(code)
    insert_after = 0
    for i, node in enumerate(tree.body):
        is_doc = i == 0 and isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant) \
            and isinstance(node.value.value, str)
        is_future = isinstance(node, ast.ImportFrom) and node.module == "__future__"
        if is_doc or is_future:
            insert_after = node.end_lineno or 0
        else:
            break
    added = [name for name in CONTRACT_IMPORTS if name in missing]
    block = "".join(CONTRACT_IMPORTS[n] + "\n" for n in added)
    lines = code.splitlines(keepends=True)
    return "".join(lines[:insert_after]) + block + "".join(lines[insert_after:]), added

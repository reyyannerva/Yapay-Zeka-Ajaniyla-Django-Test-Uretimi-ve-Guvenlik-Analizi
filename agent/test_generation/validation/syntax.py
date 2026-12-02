"""Sözdizim doğrulaması — H6-04 / Issue #48.

``ast.parse`` ile; hedef proje import edilmez/çalıştırılmaz. H3/H5 doğrulayıcılarındaki ``ast.parse``
yaklaşımı yeniden kullanılır (yeniden icat edilmez)."""
from __future__ import annotations

import ast

from .contracts import IssueType, ValidationIssue


def check_syntax(code: str) -> list[ValidationIssue]:
    """Sözdizim kontrolü. Boş çıktı ve SyntaxError engelleyici sayılır."""
    if not code or not code.strip():
        return [ValidationIssue(IssueType.EMPTY_OUTPUT, "Boş çıktı: kod üretilmemiş.")]
    try:
        ast.parse(code)
    except SyntaxError as exc:
        location = f"satır {exc.lineno}" if exc.lineno else None
        return [ValidationIssue(IssueType.SYNTAX_ERROR, f"Sözdizimi hatası: {exc.msg}", location)]
    return []

"""Sınırlı, deterministik teknik düzeltme — H6-04 / Issue #48.

Yalnızca güvenli BİÇİM düzeltmeleri: Markdown kod çitlerini ve kod öncesi düz metin satırlarını ayıklar; sabit
eşlemedeki eksik importları ekler (F-024).
İş mantığını, assert'leri, durum kodlarını, rol/güvenlik beklentisini DEĞİŞTİRMEZ. Düzeltme yalnızca
üretilen test koduna uygulanır; referans JSON / hedef proje / ground truth değişmez. En fazla bir kez
çağrılır (ikinci deneme ``service`` tarafından engellenir). Değişiklik yoksa ``None`` döner."""
from __future__ import annotations

import re

from .names import add_known_imports

_FENCE_RE = re.compile(r"^\s*```[A-Za-z0-9_+-]*\s*$")
# Kod başı sayılan satırlar: import/from/def/class/dekoratör/async veya yorum.
_CODE_START_RE = re.compile(r"^\s*(import |from |def |class |@|async def |#)")


def _strip_markdown_fences(code: str) -> str:
    lines = code.splitlines()
    kept = [ln for ln in lines if not _FENCE_RE.match(ln)]
    if len(kept) == len(lines):
        return code
    result = "\n".join(kept)
    if code.endswith("\n"):
        result += "\n"
    return result


def _strip_leading_prose(code: str) -> str:
    lines = code.splitlines()
    idx = 0
    removed = False
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            continue
        if _CODE_START_RE.match(lines[idx]):
            break
        # Kod başı olmayan düz metin satırı -> ayıkla.
        idx += 1
        removed = True
    if not removed:
        return code
    result = "\n".join(lines[idx:])
    if code.endswith("\n") and not result.endswith("\n"):
        result += "\n"
    return result


def repair(code: str) -> tuple[str, str] | None:
    """Güvenli biçim düzeltmeleri uygular. (yeni_kod, gerekçe) veya değişiklik yoksa ``None``."""
    reasons: list[str] = []
    new_code = code

    stripped = _strip_markdown_fences(new_code)
    if stripped != new_code:
        reasons.append("Markdown kod çitleri (```) kaldırıldı.")
        new_code = stripped

    stripped = _strip_leading_prose(new_code)
    if stripped != new_code:
        reasons.append("Kod öncesi açıklama metni ayıklandı.")
        new_code = stripped

    # F-024: tanımsız adlar için yalnızca sabit eşlemedeki import satırları eklenir.
    added = add_known_imports(new_code)
    if added is not None:
        new_code, names = added
        reasons.append("Eksik içe aktarım eklendi: " + ", ".join(names) + ".")

    if new_code == code:
        return None
    return new_code, " ".join(reasons)

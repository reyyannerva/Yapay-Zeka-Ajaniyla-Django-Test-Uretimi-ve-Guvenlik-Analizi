"""Üretilen test kodu için güvenlik politikası (F-004, Hafta 1–7 denetimi).

Derinlemesine savunma katmanıdır; sandbox izolasyonunun (ağsız, root olmayan, salt okunur Docker) yerine geçmez ve
sonuç protokolü güven sınırını (#114) çözmez. Yürütmeden ÖNCE, AST üzerinde, **izin listesi** ilkesiyle çalışır:

* İçe aktarma yalnızca desteklenen test kapsamındaki modüllerden yapılabilir (pytest, Django, DRF, birkaç saf
  standart kütüphane modülü ve kural tabanlı üreticinin ``h304_support`` yardımcısı).
* Süreç/kabuk, ağ, dosya sistemi, ortam/gizli değer, dinamik kod ve dinamik içe aktarma yeteneği veren yerleşik
  adlar ve modüller reddedilir.
* Dunder öznitelik ve ad erişimi (``__class__``, ``__subclasses__``, ``__builtins__`` …) reddedilir.
* Koşucu sonucunu etkileyebilecek yapılar reddedilir: ``pytest_*`` kanca tanımları, ``pytest_plugins``,
  ``pytest.skip/xfail/exit/fail`` ve ``skip``/``xfail`` işaretleri (sonucu gizleyen veya sahteleyen çıkışlar).

Her ihlal makine-okunur bir ``rule`` koduyla raporlanır. İhlal engelleyicidir ve **düzeltilmez** (teknik biçim hatası
değildir); aday yürütme kuyruğuna girmez.
"""
from __future__ import annotations

import ast

from .contracts import IssueType, ValidationIssue

POLICY_VERSION = "generated_code_policy_v1"

#: Kök modül → izin verilen. ``django`` ve ``rest_framework`` altında ayrıca yasaklı alt modüller vardır.
ALLOWED_IMPORT_ROOTS = frozenset({
    "pytest", "django", "rest_framework",
    "json", "datetime", "decimal", "uuid", "re", "math", "string", "typing", "collections", "itertools",
    "functools", "dataclasses", "enum", "copy", "http",
    "h304_support",
})
#: İzin verilen kökler altındaki tehlikeli alt modüller (önek eşleşmesi).
DENIED_SUBMODULES = (
    "django.core.management", "django.utils.module_loading", "django.db.backends", "django.core.files.storage",
    "django.core.mail", "django.test.client.RequestFactory",
    "http.client", "http.server", "http.cookiejar",
)
#: ``from http import X`` için yalnızca saf sabitler.
ALLOWED_HTTP_NAMES = frozenset({"HTTPStatus"})
DENIED_NAMES = frozenset({
    "eval", "exec", "compile", "__import__", "open", "input", "breakpoint", "globals", "locals", "vars",
    "exit", "quit", "help", "memoryview", "setattr", "delattr", "getattr",
})
DENIED_PYTEST_ATTRS = frozenset({"skip", "xfail", "exit", "fail", "importorskip"})
DENIED_MARKS = frozenset({"skip", "skipif", "xfail"})


def _issue(rule: str, message: str, node: ast.AST | None = None) -> ValidationIssue:
    loc = f"satır {getattr(node, 'lineno', '?')}" if node is not None else None
    return ValidationIssue(IssueType.SECURITY_POLICY, f"[{rule}] {message}", loc)


def _module_allowed(module: str) -> bool:
    root = module.split(".")[0]
    if root not in ALLOWED_IMPORT_ROOTS:
        return False
    return not any(module == d or module.startswith(d + ".") for d in DENIED_SUBMODULES)


def check_policy(code: str) -> list[ValidationIssue]:
    """Sözdizimi geçerli kodun güvenlik politikası ihlallerini döndürür (boş liste: uygun)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []  # sözdizimi denetimi ayrı raporlar
    issues: list[ValidationIssue] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if not _module_allowed(alias.name):
                    issues.append(_issue("IMPORT_NOT_ALLOWED", f"İzin verilmeyen modül içe aktarımı: {alias.name}", node))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level:
                issues.append(_issue("RELATIVE_IMPORT", "Göreli içe aktarma desteklenmez", node))
            elif not _module_allowed(module):
                issues.append(_issue("IMPORT_NOT_ALLOWED", f"İzin verilmeyen modül içe aktarımı: {module}", node))
            else:
                for alias in node.names:
                    full = f"{module}.{alias.name}"
                    if alias.name == "*":
                        issues.append(_issue("STAR_IMPORT", f"Yıldızlı içe aktarma desteklenmez: {module}", node))
                    elif not _module_allowed(full) or (module == "http" and alias.name not in ALLOWED_HTTP_NAMES):
                        issues.append(_issue("IMPORT_NOT_ALLOWED", f"İzin verilmeyen içe aktarım: {full}", node))
        elif isinstance(node, ast.Name):
            if node.id in DENIED_NAMES:
                issues.append(_issue("DANGEROUS_BUILTIN", f"İzin verilmeyen yerleşik ad: {node.id}", node))
            elif node.id.startswith("__") and node.id.endswith("__") and node.id != "__name__":
                issues.append(_issue("DUNDER_NAME", f"İzin verilmeyen özel ad: {node.id}", node))
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                issues.append(_issue("DUNDER_ATTRIBUTE", f"İzin verilmeyen özel öznitelik: .{node.attr}", node))
            elif (isinstance(node.value, ast.Name) and node.value.id == "pytest"
                  and node.attr in DENIED_PYTEST_ATTRS):
                issues.append(_issue("RESULT_MANIPULATION", f"Sonucu gizleyen/sahteleyen çağrı: pytest.{node.attr}", node))
            elif (isinstance(node.value, ast.Attribute) and node.value.attr == "mark"
                  and node.attr in DENIED_MARKS):
                issues.append(_issue("RESULT_MANIPULATION", f"Sonucu gizleyen işaret: mark.{node.attr}", node))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("pytest_"):
            issues.append(_issue("RUNNER_HOOK", f"Pytest kanca tanımı desteklenmez: {node.name}", node))
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "pytest_plugins":
                    issues.append(_issue("RUNNER_HOOK", "pytest_plugins tanımı desteklenmez", node))
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            issues.append(_issue("SCOPE_MANIPULATION", "global/nonlocal desteklenmez", node))
    seen: set[str] = set()
    unique = []
    for i in issues:
        key = f"{i.message}|{i.location}"
        if key not in seen:
            seen.add(key)
            unique.append(i)
    return unique

"""Bağımsız referans gereksinim uyumu (AST sezgisel) — H6-04 / Issue #48.

Testin AST'inden HTTP metodu çağrısını, hedef endpoint string'ini ve asserted durum kodlarını çıkarır;
referans ``specification`` (endpoint / method / expected_status_by_role) ile karşılaştırır. Yalnızca
AÇIK çelişkide ``MISMATCH``; kesin kurulamayan durumlar ``PARTIAL`` (otomatik başarılı sayılmaz).
Referans gereksinimi veya ground truth DEĞİŞTİRİLMEZ (salt-okunur girdi)."""
from __future__ import annotations

import ast

from .contracts import AlignmentStatus, ReferenceAlignment

_HTTP_CALLS = {"get", "post", "put", "patch", "delete"}


def _called_http_methods(tree: ast.AST) -> set[str]:
    methods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in _HTTP_CALLS:
                methods.add(node.func.attr.upper())
    return methods


def _string_constants(tree: ast.AST) -> list[str]:
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _is_status_code_attr(node: ast.AST) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == "status_code"


def _asserted_status_codes(tree: ast.AST) -> set[int]:
    codes: set[int] = set()
    for node in ast.walk(tree):
        # response.status_code == 401  /  401 == response.status_code
        if isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            if any(_is_status_code_attr(o) for o in operands):
                for o in operands:
                    if isinstance(o, ast.Constant) and isinstance(o.value, int) and not isinstance(o.value, bool):
                        codes.add(o.value)
        # assertEqual(resp.status_code, 401) / assertEqual(401, resp.status_code)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"assertEqual", "assertEquals"}:
                args = node.args
                if any(_is_status_code_attr(a) for a in args):
                    for a in args:
                        if isinstance(a, ast.Constant) and isinstance(a.value, int) and not isinstance(a.value, bool):
                            codes.add(a.value)
    return codes


def check_reference_alignment(code: str, reference: dict | None) -> ReferenceAlignment | None:
    """Referans ACCESS_RULE ise uyumu döndürür; değilse ``None`` (uygulanmaz)."""
    if not reference or reference.get("category") != "ACCESS_RULE":
        return None
    spec = reference.get("specification") or {}
    endpoint = spec.get("endpoint")
    method = spec.get("method")
    if not endpoint or not method:
        return None

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ReferenceAlignment(
            requirement_code=reference.get("requirement_code"),
            expected_method=method,
            endpoint_match=None,
            method_match=None,
            status_consistency=AlignmentStatus.PARTIAL,
            details=["Sözdizimi hatası nedeniyle referans uyumu statik olarak değerlendirilemedi."],
        )

    method = method.upper()
    called = _called_http_methods(tree)
    strings = _string_constants(tree)
    asserted = _asserted_status_codes(tree)
    expected = {v for v in (spec.get("expected_status_by_role") or {}).values() if isinstance(v, int)}

    method_match = method in called
    endpoint_match = any(endpoint in s for s in strings)
    details: list[str] = []

    # Durum kodu tutarlılığı (yalnızca metot/endpoint testte varsa anlamlı).
    if not expected:
        status_judgment = AlignmentStatus.PARTIAL
        details.append("Referansta beklenen durum kodu tanımlı değil.")
    elif not asserted:
        status_judgment = AlignmentStatus.PARTIAL
        details.append("Testte durum kodu assert'i bulunamadı; statik olarak kesinleştirilemez.")
    elif asserted <= expected:
        status_judgment = AlignmentStatus.CERTAIN
    elif asserted & expected:
        status_judgment = AlignmentStatus.PARTIAL
        details.append(f"Asserted {sorted(asserted)}; beklenen {sorted(expected)} ile kısmen örtüşüyor.")
    else:
        status_judgment = AlignmentStatus.MISMATCH
        details.append(f"Asserted {sorted(asserted)}, beklenen {sorted(expected)} ile çelişiyor.")

    # Metot/endpoint eşleşmesiyle birleştir.
    if not method_match and not endpoint_match:
        status_consistency = AlignmentStatus.MISMATCH
        details.append(f"Test, referans endpoint ({endpoint}) ve metodu ({method}) çağırmıyor.")
    elif not method_match:
        details.append(f"Referans metodu {method} testte çağrılmıyor.")
        status_consistency = AlignmentStatus.MISMATCH if status_judgment == AlignmentStatus.MISMATCH else AlignmentStatus.PARTIAL
    elif not endpoint_match:
        details.append(f"Referans endpoint ({endpoint}) test string'lerinde bulunamadı (ters URL olabilir).")
        status_consistency = AlignmentStatus.MISMATCH if status_judgment == AlignmentStatus.MISMATCH else AlignmentStatus.PARTIAL
    else:
        status_consistency = status_judgment

    return ReferenceAlignment(
        requirement_code=reference.get("requirement_code"),
        expected_method=method,
        endpoint_match=endpoint_match,
        method_match=method_match,
        status_consistency=status_consistency,
        details=details,
    )

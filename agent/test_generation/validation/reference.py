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


def _uses_reverse(tree: ast.AST) -> bool:
    """Test, Django ``reverse(...)`` / ``reverse_lazy(...)`` ile URL çözüyor mu? (Doğru/önerilen yol.)

    Endpoint'i url adıyla hedefleyen testlerde literal yol string olarak bulunmaz; bu çağrı, endpoint'in
    dolaylı ama geçerli biçimde hedeflendiğinin kanıtıdır (literal string eşleşmesi tek ölçüt değildir)."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else "")
            if name in {"reverse", "reverse_lazy"}:
                return True
    return False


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


def _focus_scope(tree: ast.AST, focus_function: str | None) -> ast.AST:
    """``focus_function`` verildiyse o test fonksiyonunun alt ağacını döndürür (bir modülde birden fazla
    test olabilir; referans uyumu yalnızca ilgili fonksiyonun çağrı/assert'lerine bakmalı). Bulunamazsa
    tüm ağaç kullanılır."""
    if not focus_function:
        return tree
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == focus_function:
            return node
    return tree


def check_reference_alignment(code: str, reference: dict | None,
                              focus_function: str | None = None) -> ReferenceAlignment | None:
    """Referans ACCESS_RULE ise uyumu döndürür; değilse ``None`` (uygulanmaz).

    ``focus_function`` verilirse (çok testli modüllerde) uyum yalnızca o test fonksiyonunun kapsamında
    değerlendirilir."""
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

    scope = _focus_scope(tree, focus_function)
    method = method.upper()
    called = _called_http_methods(scope)
    strings = _string_constants(scope)
    asserted = _asserted_status_codes(scope)
    expected = {v for v in (spec.get("expected_status_by_role") or {}).values() if isinstance(v, int)}

    method_match = method in called
    endpoint_match = any(endpoint in s for s in strings)
    # reverse()/reverse_lazy() ile URL çözen test endpoint'i dolaylı ama geçerli hedefler; literal string
    # bulunamasa bile endpoint "çözülebilir" sayılır (aksi hâlde doğru yazılmış tüm reverse testleri
    # haksızca "kesinleşmedi" olurdu).
    endpoint_resolvable = endpoint_match or _uses_reverse(scope)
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

    # Metot/endpoint eşleşmesiyle birleştir (endpoint için literal VEYA reverse() kanıtı aranır).
    if not method_match and not endpoint_resolvable:
        status_consistency = AlignmentStatus.MISMATCH
        details.append(f"Test, referans endpoint ({endpoint}) ve metodu ({method}) çağırmıyor.")
    elif not method_match:
        details.append(f"Referans metodu {method} testte çağrılmıyor.")
        status_consistency = AlignmentStatus.MISMATCH if status_judgment == AlignmentStatus.MISMATCH else AlignmentStatus.PARTIAL
    elif not endpoint_resolvable:
        details.append(f"Referans endpoint ({endpoint}) ne literal ne de reverse() ile bulunamadı.")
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

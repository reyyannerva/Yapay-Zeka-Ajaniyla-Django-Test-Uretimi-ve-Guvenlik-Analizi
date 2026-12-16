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


# Kimlik doğrulama kanıtı: DRF/Django test istemcisi çağrıları ve açık Authorization başlığı.
_AUTH_CALLS = {"force_authenticate", "force_login", "login", "credentials"}
_AUTH_STRINGS = ("HTTP_AUTHORIZATION", "Authorization", "Bearer ", "Token ")
# Ürün sandbox conftest'inin sağladığı ve kimlik doğrulamayan fixture'lar ile pytest/pytest-django yerleşikleri.
_NON_AUTH_FIXTURES = {"api_client", "seeded_db", "client", "db", "transactional_db", "django_db_setup",
                      "settings", "rf", "monkeypatch", "tmp_path", "request", "caplog", "capsys",
                      "django_user_model", "django_assert_num_queries"}
_ANONYMOUS_ROLES = {"anonymous", "anon", "unauthenticated"}


def _has_auth_evidence(node: ast.AST) -> bool:
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _AUTH_CALLS:
            # force_authenticate(None) / force_authenticate(user=None) kimliği kaldırır; kanıt değildir.
            vals = [*n.args, *(k.value for k in n.keywords if k.arg in {"user", "token"})]
            if n.func.attr == "force_authenticate" and vals and all(
                    isinstance(v, ast.Constant) and v.value is None for v in vals):
                continue
            return True
        if isinstance(n, ast.keyword) and n.arg in {"HTTP_AUTHORIZATION", "headers"}:
            return True
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and any(m in n.value for m in _AUTH_STRINGS):
            return True
    return False


def _auth_evidence_in_reach(tree: ast.AST, scope: ast.AST) -> tuple[bool, bool]:
    """(kimlik kanıtı bulundu mu, bilinmeyen dış fixture var mı).

    Kanıt odak fonksiyonda, onun istediği ya da çağırdığı modül içi fonksiyonlarda (fixture/yardımcı) ve sınıf
    tabanlı testlerin setUp/setup_method/setUpTestData metotlarında aranır."""
    local = {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    seen: set[str] = set()
    pending = [scope]
    unknown_fixture = False
    while pending:
        fn = pending.pop()
        if fn.name in seen:
            continue
        seen.add(fn.name)
        if _has_auth_evidence(fn):
            return True, unknown_fixture
        params = [a.arg for a in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs)]
        called = [c.func.id for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)]
        for name in (*params, *called):
            if name in local:
                pending.append(local[name])
            elif name in params and name not in _NON_AUTH_FIXTURES and name != "self":
                unknown_fixture = True
    for name in ("setUp", "setup_method", "setUpTestData"):
        if name in local and _has_auth_evidence(local[name]):
            return True, unknown_fixture
    return False, unknown_fixture


def _actor_match(tree: ast.AST, scope: ast.AST, roles: set[str]) -> bool | None:
    """Tek rollü referansta test o rolün aktörünü kuruyor mu?

    Kimliği doğrulanmış rol: kimlik kanıtı varsa True, yoksa False. Anonim rol: kimlik kanıtı varsa False (istek
    başka bir kullanıcı adına gidiyor; ör. mutantta yetkili kullanıcıya açılan uçta anonim senaryo için yanlış
    "kimlik doğrulamasız erişim" bulgusu), yoksa True. Kanıt yokken modülde tanımlı olmayan ve bilinen kimlik
    doğrulamasız listesinde bulunmayan bir fixture istenmişse karar verilemez (None)."""
    if len(roles) != 1 or not isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    anonymous = next(iter(roles)).lower() in _ANONYMOUS_ROLES
    if anonymous and _has_auth_evidence(scope):
        # Tek fonksiyonda önce anonim istek, ardından başka aktörler denenebilir (kapsam taşması; durum uyumu bunu
        # ayrıca KISMİ sayar). Aktör ihlali yalnızca kimlik doğrulama İLK HTTP isteğinden önce kurulmuşsa.
        return _first_line(scope, _is_http_call) < _first_line(scope, _is_auth_node)
    found, unknown_fixture = _auth_evidence_in_reach(tree, scope)
    if found:
        return not anonymous
    return None if unknown_fixture else anonymous


def _is_http_call(n: ast.AST) -> bool:
    # İstemci isteği: URL konumsal argümanı olan get/post/...; ORM yöneticisi (``X.objects.get(pk=1)``) sayılmaz.
    if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _HTTP_CALLS
            and n.args):
        return False
    recv = n.func.value
    return not (isinstance(recv, ast.Attribute) and recv.attr == "objects")


def _is_auth_node(n: ast.AST) -> bool:
    # Kimlik kanıtı taşıyan ifade (çağrı/anahtar sözcük/sabit); kanıtlı istek çağrısının kendisi de aynı satırdadır.
    return isinstance(n, (ast.Call, ast.keyword, ast.Constant)) and _has_auth_evidence(n)


def _first_line(scope: ast.AST, pred) -> float:
    lines = [getattr(n, "lineno", None) for n in ast.walk(scope) if pred(n)]
    lines = [ln for ln in lines if ln is not None]
    return min(lines) if lines else float("inf")


def check_reference_alignment(code: str, reference: dict | None,
                              focus_function: str | None = None,
                              actor_check_blocking: bool = False) -> ReferenceAlignment | None:
    """Referans ACCESS_RULE ise uyumu döndürür; değilse ``None`` (uygulanmaz).

    ``focus_function`` verilirse (çok testli modüllerde) uyum yalnızca o test fonksiyonunun kapsamında
    değerlendirilir.

    Aktör kontrolü (``actor_match``) her zaman kaydedilir; yalnızca ``actor_check_blocking`` açıkken
    kimliği doğrulanmış rol için aktör kurmayan test ``MISMATCH`` sayılır (ekip onayına bağlı, varsayılan kapalı)."""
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

    roles = {r for r, v in (spec.get("expected_status_by_role") or {}).items() if isinstance(v, int)}
    actor_match = _actor_match(tree, scope, roles)
    # Kapalıyken yalnızca alan kaydedilir: ayrıntı/sonuç metni değişmez (mevcut davranış korunur).
    if actor_match is False and actor_check_blocking:
        role_name = sorted(roles)[0]
        if role_name.lower() in _ANONYMOUS_ROLES:
            details.append("Referans rolü anonim, ancak test kimlik doğruluyor; istek başka bir aktör adına gidiyor.")
        else:
            details.append(f"Referans rolü {role_name} için testte kimlik doğrulama (force_authenticate/"
                           "force_login/login/credentials) bulunamadı; istek anonim gönderiliyor.")
        status_consistency = AlignmentStatus.MISMATCH

    return ReferenceAlignment(
        requirement_code=reference.get("requirement_code"),
        expected_method=method,
        endpoint_match=endpoint_match,
        method_match=method_match,
        status_consistency=status_consistency,
        details=details,
        actor_match=actor_match,
    )

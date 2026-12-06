"""Bağımsız referans gereksinim uyumu (AST sezgisel) — H6-04 / Issue #48.

Testin AST'inden HTTP metodu çağrısını, hedef endpoint string'ini ve asserted durum kodlarını çıkarır;
referans ``specification`` (endpoint / method / expected_status_by_role) ile karşılaştırır. Spesifikasyonda isteğe bağlı
``actor`` ({role, username, session_login}) varsa testin isteği o aktörle gönderdiği de denetlenir (PDQ-AI); bu bilgi
yalnızca ürünün senaryo başına kurduğu referansta bulunur. Yalnızca
AÇIK çelişkide ``MISMATCH``; kesin kurulamayan durumlar ``PARTIAL`` (otomatik başarılı sayılmaz).
Referans gereksinimi veya ground truth DEĞİŞTİRİLMEZ (salt-okunur girdi)."""
from __future__ import annotations

import ast

from .contracts import AlignmentStatus, ReferenceAlignment

_HTTP_CALLS = {"get", "post", "put", "patch", "delete"}


def _is_orm_or_value_call(func: ast.Attribute) -> bool:
    """``User.objects.get(...)``, ``qs.filter(...).get(...)``, ``response.json().get(...)`` HTTP isteği değildir."""
    target = func.value
    while isinstance(target, (ast.Attribute, ast.Call)):
        if isinstance(target, ast.Attribute) and target.attr == "objects":
            return True
        if isinstance(target, ast.Call):
            inner = target.func
            name = inner.attr if isinstance(inner, ast.Attribute) else getattr(inner, "id", "")
            if "client" not in name.lower():
                return True
            target = inner
        else:
            target = target.value
    return False


def _http_calls(tree: ast.AST) -> list[ast.Call]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr in _HTTP_CALLS and not _is_orm_or_value_call(n.func)]


def _called_http_methods(tree: ast.AST) -> set[str]:
    return {n.func.attr.upper() for n in _http_calls(tree)}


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


_AUTH_CALLS = {"force_authenticate", "force_login", "login", "credentials"}
_SEVERITY = {AlignmentStatus.CERTAIN: 0, AlignmentStatus.PARTIAL: 1, AlignmentStatus.MISMATCH: 2}


def _http_call_count(scope: ast.AST) -> int:
    return len(_http_calls(scope))


def _auth_calls(scope: ast.AST) -> list[tuple[str, ast.Call]]:
    """İstemci üzerinde kimlik kuran çağrılar (``force_authenticate(user=None)`` kimlik kurmaz, sayılmaz)."""
    found = []
    for n in ast.walk(scope):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _AUTH_CALLS:
            args = list(n.args) + [k.value for k in n.keywords]
            if n.func.attr == "force_authenticate" and args and all(
                    isinstance(a, ast.Constant) and a.value is None for a in args):
                continue
            found.append((n.func.attr, n))
    return found


def _literal_usernames(node: ast.AST) -> set[str]:
    """Düğüm içinde ``.get/.filter(username='x')`` / ``.get_by_natural_key('x')`` ile verilen sabit kullanıcı adları."""
    names: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            if n.func.attr in ("get", "filter"):
                for k in n.keywords:
                    if k.arg == "username" and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str):
                        names.add(k.value.value)
            elif n.func.attr == "get_by_natural_key" and n.args and isinstance(n.args[0], ast.Constant):
                names.add(str(n.args[0].value))
    return names


def _usernames(call: ast.Call, scope: ast.AST | None = None) -> set[str] | None:
    """Kimlik kuran çağrının kullandığı sabit kullanıcı adları; çözülemezse ``None``.

    Doğrudan sabit (``force_authenticate(user=User.objects.get(username='x'))``) ve aynı kapsamda yerel değişkene
    atanmış kullanıcı (``user = User.objects.get(username='x')`` → ``force_authenticate(user=user)``) çözülür.
    Değişken birden fazla kez atanmışsa tüm atamaların adları birleştirilir (yanlış kullanıcı yine çelişki verir)."""
    names = _literal_usernames(call)
    if scope is not None:
        args = list(call.args) + [k.value for k in call.keywords]
        for var in {a.id for a in args if isinstance(a, ast.Name)}:
            for n in ast.walk(scope):
                if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == var for t in n.targets):
                    names |= _literal_usernames(n.value)
                elif (isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id == var
                      and n.value is not None):
                    names |= _literal_usernames(n.value)
    return names or None


def _actor_judgment(scope: ast.AST, actor: dict) -> tuple[AlignmentStatus, list[str]]:
    """PDQ-AI aktör sözleşmesi: testin isteği referanstaki aktörle mi gönderdiği (statik).

    * anonim aktör: kimlik kuran çağrı varsa açık çelişki;
    * kimlikli aktör: kimlik kurulmuyorsa veya sabit olarak FARKLI kullanıcı kullanılıyorsa açık çelişki; kullanıcı
      adı statik çözülemiyorsa kesinleşmedi; DRF dışı (oturumlu) görünümde ``force_login`` zorunlu;
    * birden fazla HTTP isteği: assert'in hangi aktörün yanıtına ait olduğu statik kesinleşmez."""
    username = actor.get("username")
    if not username and actor.get("role") not in (None, "anonymous"):
        return AlignmentStatus.CERTAIN, []          # kimlikli rol ama kullanıcı adı bilinmiyor: sözleşme kurulamaz
    calls = _auth_calls(scope)
    details: list[str] = []
    if not username:
        if calls:
            return AlignmentStatus.MISMATCH, ["Aktör anonim ama test kimlik doğrulaması yapıyor."]
        status = AlignmentStatus.CERTAIN
    else:
        if not calls:
            return AlignmentStatus.MISMATCH, [f"Aktör '{username}' ama test kimlik doğrulaması yapmıyor (istek anonim gider)."]
        if actor.get("session_login") and not any(kind in ("force_login", "login") for kind, _ in calls):
            return AlignmentStatus.MISMATCH, ["DRF dışı (oturumlu) görünüm: force_authenticate kimlik kurmaz; force_login gerekir."]
        named = [_usernames(c, scope) for _, c in calls]
        if any(n and username not in n for n in named):
            return AlignmentStatus.MISMATCH, [f"Test referans aktörü '{username}' yerine farklı kullanıcı ile kimlik doğruluyor."]
        if any(n and username in n for n in named):
            status = AlignmentStatus.CERTAIN
        else:
            status = AlignmentStatus.PARTIAL
            details.append("Kimlik doğrulanan kullanıcı statik olarak çözülemedi.")
    if _http_call_count(scope) > 1:
        status = max(status, AlignmentStatus.PARTIAL, key=_SEVERITY.get)
        details.append("Testte birden fazla HTTP isteği var; doğrulanan yanıtın aktörü statik kesinleşmedi.")
    return status, details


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

    actor = spec.get("actor")
    if isinstance(actor, dict) and status_consistency is not AlignmentStatus.MISMATCH:
        actor_status, actor_details = _actor_judgment(scope, actor)
        details.extend(actor_details)
        status_consistency = max(status_consistency, actor_status, key=_SEVERITY.get)

    return ReferenceAlignment(
        requirement_code=reference.get("requirement_code"),
        expected_method=method,
        endpoint_match=endpoint_match,
        method_match=method_match,
        status_consistency=status_consistency,
        details=details,
    )

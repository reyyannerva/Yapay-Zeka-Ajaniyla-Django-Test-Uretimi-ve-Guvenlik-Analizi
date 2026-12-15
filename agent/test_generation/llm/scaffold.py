"""İskelet destekli üretim (``pytest_v5_scaffold``) için deterministik birleştirme.

v5 isteminde model, sabit bir test iskeletindeki ``<DOĞRULAMA>`` yer tutucusunu tek bir assert satırıyla
doldurur. Küçük modeller çoğu zaman iskeletin tamamı yerine **yalnızca** bu satırı döndürür (korpus koşusu
49653848406: kurs_api 13/24). Bu modül o durumda satırı iskelete yerleştirir.

Kabul koşulu dardır: model çıktısının modül gövdesi tam olarak **bir** ``assert`` ifadesidir ve bu ifade
``response.status_code == <tam sayı>`` (veya ters sırası) biçimindedir. Satır çalıştırılmaz; AST'den yeniden
yazılır. Diğer tüm çıktılar değiştirilmeden döner ve doğrulayıcıya gider. Yöntem zaten ``scaffold_assisted_llm``
olarak raporlanır; birleştirme uygulanıp uygulanmadığı çağrı kaydına yazılır.
"""
from __future__ import annotations

import ast
import textwrap

PLACEHOLDER = "<DOĞRULAMA>"


def _status_assert(node: ast.stmt) -> ast.Assert | None:
    if not isinstance(node, ast.Assert) or node.msg is not None:
        return None
    t = node.test
    if not (isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], ast.Eq)):
        return None
    sides = [t.left, t.comparators[0]]

    def is_status(n):
        return (isinstance(n, ast.Attribute) and n.attr == "status_code" and isinstance(n.value, ast.Name)
                and n.value.id == "response")

    def is_int(n):
        return isinstance(n, ast.Constant) and type(n.value) is int and 100 <= n.value <= 599

    if (is_status(sides[0]) and is_int(sides[1])) or (is_int(sides[0]) and is_status(sides[1])):
        return node
    return None


def assertion_only(code: str) -> int | None:
    """Çıktı yalnızca bir durum kodu assert'i ise beklenen durum kodunu döndürür; değilse ``None``."""
    try:
        tree = ast.parse(textwrap.dedent(code or "").strip())
    except SyntaxError:
        return None
    if len(tree.body) != 1:
        return None
    node = _status_assert(tree.body[0])
    if node is None:
        return None
    t = node.test
    const = t.comparators[0] if isinstance(t.comparators[0], ast.Constant) else t.left
    return const.value


def complete(code: str, scaffold: str) -> tuple[str, bool]:
    """``(kod, birleştirildi_mi)``. ``scaffold`` istemdeki iskelet (``<DOĞRULAMA>`` içerir)."""
    status = assertion_only(code)
    if status is None or PLACEHOLDER not in scaffold:
        return code, False
    return scaffold.replace(PLACEHOLDER, f"assert response.status_code == {status}"), True

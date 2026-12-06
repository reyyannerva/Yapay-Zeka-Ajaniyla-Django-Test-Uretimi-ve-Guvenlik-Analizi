"""PDQ-MUTATION — kontrollü fixture'lar için AST tabanlı mutasyon işleçleri.

Her işleç kaynakta bir AST düğümünü bulur ve **yalnızca o düğümün kaynak aralığını** değiştirir (geri kalan bayt bayt
korunur; ``ast.unparse`` kullanılmaz). Konumlar UTF-8 bayt ofsetidir (``col_offset`` bayt sayar; Türkçe karakterli
satırlarda karakter ofseti yanlış olurdu).

İşleçler güvenlik/doğrulama davranışını hedefler (test üreticisinin yakalaması beklenen hata sınıfları):

* ``PERM_DROP``        — ``permission_classes`` listesinden bir sınıf çıkarılır (BFLA/kimlik doğrulama kaybı).
* ``PERM_WEAKEN``      — izin sınıfı zayıflatılır: IsAdminUser → IsAuthenticated, IsAuthenticated → AllowAny.
* ``OBJ_PERM_TRUE``    — ``has_permission`` / ``has_object_permission`` içindeki bir ``return`` → ``return True`` (BOLA).
* ``CMP_NEGATE``       — karşılaştırma tersine çevrilir (== ↔ !=, in ↔ not in).
* ``BOUNDARY``         — sınır karşılaştırması kaydırılır (< ↔ <=, > ↔ >=).
* ``BOOLOP_SWAP``      — ``or`` ↔ ``and`` (sahip-veya-personel mantığı).
* ``STAFF_TRUE``       — ``.is_staff`` → ``True`` (ayrıcalık yükseltme).
* ``QUERYSET_UNSCOPE`` — ``.filter(...)`` → ``.all()`` (sahiplik süzgeci kaybı; veri sızıntısı).
* ``STATUS_CHANGE``    — ``status=status.HTTP_xxx`` → başka bir durum sabiti.
* ``VALIDATION_DROP``  — doğrulayıcıdaki ``raise ...ValidationError(...)`` → ``pass``.
* ``READ_ONLY_DROP``   — ``read_only_fields`` listesinden bir alan çıkarılır (toplu atama).
* ``DEFAULT_PERM``     — ayarlarda ``DEFAULT_PERMISSION_CLASSES`` IsAuthenticated → AllowAny.

Mutantların anlamsal eşdeğerliği burada iddia edilmez: hiçbir yöntemin öldüremediği mutantlar ``eşdeğer aday`` olarak
insan incelemesine bırakılır (``run.py``).
"""
from __future__ import annotations

import ast
import hashlib
from dataclasses import asdict, dataclass

WEAKER = {"IsAdminUser": "IsAuthenticated", "IsAuthenticated": "AllowAny"}
CMP_SWAP = {ast.Eq: "!=", ast.NotEq: "==", ast.In: "not in", ast.NotIn: "in"}
BOUND_SWAP = {ast.Lt: "<=", ast.LtE: "<", ast.Gt: ">=", ast.GtE: ">"}
STATUS_SWAP = {"HTTP_201_CREATED": "HTTP_200_OK", "HTTP_200_OK": "HTTP_201_CREATED",
               "HTTP_400_BAD_REQUEST": "HTTP_200_OK", "HTTP_204_NO_CONTENT": "HTTP_200_OK",
               "HTTP_403_FORBIDDEN": "HTTP_200_OK", "HTTP_404_NOT_FOUND": "HTTP_200_OK"}
PERMISSION_METHODS = {"has_permission", "has_object_permission"}


@dataclass(frozen=True)
class Mutant:
    project: str
    file: str            # proje köküne göre göreli yol
    operator: str
    line: int
    original: str        # değiştirilen kaynak parçası
    replacement: str
    description: str

    @property
    def mutant_id(self) -> str:
        key = f"{self.project}|{self.file}|{self.operator}|{self.line}|{self.original}|{self.replacement}"
        return f"{self.project}:{self.operator}:{hashlib.sha256(key.encode()).hexdigest()[:10]}"

    def as_dict(self) -> dict:
        return {"id": self.mutant_id, **asdict(self)}


class _Source:
    """Bayt ofsetli kaynak: düğüm aralığını değiştirir."""

    def __init__(self, text: str):
        self.text = text
        self.data = text.encode("utf-8")
        self.line_starts = [0]
        for i, b in enumerate(self.data):
            if b == 0x0A:
                self.line_starts.append(i + 1)

    def span(self, node: ast.AST) -> tuple[int, int]:
        start = self.line_starts[node.lineno - 1] + node.col_offset
        end = self.line_starts[node.end_lineno - 1] + node.end_col_offset
        return start, end

    def segment(self, node: ast.AST) -> str:
        s, e = self.span(node)
        return self.data[s:e].decode("utf-8")

    def replace(self, node: ast.AST, new: str) -> str:
        s, e = self.span(node)
        return (self.data[:s] + new.encode("utf-8") + self.data[e:]).decode("utf-8")


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    return {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def _enclosing_function(node, parents) -> str | None:
    while node in parents:
        node = parents[node]
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return node.name
    return None


def _list_without(src: _Source, lst: ast.List, idx: int) -> str:
    items = [src.segment(e) for i, e in enumerate(lst.elts) if i != idx]
    return "[" + ", ".join(items) + "]"


def _is_permission_list(node: ast.AST, parents) -> bool:
    """``permission_classes = [...]`` (sınıf gövdesi) veya ``@action(permission_classes=[...])`` listesi mi?"""
    parent = parents.get(node)
    if isinstance(parent, ast.Assign):
        return any(isinstance(t, ast.Name) and t.id == "permission_classes" for t in parent.targets)
    if isinstance(parent, ast.keyword):
        return parent.arg == "permission_classes"
    return False


def _name(node) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Call):
        return _name(node.func)
    return None


def mutants_for_source(project: str, rel: str, text: str) -> list[tuple[Mutant, str]]:
    """Bir kaynak dosyanın tüm aday mutantları: ``(Mutant, mutasyonlu_kaynak)``."""
    src = _Source(text)
    tree = ast.parse(text)
    parents = _parents(tree)
    out: list[tuple[Mutant, str]] = []
    imported = {a.asname or a.name for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}

    def add(op: str, node: ast.AST, new: str, desc: str, needs: str | None = None) -> None:
        original = src.segment(node)
        if original == new:
            return
        mutated = src.replace(node, new)
        if needs and needs not in imported:
            # Zayıflatılmış sınıf modülde içe aktarılmamışsa mutant yüklenemezdi (NameError): içe aktarım eklenir.
            mutated = f"from rest_framework.permissions import {needs}\n" + mutated
        try:
            ast.parse(mutated)
        except SyntaxError:  # geçersiz mutant üretilmez (envantere girmez)
            return
        out.append((Mutant(project, rel, op, node.lineno, original, new, desc), mutated))

    for node in ast.walk(tree):
        # İzin listeleri
        if isinstance(node, ast.List) and _is_permission_list(node, parents):
            for i, elt in enumerate(node.elts):
                add("PERM_DROP", node, _list_without(src, node, i), f"izin listesinden {_name(elt)} çıkarıldı")
        # İzin sınıfı zayıflatma (liste öğesi ya da get_permissions içindeki çağrı)
        if isinstance(node, (ast.Name, ast.Call)) and _name(node) in WEAKER:
            parent = parents.get(node)
            in_perm_list = isinstance(parent, ast.List) and _is_permission_list(parent, parents)
            in_get_perms = isinstance(node, ast.Call) and _enclosing_function(node, parents) == "get_permissions"
            if (isinstance(node, ast.Name) and in_perm_list) or in_get_perms:
                old = _name(node)
                new = src.segment(node).replace(old, WEAKER[old], 1)
                add("PERM_WEAKEN", node, new, f"{old} → {WEAKER[old]}", needs=WEAKER[old])
        # Nesne/istek izni → her zaman True
        if isinstance(node, ast.Return) and node.value is not None and \
                _enclosing_function(node, parents) in PERMISSION_METHODS and \
                not (isinstance(node.value, ast.Constant) and node.value.value is True):
            add("OBJ_PERM_TRUE", node, "return True", f"{_enclosing_function(node, parents)} her zaman True")
        # Karşılaştırmalar
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op = type(node.ops[0])
            left, right = src.segment(node.left), src.segment(node.comparators[0])
            if op in CMP_SWAP:
                add("CMP_NEGATE", node, f"{left} {CMP_SWAP[op]} {right}", f"karşılaştırma tersine: {CMP_SWAP[op]}")
            if op in BOUND_SWAP:
                add("BOUNDARY", node, f"{left} {BOUND_SWAP[op]} {right}", f"sınır kaydırıldı: {BOUND_SWAP[op]}")
        if isinstance(node, ast.Compare) and len(node.ops) == 2 and all(type(o) in BOUND_SWAP for o in node.ops):
            # zincir: 1 <= x <= 200 → her iki sınır ayrı mutant
            parts = [src.segment(node.left), *[src.segment(c) for c in node.comparators]]
            syms = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
            for k in range(2):
                ops = [syms[type(o)] for o in node.ops]
                ops[k] = BOUND_SWAP[type(node.ops[k])]
                add("BOUNDARY", node, f"{parts[0]} {ops[0]} {parts[1]} {ops[1]} {parts[2]}",
                    f"zincirli sınır {k + 1} kaydırıldı")
        if isinstance(node, ast.BoolOp) and len(node.values) == 2:
            new_op = "and" if isinstance(node.op, ast.Or) else "or"
            add("BOOLOP_SWAP", node, f"{src.segment(node.values[0])} {new_op} {src.segment(node.values[1])}",
                f"mantık işleci → {new_op}")
        if isinstance(node, ast.Attribute) and node.attr == "is_staff" and isinstance(node.ctx, ast.Load):
            add("STAFF_TRUE", node, "True", "is_staff → True")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "filter" \
                and any(k.arg and k.arg.split("__")[0] in {"sahip", "ogrenci", "owner", "user"} for k in node.keywords):
            add("QUERYSET_UNSCOPE", node, f"{src.segment(node.func.value)}.all()", "sahiplik süzgeci kaldırıldı")
        if isinstance(node, ast.keyword) and node.arg == "status" and isinstance(node.value, ast.Attribute) \
                and node.value.attr in STATUS_SWAP:
            new = src.segment(node.value).replace(node.value.attr, STATUS_SWAP[node.value.attr])
            add("STATUS_CHANGE", node.value, new, f"{node.value.attr} → {STATUS_SWAP[node.value.attr]}")
        if isinstance(node, ast.Raise) and node.exc is not None and _name(node.exc) == "ValidationError":
            add("VALIDATION_DROP", node, "pass", f"{_enclosing_function(node, parents)} doğrulaması kaldırıldı")
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "read_only_fields"
                                                for t in node.targets) and isinstance(node.value, ast.List):
            for i, elt in enumerate(node.value.elts):
                if isinstance(elt, ast.Constant) and elt.value != "id":
                    add("READ_ONLY_DROP", node.value, _list_without(src, node.value, i),
                        f"salt okunur alan kaldırıldı: {elt.value}")
        if isinstance(node, ast.Constant) and node.value == "rest_framework.permissions.IsAuthenticated":
            parent = parents.get(node)
            if isinstance(parent, ast.List):
                add("DEFAULT_PERM", node, '"rest_framework.permissions.AllowAny"',
                    "DEFAULT_PERMISSION_CLASSES → AllowAny")
    return out

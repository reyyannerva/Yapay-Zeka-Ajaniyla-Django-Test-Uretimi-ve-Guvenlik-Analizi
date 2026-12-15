"""Erişim ve girdi doğrulama odaklı AST mutasyon işleçleri (mutation_ops_v1).

Yalnızca GELİŞTİRME fixture'larının ``views.py``, ``permissions.py`` ve ``serializers.py`` modüllerine uygulanır.
Her mutant tek bir sözdizimsel değişikliktir; (dosya, işleç, konum sırası) ile deterministik tanımlanır. Mutant
üretimi üretilen testlere bakmaz; eşdeğerlik, testlerden bağımsız bir HTTP yoklamasıyla belirlenir (``probe.py``).

İşleçler:

* ``PERM_ALLOWANY``   — ``permission_classes = [...]`` (sınıf veya ``@action`` argümanı) → ``[AllowAny]``
* ``PERM_DROP``       — iki veya daha çok öğeli izin listesinden bir öğeyi çıkarır
* ``ADMIN_TO_AUTH``   — ``IsAdminUser`` → ``IsAuthenticated``
* ``AUTH_TO_ANY``     — ``IsAuthenticated`` → ``AllowAny``
* ``RETURN_TRUE``     — ``has_permission``/``has_object_permission`` içindeki bir ``return`` → ``return True``
* ``RETURN_FALSE``    — aynı konumda ``return False``
* ``BOOLOP_SWAP``     — ``and`` ↔ ``or``
* ``CMP_NEGATE``      — karşılaştırmanın tersi (``==``↔``!=``, ``in``↔``not in``, ``<``↔``>=``, ``<=``↔``>``)
* ``CMP_BOUNDARY``    — sınır kayması (``<``↔``<=``, ``>``↔``>=``)
* ``CONST_SHIFT``     — karşılaştırmadaki tam sayı sabiti +1
* ``QS_ALL``          — ``get_queryset`` içindeki ``.objects.filter(...)`` → ``.objects.all()``
* ``VALIDATOR_NOOP``  — ``validate_<alan>`` gövdesi → ``return <değer>``
* ``STATUS_TO_200``   — ``status.HTTP_xxx`` (200 dışı) → ``status.HTTP_200_OK``
* ``NOT_REMOVE``      — ``not x`` → ``x``
"""
from __future__ import annotations

import ast
import copy
from dataclasses import dataclass
from pathlib import Path

OPS_VERSION = "mutation_ops_v1"
TARGET_FILES = ("views.py", "permissions.py", "serializers.py")
PERM_METHODS = ("has_permission", "has_object_permission")
_NEGATE = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In,
           ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.LtE: ast.Gt, ast.Gt: ast.LtE, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
_BOUNDARY = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt}
_PERM_IMPORT = "from rest_framework.permissions import AllowAny, IsAuthenticated  # mutation\n"
_STATUS_IMPORT = "from rest_framework import status  # mutation\n"


@dataclass(frozen=True)
class Mutant:
    mutant_id: str
    file: str            # proje köküne göre göreli yol
    operator: str
    site: int            # aynı dosyada bu işlecin kaçıncı konumu
    line: int
    description: str
    source: str          # mutasyonlu dosyanın tam içeriği

    def meta(self) -> dict:
        return {"mutant_id": self.mutant_id, "file": self.file, "operator": self.operator, "site": self.site,
                "line": self.line, "description": self.description}


class _Op(ast.NodeTransformer):
    """Ziyaret sırasında eşleşen konumları sayar; yalnızca ``target`` sıradaki konumu değiştirir."""

    name = ""
    needs_perm_import = False
    needs_status_import = False

    def __init__(self, target: int | None):
        self.target = target
        self.count = 0
        self.line = 0
        self.description = ""
        self._func: list[str] = []

    def _hit(self, node, description: str) -> bool:
        idx = self.count
        self.count += 1
        if idx == self.target:
            self.line = getattr(node, "lineno", 0)
            self.description = description
            return True
        return False

    def visit_FunctionDef(self, node):
        self._func.append(node.name)
        try:
            return self.generic_visit(node)
        finally:
            self._func.pop()

    @property
    def func(self) -> str:
        return self._func[-1] if self._func else ""


def _perm_list(node) -> ast.List | None:
    return node if isinstance(node, ast.List) else None


class PermAllowAny(_Op):
    name, needs_perm_import = "PERM_ALLOWANY", True

    def _mutate(self, value):
        lst = _perm_list(value)
        if lst is None or (len(lst.elts) == 1 and isinstance(lst.elts[0], ast.Name) and lst.elts[0].id == "AllowAny"):
            return value
        if self._hit(value, f"izin listesi [{', '.join(ast.unparse(e) for e in lst.elts)}] → [AllowAny]"):
            return ast.List(elts=[ast.Name("AllowAny", ast.Load())], ctx=ast.Load())
        return value

    def visit_Assign(self, node):
        if any(isinstance(t, ast.Name) and t.id == "permission_classes" for t in node.targets):
            node.value = self._mutate(node.value)
        return self.generic_visit(node)

    def visit_keyword(self, node):
        if node.arg == "permission_classes":
            node.value = self._mutate(node.value)
        return self.generic_visit(node)


class PermDrop(_Op):
    name = "PERM_DROP"

    def _mutate(self, value):
        lst = _perm_list(value)
        if lst is None or len(lst.elts) < 2:
            return value
        for i, elt in enumerate(list(lst.elts)):
            if self._hit(value, f"izin listesinden {ast.unparse(elt)} çıkarıldı"):
                lst.elts = [e for j, e in enumerate(lst.elts) if j != i]
                break
        return value

    def visit_Assign(self, node):
        if any(isinstance(t, ast.Name) and t.id == "permission_classes" for t in node.targets):
            node.value = self._mutate(node.value)
        return self.generic_visit(node)

    def visit_keyword(self, node):
        if node.arg == "permission_classes":
            node.value = self._mutate(node.value)
        return self.generic_visit(node)


class _NameSwap(_Op):
    old = new = ""
    needs_perm_import = True

    def visit_Name(self, node):
        if node.id == self.old and isinstance(node.ctx, ast.Load) and self._hit(node, f"{self.old} → {self.new}"):
            return ast.copy_location(ast.Name(self.new, ast.Load()), node)
        return node


class AdminToAuth(_NameSwap):
    name, old, new = "ADMIN_TO_AUTH", "IsAdminUser", "IsAuthenticated"


class AuthToAny(_NameSwap):
    name, old, new = "AUTH_TO_ANY", "IsAuthenticated", "AllowAny"


class _ReturnConst(_Op):
    value = True

    def visit_Return(self, node):
        if self.func in PERM_METHODS and node.value is not None and not (
                isinstance(node.value, ast.Constant) and node.value.value is self.value):
            if self._hit(node, f"{self.func}: return {ast.unparse(node.value)} → return {self.value}"):
                return ast.copy_location(ast.Return(ast.Constant(self.value)), node)
        return node


class ReturnTrue(_ReturnConst):
    name, value = "RETURN_TRUE", True


class ReturnFalse(_ReturnConst):
    name, value = "RETURN_FALSE", False


class BoolOpSwap(_Op):
    name = "BOOLOP_SWAP"

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        new = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        if self._hit(node, f"{ast.unparse(node)}: {type(node.op).__name__} → {type(new).__name__}"):
            node.op = new
        return node


class _CmpSwap(_Op):
    table: dict = {}

    def visit_Compare(self, node):
        self.generic_visit(node)
        if len(node.ops) == 1 and type(node.ops[0]) in self.table:
            before = ast.unparse(node)
            new = self.table[type(node.ops[0])]()
            if self._hit(node, f"{before} → {ast.unparse(ast.Compare(node.left, [new], node.comparators))}"):
                node.ops = [new]
        elif len(node.ops) > 1:  # zincirli karşılaştırma: her işleç ayrı konum
            for i, op in enumerate(list(node.ops)):
                if type(op) in self.table:
                    new_ops = [self.table[type(o)]() if j == i else o for j, o in enumerate(node.ops)]
                    after = ast.unparse(ast.Compare(node.left, new_ops, node.comparators))
                    if self._hit(node, f"{ast.unparse(node)} → {after}"):
                        node.ops = new_ops
        return node


class CmpNegate(_CmpSwap):
    name, table = "CMP_NEGATE", _NEGATE


class CmpBoundary(_CmpSwap):
    name, table = "CMP_BOUNDARY", _BOUNDARY


class ConstShift(_Op):
    name = "CONST_SHIFT"

    def visit_Compare(self, node):
        self.generic_visit(node)
        parts = [node.left, *node.comparators]
        for i, p in enumerate(parts):
            if isinstance(p, ast.Constant) and type(p.value) is int:
                if self._hit(node, f"{ast.unparse(node)}: {p.value} → {p.value + 1}"):
                    new = ast.copy_location(ast.Constant(p.value + 1), p)
                    if i == 0:
                        node.left = new
                    else:
                        node.comparators[i - 1] = new
        return node


class QsAll(_Op):
    name = "QS_ALL"

    def visit_Call(self, node):
        self.generic_visit(node)
        f = node.func
        if (self.func == "get_queryset" and isinstance(f, ast.Attribute) and f.attr == "filter"
                and isinstance(f.value, ast.Attribute) and f.value.attr == "objects"):
            if self._hit(node, f"{ast.unparse(node)} → {ast.unparse(f.value)}.all()"):
                return ast.copy_location(ast.Call(ast.Attribute(f.value, "all", ast.Load()), [], []), node)
        return node


class ValidatorNoop(_Op):
    name = "VALIDATOR_NOOP"

    def visit_FunctionDef(self, node):
        node = super().visit_FunctionDef(node)
        args = node.args.args
        if node.name.startswith("validate_") and len(args) >= 2:
            if self._hit(node, f"{node.name} doğrulaması kaldırıldı"):
                node.body = [ast.Return(ast.Name(args[1].arg, ast.Load()))]
        return node


class StatusTo200(_Op):
    name = "STATUS_TO_200"

    def visit_Attribute(self, node):
        if (isinstance(node.value, ast.Name) and node.value.id == "status" and node.attr.startswith("HTTP_")
                and node.attr != "HTTP_200_OK"):
            if self._hit(node, f"status.{node.attr} → status.HTTP_200_OK"):
                return ast.copy_location(ast.Attribute(node.value, "HTTP_200_OK", ast.Load()), node)
        return node


class NotRemove(_Op):
    name = "NOT_REMOVE"

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not) and self._hit(node, f"{ast.unparse(node)} → {ast.unparse(node.operand)}"):
            return node.operand
        return node


OPERATORS: tuple[type[_Op], ...] = (PermAllowAny, PermDrop, AdminToAuth, AuthToAny, ReturnTrue, ReturnFalse,
                                    BoolOpSwap, CmpNegate, CmpBoundary, ConstShift, QsAll, ValidatorNoop,
                                    StatusTo200, NotRemove)


def _with_imports(code: str, op: _Op) -> str:
    """Gerekli içe aktarmaları en başa ekler (``from __future__`` satırlarından sonra)."""
    extra = (_PERM_IMPORT if op.needs_perm_import else "") + (_STATUS_IMPORT if op.needs_status_import else "")
    if not extra:
        return code
    lines = code.splitlines(keepends=True)
    at = 0
    for i, line in enumerate(lines):
        if line.startswith("from __future__"):
            at = i + 1
    return "".join(lines[:at]) + extra + "".join(lines[at:])


def target_files(project_dir: Path) -> list[Path]:
    return sorted(p for p in project_dir.rglob("*.py")
                  if p.name in TARGET_FILES and "migrations" not in p.parts and "__pycache__" not in p.parts)


def mutants_for_file(project_dir: Path, path: Path, prefix: str) -> list[Mutant]:
    rel = path.relative_to(project_dir).as_posix()
    original = path.read_text(encoding="utf-8")
    tree = ast.parse(original)
    out: list[Mutant] = []
    for op_cls in OPERATORS:
        probe = op_cls(target=None)
        probe.visit(copy.deepcopy(tree))
        for site in range(probe.count):
            op = op_cls(target=site)
            mutated = ast.fix_missing_locations(op.visit(copy.deepcopy(tree)))
            code = _with_imports(ast.unparse(mutated) + "\n", op)
            compile(code, rel, "exec")  # mutant sözdizimsel olarak geçerli olmalı
            mid = f"{prefix}:{rel}:{op_cls.name}:{site}"
            out.append(Mutant(mid, rel, op_cls.name, site, op.line, op.description, code))
    return out


def generate(project_dir: Path, prefix: str) -> tuple[list[Mutant], list[dict]]:
    """Projedeki hedef dosyaların mutantları (deterministik sıra) ve ayıklanan birebir kopyalar.

    Aynı dosyada aynı mutasyonlu kaynağı üreten ikinci mutant (ör. tek öğeli ``[IsAuthenticated]`` için
    ``PERM_ALLOWANY`` ve ``AUTH_TO_ANY``) kopya sayılır ve ilk mutantın kimliğiyle kaydedilir."""
    kept: list[Mutant] = []
    duplicates: list[dict] = []
    seen: dict[tuple[str, str], str] = {}
    for f in target_files(project_dir):
        for m in mutants_for_file(project_dir, f, prefix):
            key = (m.file, m.source)
            if key in seen:
                duplicates.append({**m.meta(), "duplicate_of": seen[key]})
                continue
            seen[key] = m.mutant_id
            kept.append(m)
    return kept, duplicates

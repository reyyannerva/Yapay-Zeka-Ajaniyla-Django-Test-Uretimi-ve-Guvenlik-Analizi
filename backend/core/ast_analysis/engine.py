"""Django/DRF statik AST analiz motoru — H6-07 / Issue #76.

Yalnızca ``ast.parse`` kullanılır: hedef kod import edilmez, çalıştırılmaz, ``eval``/``exec`` yoktur.
Çıktıdaki her bilgi bir **kanıt düzeyi** taşır:

* ``observed``      — kaynak kodda literal olarak görülen değer (ör. ``permission_classes = [IsAuthenticated]``)
* ``framework_rule`` — bilinen Django/DRF davranışından türetilen (ör. ``ListCreateAPIView`` → GET+POST)
* ``inferred``      — gözlenen kanıttan çıkarım (ör. ``request.method == "POST"`` dalı)
* ``unknown``       — statik olarak belirlenemedi (dinamik yapı, özel izin sınıfı, çözümlenemeyen import)

Sayısal güven puanı üretilmez (geçerli bir ölçüm yöntemi yoktur).
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from .source import AstLimits, SourceTree

ANALYZER_VERSION = "1.0.0"
REPORT_SCHEMA_VERSION = "1.0.0"
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
SAFE = {"GET", "HEAD", "OPTIONS"}

# --- Bilinen çerçeve davranışları (framework_rule) ---------------------------------------------------
_VIEWSET_BASES = {"ViewSet", "GenericViewSet", "ModelViewSet", "ReadOnlyModelViewSet", "ViewSetMixin"}
_DRF_GENERIC = {
    "GenericAPIView": (), "ListAPIView": ("GET",), "CreateAPIView": ("POST",), "RetrieveAPIView": ("GET",),
    "UpdateAPIView": ("PUT", "PATCH"), "DestroyAPIView": ("DELETE",), "ListCreateAPIView": ("GET", "POST"),
    "RetrieveUpdateAPIView": ("GET", "PUT", "PATCH"), "RetrieveDestroyAPIView": ("GET", "DELETE"),
    "RetrieveUpdateDestroyAPIView": ("GET", "PUT", "PATCH", "DELETE"),
}
_DJANGO_CBV = {
    "View": (), "TemplateView": ("GET",), "ListView": ("GET",), "DetailView": ("GET",),
    "RedirectView": METHODS, "FormView": ("GET", "POST"), "CreateView": ("GET", "POST"),
    "UpdateView": ("GET", "POST"), "DeleteView": ("GET", "POST", "DELETE"),
    "ArchiveIndexView": ("GET",), "YearArchiveView": ("GET",), "MonthArchiveView": ("GET",),
    "DayArchiveView": ("GET",), "DateDetailView": ("GET",), "LoginView": ("GET", "POST"),
    "LogoutView": ("POST",),
}
_MIXIN_ACTIONS = {
    "ListModelMixin": ("list",), "CreateModelMixin": ("create",), "RetrieveModelMixin": ("retrieve",),
    "UpdateModelMixin": ("update", "partial_update"), "DestroyModelMixin": ("destroy",),
}
_VIEWSET_DEFAULT_ACTIONS = {
    "ModelViewSet": ("list", "create", "retrieve", "update", "partial_update", "destroy"),
    "ReadOnlyModelViewSet": ("list", "retrieve"),
}
_ACTION_METHOD = {"list": "GET", "create": "POST", "retrieve": "GET", "update": "PUT",
                  "partial_update": "PATCH", "destroy": "DELETE"}
_COLLECTION_ACTIONS = {"list", "create"}
_DJANGO_AUTH_MIXINS = {"LoginRequiredMixin": "login", "PermissionRequiredMixin": "permission",
                       "UserPassesTestMixin": "test"}
#: İzin sınıfı → (kimlik doğrulama gerekir mi: güvenli metotlar, güvensiz metotlar), personel şartı.
_KNOWN_PERMISSIONS = {
    "AllowAny": (False, False, False), "IsAuthenticated": (True, True, False),
    "IsAdminUser": (True, True, True), "IsAuthenticatedOrReadOnly": (False, True, False),
    "DjangoModelPermissions": (True, True, False), "DjangoModelPermissionsOrAnonReadOnly": (False, True, False),
    "DjangoObjectPermissions": (True, True, False),
}
_DRF_DEFAULT_AUTH = ["SessionAuthentication", "BasicAuthentication"]
_HTTP_HANDLERS = {"get": "GET", "post": "POST", "put": "PUT", "patch": "PATCH", "delete": "DELETE"}
_METHOD_DECORATORS = {"require_GET": ("GET",), "require_POST": ("POST",), "require_safe": ("GET",)}
_ROUTE_CONVERTERS = {"int": "int", "str": "str", "slug": "slug", "uuid": "uuid", "path": "str"}
_SECRETISH = re.compile(r"(SECRET|PASSWORD|TOKEN|API_KEY|PRIVATE|CREDENTIAL)", re.I)


def _short(dotted: str | None) -> str:
    return (dotted or "").rsplit(".", 1)[-1]


def _is_framework(dotted: str | None) -> bool:
    return bool(dotted) and dotted.split(".")[0] in ("rest_framework", "django")


@dataclass
class Issue:
    code: str
    severity: str  # error | warning | info
    message: str
    file: str | None = None
    line: int | None = None

    def as_dict(self) -> dict:
        return {"code": self.code, "severity": self.severity, "message": self.message,
                "file": self.file, "line": self.line}


@dataclass
class Module:
    name: str
    path: str
    tree: ast.Module
    is_package: bool
    imports: dict[str, tuple[str, str | None]] = field(default_factory=dict)  # alias → (modül, ad|None)
    star_imports: list[str] = field(default_factory=list)
    defs: dict[str, ast.AST] = field(default_factory=dict)
    assigns: dict[str, ast.expr] = field(default_factory=dict)


@dataclass
class Ref:
    """Çözümlenmiş ad: proje içi tanım (``node``), proje modülü veya dış (çerçeve/3. parti) dotted ad."""
    kind: str               # class | function | module | value | external | unresolved
    dotted: str
    module: Module | None = None
    node: ast.AST | None = None


class Analyzer:
    def __init__(self, source: SourceTree, limits: AstLimits | None = None):
        self.source = source
        self.limits = limits or AstLimits()
        self.issues: list[Issue] = []
        self.modules: dict[str, Module] = {}
        self.root = ""
        self.parsed = 0
        self._class_cache: dict[str, dict] = {}

    # ------------------------------------------------------------------ modül indeksi
    def issue(self, code, severity, message, file=None, line=None):
        self.issues.append(Issue(code, severity, message, file, line))

    def _detect_root(self) -> str:
        manages = sorted((p for p in self.source.python if p.split("/")[-1] == "manage.py"),
                         key=lambda p: (p.count("/"), p))
        if manages:
            shallow = [p for p in manages if p.count("/") == manages[0].count("/")]
            if len(shallow) > 1:
                self.issue("MULTIPLE_PROJECT_ROOTS", "warning",
                           f"{len(shallow)} adet manage.py aynı derinlikte; ilki kullanıldı.", shallow[1])
            return manages[0].rsplit("/", 1)[0] if "/" in manages[0] else ""
        tops = {p.split("/")[0] for p in self.source.python if "/" in p}
        if len(tops) == 1 and all("/" in p for p in self.source.python):
            top = tops.pop()
            # Tek üst klasör bir Python paketi ise (``__init__.py``) proje kökü değil, paketin kendisidir.
            return "" if f"{top}/__init__.py" in self.source.python else top
        return ""

    def build_index(self) -> None:
        self.root = self._detect_root()
        prefix = f"{self.root}/" if self.root else ""
        for path in sorted(self.source.python):
            if not path.startswith(prefix):
                continue
            rel = path[len(prefix):]
            parts = rel[:-3].split("/")
            is_pkg = parts[-1] == "__init__"
            if is_pkg:
                parts = parts[:-1]
            if not parts or not all(p.isidentifier() for p in parts):
                continue
            try:
                tree = ast.parse(self.source.python[path], filename=path)
            except SyntaxError as exc:
                if "unicode error" in str(exc.msg) or "codec" in str(exc.msg):
                    self.issue("ENCODING_ERROR", "warning", "Dosya kodlaması çözümlenemedi; dosya atlandı.", path)
                    continue
                self.issue("PARSE_ERROR", "warning", f"Python sözdizimi hatası (satır {exc.lineno}); dosya atlandı.",
                           path, exc.lineno)
                continue
            except (UnicodeDecodeError, ValueError):
                self.issue("ENCODING_ERROR", "warning", "Dosya kodlaması çözümlenemedi; dosya atlandı.", path)
                continue
            except (RecursionError, MemoryError):
                self.issue("PARSE_LIMIT", "warning", "Dosya ayrıştırma kaynak sınırını aştı; atlandı.", path)
                continue
            self.parsed += 1
            mod = Module(".".join(parts), path, tree, is_pkg)
            self._index_module(mod)
            self.modules[mod.name] = mod

    def _index_module(self, mod: Module) -> None:
        pkg = mod.name if mod.is_package else mod.name.rpartition(".")[0]
        for node in mod.tree.body:
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.asname:
                        mod.imports[a.asname] = (a.name, None)
                    else:
                        top = a.name.split(".")[0]
                        mod.imports[top] = (top, None)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    anchor = pkg.split(".") if pkg else []
                    anchor = anchor[: len(anchor) - (node.level - 1)] if node.level > 1 else anchor
                    base = ".".join([*anchor, *([node.module] if node.module else [])])
                for a in node.names:
                    if a.name == "*":
                        mod.star_imports.append(base)
                    else:
                        mod.imports[a.asname or a.name] = (base, a.name)
            elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                mod.defs[node.name] = node
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        mod.assigns[t.id] = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
                mod.assigns[node.target.id] = node.value

    # ------------------------------------------------------------------ ad çözümleme
    def resolve_dotted(self, dotted: str, depth: int = 0) -> Ref:
        if depth > self.limits.max_resolve_depth:
            return Ref("unresolved", dotted)
        if dotted in self.modules:
            m = self.modules[dotted]
            return Ref("module", dotted, m)
        mod_name, _, attr = dotted.rpartition(".")
        if mod_name in self.modules:
            return self.resolve_name(self.modules[mod_name], attr, depth + 1)
        if mod_name and self._is_project_package(mod_name.split(".")[0]):
            return Ref("unresolved", dotted)
        return Ref("external", dotted)

    def _is_project_package(self, top: str) -> bool:
        return any(n == top or n.startswith(top + ".") for n in self.modules)

    def resolve_name(self, mod: Module, name: str, depth: int = 0) -> Ref:
        if depth > self.limits.max_resolve_depth:
            return Ref("unresolved", f"{mod.name}.{name}")
        if name in mod.defs:
            node = mod.defs[name]
            kind = "class" if isinstance(node, ast.ClassDef) else "function"
            return Ref(kind, f"{mod.name}.{name}", mod, node)
        if name in mod.imports:
            base, attr = mod.imports[name]
            return self.resolve_dotted(f"{base}.{attr}" if attr else base, depth + 1)
        if name in mod.assigns:
            return Ref("value", f"{mod.name}.{name}", mod, mod.assigns[name])
        for star in mod.star_imports:
            if star in self.modules:
                ref = self.resolve_name(self.modules[star], name, depth + 1)
                if ref.kind != "unresolved":
                    return ref
        if mod.is_package and f"{mod.name}.{name}" in self.modules:
            return Ref("module", f"{mod.name}.{name}", self.modules[f"{mod.name}.{name}"])
        return Ref("unresolved", f"{mod.name}.{name}")

    def resolve_expr(self, mod: Module, expr: ast.expr, depth: int = 0) -> Ref:
        if isinstance(expr, ast.Name):
            return self.resolve_name(mod, expr.id, depth)
        if isinstance(expr, ast.Attribute):
            base = self.resolve_expr(mod, expr.value, depth + 1)
            if base.kind == "module":
                return self.resolve_name(base.module, expr.attr, depth + 1)
            if base.kind == "external":
                return Ref("external", f"{base.dotted}.{expr.attr}")
            return Ref("unresolved", f"{base.dotted}.{expr.attr}")
        return Ref("unresolved", ast.dump(expr)[:60])

    # ------------------------------------------------------------------ sınıf modeli
    def class_model(self, ref: Ref) -> dict:
        """Proje sınıfının MRO bilgisi: dış tabanlar, birleşik öznitelikler ve metotlar."""
        if ref.dotted in self._class_cache:
            return self._class_cache[ref.dotted]
        model = {"name": ref.node.name, "module": ref.module.name, "file": ref.module.path,
                 "line": ref.node.lineno, "external": set(), "unresolved": [], "attrs": {}, "methods": {},
                 "project_bases": []}
        self._class_cache[ref.dotted] = model  # döngüsel kalıtıma karşı önce yer tutucu
        own_attrs, own_methods = {}, {}
        for stmt in ref.node.body:
            if isinstance(stmt, ast.Assign):
                for t in stmt.targets:
                    if isinstance(t, ast.Name):
                        own_attrs[t.id] = (stmt.value, ref.module)
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value:
                own_attrs[stmt.target.id] = (stmt.value, ref.module)
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                own_methods[stmt.name] = (stmt, ref.module)
        attrs, methods = {}, {}
        for base_expr in reversed(ref.node.bases):  # soldaki taban önceliklidir (yaklaşık MRO)
            b = self.resolve_expr(ref.module, base_expr)
            if b.kind == "class":
                bm = self.class_model(b)
                model["external"] |= bm["external"]
                model["unresolved"] += bm["unresolved"]
                model["project_bases"].append(b.dotted)
                attrs.update(bm["attrs"])
                methods.update(bm["methods"])
            elif b.kind == "external":
                model["external"].add(b.dotted)
            else:
                model["unresolved"].append(b.dotted)
        attrs.update(own_attrs)
        methods.update(own_methods)
        model["attrs"], model["methods"] = attrs, methods
        return model

    # ------------------------------------------------------------------ literal yardımcıları
    @staticmethod
    def literal(expr):
        try:
            return ast.literal_eval(expr)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            return _UNKNOWN

    def class_list(self, mod: Module, expr) -> tuple[list[str] | None, str | None]:
        """``[A, B]`` / ``(A,)`` → dotted ad listesi; ``A | B`` gibi bileşik ifadeler metin olarak korunur."""
        if isinstance(expr, (ast.List, ast.Tuple)):
            names = []
            for e in expr.elts:
                if isinstance(e, ast.BinOp | ast.UnaryOp):
                    names.append(self._composite(mod, e))
                else:
                    r = self.resolve_expr(mod, e)
                    names.append(r.dotted if r.kind != "unresolved" else f"?{ast.unparse(e)}")
            return names, None
        return None, "DYNAMIC_VALUE"

    def _composite(self, mod, e) -> str:
        if isinstance(e, ast.BinOp):
            op = {ast.BitOr: "|", ast.BitAnd: "&"}.get(type(e.op), "?")
            return f"({self._composite(mod, e.left)} {op} {self._composite(mod, e.right)})"
        if isinstance(e, ast.UnaryOp):
            return f"~{self._composite(mod, e.operand)}"
        r = self.resolve_expr(mod, e)
        return r.dotted if r.kind != "unresolved" else f"?{ast.unparse(e)}"


class _Unknown:
    def __repr__(self):
        return "<unknown>"


_UNKNOWN = _Unknown()

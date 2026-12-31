"""URL/router, view, HTTP metodu ve erişim kontrolü çıkarımı — H6-07 / Issue #76.

Bkz. ``engine`` modül açıklaması (kanıt düzeyleri). Dinamik veya çözümlenemeyen yapılar tahmin edilmez;
``unresolved`` kaydı ve ``uncertainties`` kodlarıyla raporlanır.
"""
from __future__ import annotations

import ast
import re

from .engine import (_ACTION_METHOD, _COLLECTION_ACTIONS, _DJANGO_AUTH_MIXINS, _DJANGO_CBV, _DRF_DEFAULT_AUTH,
                     _DRF_GENERIC, _HTTP_HANDLERS, _KNOWN_PERMISSIONS, _METHOD_DECORATORS, _MIXIN_ACTIONS,
                     _ROUTE_CONVERTERS, _UNKNOWN, _VIEWSET_BASES, _VIEWSET_DEFAULT_ACTIONS, METHODS, SAFE,
                     Analyzer, Module, Ref, _is_framework, _short)

_ROUTE_PARAM_RX = re.compile(r"<(?:(?P<conv>[^>:]+):)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)>")
_REGEX_GROUP_RX = re.compile(r"\(\?P<(?P<name>[A-Za-z_][A-Za-z0-9_]*)>(?P<pat>[^()]*)\)")
_INT_PATTERNS = {r"\d+", "[0-9]+", r"[0-9]+", r"\d{1,}", r"[\d]+"}
_INT_QUANT_RX = re.compile(r"^(\\d|\[0-9\])\{\d+(,\d*)?\}$")
_SLUG_PATTERNS = {r"[-\w]+", r"[\w-]+", "[-a-zA-Z0-9_]+", "[a-zA-Z0-9_-]+"}
_FIELD_TYPES = {
    "CharField": "string", "TextField": "string", "SlugField": "string", "EmailField": "string",
    "URLField": "string", "BooleanField": "boolean", "IntegerField": "integer",
    "PositiveIntegerField": "integer", "SmallIntegerField": "integer", "BigIntegerField": "integer",
    "PositiveSmallIntegerField": "integer", "PositiveBigIntegerField": "integer",
}
_READ_ONLY_SERIALIZER_FIELDS = {"ReadOnlyField", "SerializerMethodField", "HiddenField",
                                "HyperlinkedIdentityField"}
_AUTO_FIELDS = {"AutoField", "BigAutoField", "SmallAutoField"}
_USER_MODEL_HINTS = ("AUTH_USER_MODEL", "get_user_model", "auth.User", "django.contrib.auth.models.User")


def _template_from_route(route: str, regex: bool, an: Analyzer, where) -> tuple[str, list[dict], bool]:
    """Bir URL parçasını ``{param}`` şablonuna çevirir. Dönüş: (şablon, parametreler, statik_mi)."""
    params: list[dict] = []
    if not regex:
        def conv(m):
            c = m.group("conv") or "str"
            if c not in _ROUTE_CONVERTERS:
                an.issue("CUSTOM_PATH_CONVERTER", "info", f"Özel path dönüştürücüsü '{c}': tür str kabul edildi.",
                         *where)
            params.append({"name": m.group("name"), "type": _ROUTE_CONVERTERS.get(c, "str"), "evidence": "observed"})
            return "{" + m.group("name") + "}"
        return _ROUTE_PARAM_RX.sub(conv, route), params, True
    body = route[1:] if route.startswith("^") else route
    body = body[:-1] if body.endswith("$") else body

    def group(m):
        pat = m.group("pat")
        typ = ("int" if pat in _INT_PATTERNS or _INT_QUANT_RX.match(pat) else "slug" if pat in _SLUG_PATTERNS
               else "str")
        params.append({"name": m.group("name"), "type": typ, "evidence": "inferred"})
        return "\0" + m.group("name") + "\1"
    body = _REGEX_GROUP_RX.sub(group, body)
    out, i, static = [], 0, True
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            if nxt in "./-_":
                out.append(nxt)
            else:
                static = False
            i += 2
            continue
        if ch in ".^$*+?()[]{}|":
            static = False
        out.append(ch)
        i += 1
    template = "".join(out).replace("\0", "{").replace("\1", "}")
    return template, params, static


class RouteExtractor:
    def __init__(self, an: Analyzer, settings: dict):
        self.an = an
        self.settings = settings
        self.endpoints: dict[str, dict] = {}
        self.unresolved: list[dict] = []

    # ------------------------------------------------------------------ URLconf yürüyüşü
    def run(self, root_module: str) -> None:
        mod = self.an.modules.get(root_module)
        if mod is None:
            self.an.issue("ROOT_URLCONF_NOT_FOUND", "error", f"Kök URL yapılandırması bulunamadı: {root_module}")
            return
        self.walk(mod, [], None, [root_module])

    def _unresolved(self, kind, reason, mod: Module | None, node, prefix=None):
        rec = {"kind": kind, "reason": reason, "file": mod.path if mod else None,
               "line": getattr(node, "lineno", None), "route_prefix": prefix}
        self.unresolved.append(rec)
        self.an.issue(kind, "warning", reason, rec["file"], rec["line"])

    def _pattern_items(self, mod: Module, expr, seen: set) -> list:
        """urlpatterns ifadesini öğe listesine açar (liste, +, değişken, router.urls, format_suffix_patterns)."""
        if isinstance(expr, (ast.List, ast.Tuple)):
            items = []
            for e in expr.elts:
                items.extend(self._pattern_items(mod, e.value, seen) if isinstance(e, ast.Starred) else [e])
            return items
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
            return self._pattern_items(mod, expr.left, seen) + self._pattern_items(mod, expr.right, seen)
        if isinstance(expr, ast.Attribute) and expr.attr == "urls":
            return [expr]
        if isinstance(expr, ast.Name):
            key = (mod.name, expr.id)
            if key in seen:
                return []
            seen.add(key)
            if expr.id in mod.assigns:
                return self._pattern_items(mod, mod.assigns[expr.id], seen)
            ref = self.an.resolve_name(mod, expr.id)
            if ref.kind == "value":
                return self._pattern_items(ref.module, ref.node, seen)
        if isinstance(expr, ast.Call) and _short(ast.unparse(expr.func)) == "format_suffix_patterns" and expr.args:
            self.an.issue("FORMAT_SUFFIX_PATTERNS", "info", "format_suffix_patterns ek biçim uçları raporlanmadı.",
                          mod.path, expr.lineno)
            return self._pattern_items(mod, expr.args[0], seen)
        return [("dynamic", expr)]

    def _urlpatterns(self, mod: Module) -> list:
        items, seen = [], set()
        found = False
        for node in mod.tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "urlpatterns"
                                                    for t in node.targets):
                found = True
                items = self._pattern_items(mod, node.value, seen)
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) \
                    and node.target.id == "urlpatterns":
                items += self._pattern_items(mod, node.value, seen)
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) \
                    and isinstance(node.value.func, ast.Attribute) \
                    and ast.unparse(node.value.func.value) == "urlpatterns":
                if node.value.func.attr == "append" and node.value.args:
                    items.append(node.value.args[0])
                elif node.value.func.attr == "extend" and node.value.args:
                    items += self._pattern_items(mod, node.value.args[0], seen)
            elif isinstance(node, (ast.For, ast.While, ast.If)) and "urlpatterns" in ast.unparse(node):
                self._unresolved("DYNAMIC_ROUTE", "urlpatterns koşullu/döngüsel olarak değiştiriliyor; "
                                 "bu kısım statik olarak çözümlenmedi.", mod, node)
        if not found:
            self.an.issue("URLPATTERNS_MISSING", "warning", "Modülde urlpatterns tanımı yok.", mod.path)
        return items

    def walk(self, mod: Module, prefix: list[tuple[str, bool]], namespace: str | None, stack: list[str]) -> None:
        if len(stack) > self.an.limits.max_include_depth:
            self._unresolved("INCLUDE_DEPTH_LIMIT", "include derinlik sınırı aşıldı.", mod, None)
            return
        for item in self._urlpatterns(mod):
            if isinstance(item, tuple):
                self._unresolved("DYNAMIC_ROUTE", f"Statik olarak çözümlenemeyen URL girdisi: "
                                 f"{ast.unparse(item[1])[:80]}", mod, item[1], self._join(prefix))
            elif isinstance(item, ast.Attribute) and item.attr == "urls":
                self._router(mod, item.value, prefix, namespace)
            elif isinstance(item, ast.Call):
                self._route_call(mod, item, prefix, namespace, stack)
            else:
                self._unresolved("DYNAMIC_ROUTE", f"Desteklenmeyen URL girdisi: {ast.unparse(item)[:80]}",
                                 mod, item, self._join(prefix))

    @staticmethod
    def _join(prefix):
        return "".join(p for p, _ in prefix)

    def _route_call(self, mod, call: ast.Call, prefix, namespace, stack):
        fn = self.an.resolve_expr(mod, call.func)
        kind = _short(fn.dotted)
        if not (_is_framework(fn.dotted) and kind in ("path", "re_path", "url")):
            self._unresolved("DYNAMIC_ROUTE", f"URL girdisi path()/re_path() değil: {ast.unparse(call.func)[:60]}",
                             mod, call, self._join(prefix))
            return
        kw = {k.arg: k.value for k in call.keywords if k.arg}
        route_expr = call.args[0] if call.args else kw.get("route", kw.get("regex"))
        view_expr = call.args[1] if len(call.args) > 1 else kw.get("view")
        name_expr = kw.get("name", call.args[3] if len(call.args) > 3 else None)
        route = Analyzer.literal(route_expr) if route_expr is not None else _UNKNOWN
        if not isinstance(route, str) or view_expr is None:
            self._unresolved("DYNAMIC_ROUTE", "Route deseni statik bir metin değil.", mod, call, self._join(prefix))
            return
        regex = kind in ("re_path", "url")
        new_prefix = [*prefix, (route, regex)]
        name = Analyzer.literal(name_expr) if name_expr is not None else None
        name = name if isinstance(name, str) else None
        where = {"file": mod.path, "line": call.lineno}

        view_mod = mod
        if isinstance(view_expr, (ast.Name, ast.Attribute)):  # ör. detail = VS.as_view({...}); path(..., detail)
            vref = self.an.resolve_expr(mod, view_expr)
            if vref.kind == "value" and isinstance(vref.node, ast.Call):
                view_expr, view_mod = vref.node, vref.module
        if isinstance(view_expr, ast.Call) and _short(self.an.resolve_expr(view_mod, view_expr.func).dotted) == "include":
            self._include(mod, view_expr, new_prefix, namespace, stack)
            return
        if isinstance(view_expr, ast.Call) and isinstance(view_expr.func, ast.Attribute) \
                and view_expr.func.attr == "as_view":
            ref = self.an.resolve_expr(view_mod, view_expr.func.value)
            if ref.kind != "class":
                self._unresolved("UNRESOLVED_VIEW", f"View sınıfı çözümlenemedi: {ref.dotted}", mod, call,
                                 self._join(new_prefix))
                return
            mapping = Analyzer.literal(view_expr.args[0]) if view_expr.args else None
            init_methods = next((Analyzer.literal(k.value) for k in view_expr.keywords
                                 if k.arg == "http_method_names"), None)
            self._class_route(ref, new_prefix, name, namespace, where, mapping, init_methods)
            return
        ref = self.an.resolve_expr(mod, view_expr)
        if ref.kind == "function":
            self._function_route(ref, new_prefix, name, namespace, where)
        elif ref.kind == "class":
            self._unresolved("UNRESOLVED_VIEW", "Sınıf view'ı as_view() olmadan bağlanmış.", mod, call,
                             self._join(new_prefix))
        else:
            self._unresolved("UNRESOLVED_VIEW", f"View çözümlenemedi ({'dış' if ref.kind == 'external' else 'eksik'}"
                             f" sembol): {ref.dotted[:80]}", mod, call, self._join(new_prefix))

    def _include(self, mod, call: ast.Call, prefix, namespace, stack):
        kw = {k.arg: k.value for k in call.keywords if k.arg}
        target = call.args[0] if call.args else kw.get("arg")
        ns = Analyzer.literal(kw["namespace"]) if "namespace" in kw else None
        app_name = None
        lit = Analyzer.literal(target) if target is not None else _UNKNOWN
        if isinstance(lit, tuple) and lit and isinstance(lit[0], str):
            lit, app_name = lit[0], (lit[1] if len(lit) > 1 else None)
        if isinstance(lit, str):
            sub = self.an.modules.get(lit)
            if sub is None:
                self._unresolved("INCLUDE_TARGET_NOT_FOUND", f"include edilen URL modülü bulunamadı: {lit}", mod,
                                 call, self._join(prefix))
                return
        elif isinstance(target, ast.Attribute) and target.attr == "urls":
            ref = self.an.resolve_expr(mod, target.value)
            if ref.kind == "external":
                self._unresolved("EXTERNAL_INCLUDE", f"Çerçeve/3. parti URL kümesi analiz edilmedi: {ref.dotted}",
                                 mod, call, self._join(prefix))
                return
            self._router(mod, target.value, prefix, ns or namespace)
            return
        elif isinstance(target, (ast.List, ast.Tuple)):
            for e in target.elts:
                if isinstance(e, ast.Call):
                    self._route_call(mod, e, prefix, ns or namespace, stack)
            return
        else:
            ref = self.an.resolve_expr(mod, target) if target is not None else Ref("unresolved", "?")
            if ref.kind == "module":
                sub = ref.module
            elif ref.kind == "value" and isinstance(ref.node, (ast.List, ast.Tuple)):
                for e in ref.node.elts:
                    if isinstance(e, ast.Call):
                        self._route_call(ref.module, e, prefix, ns or namespace, stack)
                return
            else:
                self._unresolved("UNRESOLVED_INCLUDE", "include hedefi statik olarak çözümlenemedi.", mod, call,
                                 self._join(prefix))
                return
        if sub.name in stack:
            self._unresolved("CIRCULAR_INCLUDE", f"Döngüsel include: {' → '.join([*stack, sub.name])}", mod, call,
                             self._join(prefix))
            return
        sub_app = Analyzer.literal(sub.assigns["app_name"]) if "app_name" in sub.assigns else None
        ns_final = ns if isinstance(ns, str) else (app_name or (sub_app if isinstance(sub_app, str) else None))
        full_ns = ":".join(x for x in (namespace, ns_final) if x) or None
        self.walk(sub, prefix, full_ns, [*stack, sub.name])

    # ------------------------------------------------------------------ router
    def _router(self, mod, router_expr, prefix, namespace):
        ref = self.an.resolve_expr(mod, router_expr)
        if ref.kind != "value" or not isinstance(ref.node, ast.Call):
            self._unresolved("UNRESOLVED_ROUTER", "Router nesnesi statik olarak çözümlenemedi.", mod, router_expr,
                             self._join(prefix))
            return
        rtype = _short(self.an.resolve_expr(ref.module, ref.node.func).dotted)
        if rtype not in ("DefaultRouter", "SimpleRouter"):
            self._unresolved("UNSUPPORTED_ROUTER", f"Desteklenmeyen router türü: {rtype}", mod, router_expr,
                             self._join(prefix))
            return
        trailing = True
        for k in ref.node.keywords:
            if k.arg == "trailing_slash":
                v = Analyzer.literal(k.value)
                trailing = bool(v) if v is not _UNKNOWN else True
        slash = "/" if trailing else ""
        var = ref.dotted.rsplit(".", 1)[-1]
        rmod = ref.module
        if rtype == "DefaultRouter":
            self._add_endpoint(path_parts=[*prefix, ("", False)], params=[], url_name=self._qualify(namespace, "api-root"),
                               view={"name": "APIRootView", "module": "rest_framework.routers", "type": "APIView",
                                     "kind": "drf_router_root", "file": rmod.path, "line": ref.node.lineno},
                               operations={"GET": self._op("list", "framework_rule", None, "framework_rule",
                                                           self._drf_policy(None, None, {}, rmod))},
                               resource=None, route={"file": rmod.path, "line": ref.node.lineno},
                               uncertainties=["FRAMEWORK_GENERATED_ROOT"])
        for node in rmod.tree.body:
            if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == "register"
                    and isinstance(node.value.func.value, ast.Name) and node.value.func.value.id == var):
                continue
            call = node.value
            kw = {k.arg: k.value for k in call.keywords if k.arg}
            reg_prefix = Analyzer.literal(call.args[0]) if call.args else Analyzer.literal(kw.get("prefix"))
            vs_expr = call.args[1] if len(call.args) > 1 else kw.get("viewset")
            basename = Analyzer.literal(call.args[2]) if len(call.args) > 2 else (
                Analyzer.literal(kw["basename"]) if "basename" in kw else None)
            if not isinstance(reg_prefix, str) or vs_expr is None:
                self._unresolved("DYNAMIC_ROUTE", "router.register öneki statik değil.", rmod, call, self._join(prefix))
                continue
            vref = self.an.resolve_expr(rmod, vs_expr)
            if vref.kind != "class":
                self._unresolved("UNRESOLVED_VIEW", f"ViewSet çözümlenemedi: {vref.dotted}", rmod, call,
                                 self._join(prefix))
                continue
            self._viewset_routes(vref, prefix, reg_prefix, slash, basename if isinstance(basename, str) else None,
                                 namespace, {"file": rmod.path, "line": call.lineno})

    @staticmethod
    def _qualify(namespace, name):
        if name is None:
            return None
        return f"{namespace}:{name}" if namespace else name

    def _viewset_routes(self, vref, prefix, reg_prefix, slash, basename, namespace, where):
        cm = self.an.class_model(vref)
        shorts = {_short(d) for d in cm["external"] if _is_framework(d)}
        if not shorts & _VIEWSET_BASES:
            self._unresolved("UNSUPPORTED_VIEW", f"router'a kaydedilen sınıf ViewSet değil: {cm['name']}",
                             vref.module, vref.node, self._join(prefix))
            return
        resource = self._resource(cm)
        if basename is None:
            if resource.get("queryset_model"):
                basename = resource["queryset_model"].split(".")[-1].lower()
            else:
                self.an.issue("ROUTER_BASENAME_UNKNOWN", "warning",
                              f"{cm['name']}: basename ve statik queryset yok; URL adı belirlenemedi.", **where)
        lookup = self._attr_literal(cm, "lookup_url_kwarg") or self._attr_literal(cm, "lookup_field") or "pk"
        regex = self._attr_literal(cm, "lookup_value_regex")
        ltype, l_ev = ("int", "observed") if regex in {r"\d+", "[0-9]+"} else self._pk_type(resource, lookup, regex)
        allowed = self._http_method_names(cm)
        actions = self._viewset_actions(cm)
        view = {"name": cm["name"], "module": cm["module"], "type": "ViewSet", "kind": "drf_viewset",
                "file": cm["file"], "line": cm["line"]}
        lookup_param = [{"name": lookup, "type": ltype, "evidence": l_ev}]
        for detail in (False, True):
            ops = {}
            for action, (evidence, handler) in sorted(actions.items()):
                if (action in _COLLECTION_ACTIONS) == detail:
                    continue
                method = _ACTION_METHOD[action]
                if allowed is not None and method not in allowed:
                    continue
                ops[method] = self._op(action, evidence, handler, evidence,
                                       self._drf_policy(cm, None, {}, vref.module))
            if ops:
                part = f"{reg_prefix}/{{{lookup}}}{slash}" if detail else f"{reg_prefix}{slash}"
                name = self._qualify(namespace, f"{basename}-{'detail' if detail else 'list'}") if basename else None
                self._add_endpoint([*prefix, (part, False)], lookup_param if detail else [], name, view, ops,
                                   resource, where, self._class_uncertainties(cm))
        for meth_name, (fn, fmod) in sorted(cm["methods"].items()):
            deco = next((d for d in fn.decorator_list if isinstance(d, ast.Call)
                         and _short(self.an.resolve_expr(fmod, d.func).dotted) == "action"), None)
            if deco is None:
                continue
            kw = {k.arg: k.value for k in deco.keywords if k.arg}
            detail = Analyzer.literal(kw["detail"]) if "detail" in kw else _UNKNOWN
            methods = Analyzer.literal(kw["methods"]) if "methods" in kw else ["get"]
            url_path = Analyzer.literal(kw["url_path"]) if "url_path" in kw else meth_name
            url_name = Analyzer.literal(kw["url_name"]) if "url_name" in kw else meth_name.replace("_", "-")
            if not isinstance(detail, bool) or not isinstance(methods, (list, tuple)) or not isinstance(url_path, str):
                self._unresolved("DYNAMIC_ACTION", f"@action '{meth_name}' parametreleri statik değil.", fmod, fn,
                                 self._join(prefix))
                continue
            overrides = {k: kw[k] for k in ("permission_classes", "authentication_classes") if k in kw}
            ops = {}
            for m in methods:
                m = str(m).upper()
                if m in METHODS and (allowed is None or m in allowed):
                    ops[m] = self._op("custom_action", "observed", {"name": meth_name, "file": fmod.path,
                                                                    "line": fn.lineno},
                                      "observed", self._drf_policy(cm, None, overrides, fmod))
            if not ops:
                continue
            part = (f"{reg_prefix}/{{{lookup}}}/{url_path}{slash}" if detail else f"{reg_prefix}/{url_path}{slash}")
            name = self._qualify(namespace, f"{basename}-{url_name}") if basename else None
            self._add_endpoint([*prefix, (part, False)], lookup_param if detail else [], name,
                               {**view, "action": meth_name}, ops, resource, {"file": fmod.path, "line": fn.lineno},
                               self._class_uncertainties(cm))

    def _pk_type(self, resource, lookup, regex) -> tuple[str, str]:
        """Router araması varsayılan olarak ``[^/.]+`` kabul eder (str). Arama alanı modelin otomatik birincil
        anahtarıysa (pk/id, özel primary_key yok) değer türü tamsayıdır → ``int`` (inferred)."""
        if regex is not None or resource.get("_model_ref") is None:
            return "str", "framework_rule"
        fields = self._model_fields(resource["_model_ref"])
        custom_pk = [(n, c) for n, c in fields.items()
                     if any(k.arg == "primary_key" and Analyzer.literal(k.value) is True for k in c.keywords)]
        if custom_pk:
            name, call = custom_pk[0]
            if lookup in ("pk", name):
                ftype = _short(ast.unparse(call.func))
                if ftype == "UUIDField":
                    return "uuid", "inferred"
                if ftype in _AUTO_FIELDS or _FIELD_TYPES.get(ftype) == "integer":
                    return "int", "inferred"
            return "str", "framework_rule"
        if lookup in ("pk", "id"):
            return "int", "inferred"
        return "str", "framework_rule"

    def _viewset_actions(self, cm) -> dict[str, tuple[str, dict | None]]:
        actions: dict[str, tuple[str, dict | None]] = {}
        for d in cm["external"]:
            if not _is_framework(d):
                continue
            for a in _VIEWSET_DEFAULT_ACTIONS.get(_short(d), ()) + _MIXIN_ACTIONS.get(_short(d), ()):
                actions.setdefault(a, ("framework_rule", None))
        for name, (fn, fmod) in cm["methods"].items():
            if name in _ACTION_METHOD:
                actions[name] = ("observed", {"name": name, "file": fmod.path, "line": fn.lineno})
        return actions

    # ------------------------------------------------------------------ sınıf ve fonksiyon view'ları
    def _attr_literal(self, cm, name):
        if name not in cm["attrs"]:
            return None
        v = Analyzer.literal(cm["attrs"][name][0])
        return v if isinstance(v, str) else None

    def _http_method_names(self, cm, init=None) -> set[str] | None:
        value = init
        if value is None and "http_method_names" in cm["attrs"]:
            value = Analyzer.literal(cm["attrs"]["http_method_names"][0])
        if isinstance(value, (list, tuple)):
            return {str(v).upper() for v in value}
        return None

    def _class_uncertainties(self, cm) -> list[str]:
        out = []
        if cm["unresolved"]:
            out.append("UNRESOLVED_BASE_CLASS")
        if "dispatch" in cm["methods"]:
            out.append("CUSTOM_DISPATCH")
        return out

    def _view_type(self, cm) -> tuple[str | None, str | None]:
        shorts = {_short(d) for d in cm["external"] if _is_framework(d)}
        if shorts & _VIEWSET_BASES:
            return "ViewSet", "drf_viewset"
        if shorts & set(_DRF_GENERIC):
            return "GenericAPIView", "drf_generic_view"
        if "APIView" in shorts:
            return "APIView", "drf_apiview"
        if shorts & set(_DJANGO_CBV):
            return "DjangoClassView", "django_class_view"
        return None, None

    def _class_route(self, ref, prefix, name, namespace, where, mapping, init_methods):
        cm = self.an.class_model(ref)
        vtype, vkind = self._view_type(cm)
        if vtype is None:
            self._unresolved("UNSUPPORTED_VIEW", f"Desteklenmeyen/çözümlenemeyen view tabanı: {cm['name']} "
                             f"({', '.join(sorted(cm['external'] | set(cm['unresolved'])))[:120]})",
                             ref.module, ref.node, self._join(prefix))
            return
        view = {"name": cm["name"], "module": cm["module"], "type": vtype, "kind": vkind,
                "file": cm["file"], "line": cm["line"]}
        allowed = self._http_method_names(cm, init_methods if isinstance(init_methods, (list, tuple)) else None)
        params = self._params(prefix, where)
        detail = bool(params)
        is_drf = vtype != "DjangoClassView"
        ops = {}
        if vtype == "ViewSet":
            if not isinstance(mapping, dict):
                self._unresolved("DYNAMIC_ACTION", "ViewSet.as_view() eylem eşlemesi statik değil.", ref.module,
                                 ref.node, self._join(prefix))
                return
            actions = self._viewset_actions(cm)
            for m, action in sorted(mapping.items()):
                m = str(m).upper()
                if m not in METHODS or (allowed is not None and m not in allowed):
                    continue
                if action in actions:
                    evidence, handler = actions[action]
                elif action in cm["methods"]:
                    fn, fmod = cm["methods"][action]
                    evidence, handler = "observed", {"name": action, "file": fmod.path, "line": fn.lineno}
                else:
                    self.an.issue("ACTION_NOT_FOUND", "warning", f"{cm['name']}.{action} bulunamadı; {m} atlandı.",
                                  **where)
                    continue
                ops[m] = self._op(action if action in _ACTION_METHOD else "custom_action", "observed", handler,
                                  evidence, self._drf_policy(cm, None, {}, ref.module))
        else:
            methods: dict[str, tuple[str, dict | None]] = {}
            for d in cm["external"]:
                if _is_framework(d):
                    for m in _DRF_GENERIC.get(_short(d), ()) + _DJANGO_CBV.get(_short(d), ()):
                        methods.setdefault(m, ("framework_rule", None))
            for hname, (fn, fmod) in cm["methods"].items():
                if hname in _HTTP_HANDLERS:
                    methods[_HTTP_HANDLERS[hname]] = ("observed", {"name": hname, "file": fmod.path,
                                                                   "line": fn.lineno})
            for m, (evidence, handler) in sorted(methods.items(), key=lambda kv: METHODS.index(kv[0])):
                if allowed is not None and m not in allowed:
                    continue
                action, a_ev = self._action_for(m, detail)
                policy = (self._drf_policy(cm, None, {}, ref.module) if is_drf
                          else self._django_policy(cm=cm))
                ops[m] = self._op(action, a_ev, handler, evidence, policy)
        # H10-07 / B1: düz Django sınıf view'ı da aynı kanıt kurallarıyla (queryset, get_object_or_404) çözümlenir.
        resource = self._resource(cm, params)
        self._add_endpoint(prefix, params, self._qualify(namespace, name), view, ops, resource, where,
                           self._class_uncertainties(cm))

    @staticmethod
    def _action_for(method: str, detail: bool) -> tuple[str, str]:
        if method == "GET":
            return ("retrieve" if detail else "list"), "inferred_from_http_method"
        if method == "POST":
            return ("custom_action" if detail else "create"), "inferred_from_http_method"
        return {"PUT": "update", "PATCH": "partial_update", "DELETE": "destroy"}[method], "inferred_from_http_method"

    def _function_route(self, ref, prefix, name, namespace, where):
        fn, fmod = ref.node, ref.module
        decos = {}
        for d in fn.decorator_list:
            target = d.func if isinstance(d, ast.Call) else d
            short = _short(self.an.resolve_expr(fmod, target).dotted)
            decos[short] = d
        params = self._params(prefix, where)
        uncertain: list[str] = []
        methods: dict[str, str] = {}
        if "api_view" in decos:
            d = decos["api_view"]
            val = Analyzer.literal(d.args[0]) if isinstance(d, ast.Call) and d.args else (
                ["GET"] if isinstance(d, ast.Call) or isinstance(d, (ast.Name, ast.Attribute)) else _UNKNOWN)
            ev = "observed" if isinstance(d, ast.Call) and d.args else "framework_rule"
            if isinstance(val, (list, tuple)):
                methods = {str(m).upper(): ev for m in val if str(m).upper() in METHODS}
            else:
                uncertain.append("DYNAMIC_HTTP_METHODS")
            view_type, kind = "APIView", "drf_function_view"
        else:
            view_type, kind = "DjangoFunctionView", "django_function_view"
            if "require_http_methods" in decos:
                d = decos["require_http_methods"]
                val = Analyzer.literal(d.args[0]) if isinstance(d, ast.Call) and d.args else _UNKNOWN
                if isinstance(val, (list, tuple)):
                    methods = {str(m).upper(): "observed" for m in val if str(m).upper() in METHODS}
                else:
                    uncertain.append("DYNAMIC_HTTP_METHODS")
            for dn, ms in _METHOD_DECORATORS.items():
                if dn in decos:
                    methods = {m: "framework_rule" for m in ms}
            if not methods and not uncertain:
                observed = self._request_method_checks(fn)
                if observed:
                    methods = {m: "inferred" for m in sorted(observed)}
                    uncertain.append("PLAIN_VIEW_ACCEPTS_ANY_METHOD")
                else:
                    # H7-05 (H703-D05): kısıtsız düz Django view'ı Django tarafından her metotla çağrılır; GET
                    # kesin olarak işlenir (çerçeve kuralı). Diğer metotlar sıralanmaz, belirsizlik raporlanır.
                    methods = {"GET": "framework_rule"}
                    uncertain.append("PLAIN_VIEW_ACCEPTS_ANY_METHOD")
        view = {"name": fn.name, "module": fmod.name, "type": view_type, "kind": kind, "file": fmod.path,
                "line": fn.lineno}
        ops = {}
        for m in METHODS:
            if m not in methods:
                continue
            action, a_ev = self._action_for(m, bool(params))
            policy = (self._drf_policy(None, (fmod, decos), {}, fmod) if view_type == "APIView"
                      else self._django_policy(decos=decos))
            ops[m] = self._op(action, a_ev, {"name": fn.name, "file": fmod.path, "line": fn.lineno},
                              methods[m], policy, csrf_exempt="csrf_exempt" in decos)
        # H10-07 / B1: fonksiyon view'ında da kaynak modeli handler gövdesindeki ``get_object_or_404`` kanıtından
        # çıkarılır (sınıf view'larıyla aynı kural; kanıt yoksa model ``None`` kalır ve sahiplik tahmin edilmez).
        resource = self._resource({"name": fn.name, "attrs": {}, "methods": {fn.name: (fn, fmod)}}, params)
        self._add_endpoint(prefix, params, self._qualify(namespace, name), view, ops, resource, where, uncertain)

    @staticmethod
    def _request_method_checks(fn) -> set[str]:
        arg = fn.args.args[0].arg if fn.args.args else "request"
        found: set[str] = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Compare) and ast.unparse(node.left) == f"{arg}.method":
                for comp in node.comparators:
                    val = Analyzer.literal(comp)
                    vals = val if isinstance(val, (list, tuple, set)) else [val]
                    found |= {str(v).upper() for v in vals if isinstance(v, str) and v.upper() in METHODS}
        return found

    def _params(self, prefix, where) -> list[dict]:
        params = []
        for route, regex in prefix:
            params += _template_from_route(route, regex, self.an, (where["file"], where["line"]))[1]
        return params

    # ------------------------------------------------------------------ erişim politikası
    def _op(self, action, action_evidence, handler, method_evidence, policy, csrf_exempt=False) -> dict:
        auth, perm, unc = policy
        return {"action": action, "action_evidence": action_evidence, "handler": handler,
                "method_evidence": method_evidence, "authentication": auth, "authorization": perm,
                "csrf_exempt": csrf_exempt, "uncertainties": sorted(set(unc))}

    def _drf_policy(self, cm, fn_decos, overrides: dict, mod: Module):
        """DRF önceliği: @action > dekoratör > sınıf özniteliği (MRO) > REST_FRAMEWORK > DRF varsayılanı."""
        rf = self.settings["rest_framework"]
        unc: list[str] = []

        def pick(attr):
            if attr in overrides:
                return overrides[attr], mod, "action"
            if fn_decos is not None:
                fmod, decos = fn_decos
                d = decos.get(attr)
                if isinstance(d, ast.Call) and d.args:
                    return d.args[0], fmod, "decorator"
                return None, None, None
            if cm is not None and attr in cm["attrs"]:
                expr, amod = cm["attrs"][attr]
                return expr, amod, "view_attribute"
            return None, None, None

        a_expr, a_mod, a_src = pick("authentication_classes")
        if a_expr is not None:
            names, err = self.an.class_list(a_mod, a_expr)
            auth_classes = [_short(n) for n in names] if names is not None else None
            if err:
                unc.append("DYNAMIC_AUTHENTICATION_CLASSES")
        elif rf["default_authentication_classes"] is not None:
            auth_classes, a_src = list(rf["default_authentication_classes"]), "settings"
        elif rf["source"] == "dynamic":
            auth_classes, a_src = None, "settings_dynamic"
            unc.append("DYNAMIC_SETTINGS")
        else:
            auth_classes, a_src = list(_DRF_DEFAULT_AUTH), "framework_default"

        p_expr, p_mod, p_src = pick("permission_classes")
        perm_exprs = None
        if p_expr is not None:
            names, err = self.an.class_list(p_mod, p_expr)
            perm_names = [_short(n.lstrip("?")) if not n.startswith(("(", "~"))
                          else re.sub(r"[\w.]+\.(\w+)", r"\1", n) for n in names] if names is not None else None
            perm_exprs = (p_mod, list(p_expr.elts)) if isinstance(p_expr, (ast.List, ast.Tuple)) else None
            if err:
                unc.append("DYNAMIC_PERMISSION_CLASSES")
        elif rf["default_permission_classes"] is not None:
            perm_names, p_src = list(rf["default_permission_classes"]), "settings"
        elif rf["source"] == "dynamic":
            perm_names, p_src = None, "settings_dynamic"
            unc.append("DYNAMIC_SETTINGS")
        else:
            perm_names, p_src = ["AllowAny"], "framework_default"

        if cm is not None:
            if "get_permissions" in cm["methods"] and "permission_classes" not in overrides:
                unc.append("DYNAMIC_PERMISSIONS")
            if "get_authenticators" in cm["methods"]:
                unc.append("DYNAMIC_AUTHENTICATORS")
            if "check_permissions" in cm["methods"] or "check_object_permissions" in cm["methods"]:
                unc.append("CUSTOM_PERMISSION_CHECK")
        evaluation = self._evaluate_permissions(perm_exprs, perm_names, mod)
        unc += evaluation["uncertainties"]
        dynamic = any(u in unc for u in ("DYNAMIC_PERMISSIONS", "DYNAMIC_PERMISSION_CLASSES", "DYNAMIC_SETTINGS"))
        auth = {"classes": auth_classes, "classes_source": a_src,
                "required_safe": None if dynamic else evaluation["safe"],
                "required_unsafe": None if dynamic else evaluation["unsafe"],
                "evidence": "unknown" if dynamic else evaluation["evidence"]}
        perm = {"permission_classes": perm_names, "source": p_src, "staff_only": None if dynamic else evaluation["staff"],
                "object_level": evaluation["object_level"], "django_permissions": [],
                "evidence": "unknown" if dynamic else evaluation["evidence"]}
        return auth, perm, unc

    def _perm_term(self, mod, expr):
        """Tek izin ifadesi → (güvenli metot, güvensiz metot kimlik şartı, personel, nesne düzeyi, belirsizlik)."""
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.BitOr, ast.BitAnd)):
            left, right = self._perm_term(mod, expr.left), self._perm_term(mod, expr.right)
            combine = _or if isinstance(expr.op, ast.BitOr) else _and
            return (combine(left[0], right[0]), combine(left[1], right[1]),
                    combine(left[2], right[2]), left[3] | right[3], left[4] + right[4])
        if isinstance(expr, ast.UnaryOp):
            return None, None, None, set(), ["NEGATED_PERMISSION"]
        ref = self.an.resolve_expr(mod, expr) if isinstance(expr, ast.expr) else self.an.resolve_dotted(expr)
        return self._perm_ref(ref)

    def _perm_ref(self, ref):
        short = _short(ref.dotted)
        if ref.kind == "external" and _is_framework(ref.dotted) and short in _KNOWN_PERMISSIONS:
            s, u, staff = _KNOWN_PERMISSIONS[short]
            return s, u, staff, ({"framework"} if short == "DjangoObjectPermissions" else set()), []
        if ref.kind == "class":
            cm = self.an.class_model(ref)
            known = [_short(d) for d in cm["external"] if _is_framework(d) and _short(d) in _KNOWN_PERMISSIONS]
            obj = {"custom_unverified"} if "has_object_permission" in cm["methods"] else set()
            if "has_permission" not in cm["methods"] and known:
                s, u, staff = _KNOWN_PERMISSIONS[known[0]]
                return s, u, staff, obj, (["CUSTOM_PERMISSION"] if obj else [])
            if "has_permission" not in cm["methods"] and not cm["unresolved"] \
                    and {_short(d) for d in cm["external"]} == {"BasePermission"}:
                # BasePermission.has_permission True döner (çerçeve kuralı); kontrol yalnızca nesne düzeyinde.
                return False, False, False, obj, (["CUSTOM_PERMISSION"] if obj else [])
            return None, None, None, obj, ["CUSTOM_PERMISSION"]
        return None, None, None, {"unknown"}, ["UNRESOLVED_PERMISSION"]

    def _evaluate_permissions(self, perm_exprs, perm_names, mod) -> dict:
        if perm_names is None:
            return {"safe": None, "unsafe": None, "staff": None, "object_level": "unknown", "evidence": "unknown",
                    "uncertainties": []}
        terms = ([self._perm_term(perm_exprs[0], e) for e in perm_exprs[1]] if perm_exprs
                 else [self._perm_ref(self.an.resolve_dotted(n) if "." in n else Ref("external",
                                                                                      f"rest_framework.permissions.{n}"))
                       for n in perm_names])
        if not terms:  # boş liste: DRF'te herkese açık (AllowAny eşdeğeri)
            return {"safe": False, "unsafe": False, "staff": False, "object_level": "none",
                    "evidence": "framework_rule", "uncertainties": []}
        safe = _all_and([t[0] for t in terms])
        unsafe = _all_and([t[1] for t in terms])
        staff = _all_and([t[2] for t in terms])
        objs = set().union(*(t[3] for t in terms))
        unc = [u for t in terms for u in t[4]]
        object_level = ("unknown" if "unknown" in objs else "custom_unverified" if "custom_unverified" in objs
                        else "framework" if "framework" in objs else "none")
        evidence = "framework_rule" if None not in (safe, unsafe) else "unknown"
        return {"safe": safe, "unsafe": unsafe, "staff": staff, "object_level": object_level,
                "evidence": evidence, "uncertainties": unc}

    def _django_policy(self, decos=None, cm=None):
        """Django (DRF olmayan) view: login_required/permission_required ve auth mixin'leri."""
        unc: list[str] = []
        required, perms, staff, source = None, [], None, None
        if decos:
            if "login_required" in decos:
                required, source = True, "django_decorator"
            if "permission_required" in decos:
                d = decos["permission_required"]
                val = Analyzer.literal(d.args[0]) if isinstance(d, ast.Call) and d.args else _UNKNOWN
                perms = [val] if isinstance(val, str) else list(val) if isinstance(val, (list, tuple)) else ["?"]
                required, source = True, "django_decorator"
            if "staff_member_required" in decos:
                required, staff, source = True, True, "django_decorator"
            if "user_passes_test" in decos:
                unc.append("CUSTOM_ACCESS_TEST")
                source = source or "django_decorator"
        if cm is not None:
            for d in cm["external"]:
                kind = _DJANGO_AUTH_MIXINS.get(_short(d)) if _is_framework(d) else None
                if kind == "login":
                    required, source = True, "django_mixin"
                elif kind == "permission":
                    required, source = True, "django_mixin"
                    v = self._attr_literal(cm, "permission_required")
                    perms = [v] if v else ["?"]
                elif kind == "test":
                    unc.append("CUSTOM_ACCESS_TEST")
                    source = source or "django_mixin"
        if source is None:
            unc.append("NO_STATIC_ACCESS_CONTROL")
        evidence = "observed" if required else "unknown"
        auth = {"classes": ["django_session"] if required else None, "classes_source": source or "none",
                "required_safe": required, "required_unsafe": required, "evidence": evidence}
        perm = {"permission_classes": None, "source": source or "none", "staff_only": staff,
                "object_level": "unknown" if "CUSTOM_ACCESS_TEST" in unc else "none" if source else "unknown",
                "django_permissions": perms, "evidence": evidence}
        return auth, perm, unc

    # ------------------------------------------------------------------ kaynak/istek modeli
    def _model_label(self, ref) -> str | None:
        if ref.kind != "class":
            return None
        mod = ref.module.name
        app = mod.rsplit(".models", 1)[0] if ".models" in f".{mod}" else mod.rpartition(".")[0]
        app = app.split(".")[-1] if app else mod.split(".")[0]
        return f"{app}.{ref.node.name}"

    def _model_from_expr(self, mod, expr):
        node = expr
        while isinstance(node, (ast.Call, ast.Attribute)):
            if isinstance(node, ast.Attribute) and node.attr == "objects":
                return self.an.resolve_expr(mod, node.value)
            node = node.func if isinstance(node, ast.Call) else node.value
        return None

    def _resource(self, cm, params=None) -> dict:
        res = {"model": None, "model_evidence": "unknown", "lookup_field": "pk", "owner_field": None,
               "owner_evidence": "unknown", "serializer": None, "writable_fields": {}, "queryset_model": None,
               "uncertainties": []}
        model_ref = None
        if "queryset" in cm["attrs"]:
            expr, amod = cm["attrs"]["queryset"]
            r = self._model_from_expr(amod, expr)
            if r is not None and r.kind == "class":
                model_ref, res["model_evidence"] = r, "observed"
                res["queryset_model"] = self._model_label(r)
        ser_ref = None
        if "serializer_class" in cm["attrs"]:
            expr, amod = cm["attrs"]["serializer_class"]
            ser_ref = self.an.resolve_expr(amod, expr)
            if ser_ref.kind == "class":
                res["serializer"] = f"{ser_ref.module.name}.{ser_ref.node.name}"
                meta_model = self._serializer_meta(ser_ref).get("model")
                if model_ref is None and meta_model is not None:
                    model_ref, res["model_evidence"] = meta_model, "observed"
            else:
                res["uncertainties"].append("SERIALIZER_UNRESOLVED")
        elif "get_serializer_class" in cm["methods"]:
            res["uncertainties"].append("DYNAMIC_SERIALIZER")
        lookup_attr = self._attr_literal(cm, "lookup_field")
        url_kwarg = self._attr_literal(cm, "lookup_url_kwarg")
        names = {p["name"] for p in (params or [])}
        lookups = self._lookups(cm, names)
        if model_ref is None:  # handler gövdesinde get_object_or_404(Model | Model.objects…, alan=param) kanıtı
            first = next((lk for lk in lookups if lk["kind"] == "get_object_or_404"), None)
            if first is not None:
                model_ref, res["model_evidence"] = first["model"], "inferred"
                # H10-07 / B2: ilişki yolu (``ust__alan``) üst kaynağı gösterir; nesnenin kendi arama alanı değildir.
                own = [(path, p) for path, p in first["bound"] if "__" not in path]
                if own:
                    lookup_attr = lookup_attr or own[0][0]
                    url_kwarg = url_kwarg or own[0][1]
        res["lookup_field"] = lookup_attr or "pk"
        # DRF varsayılanı: ``lookup_url_kwarg`` verilmezse ``lookup_field`` ile aynıdır.
        res["lookup_url_kwarg"] = url_kwarg or res["lookup_field"]
        res["_model_ref"] = model_ref
        if model_ref is not None:
            res["model"] = self._model_label(model_ref)
        else:
            res["uncertainties"].append("RESOURCE_MODEL_UNRESOLVED")
        for hook in ("perform_create", "perform_update"):  # serializer.save(alan=self.request.user)
            if hook in cm["methods"] and res["owner_field"] is None:
                fn, _ = cm["methods"][hook]
                for node in ast.walk(fn):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "save":
                        for k in node.keywords:
                            if k.arg and ast.unparse(k.value).endswith("request.user"):
                                res["owner_field"], res["owner_evidence"] = k.arg, "observed"
        if res["owner_field"] is None and model_ref is not None:
            owner = self._user_fk(model_ref)
            if owner is not None:
                res["owner_field"], res["owner_evidence"] = owner, "inferred"
        res["parent"] = self._parent(model_ref, lookups, res["lookup_url_kwarg"]) if model_ref is not None else None
        if ser_ref is not None and ser_ref.kind == "class":
            res["writable_fields"] = self._writable_fields(ser_ref, model_ref, res)
        return res

    def _user_fk(self, model_ref) -> str | None:
        """Modelin kullanıcıya bağlanan TEK ForeignKey/OneToOne alanı (birden çok veya hiç yoksa ``None``)."""
        user_fks = [n for n, call in self._model_fields(model_ref).items()
                    if _short(ast.unparse(call.func)) in ("ForeignKey", "OneToOneField") and call.args
                    and any(h in ast.unparse(call.args[0]) for h in _USER_MODEL_HINTS)]
        return user_fks[0] if len(user_fks) == 1 else None

    @staticmethod
    def _bound_param(node, names: set[str]) -> str | None:
        """Değer bir rota parametresine bağlı mı: ``param``, ``self.kwargs["param"]`` veya ``self.kwargs.get("param")``."""
        if isinstance(node, ast.Name):
            return node.id if node.id in names else None
        key = None
        if isinstance(node, ast.Subscript) and ast.unparse(node.value) in ("self.kwargs", "kwargs"):
            key = Analyzer.literal(node.slice)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" \
                and ast.unparse(node.func.value) in ("self.kwargs", "kwargs") and node.args:
            key = Analyzer.literal(node.args[0])
        return key if isinstance(key, str) and key in names else None

    def _class_of(self, mod, expr):
        """``Model`` veya ``Model.objects…`` ifadesinin model sınıfı (çözülemezse ``None``)."""
        r = self.an.resolve_expr(mod, expr)
        if r.kind != "class":
            r = self._model_from_expr(mod, expr)
        return r if r is not None and r.kind == "class" else None

    def _lookups(self, cm, names: set[str]) -> list[dict]:
        """Handler gövdelerindeki model aramaları (kaynak sırasıyla).

        * ``get_object_or_404(Model | Model.objects…, alan=param)``
        * ``Model.objects….get(…)`` / ``.filter(…)`` (yalnızca rota parametresine bağlı anahtarlarla anlamlıdır)

        Her kayıt: ``{"kind", "model", "bound": [(alan yolu, rota parametresi), …]}``. Hedef kod çalıştırılmaz."""
        out = []
        for _hname, (fn, fmod) in sorted(cm["methods"].items()):
            for node in ast.walk(fn):
                if not isinstance(node, ast.Call):
                    continue
                if _short(ast.unparse(node.func)) == "get_object_or_404" and node.args:
                    kind, model = "get_object_or_404", self._class_of(fmod, node.args[0])
                elif isinstance(node.func, ast.Attribute) and node.func.attr in ("get", "filter"):
                    kind, model = "query", self._model_from_expr(fmod, node.func.value)
                    model = model if model is not None and model.kind == "class" else None
                else:
                    continue
                if model is None:
                    continue
                bound = [(k.arg, p) for k in node.keywords if k.arg
                         for p in [self._bound_param(k.value, names)] if p]
                if kind == "get_object_or_404" or bound:
                    out.append({"kind": kind, "model": model, "bound": bound})
        return out

    def _fk_target(self, model_ref, call):
        """ForeignKey hedef modelinin sınıfı (aynı modül veya içe aktarılmış ad; dize başvurusu son bileşenle)."""
        arg = call.args[0] if call.args else None
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            r = self.an.resolve_name(model_ref.module, arg.value.rsplit(".", 1)[-1])
        elif isinstance(arg, (ast.Name, ast.Attribute)):
            r = self.an.resolve_expr(model_ref.module, arg)
        else:
            return None
        return r if r.kind == "class" else None

    def _parent(self, model_ref, lookups: list[dict], child_kwarg: str) -> dict | None:
        """H10-07 / B2: iç içe rotada üst kaynak (ör. ``/etkinlikler/{slug}/katilimlar/{pk}/`` → ``Etkinlik``).

        Kanıt yalnızca statik koddan gelir:

        * ``Cocuk.objects.filter(ust__alan=param)`` / ``get_object_or_404(Cocuk, ust__alan=param)`` → üst model,
          çocuğun ``ust`` ForeignKey hedefidir; arama alanı ``alan`` (``ust_id``/``ust`` → ``pk``).
        * ``get_object_or_404(Ust, alan=param)`` (çocuktan farklı model) → üst model ``Ust``; bağlantı alanı çocuğun
          ``Ust``'a giden tek ForeignKey'idir (yoksa ``None``).

        Belirsizse (birden çok aday) üst kaynak raporlanmaz; tahmin yapılmaz."""
        fields = self._model_fields(model_ref)
        fks = {n: c for n, c in fields.items() if _short(ast.unparse(c.func)) in ("ForeignKey", "OneToOneField")}
        found = {}
        for lk in lookups:
            for path, param in lk["bound"]:
                if param == child_kwarg:
                    continue
                if lk["model"].node is model_ref.node:
                    head, _, rest = path.partition("__")
                    fk = head[:-3] if head.endswith("_id") and head[:-3] in fks else head
                    if fk not in fks:
                        continue
                    target = self._fk_target(model_ref, fks[fk])
                    if target is None:
                        continue
                    lookup = rest.split("__")[0] if rest and not head.endswith("_id") else "pk"
                    found[param] = (target, "pk" if lookup in ("id", "pk") else lookup, fk)
                elif "__" not in path:
                    links = [n for n, c in fks.items() if (t := self._fk_target(model_ref, c)) is not None
                             and t.node is lk["model"].node]
                    found[param] = (lk["model"], "pk" if path in ("id", "pk") else path,
                                    links[0] if len(links) == 1 else None)
        if len(found) != 1:
            return None
        param, (target, lookup, link) = next(iter(found.items()))
        return {"model": self._model_label(target), "lookup_field": lookup, "url_kwarg": param,
                "owner_field": self._user_fk(target), "link_field": link}

    def _serializer_meta(self, ser_ref) -> dict:
        out = {}
        for stmt in ser_ref.node.body:
            if isinstance(stmt, ast.ClassDef) and stmt.name == "Meta":
                for s in stmt.body:
                    if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name):
                        key = s.targets[0].id
                        if key == "model":
                            out["model"] = self.an.resolve_expr(ser_ref.module, s.value)
                        else:
                            out[key] = Analyzer.literal(s.value)
        if "model" not in out:
            for b in ser_ref.node.bases:  # Meta kalıtımı: proje tabanındaki Meta
                br = self.an.resolve_expr(ser_ref.module, b)
                if br.kind == "class":
                    return {**self._serializer_meta(br), **out}
        return out

    def _model_fields(self, model_ref) -> dict[str, ast.Call]:
        fields = {}
        for stmt in model_ref.node.body:
            if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name) \
                    and isinstance(stmt.value, ast.Call):
                fields[stmt.targets[0].id] = stmt.value
        return fields

    def _writable_fields(self, ser_ref, model_ref, res) -> dict:
        meta = self._serializer_meta(ser_ref)
        declared = {}
        for stmt in ser_ref.node.body:
            if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name) \
                    and isinstance(stmt.value, ast.Call):
                declared[stmt.targets[0].id] = stmt.value
        read_only = set(meta.get("read_only_fields") or ()) if isinstance(meta.get("read_only_fields"),
                                                                           (list, tuple)) else set()
        extra = meta.get("extra_kwargs") if isinstance(meta.get("extra_kwargs"), dict) else {}
        read_only |= {k for k, v in extra.items() if isinstance(v, dict) and v.get("read_only")}
        model_fields = self._model_fields(model_ref) if model_ref is not None else {}
        names = meta.get("fields")
        if names == "__all__":
            names = list(model_fields)
        if not isinstance(names, (list, tuple)):
            if isinstance(meta.get("exclude"), (list, tuple)):
                names = [n for n in model_fields if n not in meta["exclude"]]
            else:
                res["uncertainties"].append("SERIALIZER_FIELDS_UNRESOLVED")
                return {}
        out = {}
        for name in names:
            if name in read_only or name == "id":
                continue
            if name in declared:
                call = declared[name]
                ftype = _short(ast.unparse(call.func))
                kw = {k.arg: Analyzer.literal(k.value) for k in call.keywords if k.arg}
                if ftype in _READ_ONLY_SERIALIZER_FIELDS or kw.get("read_only") is True:
                    continue
                mapped = _FIELD_TYPES.get(ftype)
                if mapped is None:
                    res["uncertainties"].append("UNSUPPORTED_FIELD_TYPE")
                    continue
                spec = {"type": mapped, "required": kw.get("required", True) is not False}
                if mapped == "string":
                    spec["allow_blank"] = kw.get("allow_blank") is True
                    if isinstance(kw.get("max_length"), int):
                        spec["max_length"] = kw["max_length"]
                out[name] = spec
                continue
            call = model_fields.get(name)
            if call is None:
                res["uncertainties"].append("SERIALIZER_FIELD_UNRESOLVED")
                continue
            ftype = _short(ast.unparse(call.func))
            kw = {k.arg: Analyzer.literal(k.value) for k in call.keywords if k.arg}
            if ftype in _AUTO_FIELDS or kw.get("editable") is False or kw.get("auto_now") or kw.get("auto_now_add"):
                continue
            mapped = _FIELD_TYPES.get(ftype)
            if mapped is None:
                res["uncertainties"].append("UNSUPPORTED_FIELD_TYPE")
                continue
            has_default = any(k.arg == "default" for k in call.keywords)
            spec = {"type": mapped, "required": not (kw.get("blank") is True or kw.get("null") is True or has_default)}
            if mapped == "string":
                spec["allow_blank"] = kw.get("blank") is True
                if isinstance(kw.get("max_length"), int):
                    spec["max_length"] = kw["max_length"]
            out[name] = spec
        return out

    # ------------------------------------------------------------------ uç nokta kaydı
    def _add_endpoint(self, path_parts, params, url_name, view, operations, resource, route, uncertainties):
        pieces, static, all_params = [], True, []
        for part, regex in path_parts:
            tmpl, p, ok = _template_from_route(part, regex, self.an, (route.get("file"), route.get("line")))
            pieces.append(tmpl)
            all_params += [x for x in p if x["name"] not in {y["name"] for y in all_params}]
            static = static and ok
        all_params += [x for x in params if x["name"] not in {y["name"] for y in all_params}]
        path = "/" + "".join(pieces)
        path = re.sub(r"/{2,}", "/", path)
        if not static:
            raw = "".join(p for p, _ in path_parts)
            self._unresolved("DYNAMIC_ROUTE", f"Regex rota statik şablona çevrilemedi: {raw[:80]}", None, None)
            self.unresolved[-1].update({"file": route.get("file"), "line": route.get("line"),
                                        "pattern": raw[:200], "view": f"{view['module']}.{view['name']}"})
            return
        unc = sorted(set(uncertainties) | {u for o in operations.values() for u in o["uncertainties"]})
        if path in self.endpoints:
            prev = self.endpoints[path]
            self.an.issue("SHADOWED_ROUTE", "warning",
                          f"{path} daha önce {prev['view']['module']}.{prev['view']['name']} ile eşleşti; "
                          f"Django ilk eşleşmeyi kullanır, bu tanım atlandı.", route.get("file"), route.get("line"))
            return
        if resource is not None:
            resource = {k: v for k, v in resource.items() if not k.startswith("_")}
            write = {"POST", "PUT", "PATCH"} & set(operations)
            if not write:
                resource = {**resource, "writable_fields": {}}
        self.endpoints[path] = {
            "path": path, "url_name": url_name, "route_params": all_params,
            "route_source": {"file": route.get("file"), "line": route.get("line")},
            "view": view, "operations": {m: operations[m] for m in METHODS if m in operations},
            "resource": resource, "uncertainties": unc,
        }


def _or(a, b):
    if a is False or b is False:
        return False
    if a is True and b is True:
        return True
    return None


def _and(a, b):
    if a is True or b is True:
        return True
    if a is False and b is False:
        return False
    return None


def _all_and(values):
    if any(v is True for v in values):
        return True
    if all(v is False for v in values):
        return False
    return None

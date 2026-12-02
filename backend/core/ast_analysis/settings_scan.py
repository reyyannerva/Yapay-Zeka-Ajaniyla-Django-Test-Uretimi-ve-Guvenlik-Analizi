"""settings.py statik güvenlik yapılandırması analizi — H6-07 / Issue #76.

Yalnızca literal değerler değerlendirilir. Ortam değişkeni veya fonksiyon çağrısıyla gelen değerler
çözülmeye çalışılmaz (``environment`` / ``dynamic``). ``SECRET_KEY`` ve parola/anahtar adlı ayarların
değeri **hiçbir zaman** çıktıya yazılmaz; yalnızca tanımlanma biçimi raporlanır. Bulgular yapılandırma
gözlemidir; çalışma ortamı (production) bilinmediğinden doğrulanmış güvenlik açığı olarak sunulmaz.
"""
from __future__ import annotations

import ast
import re

from .engine import _SECRETISH, _UNKNOWN, Analyzer, Module

_SETTINGS_ENV_RX = re.compile(r"""DJANGO_SETTINGS_MODULE["']\s*,\s*["']([A-Za-z_][\w.]*)["']""")
_ENV_FUNCS = {"getenv", "get", "env", "env_str", "env_bool", "env_int", "env_list", "config"}
_SECURITY_MIDDLEWARE = {
    "SecurityMiddleware": "django.middleware.security.SecurityMiddleware",
    "CsrfViewMiddleware": "django.middleware.csrf.CsrfViewMiddleware",
    "AuthenticationMiddleware": "django.contrib.auth.middleware.AuthenticationMiddleware",
    "XFrameOptionsMiddleware": "django.middleware.clickjacking.XFrameOptionsMiddleware",
}
_BOOL_SETTINGS = ("DEBUG", "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_SSL_REDIRECT",
                  "SECURE_CONTENT_TYPE_NOSNIFF", "CSRF_COOKIE_HTTPONLY", "SESSION_COOKIE_HTTPONLY")
_CONTEXT = "Çalışma ortamı statik olarak bilinmiyor; bu bir yapılandırma gözlemidir, doğrulanmış açık değildir."


def find_settings_module(an: Analyzer) -> tuple[str | None, str]:
    """manage.py/wsgi.py içindeki DJANGO_SETTINGS_MODULE varsayılanı; yoksa tek settings modülü."""
    for name in ("manage", "config.wsgi", "wsgi", "config.asgi"):
        mod = an.modules.get(name)
        if mod is None:
            continue
        m = _SETTINGS_ENV_RX.search(ast.unparse(mod.tree))
        if m and m.group(1) in an.modules:
            return m.group(1), "observed"
    for path, data in sorted(an.source.python.items()):
        if path.endswith(("manage.py", "wsgi.py", "asgi.py")):
            m = _SETTINGS_ENV_RX.search(data.decode("utf-8", "replace"))
            if m and m.group(1) in an.modules:
                return m.group(1), "observed"
    candidates = sorted(n for n in an.modules if n.split(".")[-1] == "settings"
                        or (len(n.split(".")) >= 2 and n.split(".")[-2] == "settings"))
    if len(candidates) == 1:
        return candidates[0], "inferred"
    if len(candidates) > 1:
        an.issue("SETTINGS_AMBIGUOUS", "warning",
                 f"Birden fazla olası settings modülü: {', '.join(candidates[:5])}; seçim yapılmadı.")
    return None, "unknown"


def _assignments(an: Analyzer, mod: Module, seen: set[str]) -> dict[str, tuple[ast.expr, Module]]:
    """Modülün üst düzey atamaları; proje içi ``from .base import *`` önce uygulanır (sıra korunur)."""
    if mod.name in seen:
        return {}
    seen.add(mod.name)
    out: dict[str, tuple[ast.expr, Module]] = {}
    for node in mod.tree.body:
        if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
            base = next((s for s in mod.star_imports if s in an.modules and s not in seen), None)
            if base:
                out.update(_assignments(an, an.modules[base], seen))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = (node.value, mod)
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            out[node.target.id] = (ast.BinOp(left=ast.Name(id=node.target.id), op=node.op, right=node.value), mod)
    return out


def _value_kind(expr: ast.expr) -> str:
    if Analyzer.literal(expr) is not _UNKNOWN:
        return "literal"
    for node in ast.walk(expr):
        if isinstance(node, ast.Subscript) and "environ" in ast.unparse(node.value):
            return "environment"
        if isinstance(node, ast.Call):
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            text = ast.unparse(fn)
            if "environ" in text or name in _ENV_FUNCS:
                return "environment"
    return "dynamic"


def _secret_kind(expr: ast.expr) -> str:
    kind = _value_kind(expr)
    if kind == "environment":
        for node in ast.walk(expr):
            if isinstance(node, ast.Call) and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) \
                    and isinstance(node.args[1].value, str) and node.args[1].value:
                return "environment_with_hardcoded_fallback"
    return {"literal": "hardcoded_literal"}.get(kind, kind)


def _class_names(value) -> list[str]:
    return [v.rsplit(".", 1)[-1] for v in value if isinstance(v, str)] if isinstance(value, (list, tuple)) else []


def analyze_settings(an: Analyzer) -> dict:
    module_name, how = find_settings_module(an)
    result = {"settings_module": module_name, "settings_module_source": how, "root_urlconf": None,
              "values": {}, "rest_framework": {"default_authentication_classes": None,
                                                "default_permission_classes": None, "source": "unknown"},
              "middleware": None, "findings": []}
    if module_name is None:
        return result
    assigns = _assignments(an, an.modules[module_name], set())
    findings = result["findings"]

    def finding(rule, setting, observed, file_line=None):
        findings.append({"rule": rule, "setting": setting, "observed": observed, "context": _CONTEXT,
                         "verified_vulnerability": False, "evidence": file_line})

    def where(name):
        expr, mod = assigns[name]
        return {"file": mod.path, "line": getattr(expr, "lineno", None)}

    if "ROOT_URLCONF" in assigns:
        v = Analyzer.literal(assigns["ROOT_URLCONF"][0])
        result["root_urlconf"] = v if isinstance(v, str) else None

    for name in _BOOL_SETTINGS:
        if name not in assigns:
            result["values"][name] = {"kind": "not_set"}
            continue
        expr = assigns[name][0]
        kind = _value_kind(expr)
        entry = {"kind": kind}
        if kind == "literal":
            entry["value"] = Analyzer.literal(expr) if isinstance(Analyzer.literal(expr), bool) else "<literal>"
        result["values"][name] = entry
    if result["values"]["DEBUG"].get("value") is True:
        finding("DEBUG_ENABLED", "DEBUG", "literal True", where("DEBUG"))
    elif result["values"]["DEBUG"]["kind"] in ("environment", "dynamic"):
        finding("DEBUG_RUNTIME_DEPENDENT", "DEBUG", result["values"]["DEBUG"]["kind"], where("DEBUG"))
    for name in ("SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_SSL_REDIRECT"):
        v = result["values"][name]
        if v["kind"] == "not_set" or v.get("value") is False:
            finding(f"{name}_DISABLED", name, "not_set (Django varsayılanı False)" if v["kind"] == "not_set"
                    else "literal False", where(name) if name in assigns else None)

    # SECRET_KEY: değer asla yazılmaz.
    if "SECRET_KEY" in assigns:
        kind = _secret_kind(assigns["SECRET_KEY"][0])
        result["values"]["SECRET_KEY"] = {"kind": kind}
        if kind in ("hardcoded_literal", "environment_with_hardcoded_fallback"):
            finding("SECRET_KEY_HARDCODED" if kind == "hardcoded_literal" else "SECRET_KEY_HARDCODED_FALLBACK",
                    "SECRET_KEY", kind, where("SECRET_KEY"))
    else:
        result["values"]["SECRET_KEY"] = {"kind": "not_set"}
    for name, (expr, _mod) in sorted(assigns.items()):  # diğer gizli adlı ayarlar: yalnızca biçim
        if name != "SECRET_KEY" and _SECRETISH.search(name) and name.isupper():
            kind = _secret_kind(expr)
            if kind in ("hardcoded_literal", "environment_with_hardcoded_fallback") \
                    and (kind != "hardcoded_literal" or (isinstance(Analyzer.literal(expr), str)
                                                         and Analyzer.literal(expr) != "")):
                finding("SECRET_SETTING_HARDCODED", name, kind, where(name))

    if "ALLOWED_HOSTS" in assigns:
        hosts = Analyzer.literal(assigns["ALLOWED_HOSTS"][0])
        if isinstance(hosts, (list, tuple)):
            result["values"]["ALLOWED_HOSTS"] = {"kind": "literal", "wildcard": "*" in hosts, "count": len(hosts)}
            if "*" in hosts:
                finding("ALLOWED_HOSTS_WILDCARD", "ALLOWED_HOSTS", "literal ['*']", where("ALLOWED_HOSTS"))
        else:
            result["values"]["ALLOWED_HOSTS"] = {"kind": _value_kind(assigns["ALLOWED_HOSTS"][0])}

    if "MIDDLEWARE" in assigns:
        mw = Analyzer.literal(assigns["MIDDLEWARE"][0])
        if isinstance(mw, (list, tuple)):
            present = {short: full in mw for short, full in _SECURITY_MIDDLEWARE.items()}
            result["middleware"] = {"kind": "literal", "security_middleware": present}
            for short, ok in present.items():
                if not ok:
                    finding("MIDDLEWARE_MISSING", "MIDDLEWARE", short, where("MIDDLEWARE"))
        else:
            result["middleware"] = {"kind": _value_kind(assigns["MIDDLEWARE"][0])}

    rf = result["rest_framework"]
    if "REST_FRAMEWORK" in assigns:
        conf = Analyzer.literal(assigns["REST_FRAMEWORK"][0])
        if isinstance(conf, dict):
            rf["source"] = "observed"
            rf["default_authentication_classes"] = _class_names(conf.get("DEFAULT_AUTHENTICATION_CLASSES")) \
                if "DEFAULT_AUTHENTICATION_CLASSES" in conf else None
            rf["default_permission_classes"] = _class_names(conf.get("DEFAULT_PERMISSION_CLASSES")) \
                if "DEFAULT_PERMISSION_CLASSES" in conf else None
        else:
            rf["source"] = "dynamic"
            an.issue("DYNAMIC_SETTING", "warning", "REST_FRAMEWORK statik olarak çözümlenemedi.",
                     where("REST_FRAMEWORK")["file"], where("REST_FRAMEWORK")["line"])
    else:
        rf["source"] = "framework_default"
    findings.sort(key=lambda f: (f["rule"], f["setting"], str(f["observed"])))
    return result

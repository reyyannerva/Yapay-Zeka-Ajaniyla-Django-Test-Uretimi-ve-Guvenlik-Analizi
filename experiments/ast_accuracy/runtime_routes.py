"""AST doğruluğu için BAĞIMSIZ çalışma zamanı yer gerçeği (yalnızca kontrollü geliştirme fixture'ları).

Kullanım (ayrı süreçte; proje kodu bu süreçte içe aktarılır, istek GÖNDERİLMEZ):
    python runtime_routes.py <proje_dizini> <ayar_modülü> <çıktı.json>

Django URL çözümleyicisi gezilir; her desen için normalize yol, izinli HTTP metotları ve (DRF görünümlerinde)
çözümlenmiş ``permission_classes`` / ``authentication_classes`` adları çıkarılır. Ayarlar ürün sandbox'ıyla aynı
biçimde ezilir (bellek içi SQLite). ``get_permissions``/``get_authenticators`` geçersiz kılınmışsa izin kümesi
``dynamic`` olarak işaretlenir ve karşılaştırma dışında kalır. Ürün AST'i hedef kodu hiçbir zaman içe aktarmaz; bu
betik yalnızca deney tarafında, depoda bulunan kontrollü uygulamalarda çalışır.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

METHODS = ("get", "post", "put", "patch", "delete")
_PARAM_RX = re.compile(r"<[^>]+>|\(\?P<[^>]+>[^)]*\)|\{[^}]+\}")


def norm(path: str) -> str:
    p = path.replace("^", "").replace("$", "").replace("\\", "")
    p = _PARAM_RX.sub("{}", p)
    p = "/" + p.lstrip("/")
    return p if p.endswith("/") else p + "/"


def _names(classes) -> list[str]:
    return sorted(getattr(c, "__name__", str(c)) for c in (classes or []))


def _overridden(cls, attr: str) -> bool:
    for klass in cls.__mro__:
        if attr in klass.__dict__:
            return not klass.__module__.startswith("rest_framework")
    return False


def walk(patterns, prefix=""):
    from django.urls import URLPattern, URLResolver
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from walk(p.url_patterns, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefix + str(p.pattern), p.callback


def describe(callback) -> dict[str, dict]:
    ops: dict[str, dict] = {}
    actions = getattr(callback, "actions", None)
    cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    initkwargs = getattr(callback, "initkwargs", {}) or {}
    if actions:  # DRF ViewSet
        methods = [m for m in actions if m in METHODS]
    elif cls is not None:
        methods = [m for m in METHODS if hasattr(cls, m)]
    else:
        return {"ANY": {"kind": "function_view"}}
    for m in methods:
        info: dict = {"kind": "drf" if hasattr(cls, "permission_classes") else "django_cbv"}
        if info["kind"] == "drf":
            info["permission_classes"] = _names(initkwargs.get("permission_classes", cls.permission_classes))
            info["authentication_classes"] = _names(initkwargs.get("authentication_classes",
                                                                   cls.authentication_classes))
            info["permissions_dynamic"] = _overridden(cls, "get_permissions")
            info["authentication_dynamic"] = _overridden(cls, "get_authenticators")
        ops[m.upper()] = info
    return ops


def main(project_dir: str, settings_module: str, out: str) -> None:
    root = Path(project_dir).resolve()
    tmp = Path(tempfile.mkdtemp(prefix="tk-routes-"))
    (tmp / "tk_route_settings.py").write_text(
        f"from {settings_module} import *  # noqa: F401,F403\n"
        "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}\n"
        "CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}\n", encoding="utf-8")
    sys.path[:0] = [str(tmp), str(root)]
    os.environ["DJANGO_SETTINGS_MODULE"] = "tk_route_settings"
    import django
    django.setup()
    from django.urls import get_resolver
    routes: dict[str, dict] = {}
    for raw, cb in walk(get_resolver().url_patterns):
        if re.search(r"\(\?P<format>|<[^>]*:format>|<format>", raw):
            continue  # DRF biçim soneki varyantları (ayrı uç nokta değil)
        if raw.startswith(("admin/", "^admin/")):
            continue  # Django yönetim sitesi (proje API'si değil; AST de dışarıda bırakır)
        routes.setdefault(norm(raw), {}).update(describe(cb))
    Path(out).write_text(json.dumps({"status": "OK", "routes": routes}, ensure_ascii=False, indent=1),
                         encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:4])

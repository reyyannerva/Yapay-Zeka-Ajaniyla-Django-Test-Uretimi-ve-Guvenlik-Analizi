"""Bir uygulamanın /api/ altındaki URL desenlerini sayar (uç nokta kotası için).

Kullanım:  _venv/Scripts/python.exe qa/url_say.py <uygulama_N>   [--liste]
"""
import os
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "qa"))
import kume_tanimi as T  # noqa: E402

uyg = sys.argv[1]
sys.path.insert(0, str(KOK / "kaynak" / "girdiler" / uyg / "proje"))
os.environ["DJANGO_SETTINGS_MODULE"] = f"{T.UYGULAMALAR[uyg]['proje_modulu']}.settings"
sys.dont_write_bytecode = True
import django  # noqa: E402

django.setup()
from django.urls import URLPattern, URLResolver, get_resolver  # noqa: E402


def gez(desenler, on_ek=""):
    for d in desenler:
        if isinstance(d, URLResolver):
            yield from gez(d.url_patterns, on_ek + str(d.pattern))
        elif isinstance(d, URLPattern):
            yield on_ek + str(d.pattern)


yollar = sorted({y for y in gez(get_resolver().url_patterns) if y.startswith("api/")})
if "--liste" in sys.argv:
    print("\n".join(yollar))
else:
    print(len(yollar))

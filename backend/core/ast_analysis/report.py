"""Ortak AST analiz raporu (sözleşme ``schema_version`` 1.0.0) — H6-07 / Issue #76.

Rapor deterministiktir: uç noktalar yola göre, sorunlar (dosya, satır, kod) sırasına göre dizilir; zaman damgası
veya rastgele kimlik içermez. Aynı kaynak → bayt-bayt aynı JSON.
"""
from __future__ import annotations

import re

from .engine import ANALYZER_VERSION, METHODS, REPORT_SCHEMA_VERSION, Analyzer
from .routes import RouteExtractor
from .settings_scan import analyze_settings
from .source import AstLimits, SourceTree

_ID_RX = re.compile(r"[^A-Z0-9]+")


def _endpoint_id(url_name: str | None, path: str, used: set[str]) -> str:
    base = url_name.split(":")[-1] if url_name else (path.strip("/").replace("{", "").replace("}", "") or "root")
    ident = "EP-" + (_ID_RX.sub("-", base.upper()).strip("-") or "ROOT")
    candidate, n = ident, 2
    while candidate in used:
        candidate, n = f"{ident}-{n}", n + 1
    used.add(candidate)
    return candidate


def _infer_root_urlconf(an: Analyzer, settings_module: str | None) -> tuple[str | None, str]:
    """ROOT_URLCONF yoksa: settings paketindeki ``urls`` → tek ``urls`` modülü → belirsiz."""
    if settings_module:
        pkg = settings_module.rpartition(".")[0]
        cand = f"{pkg}.urls" if pkg else "urls"
        if cand in an.modules:
            return cand, "inferred"
    urls = sorted(n for n in an.modules if n == "urls" or n.endswith(".urls"))
    if len(urls) == 1:
        return urls[0], "inferred"
    if len(urls) > 1:
        an.issue("ROOT_URLCONF_AMBIGUOUS", "error",
                 f"ROOT_URLCONF statik olarak belirlenemedi; {len(urls)} aday urls modülü var. Tahmin yapılmadı.")
    else:
        an.issue("URLCONF_NOT_FOUND", "error", "Projede urls modülü bulunamadı.")
    return None, "unknown"


def analyze_source(source: SourceTree, context: dict | None = None, limits: AstLimits | None = None) -> dict:
    """Kaynak ağacını analiz eder ve ortak rapor sözlüğünü döndürür (hiçbir hedef kod çalıştırılmaz)."""
    an = Analyzer(source, limits)
    an.build_index()
    settings = analyze_settings(an)
    root_urlconf, urlconf_source = settings["root_urlconf"], "observed"
    if root_urlconf and root_urlconf not in an.modules:
        parsed_fail = any(i.code in ("PARSE_ERROR", "ENCODING_ERROR") and i.file
                          and i.file.endswith(root_urlconf.replace(".", "/") + ".py") for i in an.issues)
        an.issue("ROOT_URLCONF_UNPARSEABLE" if parsed_fail else "ROOT_URLCONF_NOT_FOUND", "error",
                 f"ROOT_URLCONF modülü {'ayrıştırılamadı' if parsed_fail else 'bulunamadı'}: {root_urlconf}")
        root_urlconf = None
        urlconf_source = "unparseable" if parsed_fail else "missing"
    elif not root_urlconf and urlconf_source == "observed":
        root_urlconf, urlconf_source = _infer_root_urlconf(an, settings["settings_module"])
    elif not root_urlconf:
        urlconf_source = "unknown"

    extractor = RouteExtractor(an, settings)
    if root_urlconf:
        extractor.run(root_urlconf)

    used: set[str] = set()
    endpoints = []
    for path in sorted(extractor.endpoints):
        ep = extractor.endpoints[path]
        endpoints.append({"endpoint_id": _endpoint_id(ep["url_name"], path, used), **ep})

    issues = sorted((i.as_dict() for i in an.issues),
                    key=lambda d: (d["file"] or "", d["line"] or 0, d["code"], d["message"]))
    unresolved = sorted(extractor.unresolved, key=lambda d: (d.get("file") or "", d.get("line") or 0, d["kind"],
                                                             d["reason"]))
    errors = [i for i in issues if i["severity"] == "error"]
    operations = sum(len(e["operations"]) for e in endpoints)
    if not root_urlconf or an.parsed == 0:
        status = "failed"
    elif unresolved or any(i["code"] in ("PARSE_ERROR", "ENCODING_ERROR", "PARSE_LIMIT") for i in issues) \
            or source.skipped or errors:
        status = "partial"
    else:
        status = "complete"
    method_counts = {m: sum(1 for e in endpoints if m in e["operations"]) for m in METHODS}
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "analyzer": {"name": "testkalkan-django-drf-ast", "version": ANALYZER_VERSION,
                     "mode": "static_ast_no_import_no_execution"},
        "context": dict(context or {}),
        "source": {"kind": source.kind, "sha256": source.digest(), "python_files": len(source.python),
                   "fixture_files": sorted(source.fixtures), "skipped": sorted(source.skipped,
                                                                               key=lambda d: (d["path"], d["reason"]))},
        "project_root": an.root,
        "settings_module": settings["settings_module"],
        "settings_module_source": settings["settings_module_source"],
        "root_urlconf": root_urlconf,
        "root_urlconf_source": urlconf_source,
        "status": status,
        "stats": {"parsed_modules": an.parsed, "endpoints": len(endpoints), "operations": operations,
                  "methods": method_counts, "unresolved": len(unresolved), "issues": len(issues),
                  "settings_findings": len(settings["findings"])},
        "endpoints": endpoints,
        "unresolved": unresolved,
        "settings": settings,
        "issues": issues,
    }

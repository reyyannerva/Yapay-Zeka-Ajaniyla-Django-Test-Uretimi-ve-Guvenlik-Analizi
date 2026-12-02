"""Django/DRF statik AST analiz servisi — H6-07 / Issue #76.

Genel arayüz:

* ``analyze_files(files)`` — bellekteki yol→içerik eşlemesi (testler, araçlar)
* ``analyze_project(project, run=None)`` — Project kaydının ZIP/izinli dizin kaynağı
* ``to_endpoint_summary(report, fixtures, target_path)`` — H6-01 girdi sözleşmesine uyarlama

Hedef kod hiçbir koşulda import edilmez veya çalıştırılmaz; yalnızca ``ast.parse`` kullanılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .report import analyze_source
from .source import AstLimits, SourceError, SourceTree, read_memory, read_project
from .summary import SummaryError, to_endpoint_summary

__all__ = ["AstLimits", "AstOutcome", "SourceError", "SummaryError", "analyze_files", "analyze_project",
           "analyze_source", "to_endpoint_summary"]


@dataclass
class AstOutcome:
    report: dict
    source: SourceTree
    summary: dict | None = None
    excluded: list = field(default_factory=list)


def analyze_files(files: dict[str, bytes | str], context: dict | None = None,
                  limits: AstLimits | None = None) -> dict:
    return analyze_source(read_memory(files, limits), context, limits)


def analyze_project(project, run=None, limits: AstLimits | None = None) -> AstOutcome:
    """Proje kaynağını okur ve analiz eder. ``SourceError`` kaynak erişilemezse yükselir."""
    limits = limits or AstLimits.from_settings()
    tree = read_project(project, limits)
    context = {"project_id": project.pk, "analysis_run_id": getattr(run, "pk", None),
               "source_type": project.source_type}
    return AstOutcome(report=analyze_source(tree, context, limits), source=tree)

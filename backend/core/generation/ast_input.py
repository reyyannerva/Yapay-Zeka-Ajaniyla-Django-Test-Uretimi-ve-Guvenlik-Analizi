"""Gerçek AST çıktısından H6-01 üretim paketi — H6-07 / Issue #76.

Akış (ANALYZING aşaması): proje kaynağı (ZIP/izinli dizin) → statik AST analizi → ``ast_results`` +
``Endpoint`` kayıtları → H3-04 özeti → H6-02 doğrulaması (``AST_*`` kodları, proje eşleşmesi) → paket.

Bağımsız referans (``ground_truth.json``) ve senaryolar **yalnızca okunur**; AST çıktısından üretilmez veya
değiştirilmez. Kullanıcı/kaynak fixture kayıtları analiz edilen projenin kendi fixture JSON'larından gelir.
"""
from __future__ import annotations

import hashlib
import json

from django.db import transaction

from . import _agentpath  # noqa: F401
from .fixtures import PATHS, ControlledBundle
from .inputs import GenerationInputError, validate_endpoint_summary
from ..security.redaction import redact_data

_REASON_MAP = {"FRAMEWORK": "FRAMEWORK_GENERATED", "Django": "UNSUPPORTED_VIEW", "Kaynak": "UNRESOLVED_RESOURCE"}


def _canonical(data) -> bytes:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def build_ast_bundle(summary: dict, fixtures: dict[str, bytes], *, expected_project_id: int | None,
                     summary_project_id: int | None) -> tuple[ControlledBundle, dict]:
    """AST özetini H6-02 kurallarıyla doğrular ve üretim paketini kurar."""
    from agent.test_generation.llm import loaders as llm_loaders
    from agent.test_generation.rule_based import loaders as rb_loaders
    from agent.test_generation.rule_based.generator import sha256

    report = validate_endpoint_summary(summary, expected_project_id=expected_project_id,
                                       summary_project_id=summary_project_id)
    if not report.ok:
        raise GenerationInputError(report.status, "Endpoint/AST özeti kullanılamaz.", report.issues)
    parsed = rb_loaders.parse_endpoint_summary(summary)
    try:
        rb_cases, join_diags = rb_loaders.load_references(
            PATHS["ground_truth"], PATHS["ground_truth_schema"], PATHS["scenarios"], PATHS["scenarios_schema"])
        users = json.loads(fixtures[parsed.users_fixture].decode("utf-8"))
        resources = json.loads(fixtures[parsed.resources_fixture].decode("utf-8"))
    except rb_loaders.InputError as exc:
        issues = [str(getattr(d, "message", d)) for d in exc.diagnostics][:20]
        raise GenerationInputError("REFERENCE_INVALID", "Bağımsız referans/senaryo verisi geçersiz.",
                                   issues) from None
    if not rb_cases:
        raise GenerationInputError("REFERENCE_INVALID", "Referans gereksinim/senaryo kümesi boş.")
    llm_cases, _warn = llm_loaders.join_cases(llm_loaders.load_json(PATHS["scenarios"]),
                                              llm_loaders.load_json(PATHS["ground_truth"]),
                                              llm_loaders.build_endpoint_index(summary))
    digests = {"endpoint_summary(ast)": hashlib.sha256(_canonical(summary)).hexdigest(),
               **{PATHS[k].name: sha256(PATHS[k]) for k in ("ground_truth", "ground_truth_schema", "scenarios",
                                                           "scenarios_schema")},
               parsed.users_fixture: hashlib.sha256(fixtures[parsed.users_fixture]).hexdigest(),
               parsed.resources_fixture: hashlib.sha256(fixtures[parsed.resources_fixture]).hexdigest()}
    bundle = ControlledBundle(summary=parsed, rb_cases=rb_cases, users=users, resources=resources, digests=digests,
                              join_diagnostics=join_diags, llm_cases=llm_cases)
    return bundle, {"endpoint_summary": report.as_metadata(), "scenario_count": len(rb_cases),
                    "input_source": "ast_analysis"}


def _endpoint_rows(report: dict, summary: dict | None) -> list[dict]:
    supported = {e["path"]: e for e in (summary or {}).get("endpoints", [])}
    rows = []
    for ep in report["endpoints"]:
        s = supported.get(ep["path"])
        reason = None
        if s is not None and not s["supported"]:
            reason = next((v for k, v in _REASON_MAP.items() if s["unsupported_reason"].startswith(k)),
                          "UNSUPPORTED_VIEW")
        elif s is None:
            reason = "UNSUPPORTED_VIEW"
        for method, op in ep["operations"].items():
            auth = op["authentication"]
            classes = auth.get("classes")
            auth_type = ",".join(classes)[:50] if classes else ("unknown" if classes is None else "none")
            rows.append({"path": ep["path"][:500], "http_method": method,
                         "view_name": f"{ep['view']['module']}.{ep['view']['name']}"[:255],
                         "auth_type": auth_type,
                         "permission_classes": op["authorization"].get("permission_classes") or [],
                         "is_supported": reason is None, "unsupported_reason": reason})
    return rows


def persist_ast_results(run, report: dict, summary: dict | None, excluded: list) -> dict[tuple[str, str], int]:
    """``run.ast_results`` (maskelenmiş) ve ``Endpoint`` satırlarını idempotent yazar. Dönüş: (yol, metot) → id."""
    from ..models import AnalysisRun, Endpoint

    stored = redact_data({**report, "summary_excluded": excluded})
    ids: dict[tuple[str, str], int] = {}
    with transaction.atomic():
        locked = AnalysisRun.objects.select_for_update().get(pk=run.pk)
        locked.ast_results = stored
        locked.save(update_fields=["ast_results", "updated_at"])
        keep = []
        for row in _endpoint_rows(report, summary):
            obj, _ = Endpoint.objects.update_or_create(
                analysis_run=locked, path=row["path"], http_method=row["http_method"],
                defaults={k: v for k, v in row.items() if k not in ("path", "http_method")})
            ids[(obj.path, obj.http_method)] = obj.pk
            keep.append(obj.pk)
        Endpoint.objects.filter(analysis_run=locked).exclude(pk__in=keep).delete()
    return ids


def prepare_ast_input(run) -> tuple[ControlledBundle, dict, dict]:
    """ANALYZING aşaması: gerçek statik analiz → kalıcı kayıt → doğrulanmış üretim paketi.

    Hata durumunda ``GenerationInputError`` (H6-02 kodu) yükselir; sahte veriyle devam edilmez.
    Dönüş: (paket, girdi meta verisi, (yol, metot) → Endpoint id)."""
    from ..ast_analysis import SourceError, SummaryError, analyze_project, to_endpoint_summary

    project = run.project
    try:
        outcome = analyze_project(project, run)
    except SourceError as exc:
        persist_ast_results(run, {"schema_version": "1.0.0", "status": "failed", "endpoints": [],
                                  "context": {"project_id": project.pk, "analysis_run_id": run.pk},
                                  "error": {"code": exc.code, "reason": exc.reason}}, None, [])
        raise GenerationInputError(exc.code, exc.message, [exc.reason]) from None
    report = outcome.report
    try:
        summary, excluded = to_endpoint_summary(report, outcome.source.fixtures,
                                                project.source_directory or "uploaded_archive")
    except SummaryError as exc:
        persist_ast_results(run, report, None, [])
        raise GenerationInputError(exc.code, exc.message, [exc.reason]) from None
    endpoint_ids = persist_ast_results(run, report, summary, excluded)
    bundle, inputs = build_ast_bundle(summary, outcome.source.fixtures, expected_project_id=project.pk,
                                      summary_project_id=report["context"].get("project_id"))
    inputs["ast"] = {"status": report["status"], "source_sha256": report["source"]["sha256"],
                     "endpoints": report["stats"]["endpoints"], "operations": report["stats"]["operations"],
                     "unresolved": report["stats"]["unresolved"], "excluded": len(excluded)}
    return bundle, inputs, endpoint_ids

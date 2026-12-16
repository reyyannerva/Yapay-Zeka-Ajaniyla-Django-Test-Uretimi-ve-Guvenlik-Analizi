"""Gerçek AST çıktısından H6-01 üretim paketi — H6-07 / Issue #76.

Akış (ANALYZING aşaması): proje kaynağı (ZIP/izinli dizin) → statik AST analizi → ``ast_results`` +
``Endpoint`` kayıtları → H3-04 özeti → H6-02 doğrulaması (``AST_*`` kodları, proje eşleşmesi) → paket.

Bağımsız referans (``ground_truth.json``) ve senaryolar **yalnızca okunur**; AST çıktısından üretilmez veya
değiştirilmez. Kullanıcı/kaynak fixture kayıtları analiz edilen projenin kendi fixture JSON'larından gelir.

H6-06 / #50 — referans kaynağı seçimi (sessiz fallback yok):

1. Çalıştırmanın dondurulmuş anlık görüntüsünde etkin ``ACCESS_RULE`` varsa beklenen sonuçlar **projenin kendi
   referansından** gelir (``project_reference.py``).
2. Yoksa ve analiz edilen kaynak, depodaki kontrollü ``sample_app`` ile **içerik özeti birebir aynıysa** H3-03
   ``ground_truth.json`` kullanılır (bu küme yalnızca o uygulama için yazılmıştır).
3. Aksi hâlde ``REFERENCE_MISSING``: bağımsız referans olmadan beklenen sonuç uydurulmaz.
"""
from __future__ import annotations

import functools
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


@functools.lru_cache(maxsize=1)
def benchmark_source_digest() -> str:
    """Kontrollü H3-01 ``sample_app`` kaynağının (AST okuyucusuyla aynı kurallarla) içerik özeti."""
    from ..ast_analysis.source import read_directory

    return rooted_digest(read_directory(PATHS["scenarios"].parents[1], "sample_app"), "")


def rooted_digest(tree, root: str) -> str:
    """Kaynak ağacının, AST'nin belirlediği proje köküne göre içerik özeti (ZIP'teki üst klasör adı etkisizdir)."""
    prefix = f"{root}/" if root else ""
    files = {**tree.python, **tree.fixtures}
    h = hashlib.sha256()
    for path in sorted(p for p in files if p.startswith(prefix)):
        h.update(path[len(prefix):].encode() + b"\0" + hashlib.sha256(files[path] or b"").digest())
    return h.hexdigest()


def candidate_roots(tree) -> set[str]:
    """AST kök tespitinin (``engine._detect_root``) seçebileceği kökler: depo kökü, ``manage.py`` klasörleri ve
    tek üst klasör. Erken kontrolde aşırı kapsayıcıdır; yanlış eşleşme yalnızca erken reddi atlar, görev düzeyindeki
    kesin kontrol yine çalışır."""
    roots = {""}
    roots |= {p.rsplit("/", 1)[0] for p in tree.python if p.split("/")[-1] == "manage.py" and "/" in p}
    roots |= {p.split("/")[0] for p in tree.python if "/" in p}
    return roots


def may_use_benchmark_reference(project) -> bool:
    """Referanssız üretim yalnızca kontrollü ``sample_app`` kaynağında mümkündür (H6-06 kuralı).

    API, analiz kaydı ve Celery işi oluşturmadan önce bu kontrolü yapar. Kaynak okunamıyorsa ``True`` döner:
    karar (AST hatası kodu ile) görevdeki kesin kontrole bırakılır, istemciye uydurma bir hata verilmez."""
    from ..ast_analysis import SourceError
    from ..ast_analysis.source import read_project

    try:
        tree = read_project(project)
    except SourceError:
        return True
    target = benchmark_source_digest()
    return any(rooted_digest(tree, root) == target for root in candidate_roots(tree))


#: H7-05 (H703-D07): boş üretim planının gerçek nedeni. Referans uyuşmazlığı ↔ eksik veri ↔ desteklenmeyen uç.
_REFERENCE_CODES = {"UNRESOLVED_ROUTE", "AMBIGUOUS_ENDPOINT", "MISSING_ROUTE_PARAM", "UNKNOWN_ROLE"}
_FIXTURE_CODES = {"MISSING_FIXTURE_USER", "MISSING_SCENARIO_DATA"}


def empty_plan_reason(entries: list[dict]) -> tuple[str, str]:
    codes = {e.get("code") for e in entries if e.get("status") == "SKIPPED"}
    # Yalnızca MISSING_SCENARIO_DATA: referans kuralı karşılanamaz (ör. gövdesiz POST) → Hafta 6 kararı korunur.
    if not codes or codes <= _REFERENCE_CODES | {"MISSING_SCENARIO_DATA"}:
        return "REFERENCE_INVALID", ("Projenin referans gereksinimleri analiz edilen projeyle eşleşmiyor; test "
                                     "üretilmedi.")
    if codes <= _FIXTURE_CODES and "MISSING_FIXTURE_USER" in codes:
        return "FIXTURE_DATA_MISSING", "Referans geçerli; ancak vakaların gerektirdiği fixture verisi projede yok."
    return "NO_APPLICABLE_CASES", ("Referans geçerli; ancak hiçbir vaka bu projede üretilebilir değil: "
                                   + ", ".join(sorted(c for c in codes if c)))


def build_ast_bundle(summary: dict, fixtures: dict[str, bytes], *, expected_project_id: int | None,
                     summary_project_id: int | None,
                     references: list[dict] | None = None) -> tuple[ControlledBundle, dict]:
    """AST özetini H6-02 kurallarıyla doğrular ve üretim paketini kurar.

    ``references`` verilirse (proje ACCESS_RULE kayıtları) beklenen sonuçlar yalnızca onlardan alınır; verilmezse
    kontrollü H3-03 ground truth kullanılır (çağıran, bunun yalnızca ``sample_app`` için seçildiğini garanti eder)."""
    if references is not None:
        return _build_project_reference_bundle(summary, fixtures, references, expected_project_id=expected_project_id,
                                               summary_project_id=summary_project_id)
    from agent.test_generation.llm import loaders as llm_loaders
    from agent.test_generation.rule_based import loaders as rb_loaders
    from agent.test_generation.rule_based.generator import sha256

    report = validate_endpoint_summary(summary, expected_project_id=expected_project_id,
                                       summary_project_id=summary_project_id)
    if not report.ok:
        raise GenerationInputError(report.status, "Endpoint/AST özeti kullanılamaz.", report.issues)
    parsed = rb_loaders.parse_endpoint_summary(summary)
    if not parsed.users_fixture or not parsed.resources_fixture:
        # Kontrollü H3-03 ground truth'u fixture kullanıcılarına ve kaynaklarına bağlıdır: burada eksiklik gerçektir.
        raise GenerationInputError("FIXTURE_DATA_MISSING", "Projede kullanıcı ve kaynak fixture'ı bulunamadı.")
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
                    "input_source": "ast_analysis",
                    "reference": {"source": "benchmark_ground_truth", "cases": len(rb_cases),
                                  "sha256": digests[PATHS["ground_truth"].name]}}


def _build_project_reference_bundle(summary: dict, fixtures: dict[str, bytes], references: list[dict], *,
                                    expected_project_id: int | None,
                                    summary_project_id: int | None) -> tuple[ControlledBundle, dict]:
    from agent.test_generation.rule_based import loaders as rb_loaders

    from .project_reference import build_cases

    report = validate_endpoint_summary(summary, expected_project_id=expected_project_id,
                                       summary_project_id=summary_project_id)
    if not report.ok:
        raise GenerationInputError(report.status, "Endpoint/AST özeti kullanılamaz.", report.issues)
    parsed = rb_loaders.parse_endpoint_summary(summary)

    def _records(path):
        # H7-05 (H703-D01): fixture dosyası yoksa boş liste; gerektiren vakalar build_cases'te gerekçeli atlanır.
        if not path:
            return []
        data = json.loads(fixtures[path].decode("utf-8"))
        if not isinstance(data, list):
            raise ValueError
        return data
    try:
        users = _records(parsed.users_fixture)
        resources = _records(parsed.resources_fixture)
    except (KeyError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise GenerationInputError("FIXTURE_DATA_MISSING", "Projenin fixture verisi okunamadı veya kayıt listesi "
                                   "değil.") from None
    rb_cases, llm_cases, diags, ref_report = build_cases(references, summary, parsed, users, resources)
    if not rb_cases:
        issues = [f"{e['scenario_id']}: {e['code']} ({e['detail']})" for e in ref_report["entries"]][:20]
        code, message = empty_plan_reason(ref_report["entries"])
        raise GenerationInputError(code, message, issues)
    digests = {"endpoint_summary(ast)": hashlib.sha256(_canonical(summary)).hexdigest(),
               "reference_requirements(project)": ref_report["sha256"],
               **{p: hashlib.sha256(fixtures[p]).hexdigest() for p in (parsed.users_fixture, parsed.resources_fixture)
                  if p}}
    bundle = ControlledBundle(summary=parsed, rb_cases=rb_cases, users=users, resources=resources, digests=digests,
                              join_diagnostics=diags, llm_cases=llm_cases,
                              actor_relations={e["scenario_id"]: e.get("actor_relation")
                                               for e in ref_report["entries"] if e.get("status") == "PLANNED"})
    return bundle, {"endpoint_summary": report.as_metadata(), "scenario_count": len(rb_cases),
                    "input_source": "ast_analysis", "reference": ref_report}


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
    from .project_reference import access_rules

    rules = access_rules(run.requirements_snapshot)
    if not rules and rooted_digest(outcome.source, report.get("project_root") or "") != benchmark_source_digest():
        raise GenerationInputError("REFERENCE_MISSING", "Projenin etkin erişim kuralı (ACCESS_RULE) referansı "
                                   "yok; beklenen sonuç uydurulmadan test üretilemez.",
                                   ["requirements_snapshot: ACCESS_RULE yok"])
    bundle, inputs = build_ast_bundle(summary, outcome.source.fixtures, expected_project_id=project.pk,
                                      summary_project_id=report["context"].get("project_id"),
                                      references=rules or None)
    inputs["ast"] = {"status": report["status"], "source_sha256": report["source"]["sha256"],
                     "endpoints": report["stats"]["endpoints"], "operations": report["stats"]["operations"],
                     "unresolved": report["stats"]["unresolved"], "excluded": len(excluded)}
    return bundle, inputs, endpoint_ids

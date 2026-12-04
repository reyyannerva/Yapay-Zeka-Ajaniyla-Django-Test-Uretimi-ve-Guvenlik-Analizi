"""H6-07 / Issue #76 — gerçek AST çıktısının H6-02 doğrulaması, H6-01 üretimi, H6-04 doğrulaması ve H6-03
PostgreSQL kayıtlarıyla entegrasyonu (ağ/LLM çağrısı yok: kural tabanlı yöntem)."""
import hashlib
import io

import pytest
from django.core.files.base import ContentFile

from core import tasks
from core.generation.ast_input import build_ast_bundle, prepare_ast_input
from core.generation.inputs import GenerationInputError
from core.models import AnalysisRun, Endpoint, GeneratedTest, Project, TestExecution

from .conftest import make_project, make_run
from .h6_02_helpers import LIST, client_for, make_user
from .h6_07_helpers import DRF_FIXTURES, SAMPLE_APP, zip_dir
from .zipkit import build_zip

pytestmark = pytest.mark.django_db
FIVE = {"GET", "POST", "PUT", "PATCH", "DELETE"}
REFERENCE_FILES = [DRF_FIXTURES.parent / "reference_cases/ground_truth.json",
                   DRF_FIXTURES / "scenarios/scenarios.json"]


def _sha(paths):
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]


def _archive_project(owner, data: bytes) -> Project:
    return make_project(owner, source_type=Project.SourceType.ARCHIVE, source_directory=None,
                        source_archive=ContentFile(data, name="kaynak.zip"),
                        archive_sha256=hashlib.sha256(data).hexdigest())


@pytest.fixture(autouse=True)
def _private_storage(tmp_path, settings):
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"


def _run_task(run):
    out = tasks.run_test_generation.apply(args=[run.id]).get()
    run.refresh_from_db()
    return out


# ------------------------------------------------------------------ uçtan uca görev (izinli dizin kaynağı)

def test_task_uses_real_ast_and_reaches_generated_with_five_methods():
    run = make_run(make_project(make_user("ast_e2e")))
    out = _run_task(run)
    assert out["status"] == run.status == "GENERATED"
    inputs = run.processing_metadata["generation"]["inputs"]
    assert inputs["input_source"] == "ast_analysis" and inputs["endpoint_summary"]["source_kind"] == "ast_analysis"
    assert set(inputs["endpoint_summary"]["operations"]) == FIVE
    methods = set(GeneratedTest.objects.filter(analysis_run=run).values_list("generation_metadata__http_method",
                                                                              flat=True))
    assert methods == FIVE


def test_ast_results_are_persisted_and_redacted_on_run():
    run = make_run(make_project(make_user("ast_kayit")))
    _run_task(run)
    ast = run.ast_results
    assert ast["schema_version"] == "1.0.0" and ast["status"] == "complete"
    assert ast["context"] == {"project_id": run.project_id, "analysis_run_id": run.id,
                              "source_type": "ALLOWED_DIRECTORY"}
    assert ast["stats"]["endpoints"] == 5 and ast["summary_excluded"] == []
    assert "dev-insecure-h3-01" not in str(ast)


def test_endpoint_rows_created_per_path_and_method():
    run = make_run(make_project(make_user("ast_endpoint")))
    _run_task(run)
    rows = Endpoint.objects.filter(analysis_run=run)
    assert rows.count() == 12
    assert set(rows.values_list("http_method", flat=True)) == FIVE
    detail = rows.get(path="/api/articles/{pk}/", http_method="DELETE")
    assert detail.view_name == "catalog.views.ArticleViewSet" and detail.is_supported
    assert detail.permission_classes == ["IsOwnerOrAdminOrReadOnly"]
    assert rows.get(path="/api/insecure/articles/", http_method="GET").permission_classes == ["AllowAny"]


def test_generated_tests_are_linked_to_endpoint_records():
    run = make_run(make_project(make_user("ast_link")))
    _run_task(run)
    tests = GeneratedTest.objects.filter(analysis_run=run)
    assert tests.count() == 38
    for t in tests.select_related("endpoint"):
        if t.endpoint is None:  # uçta bu metot yok (405 senaryosu): bağlanacak Endpoint kaydı da yoktur
            assert t.expected_status == 405 and "_405" in t.test_name
            continue
        assert t.endpoint.http_method == t.generation_metadata["http_method"]
        assert t.endpoint.analysis_run_id == run.id
    assert tests.filter(endpoint__isnull=False).count() == 36


def test_generation_is_not_execution():
    run = make_run(make_project(make_user("ast_noexec")))
    _run_task(run)
    assert run.status == "GENERATED" and run.status not in ("EXECUTING", "COMPLETED")
    assert not TestExecution.objects.filter(generated_test__analysis_run=run).exists()


def test_redelivery_does_not_duplicate_endpoints_or_ast_records():
    run = make_run(make_project(make_user("ast_redeliver")))
    _b1, _i1, ids1 = prepare_ast_input(run)
    _b2, _i2, ids2 = prepare_ast_input(run)
    assert ids1 == ids2 and Endpoint.objects.filter(analysis_run=run).count() == 12


def test_ast_generation_equals_manual_baseline_test_bodies():
    """Gerçek AST girdisi, H3-04 elle hazırlanmış özetle aynı test gövdelerini üretir (uydurma uç yok)."""
    from core.generation.engines import run_rule_based
    from core.generation.fixtures import load_controlled_bundle
    run = make_run(make_project(make_user("ast_baseline")))
    bundle, _inputs, _ids = prepare_ast_input(run)
    body = lambda code: code.split('"""', 2)[2]  # noqa: E731 — başlıktaki girdi özetleri kaynağa göre farklıdır
    ast_tests = {a.test_name: body(a.source_code) for a in run_rule_based(bundle)}
    manual = {a.test_name: body(a.source_code) for a in run_rule_based(load_controlled_bundle())}
    assert ast_tests == manual and len(ast_tests) == 38


def test_reference_files_and_source_unchanged_by_full_pipeline():
    before_ref = _sha(REFERENCE_FILES)
    before_src = _sha(sorted(p for p in SAMPLE_APP.rglob("*.py") if "__pycache__" not in p.parts))
    _run_task(make_run(make_project(make_user("ast_hash"))))
    assert _sha(REFERENCE_FILES) == before_ref
    assert _sha(sorted(p for p in SAMPLE_APP.rglob("*.py") if "__pycache__" not in p.parts)) == before_src


# ------------------------------------------------------------------ ZIP kaynağı (H4 yükleme deposu)

def test_archive_project_is_analyzed_from_private_storage():
    run = make_run(_archive_project(make_user("ast_zip"), zip_dir(SAMPLE_APP, "sample_app/")))
    _run_task(run)
    assert run.status == "GENERATED" and run.ast_results["context"]["source_type"] == "ARCHIVE"
    assert run.ast_results["project_root"] == "sample_app"


@pytest.mark.real_enqueue
def test_uploaded_zip_through_api_generates_from_real_ast(settings):
    from config.celery import app
    owner = make_user("ast_api")
    api = client_for(owner)
    from django.core.files.uploadedfile import SimpleUploadedFile
    resp = api.post("/api/projects/", {"name": "AST yükleme", "archive": SimpleUploadedFile(
        "sample_app.zip", zip_dir(SAMPLE_APP), content_type="application/zip")}, format="multipart")
    assert resp.status_code == 201, resp.json()
    prev = app.conf.task_always_eager, app.conf.task_eager_propagates
    app.conf.task_always_eager = app.conf.task_eager_propagates = True
    try:
        created = api.post(LIST, {"project": resp.json()["id"], "method": "RULE_BASED"}, format="json")
    finally:
        app.conf.task_always_eager, app.conf.task_eager_propagates = prev
    assert created.status_code == 201 and created.json()["status"] == "GENERATED"
    run = AnalysisRun.objects.get(pk=created.json()["id"])
    assert run.endpoints.count() == 12 and run.generated_tests.count() == 38


# ------------------------------------------------------------------ hata eşlemeleri (H6-02 kodları)

def test_missing_archive_fails_with_ast_not_available():
    p = _archive_project(make_user("ast_noarc"), zip_dir(SAMPLE_APP))
    p.source_archive.storage.delete(p.source_archive.name)  # depodaki dosya kaybolmuş
    run = make_run(p)
    out = _run_task(run)
    assert out["error_code"] == run.error_code == "AST_NOT_AVAILABLE"
    assert run.ast_results["error"] == {"code": "AST_NOT_AVAILABLE", "reason": "ARCHIVE_MISSING"}
    assert not GeneratedTest.objects.filter(analysis_run=run).exists()


def test_directory_source_disabled_without_root(settings):
    settings.PROJECT_SOURCE_DIRECTORY_ROOT = None
    run = make_run(make_project(make_user("ast_nodir")))
    assert _run_task(run)["error_code"] == "AST_NOT_AVAILABLE"
    assert run.processing_metadata["failure"]["technical"] == "DIRECTORY_SOURCE_DISABLED"


def test_project_without_endpoints_fails_with_ast_no_endpoints():
    data = build_zip({"manage.py": 'os.environ.setdefault("DJANGO_SETTINGS_MODULE", "p.settings")\n',
                      "p/__init__.py": "", "p/settings.py": 'ROOT_URLCONF = "p.urls"\n',
                      "p/urls.py": "urlpatterns = []\n"})
    run = make_run(_archive_project(make_user("ast_empty"), data))
    assert _run_task(run)["error_code"] == "AST_NO_ENDPOINTS" and run.status == "FAILED"


def test_broken_root_urlconf_fails_with_ast_invalid():
    data = build_zip({"manage.py": 'os.environ.setdefault("DJANGO_SETTINGS_MODULE", "p.settings")\n',
                      "p/__init__.py": "", "p/settings.py": 'ROOT_URLCONF = "p.urls"\n',
                      "p/urls.py": "urlpatterns = [\n"})
    run = make_run(_archive_project(make_user("ast_broken"), data))
    assert _run_task(run)["error_code"] == "AST_INVALID"
    assert "ROOT_URLCONF_UNPARSEABLE" in {i["code"] for i in run.ast_results["issues"]}


def test_project_without_fixture_data_fails_honestly():
    data = zip_dir(SAMPLE_APP)
    buf = io.BytesIO()
    import zipfile
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            if "/fixtures/" not in info.filename:
                dst.writestr(info, src.read(info))
    run = make_run(_archive_project(make_user("ast_nofix"), buf.getvalue()))
    # H7-05 (#56, H703-D01): fixture eksikliği artık özetin tamamını reddetmez (vaka düzeyinde gerekçeli atlama).
    # Referansı da olmayan bu proje bir sonraki dürüst denetimde, REFERENCE_MISSING ile düşer; veri uydurulmaz.
    assert _run_task(run)["error_code"] == "REFERENCE_MISSING"
    run.refresh_from_db()
    assert run.status == "FAILED" and not run.generated_tests.exists()


def test_project_mismatch_is_rejected_by_real_service():
    run = make_run(make_project(make_user("ast_mismatch")))
    bundle, _inputs, _ids = prepare_ast_input(run)
    from core.ast_analysis import to_endpoint_summary
    from core.ast_analysis.source import read_directory
    from .h6_07_helpers import lab
    tree = read_directory(DRF_FIXTURES, "sample_app")
    summary, _ = to_endpoint_summary(lab("sample_app"), tree.fixtures, "sample_app")
    with pytest.raises(GenerationInputError) as exc:
        build_ast_bundle(summary, tree.fixtures, expected_project_id=run.project_id,
                         summary_project_id=run.project_id + 1000)
    assert exc.value.code == "AST_PROJECT_MISMATCH"


def test_project_mismatch_through_task_marks_run_failed(monkeypatch):
    from core import ast_analysis
    real = ast_analysis.analyze_project

    def other_project(project, run=None, limits=None):
        outcome = real(project, run, limits)
        outcome.report["context"]["project_id"] = project.pk + 999  # başka projenin çıktısı
        return outcome
    monkeypatch.setattr(ast_analysis, "analyze_project", other_project)
    run = make_run(make_project(make_user("ast_mm_task")))
    assert _run_task(run)["error_code"] == "AST_PROJECT_MISMATCH"
    assert not GeneratedTest.objects.filter(analysis_run=run).exists()


def test_controlled_fixture_mode_is_explicit_and_labelled(settings):
    settings.GENERATION_INPUT_SOURCE = "controlled_fixture"
    run = make_run(make_project(make_user("ast_ctrl")))
    _run_task(run)
    summary = run.processing_metadata["generation"]["inputs"]["endpoint_summary"]
    assert run.status == "GENERATED" and summary["source_kind"] == "manual_fixture_metadata"
    assert run.ast_results == {} and not Endpoint.objects.filter(analysis_run=run).exists()

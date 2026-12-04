"""H6-06 / Issue #50 — AI servis entegrasyonunun uçtan uca kontrolü.

Gerçek AST (H6-07) → proje referansı / kontrollü ground truth → H6-01 üretimi → H6-04 doğrulaması → H6-03
PostgreSQL kayıtları → API. İki farklı Django/DRF projesi kullanılır: ``sample_app`` (H3-01) ve farklı URL/view/
model adlarına sahip ``kutuphane_api``. LLM yolu **sahte istemciyle** (``ScriptedClient``) sınanır; bu
dosyada gerçek sağlayıcı çağrısı yoktur (gerçek Groq çağrısı ayrı prova betiğindedir)."""
import hashlib
import logging

import pytest
from django.db.models.signals import post_save

from core import tasks
from core.generation import service
from core.generation.ast_input import benchmark_source_digest, build_ast_bundle, rooted_digest
from core.generation.inputs import GenerationInputError
from core.generation.providers import LLMProviderError
from core.models import AnalysisRun, Endpoint, GeneratedTest, LlmCall, ReferenceRequirement, TestExecution

from .conftest import make_project, make_run
from .h6_02_helpers import (ALLOWED_GROQ, ALL_CANARIES, CANARY_DB_URL, CANARY_PASSWORD, LIST, REQS,
                            assert_no_canary, body_text, client_for, make_user)
from .h6_06_helpers import (KUTUPHANE, KUTUPHANE_REFERENCE, SAMPLE_REFERENCE, ScriptedClient, archive_project,
                            kutuphane_project, reference_items, upload_references)
from .h6_07_helpers import DRF_FIXTURES, SAMPLE_APP, zip_dir

pytestmark = pytest.mark.django_db
FIVE = {"GET", "POST", "PUT", "PATCH", "DELETE"}


@pytest.fixture(autouse=True)
def _private_storage(tmp_path, settings):
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"


@pytest.fixture
def no_enqueue(monkeypatch):
    calls = []
    monkeypatch.setattr(tasks.run_test_generation, "delay",
                        lambda run_id, **kw: calls.append(run_id) or type("R", (), {"id": f"t-{run_id}"})())
    return calls


@pytest.fixture
def use_client(monkeypatch):
    def install(client):
        monkeypatch.setattr(service, "build_client", lambda provider, model=None: client)
        return client
    return install


def _refused_without_reference(api, project):
    """Hafta 6 nihai denetimi: referanssız, sample_app olmayan projede API 400 `reference_missing` döner;
    analiz kaydı ve Celery işi oluşmaz."""
    before = AnalysisRun.objects.count()
    resp = api.post(LIST, {"project": project.pk, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 400, resp.json()
    body = resp.json()
    assert body["code"] == "validation_error" and "ACCESS_RULE" in body["errors"]["project"][0]
    assert AnalysisRun.objects.count() == before
    return body


def _task_defence(project):
    """API atlanırsa (ör. ORM ile kurulan kayıt) görevdeki kontrol aynı kodla durdurur (savunma katmanı)."""
    _out, run = _execute(make_run(project, requirements_snapshot=[]).pk)
    return run


def _start(api, project_id, method="RULE_BASED", **extra):
    resp = api.post(LIST, {"project": project_id, "method": method, **extra}, format="json")
    assert resp.status_code == 201, resp.json()
    return resp.json()["id"]


def _execute(run_id):
    out = tasks.run_test_generation.apply(args=[run_id]).get()
    return out, AnalysisRun.objects.get(pk=run_id)


def _kutuphane_with_reference(name, items=None):
    owner = make_user(name)
    api = client_for(owner)
    project = kutuphane_project(owner)
    upload_references(api, project.pk, reference_items() if items is None else items)
    return owner, api, project


def _spec(code):
    item = next(i for i in reference_items() if i["requirement_code"] == code)
    return item["specification"]["expected_status_by_role"]


# ------------------------------------------------------------------ §5: iki proje, dört referans durumu

def test_second_project_generates_from_its_own_reference_and_real_ast(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_ktp")
    run_id = _start(api, project.pk)
    out, run = _execute(run_id)
    assert out["status"] == run.status == "GENERATED"
    inputs = run.processing_metadata["generation"]["inputs"]
    assert inputs["input_source"] == "ast_analysis" and inputs["reference"]["source"] == "project_reference"
    tests = list(GeneratedTest.objects.filter(analysis_run=run))
    codes = {t.requirement_code.split("-")[0] + "-" + t.requirement_code.split("-")[1] for t in tests}
    # H7-05 (#56, H703-D04): modeli olmayan IstatistikView (KTP-07) artık desteklenir ve üretilir.
    assert codes == {"KTP-01", "KTP-02", "KTP-03", "KTP-04", "KTP-05", "KTP-06", "KTP-07"}
    assert {t.generation_metadata["http_method"] for t in tests} == FIVE
    assert all("/api/kitaplar/" in t.source_code or "kitap-" in t.source_code or "/api/istatistik/" in t.source_code
               for t in tests)
    assert not any("article" in t.source_code for t in tests)


def test_expected_status_comes_only_from_reference_not_from_ast(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_ktp_status")
    _out, run = _execute(_start(api, project.pk))
    role_label = {"anonymous": "anonim", "user": "kullanici", "owner": "sahip", "admin": "yonetici"}
    for t in GeneratedTest.objects.filter(analysis_run=run):
        code = "-".join(t.requirement_code.split("-")[:2])
        assert t.expected_status == _spec(code)[role_label[t.role]]
        assert f"== {t.expected_status}" in t.source_code


def test_reference_roles_map_to_fixture_users_deterministically(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_ktp_roles")
    _out, run = _execute(_start(api, project.pk))
    entries = {e["scenario_id"]: e for e in run.processing_metadata["generation"]["inputs"]["reference"]["entries"]}
    assert entries["KTP-04-USER"]["user"] == "okur_mehmet"      # kitap 1'in sahibi değil
    assert entries["KTP-04-OWNER"]["user"] == "okur_ayse"       # kitap 1'in sahibi (fixture)
    assert entries["KTP-04-ADMIN"]["user"] == "kutuphane_yonetici"
    assert entries["KTP-06-OWNER"]["user"] == "okur_mehmet"     # kitap 2'nin sahibi
    assert entries["KTP-04-ANONYMOUS"]["user"] is None


def test_modelless_endpoint_in_reference_generates_role_cases_without_resource_checks(no_enqueue):
    # H7-05 (#56, H703-D04): önceki beklenti "modeli olmayan uç desteklenmez (KTP-07 üretilmez)" idi. Bu, kaynak
    # gerektirmeyen rol tabanlı erişim kurallarının (BFLA) hiç sınanamamasına yol açıyordu. Artık uç desteklenir;
    # model bilinmediği için kayıt sayımı/anlık görüntü gibi yan etki denetimleri UYDURULMAZ.
    _owner, api, project = _kutuphane_with_reference("h606_ktp_unsup")
    _out, run = _execute(_start(api, project.pk))
    ktp7 = list(GeneratedTest.objects.filter(analysis_run=run, requirement_code__startswith="KTP-07"))
    assert ktp7 and all(t.endpoint and t.endpoint.path == "/api/istatistik/" for t in ktp7)
    assert all("model_count(" not in t.source_code and "snapshot(" not in t.source_code for t in ktp7)
    ep = Endpoint.objects.get(analysis_run=run, path="/api/istatistik/")
    assert ep.is_supported is True


def test_generated_tests_link_to_second_project_endpoints(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_ktp_link")
    _out, run = _execute(_start(api, project.pk))
    linked = GeneratedTest.objects.filter(analysis_run=run, endpoint__isnull=False)
    assert linked.count() == GeneratedTest.objects.filter(analysis_run=run).count() > 0
    # H7-05 (#56, H703-D04): KTP-07 artık /api/istatistik/ (IstatistikView) ucuna bağlanır.
    assert {t.endpoint.path for t in linked} <= {"/api/kitaplar/", "/api/kitaplar/{pk}/", "/api/istatistik/"}
    assert {t.endpoint.view_name for t in linked} <= {"kutuphane.views.KitapViewSet", "kutuphane.views.IstatistikView"}


def test_case1_project_without_reference_fails_reference_missing(no_enqueue):
    owner = make_user("h606_noref")
    project = kutuphane_project(owner)
    _refused_without_reference(client_for(owner), project)
    run = _task_defence(project)
    assert run.status == "FAILED" and run.error_code == "REFERENCE_MISSING"
    assert not GeneratedTest.objects.filter(analysis_run=run).exists()
    assert not LlmCall.objects.filter(analysis_run=run).exists()
    assert Endpoint.objects.filter(analysis_run=run).count() == 8  # AST yine kaydedildi (izlenebilir)


def test_case2_invalid_reference_json_is_rejected_and_not_stored():
    owner = make_user("h606_badref")
    api = client_for(owner)
    project = kutuphane_project(owner)
    bad = {"requirement_code": "KTP-X", "category": "ACCESS_RULE", "title": "x", "expected_result": "x",
           "project": project.pk, "specification": {"schema_version": 1, "endpoint": "/api/kitaplar/",
                                                    "method": "TRACE", "expected_status_by_role": {"anonim": 401}}}
    assert api.post(REQS, bad, format="json").status_code == 400
    bad["specification"] = {**bad["specification"], "method": "GET", "fazla": 1}
    assert api.post(REQS, bad, format="json").status_code == 400
    assert not ReferenceRequirement.objects.filter(project=project).exists()


def test_case2_reference_not_matching_project_fails_reference_invalid(no_enqueue):
    items = [{"requirement_code": "SIP-01", "category": "ACCESS_RULE", "title": "Sipariş listesi",
              "expected_result": "401", "specification": {"schema_version": 1, "endpoint": "/api/siparisler/",
                                                          "method": "GET",
                                                          "expected_status_by_role": {"anonim": 401}}}]
    _owner, api, project = _kutuphane_with_reference("h606_mismatch", items)
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "FAILED" and run.error_code == "REFERENCE_INVALID"
    assert "UNRESOLVED_ROUTE" in str(run.processing_metadata["failure"])
    assert not GeneratedTest.objects.filter(analysis_run=run).exists()


def test_partial_reference_mismatch_is_reported_not_hidden(no_enqueue):
    items = reference_items() + [
        {"requirement_code": "SIP-01", "category": "ACCESS_RULE", "title": "Olmayan uç",
         "expected_result": "401", "specification": {"schema_version": 1, "endpoint": "/api/siparisler/",
                                                     "method": "GET", "expected_status_by_role": {"anonim": 401}}},
        {"requirement_code": "KTP-90", "category": "ACCESS_RULE", "title": "Tanınmayan rol",
         "expected_result": "200", "specification": {"schema_version": 1, "endpoint": "/api/kitaplar/",
                                                     "method": "GET", "expected_status_by_role": {"misafir_okur": 200}}},
        {"requirement_code": "KTP-91", "category": "ACCESS_RULE", "title": "Şablon yol",
         "expected_result": "401", "specification": {"schema_version": 1, "endpoint": "/api/kitaplar/{pk}/",
                                                     "method": "DELETE", "expected_status_by_role": {"anonim": 401}}},
    ]
    _owner, api, project = _kutuphane_with_reference("h606_partial", items)
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "GENERATED"
    ref = run.processing_metadata["generation"]["inputs"]["reference"]
    skipped = {e["scenario_id"]: e["code"] for e in ref["entries"]
               if e["status"] == "SKIPPED" and not e["scenario_id"].startswith("KTP-07")}
    assert skipped == {"SIP-01-ANONYMOUS": "UNRESOLVED_ROUTE", "KTP-90-MISAFIR-OKUR": "UNKNOWN_ROLE",
                       "KTP-91-ANONYMOUS": "MISSING_ROUTE_PARAM"}
    assert not GeneratedTest.objects.filter(analysis_run=run, requirement_code__startswith="SIP").exists()


def test_case3_valid_reference_without_fixture_data_generates_only_fixture_free_cases(no_enqueue):
    owner = make_user("h606_nofx")
    api = client_for(owner)
    data = zip_dir(KUTUPHANE)
    import io
    import zipfile
    src, buf = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
    with zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            if "/fixtures/" not in info.filename:
                dst.writestr(info, src.read(info))
    project = archive_project(owner, buf.getvalue())
    upload_references(api, project.pk, reference_items())
    _out, run = _execute(_start(api, project.pk))
    # H7-05 (#56, H703-D01): fixture'sız projede yalnızca fixture GEREKTİRMEYEN vakalar (anonim, kaynaksız)
    # üretilir; kullanıcı/kaynak gerektirenler gerekçeli atlanır. Kayıt uydurulmaz. (Önceki beklenti: tüm analiz
    # FIXTURE_DATA_MISSING ile düşer — fixture'ı olmayan veya model bağlanmamış projeleri hiç sınamıyordu.)
    tests = GeneratedTest.objects.filter(analysis_run=run)
    assert run.status == "GENERATED" and tests.exists()
    assert all(t.role == "anonymous" for t in tests)
    skipped = {e["code"] for e in run.processing_metadata["generation"]["inputs"]["reference"]["entries"]
               if e["status"] == "SKIPPED"}
    assert skipped <= {"MISSING_FIXTURE_USER", "MISSING_SCENARIO_DATA"} and "MISSING_FIXTURE_USER" in skipped


def test_case4_sample_app_without_reference_uses_controlled_ground_truth(no_enqueue):
    owner = make_user("h606_sample")
    _out, run = _execute(_start(client_for(owner), make_project(owner).pk))
    ref = run.processing_metadata["generation"]["inputs"]["reference"]
    assert run.status == "GENERATED" and ref["source"] == "benchmark_ground_truth"
    assert GeneratedTest.objects.filter(analysis_run=run).count() == 38


def test_sample_app_with_project_reference_prefers_project_reference(no_enqueue):
    owner = make_user("h606_sample_ref")
    api = client_for(owner)
    project = make_project(owner)
    upload_references(api, project.pk, reference_items(SAMPLE_REFERENCE))
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "GENERATED"
    assert run.processing_metadata["generation"]["inputs"]["reference"]["source"] == "project_reference"
    tests = GeneratedTest.objects.filter(analysis_run=run)
    assert {t.requirement_code.split("-")[0] for t in tests} == {"ART"}  # benchmark senaryosu karışmaz
    assert {t.generation_metadata["http_method"] for t in tests} == FIVE


def test_modified_sample_app_is_not_treated_as_benchmark(no_enqueue):
    """Kontrollü küme yalnızca içerik özeti birebir aynı sample_app'e uygulanır (sessiz fallback yok)."""
    owner = make_user("h606_sample_mod")
    data = zip_dir(SAMPLE_APP)
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            content = src.read(info)
            if info.filename == "catalog/views.py":
                content += b"\n# degistirildi\n"
            dst.writestr(info, content)
    project = archive_project(owner, buf.getvalue())
    _refused_without_reference(client_for(owner), project)
    run = _task_defence(project)
    assert run.status == "FAILED" and run.error_code == "REFERENCE_MISSING"


def test_benchmark_identity_ignores_zip_top_folder():
    from core.ast_analysis.source import read_archive
    import io
    for prefix in ("", "sample_app/", "baska_ad/"):
        tree = read_archive(io.BytesIO(zip_dir(SAMPLE_APP, prefix)))
        assert rooted_digest(tree, prefix.rstrip("/")) == benchmark_source_digest()


@pytest.mark.real_enqueue
def test_uploaded_second_project_zip_through_api_with_eager_celery(settings):
    from django.core.files.uploadedfile import SimpleUploadedFile
    from config.celery import app
    owner = make_user("h606_api_zip")
    api = client_for(owner)
    resp = api.post("/api/projects/", {"name": "Kütüphane", "archive": SimpleUploadedFile(
        "kutuphane.zip", zip_dir(KUTUPHANE, "kutuphane_api/"), content_type="application/zip")}, format="multipart")
    assert resp.status_code == 201, resp.json()
    upload_references(api, resp.json()["id"], reference_items())
    prev = app.conf.task_always_eager, app.conf.task_eager_propagates
    app.conf.task_always_eager = app.conf.task_eager_propagates = True
    try:
        created = api.post(LIST, {"project": resp.json()["id"], "method": "RULE_BASED"}, format="json")
    finally:
        app.conf.task_always_eager, app.conf.task_eager_propagates = prev
    assert created.status_code == 201 and created.json()["status"] == "GENERATED"
    detail = api.get(f"{LIST}{created.json()['id']}/").json()
    assert detail["status"] == "GENERATED"


def test_reference_snapshot_is_frozen_at_run_creation(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_snapshot")
    run_id = _start(api, project.pk)
    ReferenceRequirement.objects.filter(project=project, category="ACCESS_RULE").update(is_active=False)
    _out, run = _execute(run_id)
    assert run.status == "GENERATED"  # çalıştırma kendi anlık görüntüsüyle üretir
    assert run.processing_metadata["generation"]["inputs"]["reference"]["access_rules"] == 7


def test_source_and_reference_files_are_not_modified(no_enqueue):
    files = sorted(p for p in KUTUPHANE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    files += [KUTUPHANE_REFERENCE, SAMPLE_REFERENCE, DRF_FIXTURES.parent / "reference_cases/ground_truth.json"]
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in files]
    _owner, api, project = _kutuphane_with_reference("h606_hash")
    _execute(_start(api, project.pk))
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in files] == before


def test_ast_project_mismatch_with_real_second_project_context():
    from core.ast_analysis import analyze_source, to_endpoint_summary
    from core.ast_analysis.source import read_directory
    tree = read_directory(KUTUPHANE.parent, "kutuphane_api")
    report = analyze_source(tree, {"project_id": 11})
    summary, _ = to_endpoint_summary(report, tree.fixtures, "kutuphane_api")
    rules = [dict(i, is_active=True) for i in reference_items() if i["category"] == "ACCESS_RULE"]
    with pytest.raises(GenerationInputError) as exc:
        build_ast_bundle(summary, tree.fixtures, expected_project_id=12, summary_project_id=11, references=rules)
    assert exc.value.code == "AST_PROJECT_MISMATCH"
    bundle, inputs = build_ast_bundle(summary, tree.fixtures, expected_project_id=11, summary_project_id=11,
                                      references=rules)
    assert inputs["reference"]["source"] == "project_reference" and len(bundle.rb_cases) == len(bundle.llm_cases)


# ------------------------------------------------------------------ §7: durum geçişleri (enstrümantasyon)

def test_state_transitions_are_observed_in_order(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_states")
    run_id = _start(api, project.pk)
    seen = []

    def spy(sender, instance, **kw):
        if instance.pk == run_id and (not seen or seen[-1] != instance.status):
            seen.append(instance.status)
    post_save.connect(spy, sender=AnalysisRun)
    try:
        _execute(run_id)
    finally:
        post_save.disconnect(spy, sender=AnalysisRun)
    assert seen == ["ANALYZING", "GENERATING", "GENERATED"]
    run = AnalysisRun.objects.get(pk=run_id)
    assert run.celery_task_id == f"t-{run_id}" and run.started_at and run.finished_at


# ------------------------------------------------------------------ §8/§11: yöntemler ve sağlayıcılar (sahte istemci)

def test_direct_llm_on_second_project_records_calls_and_provider(no_enqueue, use_client):
    client = use_client(ScriptedClient())
    _owner, api, project = _kutuphane_with_reference("h606_llm")
    _out, run = _execute(_start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ))
    tests = GeneratedTest.objects.filter(analysis_run=run)
    assert run.status == "GENERATED" and run.processing_metadata["generation"]["method_used"] == "DIRECT_LLM"
    assert tests.count() == len(client.prompts) == LlmCall.objects.filter(analysis_run=run, status="SUCCESS").count()
    assert all(t.generation_method == "LLM" and t.validation_status == "VALID" for t in tests)
    assert set(LlmCall.objects.filter(analysis_run=run).values_list("provider", flat=True)) == {"GROQ"}
    assert any('reverse("kitap-detail"' in p or "kitap-detail" in p for p in client.prompts)
    assert not any("is_known_flaw" in p or "observed_flawed_status" in p for p in client.prompts)


def test_hybrid_replaces_invalid_llm_output_with_rule_based(no_enqueue, use_client):
    use_client(ScriptedClient(broken=True))
    _owner, api, project = _kutuphane_with_reference("h606_hybrid")
    _out, run = _execute(_start(api, project.pk, "HYBRID", llm_provider="GROQ", llm_model=ALLOWED_GROQ))
    gen = run.processing_metadata["generation"]
    tests = GeneratedTest.objects.filter(analysis_run=run)
    assert run.status == "GENERATED" and gen["method_used"] == "HYBRID"
    assert set(tests.values_list("generation_method", flat=True)) == {"RULE_BASED"}
    assert all(t.validation_status == "VALID" for t in tests)
    assert any("Hibrit" in d for d in gen["diagnostics"])


def test_connection_error_falls_back_with_full_metadata(no_enqueue, use_client):
    use_client(ScriptedClient(raises=LLMProviderError("connection", "bağlantı reddedildi")))
    _owner, api, project = _kutuphane_with_reference("h606_fallback")
    _out, run = _execute(_start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ))
    gen = run.processing_metadata["generation"]
    assert run.status == "GENERATED" and gen["fallback_applied"] is True
    assert gen["method_requested"] == "DIRECT_LLM" and gen["method_used"] == "RULE_BASED"
    assert gen["error_kind"] == "connection"
    calls = LlmCall.objects.filter(analysis_run=run)
    assert list(calls.values_list("status", flat=True)) == ["ERROR"]  # başarılı çağrı uydurulmadı
    assert calls[0].prompt_tokens is None and calls[0].completion_tokens is None


def test_timeout_without_fallback_fails_without_tests(no_enqueue, use_client, settings):
    # Sağlayıcı "yapılandırılmış" görünsün diye yer tutucu (gerçek anahtar değil; istemci zaten sahte).
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS,
                              "groq": {**settings.LLM_PROVIDERS["groq"], "api_key": "yer-tutucu-anahtar-degil"}}
    use_client(ScriptedClient(raises=LLMProviderError("timeout", "zaman aşımı")))
    _owner, api, project = _kutuphane_with_reference("h606_timeout")
    _out, run = _execute(_start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ,
                                fallback_enabled=False))
    assert run.status == "FAILED" and run.error_code == "LLM_TIMEOUT"
    assert not GeneratedTest.objects.filter(analysis_run=run).exists()
    assert list(LlmCall.objects.filter(analysis_run=run).values_list("status", flat=True)) == ["TIMEOUT"]


def test_unconfigured_gemini_is_controlled_fallback(no_enqueue, settings):
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS,
                              "gemini": {**settings.LLM_PROVIDERS["gemini"], "api_key": ""}}
    _owner, api, project = _kutuphane_with_reference("h606_gemini")
    run_id = _start(api, project.pk, "HYBRID", llm_provider="GEMINI",
                    llm_model=settings.LLM_PROVIDERS["gemini"]["model"])
    _out, run = _execute(run_id)
    gen = run.processing_metadata["generation"]
    assert run.status == "GENERATED" and gen["fallback_applied"] and gen["method_used"] == "RULE_BASED"
    assert not LlmCall.objects.filter(analysis_run=run, status="SUCCESS").exists()


# ------------------------------------------------------------------ §9: doğrulama ve tek onarım

def test_repaired_llm_output_keeps_original_separately(no_enqueue, use_client):
    use_client(ScriptedClient(fenced_prose=True))
    _owner, api, project = _kutuphane_with_reference("h606_repair")
    _out, run = _execute(_start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ))
    t = GeneratedTest.objects.filter(analysis_run=run).first()
    # H6-03 eşlemesi: onarılmış geçerli çıktı VALID + repair_count=1; ilk üretim ayrı alanda.
    assert t.repair_count == 1 and t.validation_status == "VALID"
    assert t.generation_metadata["validation"]["repair_applied"] is True
    assert t.original_source_code.startswith("İşte test") and t.source_code.startswith("import pytest")
    assert t.code_sha256 == hashlib.sha256(t.source_code.encode()).hexdigest()


def test_unrepairable_llm_output_is_never_execution_ready(no_enqueue, use_client):
    use_client(ScriptedClient(broken=True))
    _owner, api, project = _kutuphane_with_reference("h606_invalid")
    _out, run = _execute(_start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ))
    # Hiçbir LLM çıktısı geçerli değil → fallback (varsayılan açık) kural tabanlıya döner; geçersiz kod
    # "çalıştırmaya hazır" olarak kaydedilmez.
    gen = run.processing_metadata["generation"]
    assert gen["error_kind"] == "invalid_output" and gen["method_used"] == "RULE_BASED"
    assert not GeneratedTest.objects.filter(analysis_run=run, validation_status="VALID",
                                            generation_method="LLM").exists()


def test_generated_is_not_executed_or_completed(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_noexec")
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "GENERATED" and run.status != "COMPLETED"
    assert not TestExecution.objects.filter(generated_test__analysis_run=run).exists()
    body = api.get(f"/api/generated-tests/?analysis_run={run.pk}").json()
    rows = body["results"] if isinstance(body, dict) else body
    assert rows and all(not r.get("latest_execution") for r in rows)


# ------------------------------------------------------------------ §10: idempotency ve geri alma

def test_redelivery_does_not_duplicate_rows(no_enqueue):
    _owner, api, project = _kutuphane_with_reference("h606_redeliver")
    run_id = _start(api, project.pk)
    _execute(run_id)
    counts = (GeneratedTest.objects.filter(analysis_run_id=run_id).count(),
              Endpoint.objects.filter(analysis_run_id=run_id).count())
    out, run = _execute(run_id)
    assert out.get("skipped") and run.status == "GENERATED"
    assert counts == (GeneratedTest.objects.filter(analysis_run_id=run_id).count(),
                      Endpoint.objects.filter(analysis_run_id=run_id).count())


def test_persistence_failure_rolls_back_tests(no_enqueue, monkeypatch):
    _owner, api, project = _kutuphane_with_reference("h606_rollback")
    run_id = _start(api, project.pk)

    def boom(*a, **k):
        raise RuntimeError("yazma hatası")
    monkeypatch.setattr(tasks, "_persist_llm_calls", boom)
    with pytest.raises(RuntimeError):
        _execute(run_id)
    run = AnalysisRun.objects.get(pk=run_id)
    assert run.status == "FAILED" and run.error_code == "TASK_ERROR"
    assert not GeneratedTest.objects.filter(analysis_run=run).exists()  # kısmi test kaydı kalmadı


# ------------------------------------------------------------------ §13: sahiplik ve sızıntı

def test_second_user_cannot_reach_first_users_second_project_artifacts(no_enqueue):
    _owner, api_a, project = _kutuphane_with_reference("h606_owner_a")
    _out, run = _execute(_start(api_a, project.pk))
    test_id = GeneratedTest.objects.filter(analysis_run=run).values_list("pk", flat=True)[0]
    ref_id = ReferenceRequirement.objects.filter(project=project).values_list("pk", flat=True)[0]
    api_b = client_for(make_user("h606_owner_b"))
    assert api_b.get(f"{LIST}{run.pk}/").status_code == 404
    assert api_b.get(f"/api/generated-tests/{test_id}/").status_code == 404
    assert api_b.get(f"{REQS}{ref_id}/").status_code == 404
    # H7-05 (#56, H703-OWN-01): başkasının analiziyle filtreleme artık boş liste değil 404 (ayrıntı uçlarıyla aynı).
    assert api_b.get(f"/api/generated-tests/?analysis_run={run.pk}").status_code == 404
    before = AnalysisRun.objects.count()
    assert api_b.post(LIST, {"project": project.pk, "method": "RULE_BASED"}, format="json").status_code in (400, 404)
    assert AnalysisRun.objects.count() == before


def test_secrets_in_second_project_never_leak(no_enqueue, caplog):
    import io
    import zipfile
    owner = make_user("h606_canary")
    api = client_for(owner)
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(zip_dir(KUTUPHANE))) as src, zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            content = src.read(info)
            if info.filename.endswith("settings.py"):
                content += (f'\nSECRET_KEY = "{ALL_CANARIES[0]}"\nDATABASE_URL = "{CANARY_DB_URL}"\n'
                            f'EMAIL_HOST_PASSWORD = "{CANARY_PASSWORD}"\n').encode()
            dst.writestr(info, content)
    project = archive_project(owner, buf.getvalue())
    upload_references(api, project.pk, reference_items())
    caplog.set_level(logging.DEBUG)
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "GENERATED"
    assert_no_canary(str(run.ast_results) + str(run.processing_metadata))
    assert_no_canary(body_text(api.get(f"{LIST}{run.pk}/")))
    assert_no_canary(body_text(api.get(f"/api/generated-tests/?analysis_run={run.pk}")))
    assert_no_canary(caplog.text)
    assert_no_canary("".join(GeneratedTest.objects.filter(analysis_run=run).values_list("source_code", flat=True)))


# ------------------------------------------------------------------ §5: H5-06 demo uyumu

DEMO = DRF_FIXTURES.parents[1] / "docs/demo/h5-06/demo-verileri"


def test_h5_06_demo_archive_and_reference_generate_through_real_ast(no_enqueue):
    import json
    owner = make_user("h606_demo")
    api = client_for(owner)
    project = archive_project(owner, (DEMO / "ornek-proje.zip").read_bytes())
    upload_references(api, project.pk, json.loads((DEMO / "referans-gereksinimler.json").read_text("utf-8")))
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "GENERATED"
    tests = GeneratedTest.objects.filter(analysis_run=run)
    assert {t.generation_metadata["http_method"] for t in tests} == FIVE
    assert {t.requirement_code.rsplit("-", 1)[0] for t in tests} == {
        "REQ-ART-LIST", "REQ-ART-CREATE", "REQ-ART-REPLACE", "REQ-ART-PATCH", "REQ-ART-DELETE"}
    assert run.ast_results["project_root"] == "ornek-proje"


def test_h5_06_demo_archive_without_reference_is_reference_missing(no_enqueue):
    owner = make_user("h606_demo_noref")
    project = archive_project(owner, (DEMO / "ornek-proje.zip").read_bytes())
    _refused_without_reference(client_for(owner), project)
    run = _task_defence(project)
    assert run.status == "FAILED" and run.error_code == "REFERENCE_MISSING"
    assert not GeneratedTest.objects.filter(analysis_run=run).exists()


def test_early_reference_check_allows_unmodified_sample_app_without_reference(no_enqueue):
    """Erken kontrol kontrollü sample_app'i (ZIP üst klasörü ne olursa olsun) engellemez."""
    owner = make_user("h606_early_sample")
    api = client_for(owner)
    for prefix in ("", "baska_ad/"):
        project = archive_project(owner, zip_dir(SAMPLE_APP, prefix), name=f"s{len(prefix)}.zip")
        _start(api, project.pk)


def test_early_reference_check_accepts_project_with_access_rule(no_enqueue):
    owner, api, project = _kutuphane_with_reference("h606_early_ref")
    assert AnalysisRun.objects.get(pk=_start(api, project.pk)).status == "QUEUED"


def test_early_reference_check_ignores_inactive_and_non_access_rules(no_enqueue):
    owner = make_user("h606_early_inactive")
    api = client_for(owner)
    project = kutuphane_project(owner)
    upload_references(api, project.pk, reference_items()[:5])
    ReferenceRequirement.objects.filter(project=project, category="ACCESS_RULE").update(is_active=False)
    assert ReferenceRequirement.objects.filter(project=project, is_active=True).exists()  # yalnız ROLE kayıtları
    _refused_without_reference(api, project)


def test_early_reference_check_leaves_unreadable_source_to_task(no_enqueue):
    """Kaynak okunamıyorsa erken kontrol uydurma hata vermez; kesin AST hata kodu görevden gelir."""
    owner = make_user("h606_early_missing")
    project = make_project(owner, source_directory="yok_boyle_dizin")
    run = AnalysisRun.objects.get(pk=_start(client_for(owner), project.pk))
    assert run.status == "QUEUED"

"""H7-01 / Issue #52 — frontend MVP'nin kullandığı salt-okunur sunum API'leri.

* ``GET /api/analysis-runs/{id}/ast/``: kaydedilmiş gerçek AST sonucu (H6-07), bilinmeyen değerler korunur.
* ``AnalysisRunDetail.generation``: istenen/kullanılan yöntem-sağlayıcı-model ve fallback özeti.
* ``GET /api/analysis-runs/generation-options/``: sunucu izin listesi (anahtar/adres yok).

LLM yolu sahte istemciyle (``ScriptedClient``) sınanır; bu **gerçek sağlayıcı çağrısı değildir**."""
import json

import pytest

from core.generation import service
from core.generation.providers import LLMProviderError
from core.models import AnalysisRun

from . import h6_06_helpers as h
from .conftest import make_project, make_run
from .h6_02_helpers import ALLOWED_GROQ, CANARY_GROQ, LIST, client_for, make_user
from .test_h6_06_end_to_end import _execute, _kutuphane_with_reference, _start

pytestmark = pytest.mark.django_db
FIVE = {"GET", "POST", "PUT", "PATCH", "DELETE"}
OPTIONS = LIST + "generation-options/"


@pytest.fixture(autouse=True)
def _private_storage(tmp_path, settings):
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"


@pytest.fixture(autouse=True)
def _no_enqueue(monkeypatch):
    from core import tasks
    monkeypatch.setattr(tasks.run_test_generation, "delay",
                        lambda run_id, **kw: type("R", (), {"id": f"t-{run_id}"})())


@pytest.fixture
def use_client(monkeypatch):
    def install(client):
        monkeypatch.setattr(service, "build_client", lambda provider, model=None: client)
        return client
    return install


def _ast(api, run_id):
    resp = api.get(f"{LIST}{run_id}/ast/")
    assert resp.status_code == 200, resp.content
    return resp.json()


def _generated_sample_run(name):
    owner = make_user(name)
    api = client_for(owner)
    run_id = _start(api, make_project(owner).pk)  # kontrollü sample_app (izinli dizin)
    _execute(run_id)
    return owner, api, run_id


# ------------------------------------------------------------------------------------------ AST

def test_ast_endpoint_returns_real_operations_for_all_five_methods():
    _owner, api, run_id = _generated_sample_run("h701_ast")
    body = _ast(api, run_id)
    assert body["available"] is True and body["status"] == "complete"
    assert body["analyzer"]["mode"] == "static_ast_no_import_no_execution"
    assert {op["http_method"] for op in body["operations"]} == FIVE
    assert len(body["operations"]) == body["stats"]["operations"] == 12
    assert all(op["endpoint"] for op in body["operations"])  # Endpoint kayıtlarına bağlı


def test_ast_operation_carries_view_auth_and_permission_details():
    _owner, api, run_id = _generated_sample_run("h701_ast_detail")
    ops = {(o["path"], o["http_method"]): o for o in _ast(api, run_id)["operations"]}
    insecure = ops[("/api/insecure/articles/{pk}/", "DELETE")]
    assert insecure["view"]["type"] and insecure["view"]["file"].endswith(".py")
    assert insecure["authorization"]["permission_classes"] == ["IsAuthenticated"]
    assert insecure["authorization"]["object_level"] == "none"
    assert insecure["authentication"]["required_unsafe"] is True
    viewset = ops[("/api/articles/", "POST")]
    assert viewset["view"]["type"] == "ViewSet" and "CUSTOM_PERMISSION" in viewset["uncertainties"]


def test_ast_unknown_permission_stays_null_not_empty_list():
    owner = make_user("h701_unknown")
    run = make_run(make_project(owner))
    run.ast_results = {"status": "partial", "endpoints": [{
        "path": "/x/", "view": {"name": "V", "type": "function"},
        "operations": {"GET": {"authentication": {"classes": None}, "authorization": {"permission_classes": None},
                               "uncertainties": ["DYNAMIC_PERMISSIONS"]}}}]}
    run.save()
    op = _ast(client_for(owner), run.pk)["operations"][0]
    assert op["authorization"]["permission_classes"] is None  # bilinmiyor ≠ herkese açık
    assert op["authentication"]["classes"] is None
    assert op["endpoint"] is None and op["is_supported"] is None
    assert op["uncertainties"] == ["DYNAMIC_PERMISSIONS"]


def test_ast_settings_findings_are_not_verified_vulnerabilities():
    _owner, api, run_id = _generated_sample_run("h701_settings")
    findings = _ast(api, run_id)["settings_findings"]
    assert findings and all(f["verified_vulnerability"] is False for f in findings)
    assert any(f["rule"] == "ALLOWED_HOSTS_WILDCARD" for f in findings)


def test_ast_before_analysis_is_unavailable_not_empty_success():
    owner = make_user("h701_queued")
    run = make_run(make_project(owner))
    body = _ast(client_for(owner), run.pk)
    assert body["available"] is False and body["operations"] == [] and body["status"] is None


def test_failed_ast_reports_error_code_without_operations():
    owner = make_user("h701_failed_ast")
    run = make_run(make_project(owner))
    run.ast_results = {"schema_version": "1.0.0", "status": "failed", "endpoints": [],
                       "error": {"code": "AST_NOT_AVAILABLE", "reason": "arşiv yok"}}
    run.save()
    body = _ast(client_for(owner), run.pk)
    assert body["status"] == "failed" and body["error_code"] == "AST_NOT_AVAILABLE" and body["operations"] == []
    assert "reason" not in json.dumps(body)


def test_ast_of_another_users_run_is_404():
    _owner, _api, run_id = _generated_sample_run("h701_owner")
    other = client_for(make_user("h701_intruder"))
    assert other.get(f"{LIST}{run_id}/ast/").status_code == 404


def test_ast_requires_authentication():
    _owner, _api, run_id = _generated_sample_run("h701_anon")
    from rest_framework.test import APIClient
    assert APIClient().get(f"{LIST}{run_id}/ast/").status_code == 401


# ------------------------------------------------------------------------------------------ üretim özeti

def test_generation_summary_is_null_before_generation():
    owner = make_user("h701_gen_none")
    run = make_run(make_project(owner))
    body = client_for(owner).get(f"{LIST}{run.pk}/").json()
    assert body["generation"] is None


def test_rule_based_generation_summary():
    _owner, api, run_id = _generated_sample_run("h701_gen_rb")
    gen = api.get(f"{LIST}{run_id}/").json()["generation"]
    assert gen["method_requested"] == gen["method_used"] == "RULE_BASED"
    assert gen["fallback_applied"] is False and gen["llm_error_code"] == ""
    assert gen["provider_used"] is None and gen["model_used"] is None
    assert gen["generated_count"] > 0 and gen["ast"]["operations"] == 12


def test_llm_success_reports_actual_provider_and_model(use_client):
    use_client(h.ScriptedClient())
    _o, api, project = _kutuphane_with_reference("h701_gen_llm")
    run_id = _start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ)
    _execute(run_id)
    gen = api.get(f"{LIST}{run_id}/").json()["generation"]
    assert gen["method_used"] == "DIRECT_LLM" and gen["fallback_applied"] is False
    assert gen["provider_requested"] == gen["provider_used"] == "GROQ"
    assert gen["model_used"] == ALLOWED_GROQ


def test_generation_summary_exposes_prompt_version_and_call_settings(use_client):
    """H8-06 / #63 (H7-04 G-05, İST-13): tekrar deney için istem sürümü ve çağrı ayarları çalışma kaydında."""
    from core.generation.contracts import GenerationMethod

    client = h.ScriptedClient()
    client.temperature, client.max_tokens = 0.0, 1500  # LLMClient'ın gerçek varsayılanları
    use_client(client)
    _o, api, project = _kutuphane_with_reference("h806_gen_settings")
    run_id = _start(api, project.pk, "DIRECT_LLM", llm_provider="GROQ", llm_model=ALLOWED_GROQ)
    _execute(run_id)
    gen = api.get(f"{LIST}{run_id}/").json()["generation"]
    expected = service.generation_protocol(GenerationMethod.DIRECT_LLM)
    assert gen["protocol"] == expected and gen["protocol"]["prompt_version"]
    assert gen["llm_settings"] == [{"prompt_version": expected["prompt_version"], "temperature": 0.0,
                                    "max_tokens": 1500}]


def test_rule_based_summary_has_no_llm_settings():
    _owner, api, run_id = _generated_sample_run("h806_gen_rb_settings")
    gen = api.get(f"{LIST}{run_id}/").json()["generation"]
    assert gen["protocol"]["prompt_version"] is None and gen["protocol"]["security_policy"]
    assert gen["llm_settings"] == []


def test_fallback_shows_requested_vs_used_and_safe_reason(use_client):
    use_client(h.ScriptedClient(raises=LLMProviderError("connection", f"bağlantı reddedildi key={CANARY_GROQ}")))
    _o, api, project = _kutuphane_with_reference("h701_gen_fb")
    run_id = _start(api, project.pk, "HYBRID", llm_provider="GROQ", llm_model=ALLOWED_GROQ)
    _execute(run_id)
    body = api.get(f"{LIST}{run_id}/").json()
    gen = body["generation"]
    assert body["status"] == "GENERATED"
    assert gen["method_requested"] == "HYBRID" and gen["method_used"] == "RULE_BASED"
    assert gen["fallback_applied"] is True and gen["llm_error_code"] == "LLM_CONNECTION"
    assert gen["llm_error_message"] == "LLM sağlayıcısına bağlanılamadı."
    assert gen["provider_used"] is None  # başarılı LLM üretimi uydurulmadı
    raw = json.dumps(body, ensure_ascii=False)
    assert CANARY_GROQ not in raw and "bağlantı reddedildi" not in raw


def test_skipped_scenarios_are_reported():
    _o, api, project = _kutuphane_with_reference("h701_skipped")
    run_id = _start(api, project.pk)
    _execute(run_id)
    gen = api.get(f"{LIST}{run_id}/").json()["generation"]
    assert gen["input_source"] == "ast_analysis"
    assert all(set(s) == {"scenario_id", "code"} for s in gen["skipped_scenarios"])


def test_list_endpoint_does_not_carry_generation():
    _owner, api, _run_id = _generated_sample_run("h701_list")
    assert "generation" not in api.get(LIST).json()[0]


# ------------------------------------------------------------------------------------------ seçenekler

def test_generation_options_list_allowlist_without_secrets(settings):
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS,
                              "groq": {**settings.LLM_PROVIDERS["groq"], "api_key": CANARY_GROQ}}
    resp = client_for(make_user("h701_opts")).get(OPTIONS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["methods"] == ["RULE_BASED", "DIRECT_LLM", "HYBRID"] and body["default_method"] == "RULE_BASED"
    providers = {p["provider"]: p for p in body["providers"]}
    assert set(providers) == {"GROQ", "GEMINI", "OLLAMA"}
    assert providers["GROQ"]["default_model"] == ALLOWED_GROQ and ALLOWED_GROQ in providers["GROQ"]["models"]
    assert providers["GROQ"]["configured"] is True
    raw = json.dumps(body)
    assert CANARY_GROQ not in raw and "api_key" not in raw and "base_url" not in raw and "11434" not in raw


def test_generation_options_follow_server_allowlist(settings):
    settings.LLM_ALLOWED_MODELS = {**settings.LLM_ALLOWED_MODELS, "gemini": ["gemini/gemini-a", "gemini-b"]}
    body = client_for(make_user("h701_opts2")).get(OPTIONS).json()
    gemini = next(p for p in body["providers"] if p["provider"] == "GEMINI")
    assert gemini["models"] == ["gemini-a", "gemini-b"]  # önek temizlenir, sıra korunur
    assert gemini["default_model"] == "gemini-a"  # yapılandırılan varsayılan listede yoksa ilk izinli model


def test_generation_options_require_authentication():
    from rest_framework.test import APIClient
    assert APIClient().get(OPTIONS).status_code == 401


def test_options_path_is_not_parsed_as_run_id():
    owner = make_user("h701_route")
    assert client_for(owner).get(OPTIONS).status_code == 200
    assert AnalysisRun.objects.count() == 0

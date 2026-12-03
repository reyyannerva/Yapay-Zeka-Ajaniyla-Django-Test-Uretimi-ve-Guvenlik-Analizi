"""H6-02 / Issue #46 — başarılı API akışları ve OpenAPI sözleşmesi (test üretimi endpoint'i)."""
import json

import pytest
from drf_spectacular.drainage import GENERATOR_STATS
from drf_spectacular.generators import SchemaGenerator

from core.models import AnalysisRun, GeneratedTest

from .conftest import make_project
from .h6_02_helpers import ALLOWED_GROQ, LIST, client_for, delay_spy, make_user  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(scope="module")
def schema(django_db_blocker):
    with django_db_blocker.unblock():
        GENERATOR_STATS.reset()
        return json.loads(json.dumps(SchemaGenerator().get_schema(request=None, public=True), default=str))


def _create_op(schema):
    return schema["paths"]["/api/analysis-runs/"]["post"]


def _examples(schema, status):
    content = _create_op(schema)["responses"][str(status)]["content"]["application/json"]
    return {e["summary"]: e["value"] for e in content.get("examples", {}).values()}


def test_create_operation_documents_all_h6_02_statuses(schema):
    assert {"201", "400", "401", "409", "415", "429", "503"} <= set(_create_op(schema)["responses"])


def test_create_operation_documents_methods_providers_and_allowlist(schema):
    desc = _create_op(schema)["description"]
    for word in ("RULE_BASED", "DIRECT_LLM", "HYBRID", "GROQ", "GEMINI", "OLLAMA", "openai/gpt-oss-120b",
                 "queue_unavailable", "llm_provider_unavailable", "active_run_exists", "error_code"):
        assert word in desc


def test_documented_error_examples_equal_real_responses(schema, delay_spy):
    owner = make_user("openapi_sahibi")
    api = client_for(owner)
    pid = make_project(owner).id
    cases = {
        ("İzinli olmayan model", 400): lambda: api.post(LIST, {"project": pid, "method": "DIRECT_LLM",
                                                               "llm_provider": "GROQ", "llm_model": "gizli-model"},
                                                        format="json"),
        ("Bilinmeyen yöntem", 400): lambda: api.post(LIST, {"project": pid, "method": "MAGIC"}, format="json"),
        ("Kabul edilmeyen alan", 400): lambda: api.post(LIST, {"project": pid, "method": "RULE_BASED",
                                                              "api_key": "x"}, format="json"),
        ("Bozuk JSON", 400): lambda: api.post(LIST, "{", content_type="application/json"),
        ("Yanlış içerik türü", 415): lambda: api.post(LIST, "x", content_type="text/plain"),
    }
    for (name, status), call in cases.items():
        resp = call()
        assert resp.status_code == status, (name, resp.content[:200])
        assert resp.json() == _examples(schema, status)[name], name


def test_documented_409_example_equals_real_response(schema, delay_spy):
    owner = make_user("openapi_409")
    api = client_for(owner)
    pid = make_project(owner).id
    assert api.post(LIST, {"project": pid, "method": "RULE_BASED"}, format="json").status_code == 201
    resp = api.post(LIST, {"project": pid, "method": "RULE_BASED"}, format="json")
    assert resp.json() == _examples(schema, 409)["Projede aktif analiz var"]


def test_error_component_requires_code_and_detail(schema):
    comp = schema["components"]["schemas"]["DetailError"]
    assert set(comp["required"]) >= {"code", "detail"}


@pytest.mark.real_enqueue
def test_valid_requests_generate_end_to_end_in_eager_mode():
    """Gerçek H6-01 servisi + H6-04 doğrulama (eager Celery; ağ çağrısı yok: kural tabanlı)."""
    from config.celery import app
    owner = make_user("eager_sahibi")
    api = client_for(owner)
    prev = app.conf.task_always_eager, app.conf.task_eager_propagates
    app.conf.task_always_eager = app.conf.task_eager_propagates = True
    try:
        resp = api.post(LIST, {"project": make_project(owner).id, "method": "RULE_BASED"}, format="json")
    finally:
        app.conf.task_always_eager, app.conf.task_eager_propagates = prev
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "GENERATED" and body["generated_test_count"] > 0
    run = AnalysisRun.objects.get(pk=body["id"])
    assert run.celery_task_id and run.processing_metadata["generation"]["method_used"] == "RULE_BASED"
    tests = GeneratedTest.objects.filter(analysis_run=run)
    methods = {t.generation_metadata["http_method"] for t in tests}
    assert {"GET", "POST", "PUT", "PATCH", "DELETE"} <= methods
    assert all(t.repair_count <= 1 for t in tests)  # H6-04 en fazla bir düzeltme sınırı korunur


def test_successful_create_response_shape_is_unchanged(delay_spy):
    owner = make_user("sekil_sahibi")
    resp = client_for(owner).post(LIST, {"project": make_project(owner).id, "method": "HYBRID",
                                         "llm_provider": "GROQ", "llm_model": ALLOWED_GROQ}, format="json")
    assert resp.status_code == 201
    expected_keys = {"id", "project", "status", "method", "llm_provider", "llm_model", "fallback_enabled",
                     "celery_task_id", "coverage_percent", "error_code", "error_message", "created_at",
                     "started_at", "finished_at", "updated_at", "requirements_snapshot", "generated_test_count",
                     "progress",
                     # H7-01 / #52: eklemeli alan (üretim özeti); oluşturma anında üretim yapılmadığı için null.
                     "generation",
                     # H7-02 / #53: eklemeli alanlar (yürütme/güvenlik özeti); oluşturma anında ikisi de null.
                     "execution", "security"}
    assert set(resp.json()) == expected_keys  # H5-03 sözleşmesi + H7-01/H7-02 eklemeli alanlar; başka alan yok
    assert resp.json()["generation"] is None
    assert resp.json()["execution"] is None and resp.json()["security"] is None

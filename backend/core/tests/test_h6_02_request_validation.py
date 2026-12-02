"""H6-02 / Issue #46 — test üretimi API'si (POST /api/analysis-runs/) istek doğrulaması.

Her geçersiz istek için yalnızca durum kodu değil; standart hata kodu, alan bazlı ayrıntı, veritabanında
kayıt oluşmadığı ve Celery görevinin çağrılmadığı da doğrulanır.
"""
import json

import pytest

from core.models import AnalysisRun

from .h6_02_helpers import ALLOWED_GROQ, LIST, client_for, delay_spy, make_user, run_count  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner():
    return make_user("dogrulama_sahibi")


@pytest.fixture
def api(owner):
    return client_for(owner)


@pytest.fixture
def pid(owner):
    from .conftest import make_project
    return make_project(owner).id


def _rejected(resp, field, delay_spy, before, code="validation_error"):
    assert resp.status_code == 400, resp.content[:300]
    body = resp.json()
    assert body["code"] == code
    assert isinstance(body["detail"], str) and body["detail"]
    if field is not None:
        assert field in body["errors"], body
        assert field in body  # geriye dönük uyumlu üst düzey alan hatası (H5-03 frontend)
    assert run_count() == before, "geçersiz istek AnalysisRun oluşturmamalı"
    assert delay_spy.calls == [], "geçersiz istek görev kuyruğuna gitmemeli"


@pytest.mark.parametrize("payload_fn,field", [
    (lambda pid: {"method": "RULE_BASED"}, "project"),                                   # proje eksik
    (lambda pid: {"project": pid}, "method"),                                              # yöntem eksik
    (lambda pid: {"project": None, "method": "RULE_BASED"}, "project"),                    # null proje
    (lambda pid: {"project": pid, "method": None}, "method"),                              # null yöntem
    (lambda pid: {"project": pid, "method": ""}, "method"),                                # boş yöntem
    (lambda pid: {"project": pid, "method": 3}, "method"),                                 # yanlış tür
    (lambda pid: {"project": pid, "method": "MAGIC"}, "method"),                           # bilinmeyen yöntem
    (lambda pid: {"project": pid, "method": "rule_based"}, "method"),                      # küçük harf dönüştürülmez
    (lambda pid: {"project": pid, "method": "LLM"}, "method"),                             # desteklenmeyen ad
    (lambda pid: {"project": "abc", "method": "RULE_BASED"}, "project"),                   # geçersiz kimlik türü
    (lambda pid: {"project": -1, "method": "RULE_BASED"}, "project"),                      # var olmayan kimlik
    (lambda pid: {"project": [pid], "method": "RULE_BASED"}, "project"),                   # liste kimlik
    (lambda pid: {"project": pid, "method": "RULE_BASED", "fallback_enabled": "belki"}, "fallback_enabled"),
    (lambda pid: {"project": pid, "method": "RULE_BASED", "fallback_enabled": None}, "fallback_enabled"),
    (lambda pid: {"project": pid, "method": "DIRECT_LLM", "llm_provider": "groq",
                  "llm_model": ALLOWED_GROQ}, "llm_provider"),                             # sağlayıcı küçük harf
    (lambda pid: {"project": pid, "method": "DIRECT_LLM", "llm_provider": "OPENAI",
                  "llm_model": ALLOWED_GROQ}, "llm_provider"),                             # bilinmeyen sağlayıcı
])
def test_invalid_field_values_are_rejected(api, pid, delay_spy, payload_fn, field):
    before = run_count()
    _rejected(api.post(LIST, payload_fn(pid), format="json"), field, delay_spy, before)


@pytest.mark.parametrize("extra", ["owner", "user", "status", "celery_task_id", "api_key", "base_url",
                                   "error_code", "requirements_snapshot"])
def test_unknown_or_protected_fields_are_rejected_not_ignored(api, pid, delay_spy, extra):
    before = run_count()
    resp = api.post(LIST, {"project": pid, "method": "RULE_BASED", extra: "x"}, format="json")
    _rejected(resp, extra, delay_spy, before)
    assert resp.json()["errors"][extra] == ["Bu alan kabul edilmez."]


def test_empty_body_lists_required_fields(api, delay_spy):
    before = run_count()
    resp = api.post(LIST, {}, format="json")
    _rejected(resp, "project", delay_spy, before)
    assert set(resp.json()["errors"]) == {"project", "method"}


def test_non_object_json_body_is_rejected(api, delay_spy):
    before = run_count()
    resp = api.post(LIST, json.dumps([1, 2]), content_type="application/json")
    _rejected(resp, "non_field_errors", delay_spy, before)


def test_malformed_json_returns_parse_error_without_parser_details(api, delay_spy):
    before = run_count()
    resp = api.post(LIST, '{"project": 1, "method": ', content_type="application/json")
    assert resp.status_code == 400
    body = resp.json()
    assert body == {"code": "parse_error", "detail": "İstek gövdesi geçerli bir JSON değil."}
    assert "line" not in body["detail"] and "char" not in body["detail"]
    assert run_count() == before and delay_spy.calls == []


def test_unsupported_content_type_returns_415(api, pid, delay_spy):
    before = run_count()
    resp = api.post(LIST, f"project={pid}&method=RULE_BASED", content_type="text/plain")
    assert resp.status_code == 415
    assert resp.json()["code"] == "unsupported_media_type"
    assert run_count() == before and delay_spy.calls == []


def test_oversized_body_is_rejected_413(api, pid, delay_spy, settings):
    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 1024
    before = run_count()
    resp = api.post(LIST, {"project": pid, "method": "RULE_BASED", "pad": "x" * 4096}, format="json")
    assert resp.status_code == 413
    assert resp.json()["code"] == "payload_too_large"
    assert run_count() == before and delay_spy.calls == []


@pytest.mark.parametrize("model,code", [
    ("m" * 101, "max_length"),
    ("http://evil.example/v1", "invalid_model_format"),
    ("../../etc/passwd", "invalid_model_format"),
    ("gpt oss", "invalid_model_format"),
])
def test_unsafe_model_strings_are_rejected(api, pid, delay_spy, model, code):
    before = run_count()
    resp = api.post(LIST, {"project": pid, "method": "DIRECT_LLM", "llm_provider": "GROQ", "llm_model": model},
                    format="json")
    _rejected(resp, "llm_model", delay_spy, before)


def test_project_with_rejected_archive_cannot_start_generation(owner, api, delay_spy):
    from core.models import Project

    from .conftest import make_project
    bad = make_project(owner, validation_status=Project.ValidationStatus.INVALID)
    before = run_count()
    resp = api.post(LIST, {"project": bad.id, "method": "RULE_BASED"}, format="json")
    _rejected(resp, "project", delay_spy, before)
    assert "doğrulamadan geçmedi" in resp.json()["errors"]["project"][0]


def test_valid_request_still_accepted_and_enqueued_once(api, pid, delay_spy):
    resp = api.post(LIST, {"project": pid, "method": "RULE_BASED", "fallback_enabled": False}, format="json")
    assert resp.status_code == 201
    run = AnalysisRun.objects.get(pk=resp.json()["id"])
    assert run.status == "QUEUED" and run.method == "RULE_BASED"
    assert run.llm_provider is None and run.llm_model is None
    assert delay_spy.calls == [run.id]
    assert run.celery_task_id == f"task-spy-1-{run.id}"  # yayınlanan görevin kimliği kayda bağlandı

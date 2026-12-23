"""Kanonik destek tabloları: Endpoint, Report, LlmCall (Issue #33'ün yedi temel varlığı dışında)."""
import pytest

from core.models import Endpoint, LlmCall, Report

from .conftest import assert_integrity, make_endpoint, make_test

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE"])
def test_endpoint_methods(run, method):
    assert Endpoint.objects.get(pk=make_endpoint(run, http_method=method).pk).http_method == method


def test_endpoint_constraints(run):
    assert_integrity(lambda: make_endpoint(run, http_method="HEAD"), "ck_endpoints_http_method_valid")
    assert_integrity(lambda: make_endpoint(run, is_supported=False), "ck_endpoints_unsupported_has_reason")
    make_endpoint(run, path="/api/a/", http_method="GET")
    assert_integrity(lambda: make_endpoint(run, path="/api/a/", http_method="GET"), "uq_endpoints_run_path_method")
    e = make_endpoint(run, is_supported=False, unsupported_reason="DYNAMIC_ROUTE", permission_classes=["IsAdmin"])
    assert Endpoint.objects.get(pk=e.pk).permission_classes == ["IsAdmin"]


@pytest.mark.parametrize("kw,constraint", [
    ({"path": ""}, "ck_endpoints_path_not_blank"),
    ({"is_supported": False, "unsupported_reason": "UNKNOWN"}, "ck_endpoints_unsupported_reason_valid"),
])
def test_endpoint_value_constraints(run, kw, constraint):
    """H9-01 / #64: boş yol ve tanımsız desteklenmeme nedeni veritabanında reddedilir."""
    assert_integrity(lambda: make_endpoint(run, **kw), constraint)


def _report(run, **kw):
    data = dict(analysis_run=run, format="JSON", scope="FULL", file_path="reports/1.json", file_size_bytes=10)
    data.update(kw)
    return Report.objects.create(**data)


@pytest.mark.parametrize("kw,constraint", [
    ({"format": "HTML"}, "ck_reports_format_valid"),
    ({"scope": "SUMMARY"}, "ck_reports_scope_valid"),
    ({"file_size_bytes": -1}, "ck_reports_file_size_non_negative"),
    ({"file_path": "reports/../../etc/passwd"}, "ck_reports_file_path_relative"),
    ({"file_path": ""}, "ck_reports_file_path_relative"),
])
def test_report_value_constraints(run, kw, constraint):
    """H9-01 / #64: rapor biçimi, kapsamı, boyutu ve göreli dosya yolu veritabanı düzeyinde korunur."""
    assert_integrity(lambda: _report(run, **kw), constraint)


def test_report_is_removed_with_its_run(run):
    _report(run)
    run.delete()
    assert not Report.objects.exists()


def _llm_call(run, **kw):
    data = dict(analysis_run=run, provider="OLLAMA", model="qwen2.5-coder:1.5b", purpose="GENERATE",
                status="ERROR", error_message="LLM_TIMEOUT")
    data.update(kw)
    return LlmCall.objects.create(**data)


@pytest.mark.parametrize("kw,constraint", [
    ({"provider": "OPENAI"}, "ck_llm_calls_provider_valid"),
    ({"model": ""}, "ck_llm_calls_model_not_blank"),
    ({"purpose": "CHAT"}, "ck_llm_calls_purpose_valid"),
    ({"status": "DONE"}, "ck_llm_calls_status_valid"),
    ({"prompt_tokens": -1}, "ck_llm_calls_tokens_non_negative"),
    ({"completion_tokens": -1}, "ck_llm_calls_tokens_non_negative"),
    ({"latency_ms": -1}, "ck_llm_calls_latency_non_negative"),
])
def test_llm_call_value_constraints(run, kw, constraint):
    """H9-01 / #64: sağlayıcı, model, amaç, durum ve sayaç alanları veritabanında doğrulanır (İST-13)."""
    assert_integrity(lambda: _llm_call(run, **kw), constraint)


def test_failed_llm_call_is_stored_without_tokens_and_removed_with_run(run):
    call = _llm_call(run)
    got = LlmCall.objects.get(pk=call.pk)
    assert (got.status, got.prompt_tokens, got.error_message) == ("ERROR", None, "LLM_TIMEOUT")
    run.delete()
    assert not LlmCall.objects.exists()


def test_report(run):
    r = Report.objects.create(analysis_run=run, format="PDF", scope="FULL", file_path="reports/1.pdf",
                              file_size_bytes=1024, sections=["summary", "findings"])
    assert Report.objects.get(pk=r.pk).sections == ["summary", "findings"]
    assert_integrity(lambda: Report.objects.create(analysis_run=run, format="PDF", scope="FULL",
                                                   file_path="/abs.pdf", file_size_bytes=1),
                     "ck_reports_file_path_relative")


def test_llm_call(run):
    t = make_test(run, generation_method="LLM")
    c = LlmCall.objects.create(analysis_run=run, generated_test=t, provider="GROQ", model="openai/gpt-oss-120b",
                               purpose="GENERATE", status="SUCCESS", prompt_tokens=674, completion_tokens=248,
                               latency_ms=1666)
    assert list(t.llm_calls.all()) == [c]
    assert_integrity(lambda: LlmCall.objects.create(analysis_run=run, provider="GROQ", model="m",
                                                    purpose="GENERATE", status="SUCCESS"),
                     "ck_llm_calls_success_has_tokens")
    t.delete()
    c.refresh_from_db()
    assert c.generated_test is None

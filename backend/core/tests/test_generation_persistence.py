"""Üretilen test + LLM çağrı kalıcılığı testleri — H6-03 / Issue #47.

``_persist_artifacts`` biriminin kaydını doğrular: ilk üretim ↔ düzeltilmiş ayrımı (original_source_code),
LlmCall satırları ve idempotentlik. Gerçek #48 doğrulama sonucu kullanılır (uydurma yok)."""
import types

import pytest
from django.utils import timezone

from core.generation import _agentpath  # noqa: F401 (agent import yolu)
from core.generation.contracts import GeneratedArtifact, GenerationEngine
from core.models import AnalysisRun, GeneratedTest, LlmCall
from core.tasks import _persist_artifacts
from core.tests.conftest import make_run

from agent.test_generation.validation.service import validate_generated_test

pytestmark = pytest.mark.django_db

_VALID = "import pytest\n\n\ndef test_sc_1():\n    assert True\n"
_FENCED = "```python\n" + _VALID + "```\n"  # #48 çitleri kaldırıp REPAIRED üretir
_CLEAN = "import pytest\n\n\ndef test_sc_2():\n    assert True\n"


def _artifact(module, name, code, req, http="GET", reference=None, endpoint_path=""):
    a = GeneratedArtifact(
        test_module=module, test_name=name, http_method=http, source_code=code,
        engine=GenerationEngine.LLM, requirement_code=req, role="anonymous", expected_status=200,
        endpoint_path=endpoint_path,
    )
    a.validation = validate_generated_test(code, reference, module_name=module)
    return a


@pytest.fixture
def llm_run(project):
    return make_run(project, method=AnalysisRun.Method.DIRECT_LLM, llm_provider="GROQ",
                    llm_model="openai/gpt-oss-120b", status=AnalysisRun.Status.GENERATING,
                    started_at=timezone.now())


def _result(artifacts):
    return types.SimpleNamespace(
        artifacts=artifacts,
        llm_calls=[
            {"scenario_id": "SC-1", "model": "groq/openai/gpt-oss-120b",
             "prompt_tokens": 10, "completion_tokens": 5, "latency_ms": 120},
            {"scenario_id": "SC-2", "model": "groq/openai/gpt-oss-120b",
             "prompt_tokens": 8, "completion_tokens": 4, "latency_ms": 90},
        ],
    )


def test_repair_preserves_first_pass_code(llm_run):
    a = _artifact("test_sc_1.py", "test_sc_1", _FENCED, "SC-1")
    _persist_artifacts(llm_run, _result([a]))
    gt = GeneratedTest.objects.get(analysis_run=llm_run, test_name="test_sc_1")
    assert gt.repair_count == 1
    assert "```" not in gt.source_code          # düzeltilmiş kod
    assert gt.original_source_code == _FENCED     # ilk üretim ayrı saklandı
    assert gt.validation_status == GeneratedTest.ValidationStatus.VALID


def test_no_repair_leaves_original_empty(llm_run):
    a = _artifact("test_sc_2.py", "test_sc_2", _CLEAN, "SC-2")
    _persist_artifacts(llm_run, _result([a]))
    gt = GeneratedTest.objects.get(analysis_run=llm_run, test_name="test_sc_2")
    assert gt.repair_count == 0
    assert gt.original_source_code == ""          # düzeltme yok -> source_code zaten ilk üretim
    assert gt.source_code == _CLEAN


def test_llm_calls_are_persisted_and_linked(llm_run):
    arts = [_artifact("test_sc_1.py", "test_sc_1", _CLEAN.replace("test_sc_2", "test_sc_1"), "SC-1"),
            _artifact("test_sc_2.py", "test_sc_2", _CLEAN, "SC-2")]
    _persist_artifacts(llm_run, _result(arts))
    calls = LlmCall.objects.filter(analysis_run=llm_run)
    assert calls.count() == 2
    for c in calls:
        assert c.provider == "GROQ"
        assert c.purpose == LlmCall.Purpose.GENERATE
        assert c.status == LlmCall.Status.SUCCESS
        assert c.prompt_tokens is not None and c.completion_tokens is not None
        assert c.generated_test is not None  # senaryo -> test bağlantısı


def test_rule_based_run_writes_no_llm_calls(project):
    run = make_run(project, method=AnalysisRun.Method.RULE_BASED, status=AnalysisRun.Status.GENERATING,
                   started_at=timezone.now())
    a = _artifact("test_sc_2.py", "test_sc_2", _CLEAN, "SC-2")
    a.engine = GenerationEngine.RULE_BASED
    # Kural tabanlı sonuçta llm_calls boştur.
    _persist_artifacts(run, types.SimpleNamespace(artifacts=[a], llm_calls=[]))
    assert LlmCall.objects.filter(analysis_run=run).count() == 0


_REF_NO_STATUS = {
    "category": "ACCESS_RULE", "requirement_code": "SC-U",
    "specification": {"endpoint": "/api/x/", "method": "GET", "expected_status_by_role": {"anonymous": 401}},
}
_CODE_NO_ASSERT = ("from rest_framework.test import APIClient\n\n\n"
                   "def test_sc_u():\n    client = APIClient()\n    client.get('/api/x/')\n")


def test_unverifiable_is_not_marked_valid(llm_run):
    # Referans var ama durum assert'i yok -> #48 UNVERIFIABLE; VALID sayılMAMALI (Eksiklik 2).
    a = _artifact("test_sc_u.py", "test_sc_u", _CODE_NO_ASSERT, "SC-U",
                  reference=_REF_NO_STATUS, endpoint_path="/api/x/")
    _persist_artifacts(llm_run, _result([a]))
    gt = GeneratedTest.objects.get(analysis_run=llm_run, test_name="test_sc_u")
    assert gt.validation_status == GeneratedTest.ValidationStatus.UNVERIFIABLE
    assert gt.validation_status != GeneratedTest.ValidationStatus.VALID


def test_failed_llm_call_is_recorded_with_error_class(llm_run):
    # LLM yolu hata verip fallback uygulandı: HATA LlmCall'ı (durum + hata sınıfı) yazılmalı, token uydurulmaz.
    a = _artifact("test_sc_2.py", "test_sc_2", _CLEAN, "SC-2")
    a.engine = GenerationEngine.RULE_BASED  # fallback sonucu kural tabanlı
    result = types.SimpleNamespace(artifacts=[a], llm_calls=[], error_kind="quota",
                                   fallback_applied=True, fallback_reason="quota: limit aşıldı", model_used="x")
    _persist_artifacts(llm_run, result)
    calls = LlmCall.objects.filter(analysis_run=llm_run)
    assert calls.count() == 1
    c = calls.first()
    assert c.status == LlmCall.Status.QUOTA_EXCEEDED
    assert c.prompt_tokens is None and c.completion_tokens is None  # uydurma yok
    assert c.generated_test is None


def test_persistence_is_idempotent(llm_run):
    arts = [_artifact("test_sc_1.py", "test_sc_1", _CLEAN.replace("test_sc_2", "test_sc_1"), "SC-1"),
            _artifact("test_sc_2.py", "test_sc_2", _CLEAN, "SC-2")]
    _persist_artifacts(llm_run, _result(arts))
    _persist_artifacts(llm_run, _result(arts))  # yeniden kalıcılaştır
    assert GeneratedTest.objects.filter(analysis_run=llm_run).count() == 2
    assert LlmCall.objects.filter(analysis_run=llm_run).count() == 2  # çoğalmadı

"""H9-02 / #65 — LLM hata sınıflarının frontend'in okuduğu API sözleşmesine yansıması.

Görev (Celery ``apply``), gerçek AST + bağımsız referans ve gerçek doğrulama hattı çalışır; yalnızca sağlayıcı
çağrısı sahte istemciyle (``ScriptedClient``) değiştirilir. Bu bir **mock senaryosudur**, gerçek sağlayıcı çağrısı
değildir: kota, hız sınırı ve geçersiz çıktı ücretli servislerde güvenle tetiklenemez (H8-03'te gerçek
tetiklenebilenler — bağlantı kesintisi, zaman aşımı, olmayan model, geçersiz anahtar — ayrıca belgelenmiştir).

Doğrulanan sözleşme (arayüz ``GenerationPanel`` ve test listesi bu alanlardan beslenir):
* fallback açık: ``generation.fallback_applied``, istenen ↔ kullanılan yöntem, katalogdaki güvenli neden; "kullanılan
  sağlayıcı/model" boş (başarılı LLM üretimi uydurulmaz); listelenen her test ``RULE_BASED`` etiketli;
* fallback kapalı: analiz ``FAILED``, ``error_code`` sınıfa özgü, ``error_message`` katalogdan; test kaydı yok;
* her iki durumda ham sağlayıcı metni ve anahtar biçimli değer API yanıtlarına girmez.
"""
import json

import pytest

from core.generation import service
from core.generation.failures import FAILURE_MESSAGES
from core.generation.providers import LLMProviderError

from . import h6_06_helpers as h
from .h6_02_helpers import ALLOWED_GROQ, CANARY_GROQ, LIST
from .test_h6_06_end_to_end import _execute, _kutuphane_with_reference, _start

pytestmark = pytest.mark.django_db

RAW = "ham sağlayıcı metni"
KINDS = [("quota", "LLM_QUOTA"), ("rate_limit", "LLM_RATE_LIMIT"), ("timeout", "LLM_TIMEOUT"),
         ("connection", "LLM_CONNECTION"), ("service_unavailable", "LLM_UNAVAILABLE"),
         ("model_not_found", "LLM_MODEL_NOT_FOUND"), ("auth", "LLM_AUTH"), ("other", "LLM_ERROR")]
CASES = [pytest.param(lambda k=k: h.ScriptedClient(raises=LLMProviderError(k, f"{RAW} key={CANARY_GROQ}")), code,
                      id=code) for k, code in KINDS]
INVALID = pytest.param(lambda: h.ScriptedClient(broken=True), "LLM_INVALID_OUTPUT", id="LLM_INVALID_OUTPUT")


@pytest.fixture(autouse=True)
def _private_storage(tmp_path, settings):
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"
    # Sağlayıcı "yapılandırılmış" görünsün (sentetik değer); yoksa fallback kapalı istek baştan 503 alır (MVP-05).
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS,
                              "groq": {**settings.LLM_PROVIDERS["groq"], "api_key": "x" * 10}}


@pytest.fixture(autouse=True)
def _no_enqueue(monkeypatch):
    from core import tasks
    monkeypatch.setattr(tasks.run_test_generation, "delay",
                        lambda run_id, **kw: type("R", (), {"id": f"t-{run_id}"})())


def _run(monkeypatch, client, name, method, fallback):
    monkeypatch.setattr(service, "build_client", lambda provider, model=None: client)
    _o, api, project = _kutuphane_with_reference(name)
    run_id = _start(api, project.pk, method, llm_provider="GROQ", llm_model=ALLOWED_GROQ, fallback_enabled=fallback)
    _execute(run_id)
    detail = api.get(f"{LIST}{run_id}/")
    tests = api.get(f"/api/generated-tests/?analysis_run={run_id}")
    assert detail.status_code == 200 and tests.status_code == 200
    rows = tests.json()
    return detail.json(), rows if isinstance(rows, list) else rows["results"]


def _no_leak(*payloads):
    raw = json.dumps(payloads, ensure_ascii=False)
    assert CANARY_GROQ not in raw and RAW not in raw


@pytest.mark.parametrize("method", ["DIRECT_LLM", "HYBRID"])
@pytest.mark.parametrize("make_client,code", CASES)
def test_fallback_reason_and_rule_based_labels_reach_the_api(monkeypatch, make_client, code, method):
    _assert_fallback(monkeypatch, make_client, code, method)


@pytest.mark.parametrize("make_client,code", [INVALID])
def test_direct_llm_invalid_output_falls_back_with_its_own_reason(monkeypatch, make_client, code):
    _assert_fallback(monkeypatch, make_client, code, "DIRECT_LLM")


def test_hybrid_with_only_invalid_llm_output_keeps_truthful_per_test_labels(monkeypatch):
    """Hibrit politika (H6-01): geçersiz LLM testi aynı senaryonun kural tabanlı testiyle değiştirilir; bu fallback
    değildir ve model çağrısı gerçekten yanıt vermiştir. Arayüzün test bazında gösterdiği etiket yine de doğru
    kalmalıdır: geçerli LLM testi yoksa hiçbir test LLM üretimi olarak listelenmez."""
    body, tests = _run(monkeypatch, h.ScriptedClient(broken=True), "h902_hybrid_invalid", "HYBRID", True)
    gen = body["generation"]
    assert body["status"] == "GENERATED"
    assert (gen["method_used"], gen["fallback_applied"], gen["llm_error_code"]) == ("HYBRID", False, "")
    assert tests and {t["generation_method"] for t in tests} == {"RULE_BASED"}
    assert gen["generated_count"] == len(tests)


def _assert_fallback(monkeypatch, make_client, code, method):
    body, tests = _run(monkeypatch, make_client(), f"h902_fb_{code.lower()}_{method.lower()}", method, True)
    gen = body["generation"]
    assert body["status"] == "GENERATED" and body["error_code"] == ""
    assert (gen["method_requested"], gen["method_used"], gen["fallback_applied"]) == (method, "RULE_BASED", True)
    assert gen["llm_error_code"] == code and gen["llm_error_message"] == FAILURE_MESSAGES[code]
    assert gen["provider_requested"] == "GROQ" and gen["model_requested"] == ALLOWED_GROQ
    assert gen["provider_used"] is None and gen["model_used"] is None
    assert tests and {t["generation_method"] for t in tests} == {"RULE_BASED"}
    assert gen["generated_count"] == len(tests)
    _no_leak(body, tests)


@pytest.mark.parametrize("make_client,code", [*CASES, INVALID])
def test_without_fallback_the_failure_is_classified_and_no_test_is_listed(monkeypatch, make_client, code):
    body, tests = _run(monkeypatch, make_client(), f"h902_nofb_{code.lower()}", "DIRECT_LLM", False)
    gen = body["generation"]
    assert body["status"] == "FAILED" and body["error_code"] == code
    assert body["error_message"] == FAILURE_MESSAGES[code]
    assert gen["fallback_applied"] is False and gen["llm_error_code"] == code
    assert gen["provider_used"] is None and gen["model_used"] is None and gen["generated_count"] == 0
    assert tests == []
    _no_leak(body, tests)

"""Ortak üretim servisi testleri — H6-01 / Issue #45.

Kural tabanlı yol gerçek generatör + kontrollü fixture ile çalıştırılır (DB gerektirmez). LLM/hibrit
yolları yalnızca GROQ_API_KEY yapılandırılmışsa canlı çalışır (opt-in). Fallback, LLM erişilemezken
kural tabanlıya düşmeyi doğrular.
"""
import pytest
from django.conf import settings

from core.generation.contracts import GenerationMethod, GenerationEngine
from core.generation.fixtures import load_controlled_bundle
from core.generation.service import generate_tests

_groq_key = settings.LLM_PROVIDERS.get("groq", {}).get("api_key")


@pytest.fixture(scope="module")
def bundle():
    return load_controlled_bundle()


# --- Kontrollü fixture yüklenebiliyor ---

def test_controlled_bundle_loads(bundle):
    assert bundle.summary is not None
    assert bundle.rb_cases, "kural tabanlı referans senaryoları boş"
    assert bundle.llm_cases, "LLM senaryoları boş"


# --- Kural tabanlı yol (gerçek generatör, DB'siz) ---

def test_rule_based_generation_produces_validated_tests(bundle):
    result = generate_tests(method=GenerationMethod.RULE_BASED, bundle=bundle)
    assert result.method_used is GenerationMethod.RULE_BASED
    assert result.fallback_applied is False
    assert result.artifacts, "hiç test üretilmedi"
    for a in result.artifacts:
        assert a.engine is GenerationEngine.RULE_BASED
        assert a.validation is not None
        assert a.test_module.startswith("test_") and a.test_module.endswith(".py")
    # En az bir test yürütmeye uygun (geçerli) olmalı.
    assert any(getattr(a.validation, "execution_ready", False) for a in result.artifacts)


def test_rule_based_covers_all_five_http_methods(bundle):
    result = generate_tests(method=GenerationMethod.RULE_BASED, bundle=bundle)
    methods = {a.http_method for a in result.artifacts}
    assert {"GET", "POST", "PUT", "PATCH", "DELETE"} <= methods


def test_rule_based_records_planned_cases_it_cannot_generate(bundle):
    """F-027: üretilemeyen planlı vaka (ör. kural tabanlı sözleşmede desteklenmeyen 302) tanıya yazılır."""
    import dataclasses
    first = bundle.rb_cases[0]
    changed = dataclasses.replace(bundle, rb_cases=[dataclasses.replace(first, expected_status=302),
                                                    *bundle.rb_cases[1:]])
    base = generate_tests(method=GenerationMethod.RULE_BASED, bundle=bundle)
    result = generate_tests(method=GenerationMethod.RULE_BASED, bundle=changed)
    assert len(result.artifacts) == len(base.artifacts) - 1
    assert not any(d.startswith("Kural tabanlı:") for d in base.diagnostics)
    notes = [d for d in result.diagnostics if first.scenario_id in d]
    assert notes and "INVALID_STATUS" in notes[0]


# --- Fallback (LLM erişilemez -> kural tabanlı) ---

def test_llm_falls_back_to_rule_based_when_provider_unconfigured(bundle, monkeypatch):
    # gemini anahtarsız -> ImproperlyConfigured -> kontrollü fallback.
    providers = {**settings.LLM_PROVIDERS, "gemini": {"requires": "api_key", "api_key": "", "model": "x"}}
    monkeypatch.setattr(settings, "LLM_PROVIDERS", providers)
    result = generate_tests(method=GenerationMethod.DIRECT_LLM, provider="gemini", bundle=bundle)
    assert result.fallback_applied is True
    assert result.method_used is GenerationMethod.RULE_BASED
    assert "auth" in result.fallback_reason
    assert result.artifacts


def test_fallback_disabled_yields_no_tests_and_records_reason(bundle, monkeypatch):
    providers = {**settings.LLM_PROVIDERS, "gemini": {"requires": "api_key", "api_key": "", "model": "x"}}
    monkeypatch.setattr(settings, "LLM_PROVIDERS", providers)
    result = generate_tests(method=GenerationMethod.DIRECT_LLM, provider="gemini",
                            fallback_enabled=False, bundle=bundle)
    assert result.fallback_applied is False
    assert result.artifacts == []
    assert result.fallback_reason


# --- Canlı Groq (opt-in) ---

@pytest.mark.skipif(not _groq_key, reason="GROQ_API_KEY yok; canlı LLM üretimi atlanır.")
def test_direct_llm_generation_live(bundle):
    result = generate_tests(method=GenerationMethod.DIRECT_LLM, provider="groq", limit=2, bundle=bundle)
    assert result.method_used is GenerationMethod.DIRECT_LLM
    assert result.provider_used == "GROQ"
    assert result.fallback_applied is False
    assert len(result.artifacts) == 2
    assert len(result.llm_calls) == 2
    for a in result.artifacts:
        assert a.engine is GenerationEngine.LLM
        assert a.validation is not None


@pytest.mark.skipif(not _groq_key, reason="GROQ_API_KEY yok; canlı hibrit üretimi atlanır.")
def test_hybrid_generation_live(bundle):
    result = generate_tests(method=GenerationMethod.HYBRID, provider="groq", limit=2, bundle=bundle)
    assert result.method_used is GenerationMethod.HYBRID
    assert len(result.artifacts) == 2

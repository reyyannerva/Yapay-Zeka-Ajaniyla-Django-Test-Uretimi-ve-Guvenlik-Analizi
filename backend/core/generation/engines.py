"""Üretim motoru adaptörleri — H6-01 / Issue #45.

Mevcut H3/H5 generatörlerini (kural tabanlı, LLM) yeniden kullanarak ortak ``GeneratedArtifact``
listesi üretir. Doğrulama burada YAPILMAZ (servis katmanı #48 ile doğrular); motorlar yalnızca kod üretir.
"""
from __future__ import annotations

from . import _agentpath  # noqa: F401
from .contracts import GeneratedArtifact, GenerationEngine
from .fixtures import ControlledBundle
from .providers import LLMClient, native_model_name


def run_rule_based(bundle: ControlledBundle) -> list[GeneratedArtifact]:
    """Kural tabanlı generatörü (H3-04) çağırır; üretilen her senaryoyu bir artefakta eşler."""
    from agent.test_generation.rule_based.contracts import Status
    from agent.test_generation.rule_based.generator import generate

    result = generate(bundle.rb_cases, bundle.summary, bundle.users, bundle.resources,
                       bundle.digests, bundle.join_diagnostics, ".")
    artifacts: list[GeneratedArtifact] = []
    for oc in result.outcomes:
        if oc.status is Status.GENERATED and oc.plan is not None:
            p = oc.plan
            artifacts.append(GeneratedArtifact(
                test_module=p.module,
                test_name=p.test_name,
                http_method=p.http_method,
                source_code=result.modules.get(p.module, ""),
                engine=GenerationEngine.RULE_BASED,
                requirement_code=p.scenario_id,
                role=p.user_role,
                expected_status=p.expected_status,
                is_security_test=bool(p.security_finding),
                endpoint_id=p.endpoint_id,
                endpoint_path=p.path,
            ))
    return artifacts


def run_llm(bundle: ControlledBundle, client: LLMClient, *, limit: int | None = None
            ) -> tuple[list[GeneratedArtifact], list[dict]]:
    """LLM generatörünü (H3-05) bellek içinde çalıştırır. İlk LLM hatasını yükseltir (servis fallback'i).

    ``limit`` verilirse yalnızca ilk N senaryo üretilir (kota/süre kontrolü)."""
    from agent.test_generation.llm.extract import extract_code
    from agent.test_generation.llm.prompt import SYSTEM, render, test_name

    cases = bundle.llm_cases if limit is None else bundle.llm_cases[:limit]
    artifacts: list[GeneratedArtifact] = []
    llm_calls: list[dict] = []
    for case in cases:
        comp = client.complete(SYSTEM, render(case))  # LLMProviderError -> servis yakalar
        code = extract_code(comp.text)
        tname = test_name(case.scenario_id)
        artifacts.append(GeneratedArtifact(
            test_module=f"{tname}.py",
            test_name=tname,
            http_method=case.http_method,
            source_code=code,
            engine=GenerationEngine.LLM,
            requirement_code=case.scenario_id,
            role=case.user_role,
            expected_status=case.expected_secure_status,
            is_security_test=bool(case.is_known_flaw),
            endpoint_id=None,
            endpoint_path=case.endpoint_path,
        ))
        llm_calls.append({
            "scenario_id": case.scenario_id, "model": native_model_name(getattr(client, "provider", ""), comp.model),
            "prompt_tokens": comp.prompt_tokens, "completion_tokens": comp.completion_tokens,
            "latency_ms": comp.latency_ms,
        })
    return artifacts, llm_calls

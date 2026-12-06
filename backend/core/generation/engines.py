"""Üretim motoru adaptörleri — H6-01 / Issue #45.

Mevcut H3/H5 generatörlerini (kural tabanlı, LLM) yeniden kullanarak ortak ``GeneratedArtifact``
listesi üretir. Doğrulama burada YAPILMAZ (servis katmanı #48 ile doğrular); motorlar yalnızca kod üretir.
"""
from __future__ import annotations

from . import _agentpath  # noqa: F401
from .contracts import GeneratedArtifact, GenerationEngine
from .fixtures import ControlledBundle
from .providers import LLMClient, native_model_name


def access_denial_expected(status, role: str, *, resource_exists: bool | None = None,
                           has_lookup: bool = False) -> bool:
    """H7-05 (H703-D02): referans bir erişim REDDİ bekliyorsa test bir güvenlik gereksinimini sınar.

    * 401 → kimlik doğrulama; 403 → yetkilendirme (rol/işlev veya nesne).
    * 404 yalnızca kimliği doğrulanmış, sahibi olmayan kullanıcı için ve hedef nesne mevcutken (nesne gizleme).
      Olmayan kaynak için 404, 400 girdi doğrulaması ve 405 işlevsel beklentilerdir.
    Bu işaret tek başına bulgu üretmez: davranışsal bulgu yalnızca reddin beklendiği testte gerçek yürütmede
    2xx GÖZLENDİĞİNDE (ve sonuç olay akışı güvenilir olduğunda) oluşur (core.security_analysis)."""
    if status in (401, 403):
        return True
    if status == 404 and role == "user":
        return bool(resource_exists) if resource_exists is not None else has_lookup
    return False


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
                is_security_test=bool(p.security_finding) or access_denial_expected(
                    p.expected_status, p.user_role, resource_exists=p.resource_exists),
                endpoint_id=p.endpoint_id,
                endpoint_path=p.path,
                actor_username=p.username,
                session_login=bool(getattr(p, "session_login", False)),
            ))
    return artifacts


def run_llm(bundle: ControlledBundle, client: LLMClient, *, limit: int | None = None,
            prompt_version: str | None = None) -> tuple[list[GeneratedArtifact], list[dict]]:
    """LLM generatörünü (H3-05) bellek içinde çalıştırır. İlk LLM hatasını yükseltir (servis fallback'i).

    ``limit`` verilirse yalnızca ilk N senaryo üretilir (kota/süre kontrolü)."""
    from agent.test_generation.llm import PROMPT_VERSION, SCAFFOLD_ASSISTED
    from agent.test_generation.llm.extract import extract_code
    from agent.test_generation.llm.prompt import SYSTEM, assemble_scaffold, render, test_name

    version = prompt_version or PROMPT_VERSION
    scaffold = version in SCAFFOLD_ASSISTED
    cases = bundle.llm_cases if limit is None else bundle.llm_cases[:limit]
    artifacts: list[GeneratedArtifact] = []
    llm_calls: list[dict] = []
    for case in cases:
        comp = client.complete(SYSTEM, render(case, version))  # LLMProviderError -> servis yakalar
        code = extract_code(comp.text)
        # PDQ-AI (D-5): iskelet protokolünde model yalnızca yer tutucuyu (tek assert) döndürebilir; yerleştirme
        # sistemin işidir ve kayıtta ayrıca işaretlenir (model katkısı yalnızca assert ifadesidir).
        assembled = False
        if scaffold:
            code, assembled = assemble_scaffold(case, code)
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
            is_security_test=bool(case.is_known_flaw) or access_denial_expected(
                case.expected_secure_status, case.user_role, has_lookup=case.pk is not None),
            endpoint_id=None,
            endpoint_path=case.endpoint_path,
            actor_username=case.user_username,
            session_login=bool(case.session_login),
        ))
        llm_calls.append({
            "scenario_id": case.scenario_id, "model": native_model_name(getattr(client, "provider", ""), comp.model),
            "prompt_tokens": comp.prompt_tokens, "completion_tokens": comp.completion_tokens,
            "latency_ms": comp.latency_ms,
            "settings": {"prompt_version": version, "temperature": getattr(client, "temperature", None),
                         "max_tokens": getattr(client, "max_tokens", None)},
            **({"scaffold_assembled": assembled} if scaffold else {}),
        })
    return artifacts, llm_calls

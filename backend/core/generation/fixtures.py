"""Kontrollü Django/DRF fixture paketini yükler — H6-01 / Issue #45.

Gerçek AST analizi (#76) hazır olana kadar, üretim girdileri depodaki **kontrollü** fixture'dan gelir:
endpoint özeti (H3-04), bağımsız referans ``ground_truth.json`` (H3-03) ve senaryolar (H3-01). #45 kabul
kriteri de üretimi kontrollü fixture üzerinde ister. Yükleme, mevcut generatör loader'larını yeniden
kullanır (yeni çıkarım kodu yazılmaz)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _agentpath  # noqa: F401  (sys.path'e depo kökünü ekler)

REPO_ROOT = _agentpath.REPO_ROOT
_EXP = REPO_ROOT / "experiments/h3_04_rule_based_baseline"
PATHS = {
    "endpoints": _EXP / "endpoint_summary.json",
    "ground_truth": REPO_ROOT / "benchmarks/reference_cases/ground_truth.json",
    "ground_truth_schema": REPO_ROOT / "benchmarks/reference_cases/ground_truth.schema.json",
    "scenarios": REPO_ROOT / "benchmarks/drf_fixtures/scenarios/scenarios.json",
    "scenarios_schema": REPO_ROOT / "benchmarks/drf_fixtures/scenarios/scenarios.schema.json",
}


@dataclass
class ControlledBundle:
    summary: Any                     # rule_based EndpointSummary
    rb_cases: list                   # rule_based ReferenceCase listesi
    users: list[dict]
    resources: list[dict]
    digests: dict[str, str]
    join_diagnostics: list = field(default_factory=list)
    llm_cases: list = field(default_factory=list)   # llm Case listesi
    # Senaryo → planlayıcının aktör–kaynak ilişkisi (ör. sahip_olmayan); üretim motorundan bağımsız (F-033).
    actor_relations: dict = field(default_factory=dict)


def load_controlled_bundle() -> ControlledBundle:
    from agent.test_generation.llm import loaders as llm_loaders
    from agent.test_generation.rule_based import loaders as rb_loaders
    from agent.test_generation.rule_based.generator import sha256

    summary = rb_loaders.load_endpoint_summary(PATHS["endpoints"])
    rb_cases, join_diags = rb_loaders.load_references(
        PATHS["ground_truth"], PATHS["ground_truth_schema"], PATHS["scenarios"], PATHS["scenarios_schema"],
    )
    users = rb_loaders.load_fixture_records(REPO_ROOT / summary.users_fixture)
    resources = rb_loaders.load_fixture_records(REPO_ROOT / summary.resources_fixture)

    input_paths = [PATHS["endpoints"], PATHS["ground_truth"], PATHS["ground_truth_schema"],
                   PATHS["scenarios"], PATHS["scenarios_schema"],
                   REPO_ROOT / summary.users_fixture, REPO_ROOT / summary.resources_fixture]
    digests = {Path(p).name: sha256(p) for p in input_paths}

    llm_cases, _warn = llm_loaders.join_cases(
        llm_loaders.load_json(PATHS["scenarios"]),
        llm_loaders.load_json(PATHS["ground_truth"]),
        llm_loaders.build_endpoint_index(llm_loaders.load_json(PATHS["endpoints"])),
    )
    return ControlledBundle(summary=summary, rb_cases=rb_cases, users=users, resources=resources,
                            digests=digests, join_diagnostics=join_diags, llm_cases=llm_cases)

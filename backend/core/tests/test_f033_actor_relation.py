"""F-033: aktör–kaynak ilişkisi her iki motor için planlayıcıdan kaydedilir; bulgu türü motora bağlı değildir.

before: ilişki yalnızca kural tabanlı testin docstring'inden okunuyordu. LLM testinde bulunmadığı için sahibi
olmayan kullanıcının başkasının talebine erişimi (BOLA) LLM testlerinde BFLA (AUTHZ_FUNCTION_ACCESS) sınıflanıyordu
(mut4 v5r: 21 tür uyuşmazlığı; aynı mutantlarda kural tabanlı 2)."""
from types import SimpleNamespace

from core.ast_analysis import analyze_source, to_endpoint_summary
from core.ast_analysis.source import read_directory
from core.generation.ast_input import build_ast_bundle
from core.security_analysis import actor_relation

from .test_h7_05_regressions import H703, _refs


def _bundle(name):
    tree = read_directory(H703 / "fixtures", name)
    summary, _ = to_endpoint_summary(analyze_source(tree, {"project_id": 1}), tree.fixtures, name)
    rules = [dict(r, is_active=True) for r in _refs(name) if r.get("category") == "ACCESS_RULE"]
    return build_ast_bundle(summary, tree.fixtures, expected_project_id=1, summary_project_id=1, references=rules)


def test_planner_relation_is_recorded_for_every_planned_scenario():
    bundle, inputs = _bundle("destek_api")
    planned = [e for e in inputs["reference"]["entries"] if e["status"] == "PLANNED"]
    assert planned and set(bundle.actor_relations) == {e["scenario_id"] for e in planned}
    assert bundle.actor_relations["DST-02-USER"] == "sahip_olmayan"
    assert bundle.actor_relations["DST-02-OWNER"] == "kaynak_sahibi"
    assert bundle.actor_relations["DST-02-ADMIN"] == "yonetici"
    assert bundle.actor_relations["DST-01-ANONYMOUS"] == "anonim"
    # LLM vakaları da aynı senaryo kimliklerini taşır (motor bağımsız eşleme).
    assert {c.scenario_id for c in bundle.llm_cases} <= set(bundle.actor_relations)


def test_rule_based_and_llm_artifacts_carry_the_same_relation():
    from core.generation.engines import run_llm, run_rule_based
    bundle, _ = _bundle("destek_api")
    rb = {a.requirement_code: a.actor_relation for a in run_rule_based(bundle)}

    class Echo:
        def complete(self, system, user):
            return SimpleNamespace(text="```python\ndef test_x():\n    assert True\n```", provider="OLLAMA",
                                   model="fake", prompt_tokens=1, completion_tokens=1, latency_ms=1)

    llm, _calls = run_llm(bundle, Echo(), prompt_version="pytest_v2")
    llm_rel = {a.requirement_code: a.actor_relation for a in llm}
    assert llm_rel["DST-02-USER"] == "sahip_olmayan"
    assert all(llm_rel[k] == v for k, v in rb.items() if k in llm_rel)


def test_metadata_relation_is_preferred_over_docstring():
    code = 'def test_a():\n    """fixture ilişkisi: kaynak_sahibi"""\n'
    gt = SimpleNamespace(source_code=code, test_name="test_a", generation_metadata={"actor_relation": "sahip_olmayan"})
    assert actor_relation(gt) == "sahip_olmayan"
    # Üst veri yoksa (eski kayıtlar) docstring okunur; LLM testinde ikisi de yoksa None.
    assert actor_relation(SimpleNamespace(source_code=code, test_name="test_a", generation_metadata={})) == "kaynak_sahibi"
    assert actor_relation(SimpleNamespace(source_code="def test_b():\n    pass\n", test_name="test_b",
                                          generation_metadata=None)) is None

"""PDQ-AI (D-5): iskelet destekli LLM (pytest_v5_scaffold) yanıt birleştirmesinin motor düzeyi regresyonu.

qwen2.5-coder:7b talimata uyup yalnızca yer tutucunun yerine geçen assert satırını döndürüyordu; motor bunu tam modül
sandığı için yerel matriste 5 projenin hepsi ``LLM_INVALID_OUTPUT`` ile başarısız oldu (17/17 çıktı geçersiz).
"""
from __future__ import annotations

from core.generation import service
from core.generation.engines import run_llm
from core.generation.providers import LLMCompletion
from agent.test_generation.validation.contracts import IssueType


class AssertOnlyClient:
    """Her istem için yalnızca beklenen durumu doğrulayan assert satırını döndüren sahte istemci."""

    model, provider, temperature, max_tokens = "ollama/fake", "OLLAMA", 0.0, 512

    def __init__(self, text: str):
        self.text = text

    def complete(self, system, user):
        return LLMCompletion(text=self.text, provider="OLLAMA", model=self.model, prompt_tokens=10,
                             completion_tokens=5, latency_ms=3)


ASSERT_ONLY = "```python\nassert response.status_code == 403\n```"


def _bundle():
    bundle, _inputs = service._load_validated_bundle()
    return bundle


def test_scaffold_answer_is_assembled_and_flagged():
    artifacts, calls = run_llm(_bundle(), AssertOnlyClient(ASSERT_ONLY), limit=3, prompt_version="pytest_v5_scaffold")
    assert len(artifacts) == 3
    for art, call in zip(artifacts, calls):
        assert f"def {art.test_name}(seeded_db, api_client):" in art.source_code
        assert art.source_code.rstrip().endswith("assert response.status_code == 403")
        assert "<DOĞRULAMA>" not in art.source_code
        assert call["scaffold_assembled"] is True
        issues = {i.type for i in service._validate(art).validation.issues}
        assert IssueType.MISSING_TEST_FUNCTION not in issues and IssueType.UNDEFINED_NAME not in issues


def test_non_scaffold_prompt_is_never_assembled():
    artifacts, calls = run_llm(_bundle(), AssertOnlyClient(ASSERT_ONLY), limit=2, prompt_version="pytest_v6")
    assert all(a.source_code == "assert response.status_code == 403" for a in artifacts)
    assert all("scaffold_assembled" not in c for c in calls)


def test_invalid_scaffold_answer_stays_invalid():
    artifacts, calls = run_llm(_bundle(), AssertOnlyClient("Bu testi yazamam."), limit=1,
                               prompt_version="pytest_v5_scaffold")
    assert calls[0]["scaffold_assembled"] is False
    assert service._validate(artifacts[0]).validation.execution_ready is False

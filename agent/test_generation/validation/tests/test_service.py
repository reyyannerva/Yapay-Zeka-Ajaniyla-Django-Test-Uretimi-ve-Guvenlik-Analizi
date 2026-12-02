"""Düzeltme + orkestrasyon birim testleri — H6-04 / Issue #48."""
from __future__ import annotations

from pathlib import Path

import pytest

from agent.test_generation.validation.contracts import IssueType, ValidationOutcome
from agent.test_generation.validation.repair import repair
from agent.test_generation.validation.service import validate_generated_test

VALID = (
    "import pytest\n"
    "from rest_framework.test import APIClient\n\n\n"
    "def test_list(api_client):\n"
    "    response = api_client.get('/api/articles/')\n"
    "    assert response.status_code == 401\n"
)

REQ_GET = {
    "requirement_code": "REQ-ART-LIST",
    "category": "ACCESS_RULE",
    "specification": {
        "endpoint": "/api/articles/",
        "method": "GET",
        "expected_status_by_role": {"anonymous": 401, "user": 200},
    },
}

FENCED = "```python\n" + VALID + "```\n"
PROSE = "İşte istenen test:\n\n" + VALID
BROKEN = "def test_x(:\n    assert True\n"
NO_TEST_FUNC = "import pytest\n\n\ndef helper():\n    return 1\n"


# --- repair (deterministik, saf biçim) ---

def test_repair_strips_markdown_fences():
    out = repair(FENCED)
    assert out is not None
    new_code, _reason = out
    assert "```" not in new_code


def test_repair_strips_leading_prose():
    out = repair(PROSE)
    assert out is not None
    new_code, _reason = out
    assert new_code.lstrip().startswith("import")


def test_repair_returns_none_for_clean_code():
    assert repair(VALID) is None


def test_repair_returns_none_for_unfixable_syntax_error():
    assert repair(BROKEN) is None


def test_repair_does_not_change_asserted_status_code():
    # Anlam korunur: düzeltme durum kodunu/assert'i değiştirmez.
    new_code, _ = repair(FENCED)
    assert "status_code == 401" in new_code


# --- service orchestration ---

def test_service_valid_code_no_reference():
    result = validate_generated_test(VALID)
    assert result.outcome == ValidationOutcome.VALID
    assert result.execution_ready is True
    assert result.repair_count == 0


def test_service_valid_code_matching_reference():
    result = validate_generated_test(VALID, REQ_GET)
    assert result.outcome == ValidationOutcome.VALID
    assert result.execution_ready is True


def test_service_fenced_code_is_repaired_then_valid():
    result = validate_generated_test(FENCED)
    assert result.first_pass_outcome == ValidationOutcome.INVALID
    assert result.repair_applied is True
    assert result.repair_count == 1
    assert result.outcome == ValidationOutcome.REPAIRED
    assert result.execution_ready is True
    assert "```" not in (result.repaired_code or "")


def test_service_unfixable_syntax_is_invalid_without_repair():
    result = validate_generated_test(BROKEN)
    assert result.outcome == ValidationOutcome.INVALID
    assert result.execution_ready is False
    assert result.repair_applied is False
    assert any(i.type == IssueType.SYNTAX_ERROR for i in result.issues)


def test_service_missing_test_function_is_invalid():
    result = validate_generated_test(NO_TEST_FUNC)
    assert result.outcome == ValidationOutcome.INVALID
    assert result.execution_ready is False
    assert any(i.type == IssueType.MISSING_TEST_FUNCTION for i in result.issues)


def test_service_reference_mismatch_is_invalid_not_executed():
    code = VALID.replace("== 401", "== 500")
    result = validate_generated_test(code, REQ_GET)
    assert result.outcome == ValidationOutcome.INVALID
    assert result.execution_ready is False
    assert any(i.type == IssueType.REFERENCE_MISMATCH for i in result.issues)


def test_service_unverifiable_when_reference_partial():
    code = (
        "from rest_framework.test import APIClient\n\n"
        "def test_list():\n"
        "    client = APIClient()\n"
        "    client.get('/api/articles/')\n"
    )
    result = validate_generated_test(code, REQ_GET)
    assert result.outcome == ValidationOutcome.UNVERIFIABLE
    assert result.execution_ready is True
    assert result.unverifiable_conditions  # boş değil


def test_service_blocks_second_repair_attempt():
    # Çitler kaldırıldıktan sonra hâlâ sözdizimi hatası -> yalnızca 1 düzeltme, sonuç INVALID.
    still_broken = "```python\ndef test_x(:\n    assert True\n```\n"
    result = validate_generated_test(still_broken)
    assert result.repair_applied is True
    assert result.repair_count == 1
    assert result.outcome == ValidationOutcome.INVALID


def test_service_rejects_bad_module_name():
    result = validate_generated_test(VALID, module_name="articles_test.py")
    assert result.outcome == ValidationOutcome.INVALID
    assert result.execution_ready is False
    assert any(i.type == IssueType.STRUCTURAL_ERROR for i in result.issues)


def test_service_accepts_good_module_name_and_reports_structure_info():
    result = validate_generated_test(VALID, module_name="test_articles.py")
    assert result.outcome == ValidationOutcome.VALID
    assert result.structure_info is not None
    assert "api_client" in result.structure_info["requested_fixtures"]


def test_service_to_metadata_is_serializable_summary():
    result = validate_generated_test(VALID, REQ_GET)
    meta = result.to_metadata()
    assert meta["outcome"] == "VALID"
    assert meta["repair_count"] == 0
    assert "reference_alignment" in meta


# --- gerçek üretilmiş kod (elle hazırlanmış değil) üzerinde entegrasyon ---

_REPO_ROOT = Path(__file__).resolve().parents[4]
_REAL_TESTS = [
    _REPO_ROOT / "experiments/h3_05_llm_baseline/generated_tests/test_sc_aut_001.py",
    _REPO_ROOT / "experiments/h3_04_rule_based_baseline/generated_tests/test_get_generated.py",
]


@pytest.mark.parametrize("path", _REAL_TESTS, ids=lambda p: p.parent.parent.name)
def test_service_accepts_real_generated_tests(path):
    assert path.exists(), f"gerçek üretilmiş test dosyası yok: {path}"
    code = path.read_text(encoding="utf-8")
    result = validate_generated_test(code)  # referanssız: sözdizim + yapı
    assert result.outcome == ValidationOutcome.VALID
    assert result.execution_ready is True
    assert result.repair_count == 0

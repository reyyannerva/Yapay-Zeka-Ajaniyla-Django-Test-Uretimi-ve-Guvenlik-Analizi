"""Statik kontrol birim testleri — H6-04 / Issue #48 (sözdizim, yapı, referans uyumu)."""
from __future__ import annotations

from agent.test_generation.validation.contracts import AlignmentStatus, IssueType
from agent.test_generation.validation.reference import check_reference_alignment
from agent.test_generation.validation.structure import (
    check_module_name,
    check_structure,
    collect_structure_info,
)
from agent.test_generation.validation.syntax import check_syntax

VALID_TEST = '''\
import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


def test_article_list_requires_auth(api_client):
    response = api_client.get("/api/articles/")
    assert response.status_code == 401
'''


# --- syntax ---

def test_syntax_valid_code_has_no_issues():
    assert check_syntax(VALID_TEST) == []


def test_syntax_empty_code_is_empty_output():
    issues = check_syntax("   \n  ")
    assert len(issues) == 1
    assert issues[0].type == IssueType.EMPTY_OUTPUT


def test_syntax_error_is_reported_with_line():
    issues = check_syntax("def test_x(:\n    pass\n")
    assert len(issues) == 1
    assert issues[0].type == IssueType.SYNTAX_ERROR
    assert issues[0].location is not None


# --- structure ---

def test_structure_accepts_test_function():
    assert check_structure(VALID_TEST) == []


def test_structure_rejects_code_without_test_function():
    code = "import pytest\n\ndef helper():\n    return 1\n"
    issues = check_structure(code)
    assert any(i.type == IssueType.MISSING_TEST_FUNCTION for i in issues)


def test_structure_accepts_test_method_in_test_class():
    code = (
        "import pytest\n\n"
        "class TestArticles:\n"
        "    def test_list(self):\n"
        "        assert True\n"
    )
    assert check_structure(code) == []


# --- file name ("beklenen test dosyası yapısı") ---

def test_module_name_ok_when_matches_pattern():
    assert check_module_name("test_articles.py") == []


def test_module_name_rejected_when_not_test_prefixed():
    issues = check_module_name("articles_test.py")
    assert any(i.type == IssueType.STRUCTURAL_ERROR for i in issues)


def test_module_name_skipped_when_none():
    assert check_module_name(None) == []


# --- fixture examination ("temel fixture kullanımı statik olarak incelemek") ---

def test_collect_structure_info_reports_fixtures_and_requests():
    code = (
        "import pytest\n\n"
        "@pytest.fixture\n"
        "def api_client():\n"
        "    return object()\n\n"
        "def test_list(api_client, seeded_db):\n"
        "    assert api_client is not None\n"
    )
    info = collect_structure_info(code)
    assert "api_client" in info["defined_fixtures"]
    assert set(info["requested_fixtures"]) == {"api_client", "seeded_db"}
    assert info["test_callables"] == ["test_list"]


# --- reference alignment ---

REQ_GET = {
    "requirement_code": "REQ-ART-LIST",
    "category": "ACCESS_RULE",
    "specification": {
        "endpoint": "/api/articles/",
        "method": "GET",
        "expected_status_by_role": {"anonymous": 401, "user": 200, "owner": 200, "admin": 200},
    },
}


def test_reference_none_when_not_access_rule():
    assert check_reference_alignment(VALID_TEST, {"category": "ROLE", "specification": {}}) is None


def test_reference_certain_when_method_endpoint_and_status_match():
    alignment = check_reference_alignment(VALID_TEST, REQ_GET)
    assert alignment is not None
    assert alignment.method_match is True
    assert alignment.endpoint_match is True
    assert alignment.status_consistency == AlignmentStatus.CERTAIN


def test_reference_certain_when_endpoint_via_reverse():
    # reverse() ile URL çözen test (literal yol yok) yine de endpoint'i geçerli hedefler -> CERTAIN.
    code = (
        "from django.urls import reverse\n"
        "from rest_framework.test import APIClient\n\n\n"
        "def test_list():\n"
        "    client = APIClient()\n"
        "    response = client.get(reverse('article-list'))\n"
        "    assert response.status_code == 401\n"
    )
    alignment = check_reference_alignment(code, REQ_GET)
    assert alignment.method_match is True
    assert alignment.endpoint_match is False  # literal yol yok
    assert alignment.status_consistency == AlignmentStatus.CERTAIN  # reverse() kanıtı yeterli


def test_reference_mismatch_when_status_contradicts_reference():
    # 500 beklenen küme {401,200} içinde değil -> açık çelişki
    code = VALID_TEST.replace("== 401", "== 500")
    alignment = check_reference_alignment(code, REQ_GET)
    assert alignment.status_consistency == AlignmentStatus.MISMATCH


def test_reference_partial_when_no_status_asserted():
    code = (
        "import pytest\n"
        "from rest_framework.test import APIClient\n\n"
        "def test_list():\n"
        "    client = APIClient()\n"
        "    client.get('/api/articles/')\n"
    )
    alignment = check_reference_alignment(code, REQ_GET)
    assert alignment.status_consistency == AlignmentStatus.PARTIAL


def test_reference_mismatch_when_required_method_absent():
    # Referans POST istiyor ama test yalnızca GET çağırıyor ve endpoint yok
    req_post = {
        "category": "ACCESS_RULE",
        "specification": {
            "endpoint": "/api/orders/",
            "method": "POST",
            "expected_status_by_role": {"anonymous": 401},
        },
    }
    alignment = check_reference_alignment(VALID_TEST, req_post)
    assert alignment.method_match is False
    assert alignment.status_consistency == AlignmentStatus.MISMATCH


def test_reference_supports_all_five_http_methods():
    for method, call in [
        ("GET", "get"), ("POST", "post"), ("PUT", "put"), ("PATCH", "patch"), ("DELETE", "delete"),
    ]:
        code = (
            "from rest_framework.test import APIClient\n\n"
            "def test_m():\n"
            "    client = APIClient()\n"
            f"    response = client.{call}('/api/x/')\n"
            "    assert response.status_code == 401\n"
        )
        req = {
            "category": "ACCESS_RULE",
            "specification": {
                "endpoint": "/api/x/",
                "method": method,
                "expected_status_by_role": {"anonymous": 401},
            },
        }
        alignment = check_reference_alignment(code, req)
        assert alignment.method_match is True, method
        assert alignment.status_consistency == AlignmentStatus.CERTAIN, method

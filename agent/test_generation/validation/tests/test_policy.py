"""F-004 üretilen kod güvenlik politikası regresyonları."""
import pytest

from agent.test_generation.validation.contracts import IssueType, ValidationOutcome
from agent.test_generation.validation.policy import check_policy
from agent.test_generation.validation.service import validate_generated_test

HEADER = ("import pytest\nfrom django.contrib.auth.models import User\nfrom django.urls import reverse\n\n"
          "pytestmark = pytest.mark.django_db\n\n\n")
GOOD_BODY = ("def test_x(seeded_db, api_client):\n"
             "    api_client.force_authenticate(user=User.objects.get(username='u1'))\n"
             "    url = reverse('talep-list')\n"
             "    response = api_client.get(url, format='json')\n"
             "    assert response.status_code == 403\n")


def body(stmt: str) -> str:
    return HEADER + "def test_x(seeded_db, api_client):\n    " + stmt + "\n    assert 1 == 1\n"


def rules(code: str) -> set[str]:
    return {i.message.split("]")[0].lstrip("[") for i in check_policy(code)}


def test_legitimate_django_drf_test_passes_policy():
    code = HEADER + "import json\nfrom http import HTTPStatus\nfrom rest_framework.test import APIClient\n" + GOOD_BODY
    assert check_policy(code) == []
    assert validate_generated_test(code).outcome == ValidationOutcome.VALID


def test_rule_based_support_module_import_is_allowed():
    code = HEADER + "from h304_support import model_count, snapshot, status_message\n" + GOOD_BODY
    assert check_policy(code) == []


@pytest.mark.parametrize("code, rule", [
    (HEADER.replace("import pytest\n", "import pytest\nimport subprocess\n") + GOOD_BODY, "IMPORT_NOT_ALLOWED"),
    ("import os\n" + HEADER + GOOD_BODY, "IMPORT_NOT_ALLOWED"),
    ("from socket import socket\n" + HEADER + GOOD_BODY, "IMPORT_NOT_ALLOWED"),
    ("import requests\n" + HEADER + GOOD_BODY, "IMPORT_NOT_ALLOWED"),
    ("from django.core.management import call_command\n" + HEADER + GOOD_BODY, "IMPORT_NOT_ALLOWED"),
    ("from http.client import HTTPConnection\n" + HEADER + GOOD_BODY, "IMPORT_NOT_ALLOWED"),
    ("from . import x\n" + HEADER + GOOD_BODY, "RELATIVE_IMPORT"),
    ("from json import *\n" + HEADER + GOOD_BODY, "STAR_IMPORT"),
    (body("eval('1')"), "DANGEROUS_BUILTIN"),
    (body("exec('x=1')"), "DANGEROUS_BUILTIN"),
    (body("__import__('os')"), "DANGEROUS_BUILTIN"),
    (body("open('/etc/passwd')"), "DANGEROUS_BUILTIN"),
    (body("getattr(User, 'objects')"), "DANGEROUS_BUILTIN"),
    (body("x = ().__class__.__bases__[0].__subclasses__()"), "DUNDER_ATTRIBUTE"),
    (body("b = __builtins__"), "DUNDER_NAME"),
    (body("pytest.skip('gizle')"), "RESULT_MANIPULATION"),
    (body("pytest.exit('dur')"), "RESULT_MANIPULATION"),
    (HEADER + "@pytest.mark.xfail\n" + GOOD_BODY, "RESULT_MANIPULATION"),
    (HEADER + GOOD_BODY + "\ndef pytest_runtest_makereport(item, call):\n    pass\n", "RUNNER_HOOK"),
    (HEADER + "pytest_plugins = ['x']\n" + GOOD_BODY, "RUNNER_HOOK"),
    (body("global response"), "SCOPE_MANIPULATION"),
])
def test_dangerous_capabilities_are_rejected_and_not_repaired(code, rule):
    assert rule in rules(code)
    result = validate_generated_test(code)
    assert result.outcome == ValidationOutcome.INVALID and not result.execution_ready
    assert result.repair_count == 0
    assert any(i.type == IssueType.SECURITY_POLICY for i in result.issues)


def test_subprocess_case_from_audit_is_no_longer_valid():
    code = ("import os, subprocess\nimport pytest\n\npytestmark = pytest.mark.django_db\n\n"
            "def test_x(seeded_db, api_client):\n    subprocess.run(['id'])\n"
            "    response = api_client.get('/api/x/')\n    assert response.status_code == 401\n")
    assert validate_generated_test(code, module_name="test_x.py", test_name="test_x").outcome == ValidationOutcome.INVALID


def test_reference_filtering_off_records_alignment_but_does_not_filter():
    code = HEADER + ("def test_x(seeded_db, api_client):\n    url = reverse('talep-list')\n"
                     "    response = api_client.get(url)\n    assert response.status_code in (200, 401)\n"
                     "    assert response.status_code == 401\n    assert response.status_code == 200\n")
    ref = {"category": "ACCESS_RULE", "requirement_code": "R-1",
           "specification": {"endpoint": "/api/talepler/", "method": "GET", "expected_status_by_role": {"user": 200}}}
    on = validate_generated_test(code, ref, test_name="test_x")
    off = validate_generated_test(code, ref, test_name="test_x", reference_filtering=False)
    assert on.outcome == ValidationOutcome.UNVERIFIABLE
    assert off.outcome == ValidationOutcome.VALID and off.reference_alignment is not None
    assert off.to_metadata()["reference_filtering"] is False


def test_reference_filtering_off_still_enforces_security_policy():
    code = "import subprocess\n" + HEADER + GOOD_BODY
    assert validate_generated_test(code, reference_filtering=False).outcome == ValidationOutcome.INVALID

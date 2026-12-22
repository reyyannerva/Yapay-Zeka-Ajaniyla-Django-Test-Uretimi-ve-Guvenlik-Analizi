"""F-024: tanımsız ad denetimi ve sabit eşlemeli import düzeltmesi."""
from agent.test_generation.validation.contracts import IssueType, ValidationOutcome
from agent.test_generation.validation.names import add_known_imports, undefined_names
from agent.test_generation.validation.service import validate_generated_test

GOOD = """import pytest
from django.contrib.auth.models import User
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_x(seeded_db, api_client):
    api_client.force_authenticate(user=User.objects.get(username='ali'))
    url = reverse('ekipman-liste')
    response = api_client.post(url, format='json')
    assert response.status_code == 400
"""

MISSING_IMPORTS = GOOD.replace("from django.contrib.auth.models import User\n", "").replace(
    "from django.urls import reverse\n", "")


def test_good_code_has_no_undefined_names():
    assert undefined_names(GOOD) == []


def test_scoping_constructs_are_bound():
    code = """
import os.path as p
from collections import *
"""
    assert undefined_names(code) == []  # yıldızlı import: denetim yapılmaz
    code = """
def test_a(api_client, *args, k=1, **kw):
    for i, j in [(1, 2)]:
        pass
    with open_x() as fh:
        pass
    try:
        pass
    except ValueError as exc:
        print(exc)
    total = [y for y in range(3)]
    if (n := len(total)) > 1:
        print(n, i, j, fh, args, kw, k, __name__, lambda z: z)
"""
    assert undefined_names(code) == ["open_x"]


def test_assertion_only_response_is_undefined():
    assert undefined_names("assert response.status_code == 200\n") == ["response"]


def test_missing_known_imports_are_detected_and_repaired_once():
    assert undefined_names(MISSING_IMPORTS) == ["User", "reverse"]
    vr = validate_generated_test(MISSING_IMPORTS)
    assert vr.first_pass_outcome == ValidationOutcome.INVALID
    assert vr.outcome == ValidationOutcome.REPAIRED and vr.repair_count == 1
    assert "from django.contrib.auth.models import User" in vr.repaired_code
    assert "from django.urls import reverse" in vr.repaired_code
    assert undefined_names(vr.repaired_code) == []
    # assert satırı ve istek değişmez
    assert "assert response.status_code == 400" in vr.repaired_code
    assert "api_client.post(url, format='json')" in vr.repaired_code


def test_unknown_undefined_name_is_blocking_and_not_repaired():
    code = GOOD.replace("    response = api_client.post(url, format='json')\n", "")
    vr = validate_generated_test(code)
    assert vr.outcome == ValidationOutcome.INVALID and not vr.execution_ready
    assert any(i.type == IssueType.UNDEFINED_NAME and "response" in i.message for i in vr.issues)


def test_imports_inserted_after_docstring_and_future():
    code = '"""doc"""\nfrom __future__ import annotations\n\ndef test_a():\n    assert reverse("x")\n'
    new, names = add_known_imports(code)
    assert names == ["reverse"]
    lines = new.splitlines()
    assert lines[0] == '"""doc"""' and lines[1].startswith("from __future__")
    assert lines[2] == "from django.urls import reverse"


def test_no_change_when_nothing_fixable():
    assert add_known_imports(GOOD) is None
    assert add_known_imports("def test_a():\n    assert foo\n") is None

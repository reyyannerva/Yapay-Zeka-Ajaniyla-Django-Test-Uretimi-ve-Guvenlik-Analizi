"""Tanımsız ad denetimi, ortam-sözleşmesi import düzeltmesi ve aktör sözleşmesi — deploy öncesi kalite (PDQ-AI).

Ölçülmüş kök nedenler (tanı koşusu 47406266425, qwen2.5-coder:1.5b):
* pytest_v4: 35 test ``NameError: User/reverse`` ile ERROR — model import başlığını atlıyor. Yürütmeden önce statik
  olarak yakalanmalı; yalnızca istemde ortam sözleşmesi olarak verilen 3 standart import eksikse TEK teknik düzeltme
  (mantık/assert/durum değişmez; ilk geçişe sayılmaz).
* pytest_v3: kimliği doğrulanması gereken senaryoların 21'inde model ``force_authenticate`` satırını yazmadı → 401.
  Referans farkındalıklı yollarda (ürün DIRECT, HYBRID) bu açık aktör çelişkisi olarak elenir; bilimsel saf DIRECT'te
  (referans filtresi kapalı) yalnızca kaydedilir, adayı ELEMEZ.
"""
from __future__ import annotations

import pytest

from agent.test_generation.validation.contracts import AlignmentStatus, IssueType, ValidationOutcome
from agent.test_generation.validation.names import undefined_names
from agent.test_generation.validation.reference import check_reference_alignment
from agent.test_generation.validation.repair import repair
from agent.test_generation.validation.service import validate_generated_test

HEADER = ("import pytest\nfrom django.contrib.auth.models import User\nfrom django.urls import reverse\n\n"
          "pytestmark = pytest.mark.django_db\n\n\n")


def _ref(role: str, status: int, username: str | None, method: str = "GET", session: bool = False) -> dict:
    return {"requirement_code": "R-1", "category": "ACCESS_RULE",
            "specification": {"endpoint": "/api/talepler/", "method": method,
                              "expected_status_by_role": {role: status},
                              "actor": {"role": role, "username": username, "session_login": session}}}


def _test(body: str, header: str = HEADER) -> str:
    return header + "def test_x(seeded_db, api_client):\n" + "".join(f"    {ln}\n" for ln in body.splitlines())


AUTH = "api_client.force_authenticate(user=User.objects.get(username='ayse'))"
URL = "url = reverse('talep-list')"
GET = "response = api_client.get(url, format='json')"


# ---------------------------------------------------------------- tanımsız adlar

def test_undefined_names_detects_missing_imports_and_unassigned_response():
    code = "def test_x(api_client):\n    url = reverse('a')\n    api_client.get(url)\n" \
           "    assert response.status_code == 200\n    User.objects.get(username='x')\n"
    assert undefined_names(code) == {"reverse", "response", "User"}


def test_undefined_names_accepts_builtins_params_locals_comprehensions_and_imports():
    code = ("import json\nfrom x import y as z\nK = 1\n\n"
            "def helper(a, *args, b=2, **kw):\n    return a\n\n"
            "class C:\n    pass\n\n"
            "def test_ok(api_client):\n    data = [i for i in range(3)]\n    for k, v in {}.items():\n        pass\n"
            "    with open('f') as fh:\n        pass\n    try:\n        pass\n    except ValueError as exc:\n"
            "        print(exc)\n    if (n := len(data)):\n        pass\n"
            "    assert json and z and K and helper and C and isinstance(n, int) and fh and k and v\n")
    assert undefined_names(code) == set()


def test_undefined_names_is_conservative_with_star_import():
    assert undefined_names("from x import *\n\ndef test_a():\n    assert foo\n") == set()


def test_validator_blocks_undefined_name_before_execution():
    code = _test(f"{URL}\napi_client.get(url, format='json')\nassert response.status_code == 200")
    r = validate_generated_test(code)
    assert r.outcome is ValidationOutcome.INVALID
    assert any(i.type is IssueType.UNDEFINED_NAME and "response" in i.message for i in r.issues)
    assert r.repair_applied is False                               # mantık hatası düzeltilmez


def test_missing_contract_imports_are_repaired_once_and_not_counted_as_first_pass():
    code = "pytestmark = pytest.mark.django_db\n\n\n" + _test(f"{AUTH}\n{URL}\n{GET}\nassert response.status_code == 200",
                                                            header="")
    r = validate_generated_test(code, _ref("user", 200, "ayse"))
    assert r.first_pass_outcome is ValidationOutcome.INVALID
    assert r.outcome is ValidationOutcome.REPAIRED and r.repair_count == 1
    fixed = r.repaired_code
    assert fixed.startswith("import pytest\nfrom django.contrib.auth.models import User\nfrom django.urls import reverse\n")
    assert fixed.endswith(code)                                    # gövde birebir korunur
    assert "ortam sözleşmesi" in r.repair_reason


def test_repair_adds_only_missing_contract_imports():
    code = "import pytest\n\ndef test_a():\n    reverse('x')\n"
    out, reason = repair(code)
    assert out == "from django.urls import reverse\n" + code and "reverse" in reason


def test_non_contract_undefined_name_is_not_repaired():
    code = _test(f"{URL}\nresponse = APIClient().get(url)\nassert response.status_code == 200")
    r = validate_generated_test(code)
    assert r.outcome is ValidationOutcome.INVALID and r.repair_applied is False


# ---------------------------------------------------------------- aktör sözleşmesi (yalnızca referans farkındalıklı)

def test_actor_certain_when_authenticated_as_reference_user():
    a = check_reference_alignment(_test(f"{AUTH}\n{URL}\n{GET}\nassert response.status_code == 200"),
                                  _ref("user", 200, "ayse"), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.CERTAIN


@pytest.mark.parametrize("body,role,username,fragment", [
    (f"{URL}\n{GET}\nassert response.status_code == 200", "user", "ayse", "kimlik doğrulaması yapmıyor"),
    ("api_client.force_authenticate(user=User.objects.get(username='mehmet'))\n"
     f"{URL}\n{GET}\nassert response.status_code == 200", "user", "ayse", "farklı kullanıcı"),
    (f"{AUTH}\n{URL}\n{GET}\nassert response.status_code == 200", "anonymous", None, "anonim"),
])
def test_actor_mismatch_is_explicit_contradiction(body, role, username, fragment):
    a = check_reference_alignment(_test(body), _ref(role, 200, username), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.MISMATCH
    assert any(fragment in d for d in a.details), a.details


@pytest.mark.parametrize("assign", [
    "user = User.objects.get(username='ayse')",
    "user: User = User.objects.get(username='ayse')",
    "user = User.objects.filter(username='ayse').first()",
])
def test_actor_resolves_user_assigned_to_local_variable(assign):
    # Gerçek 1.5b çıktısı kalıbı (CI 47644562265, DST-02-USER): kullanıcı önce değişkene atanıyor.
    body = f"{assign}\napi_client.force_authenticate(user=user)\n{URL}\n{GET}\nassert response.status_code == 200"
    a = check_reference_alignment(_test(body), _ref("user", 200, "ayse"), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.CERTAIN, a.details


def test_actor_variable_bound_to_other_user_is_contradiction():
    body = ("user = User.objects.get(username='mehmet')\napi_client.force_authenticate(user=user)\n"
            f"{URL}\n{GET}\nassert response.status_code == 200")
    a = check_reference_alignment(_test(body), _ref("user", 200, "ayse"), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.MISMATCH
    assert any("farklı kullanıcı" in d for d in a.details), a.details


def test_actor_variable_from_unknown_source_stays_partial():
    body = f"user = User.objects.first()\napi_client.force_authenticate(user=user)\n{URL}\n{GET}\nassert response.status_code == 200"
    a = check_reference_alignment(_test(body), _ref("user", 200, "ayse"), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.PARTIAL


def test_actor_partial_when_username_not_statically_known():
    body = f"api_client.force_authenticate(user=User.objects.first())\n{URL}\n{GET}\nassert response.status_code == 200"
    a = check_reference_alignment(_test(body), _ref("user", 200, "ayse"), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.PARTIAL


def test_actor_session_view_requires_force_login():
    a = check_reference_alignment(_test(f"{AUTH}\n{URL}\n{GET}\nassert response.status_code == 200"),
                                  _ref("user", 200, "ayse", session=True), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.MISMATCH
    ok = "api_client.force_login(User.objects.get(username='ayse'))"
    a = check_reference_alignment(_test(f"{ok}\n{URL}\n{GET}\nassert response.status_code == 200"),
                                  _ref("user", 200, "ayse", session=True), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.CERTAIN


def test_actor_second_request_is_not_statically_certain():
    body = f"{AUTH}\n{URL}\n{GET}\nother = api_client.post(url, {{}}, format='json')\nassert response.status_code == 200"
    a = check_reference_alignment(_test(body), _ref("user", 200, "ayse"), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.PARTIAL


def test_reference_without_actor_keeps_previous_behaviour():
    ref = _ref("user", 200, "ayse")
    del ref["specification"]["actor"]
    a = check_reference_alignment(_test(f"{URL}\n{GET}\nassert response.status_code == 200"), ref, focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.CERTAIN


def test_actor_contract_eliminates_only_when_reference_filtering_is_on():
    code = _test(f"{URL}\n{GET}\nassert response.status_code == 200")   # v3 hatası: kimlik satırı yok
    product = validate_generated_test(code, _ref("user", 200, "ayse"), test_name="test_x")
    assert product.outcome is ValidationOutcome.INVALID
    assert any(i.type is IssueType.REFERENCE_MISMATCH for i in product.issues)
    scientific = validate_generated_test(code, _ref("user", 200, "ayse"), test_name="test_x", reference_filtering=False)
    assert scientific.outcome is ValidationOutcome.VALID              # saf DIRECT: elenmez, yürütülür
    assert scientific.reference_alignment.status_consistency is AlignmentStatus.MISMATCH  # ama kayıtta görünür


def test_prose_stripper_never_deletes_a_valid_first_statement():
    code = "pytestmark = pytest.mark.django_db\nimport pytest\n\ndef test_a():\n    reverse('x')\n"
    out, _reason = repair(code)
    assert "pytestmark = pytest.mark.django_db" in out


def test_actor_contract_skipped_when_authenticated_role_has_no_known_username():
    a = check_reference_alignment(_test(f"{AUTH}\n{URL}\n{GET}\nassert response.status_code == 200"),
                                  _ref("user", 200, None), focus_function="test_x")
    assert a.status_consistency is AlignmentStatus.CERTAIN

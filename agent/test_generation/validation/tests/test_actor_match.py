"""Referans uyumunda aktör kontrolü: kimliği doğrulanmış rol için test aktörü kuruyor mu?

Varsayılan davranış değişmez (yalnızca ``actor_match`` kaydedilir); engelleme ``actor_check_blocking`` ile."""
from agent.test_generation.validation.contracts import AlignmentStatus, ValidationOutcome
from agent.test_generation.validation.reference import check_reference_alignment
from agent.test_generation.validation.service import validate_generated_test


def _ref(role, status=200, endpoint="/api/kayitlar/", method="GET"):
    return {"requirement_code": "R-1", "category": "ACCESS_RULE",
            "specification": {"endpoint": endpoint, "method": method, "expected_status_by_role": {role: status}}}


NO_AUTH = '''
def test_user_lists(api_client, seeded_db):
    response = api_client.get("/api/kayitlar/")
    assert response.status_code == 200
'''

WITH_AUTH = '''
from django.contrib.auth import get_user_model

def test_user_lists(api_client, seeded_db):
    user = get_user_model().objects.get(username="ayse")
    api_client.force_authenticate(user=user)
    response = api_client.get("/api/kayitlar/")
    assert response.status_code == 200
'''

AUTH_IN_LOCAL_FIXTURE = '''
import pytest
from django.contrib.auth import get_user_model

@pytest.fixture
def user_client(api_client, seeded_db):
    api_client.force_login(get_user_model().objects.get(username="ayse"))
    return api_client

def test_user_lists(user_client):
    response = user_client.get("/api/kayitlar/")
    assert response.status_code == 200
'''

UNKNOWN_FIXTURE = '''
def test_user_lists(authenticated_client):
    response = authenticated_client.get("/api/kayitlar/")
    assert response.status_code == 200
'''

MULTI = '''
def test_anon(api_client, seeded_db):
    assert api_client.get("/api/kayitlar/").status_code == 401

def test_user_lists(api_client, seeded_db, django_user_model):
    api_client.force_authenticate(user=django_user_model.objects.get(username="ayse"))
    response = api_client.get("/api/kayitlar/")
    assert response.status_code == 200
'''


def test_missing_auth_for_authenticated_role_is_recorded():
    al = check_reference_alignment(NO_AUTH, _ref("user"), focus_function="test_user_lists")
    assert al.actor_match is False
    # Varsayılan: sonuç ve ayrıntılar değişmez.
    assert al.status_consistency == AlignmentStatus.CERTAIN
    assert al.details == []


def test_blocking_turns_missing_actor_into_mismatch():
    al = check_reference_alignment(NO_AUTH, _ref("user"), focus_function="test_user_lists",
                                   actor_check_blocking=True)
    assert al.status_consistency == AlignmentStatus.MISMATCH
    r = validate_generated_test(NO_AUTH, _ref("user"), test_name="test_user_lists", actor_check_blocking=True)
    assert r.outcome == ValidationOutcome.INVALID
    r0 = validate_generated_test(NO_AUTH, _ref("user"), test_name="test_user_lists")
    assert r0.outcome == ValidationOutcome.VALID


def test_auth_evidence_inline_or_in_module_fixture():
    for code in (WITH_AUTH, AUTH_IN_LOCAL_FIXTURE):
        al = check_reference_alignment(code, _ref("user"), focus_function="test_user_lists",
                                       actor_check_blocking=True)
        assert al.actor_match is True
        assert al.status_consistency == AlignmentStatus.CERTAIN


def test_unknown_external_fixture_is_undecided_not_rejected():
    al = check_reference_alignment(UNKNOWN_FIXTURE, _ref("user"), focus_function="test_user_lists",
                                   actor_check_blocking=True)
    assert al.actor_match is None
    assert al.status_consistency == AlignmentStatus.CERTAIN


def test_anonymous_role_must_not_authenticate():
    al = check_reference_alignment(NO_AUTH, _ref("anonymous", 401), focus_function="test_user_lists",
                                   actor_check_blocking=True)
    assert al.actor_match is True
    # Anonim senaryoda kimlik doğrulayan test (mut4 KRS-09-ANONYMOUS: özgünde 401 yerine 403 gördü).
    al = check_reference_alignment(WITH_AUTH, _ref("anonymous", 401), focus_function="test_user_lists",
                                   actor_check_blocking=True)
    assert al.actor_match is False and al.status_consistency == AlignmentStatus.MISMATCH
    # force_authenticate(None) anonim kalmaktır.
    code = NO_AUTH.replace('    response =', '    api_client.force_authenticate(user=None)\n    response =', 1)
    assert check_reference_alignment(code, _ref("anonymous", 401), focus_function="test_user_lists").actor_match
    # Bilinmeyen dış fixture: karar yok.
    assert check_reference_alignment(UNKNOWN_FIXTURE, _ref("anonymous", 401),
                                     focus_function="test_user_lists").actor_match is None


def test_focus_scope_only_counts_the_focused_function():
    al = check_reference_alignment(MULTI, _ref("user"), focus_function="test_user_lists")
    assert al.actor_match is True
    al2 = check_reference_alignment(MULTI, _ref("user", 401), focus_function="test_anon")
    assert al2.actor_match is False


def test_force_authenticate_none_is_not_auth_evidence():
    code = NO_AUTH.replace('    response =', '    api_client.force_authenticate(user=None)\n    response =', 1)
    al = check_reference_alignment(code, _ref("user"), focus_function="test_user_lists")
    assert al.actor_match is False


ANON_THEN_OTHERS = '''
def test_dst_05_anonymous(api_client, seeded_db, django_user_model):
    response = api_client.delete("/api/kayitlar/")
    assert response.status_code == 401
    api_client.force_authenticate(user=django_user_model.objects.get(username="ayse"))
    assert api_client.delete("/api/kayitlar/").status_code == 403
'''

AUTH_THEN_ANON = '''
def test_dst_05_anonymous(api_client, seeded_db, django_user_model):
    api_client.force_authenticate(user=django_user_model.objects.get(username="ayse"))
    response = api_client.delete("/api/kayitlar/")
    assert response.status_code == 401
'''


def test_anonymous_request_before_other_actors_is_not_an_actor_violation():
    ref = _ref("anonymous", 401, method="DELETE")
    assert check_reference_alignment(ANON_THEN_OTHERS, ref, focus_function="test_dst_05_anonymous").actor_match
    assert check_reference_alignment(AUTH_THEN_ANON, ref,
                                     focus_function="test_dst_05_anonymous").actor_match is False

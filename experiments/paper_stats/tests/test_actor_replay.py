"""K-2: kayıtlı test kodlarında aktör uyumunun güncel doğrulayıcıyla yeniden hesaplanması (sentetik kayıtlarla)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from actor_replay import first_pass_summary, replay_actor_match  # noqa: E402

REFERENCE = [
    {"requirement_code": "T-01", "category": "ACCESS_RULE",
     "specification": {"endpoint": "/api/t/1/", "method": "GET",
                       "expected_status_by_role": {"anonim": 401, "kullanici": 404}}},
]
NO_LOGIN = """import pytest

@pytest.mark.django_db
def test_t_01_user(seeded_db, api_client):
    response = api_client.get('/api/t/1/')
    assert response.status_code == 404
"""
WITH_LOGIN = """import pytest
from django.contrib.auth.models import User

@pytest.mark.django_db
def test_t_01_user(seeded_db, api_client):
    api_client.force_authenticate(user=User.objects.get(username='u2'))
    response = api_client.get('/api/t/1/')
    assert response.status_code == 404
"""
ANON = NO_LOGIN.replace("test_t_01_user", "test_t_01_anonymous").replace("404", "401")


def record(scenario, test_name, code, first_pass="VALID", status="PASS", engine="LLM"):
    return {"scenario": scenario, "test_name": test_name, "engine": engine, "source_code": code,
            "validation": {"first_pass_outcome": first_pass}, "execution": {"status": status}}


def test_authenticated_role_without_login_is_actor_mismatch():
    assert replay_actor_match(record("T-01-USER", "test_t_01_user", NO_LOGIN), REFERENCE) is False


def test_authenticated_role_with_login_matches():
    assert replay_actor_match(record("T-01-USER", "test_t_01_user", WITH_LOGIN), REFERENCE) is True


def test_anonymous_role_without_login_matches():
    assert replay_actor_match(record("T-01-ANONYMOUS", "test_t_01_anonymous", ANON), REFERENCE) is True


def test_scenario_without_reference_rule_is_undecidable():
    assert replay_actor_match(record("X-09-USER", "test_t_01_user", NO_LOGIN), REFERENCE) is None


def test_first_pass_summary_separates_raw_and_actor_correct_executability():
    run = {"tests": [record("T-01-USER", "test_t_01_user", NO_LOGIN, status="FAIL"),
                     record("T-01-ANONYMOUS", "test_t_01_anonymous", ANON),
                     record("T-01-USER", "test_t_01_user", WITH_LOGIN, first_pass="INVALID", status=None)],
           "skipped": [{"scenario_id": "T-02-OWNER"}], "reference": REFERENCE}
    s = first_pass_summary([run])
    assert s == {"generated": 3, "first_pass_valid": 2, "actor_mismatch": 1,
                 "actor_undecidable": 0, "first_pass_valid_actor_correct": 1}

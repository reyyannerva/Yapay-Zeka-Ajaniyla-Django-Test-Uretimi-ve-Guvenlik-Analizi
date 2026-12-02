"""H6-02 / Issue #46 — Project / AnalysisRun / referans gereksinim sahipliği (iki bağımsız kullanıcı, PostgreSQL).

Mevcut politika korunur: başkasına ait kayıt **404** (varlık ifşa edilmez); istek gövdesinde başkasının
proje kimliği **400** ``does_not_exist`` (var olmayan kimlikle aynı yanıt). Her senaryoda yanıt gövdesi,
veritabanı ve görev çağrıları da doğrulanır.
"""
import pytest
from rest_framework.test import APIClient

from core.models import AnalysisRun, GeneratedTest, ReferenceRequirement

from .conftest import make_project, make_requirement, make_run, make_test
from .h6_02_helpers import ALLOWED_GROQ, LIST, REQS, access_rule, client_for, delay_spy, make_user, run_count  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice():
    return make_user("sahiplik_alice")


@pytest.fixture
def bob():
    return make_user("sahiplik_bob")


@pytest.fixture
def bob_project(bob):
    return make_project(bob, name="bob-gizli-proje")


def test_cannot_start_generation_on_another_users_project(alice, bob_project, delay_spy):
    before = run_count()
    resp = client_for(alice).post(LIST, {"project": bob_project.id, "method": "RULE_BASED"}, format="json")
    nonexistent = client_for(alice).post(LIST, {"project": 987654, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == nonexistent.status_code == 400
    # Başkasının projesi ile hiç var olmayan proje AYNI hata gövdesini alır (varlık ifşa edilmez).
    assert resp.json()["errors"]["project"][0].replace(str(bob_project.id), "N") == \
        nonexistent.json()["errors"]["project"][0].replace("987654", "N")
    assert "bob-gizli-proje" not in resp.content.decode()
    assert run_count() == before and delay_spy.calls == []


def test_cannot_read_another_users_analysis_run(alice, bob_project):
    run = make_run(bob_project, error_message="bob'a ait hata ayrıntısı")
    resp = client_for(alice).get(f"{LIST}{run.id}/")
    assert resp.status_code == 404
    assert resp.json()["code"] == "not_found"
    assert "bob'a ait" not in resp.content.decode()


def test_analysis_list_is_isolated_per_user(alice, bob, bob_project):
    make_run(bob_project)
    alice_project = make_project(alice)
    mine = make_run(alice_project)
    assert [r["id"] for r in client_for(alice).get(LIST).json()] == [mine.id]
    assert all(r["project"] == bob_project.id for r in client_for(bob).get(LIST).json())


def test_cannot_see_generated_tests_of_another_user_via_run_detail(alice, bob_project):
    run = make_run(bob_project)
    make_test(run, source_code="def test_bob_gizli():\n    assert True\n")
    resp = client_for(alice).get(f"{LIST}{run.id}/")
    assert resp.status_code == 404 and "test_bob_gizli" not in resp.content.decode()
    assert GeneratedTest.objects.filter(analysis_run=run).count() == 1


@pytest.mark.parametrize("verb", ["put", "patch", "delete"])
def test_analysis_runs_cannot_be_modified_via_api(alice, verb):
    run = make_run(make_project(alice))
    resp = getattr(client_for(alice), verb)(f"{LIST}{run.id}/", {"status": "COMPLETED"}, format="json")
    assert resp.status_code == 405
    assert resp.json()["code"] == "method_not_allowed"
    run.refresh_from_db()
    assert run.status == "QUEUED"


def test_cannot_create_reference_for_another_users_project(alice, bob_project):
    resp = client_for(alice).post(REQS, access_rule(bob_project.id, "ACC-HIJACK"), format="json")
    assert resp.status_code == 400 and "project" in resp.json()["errors"]
    assert not ReferenceRequirement.objects.filter(requirement_code="ACC-HIJACK").exists()


@pytest.mark.parametrize("verb", ["get", "put", "patch", "delete"])
def test_cannot_access_or_change_another_users_reference(alice, bob_project, verb):
    req = make_requirement(bob_project, requirement_code="ACC-BOB")
    payload = access_rule(bob_project.id, "ACC-BOB", method="POST")
    resp = getattr(client_for(alice), verb)(f"{REQS}{req.id}/", payload, format="json")
    assert resp.status_code == 404 and resp.json()["code"] == "not_found"
    req.refresh_from_db()
    assert req.specification["method"] == "DELETE" and req.revision == 1  # değişmedi


def test_cannot_move_own_reference_into_another_users_project(alice, bob_project):
    own = make_requirement(make_project(alice), requirement_code="ACC-OWN")
    resp = client_for(alice).patch(f"{REQS}{own.id}/", {"project": bob_project.id}, format="json")
    assert resp.status_code == 400 and "project" in resp.json()["errors"]
    own.refresh_from_db()
    assert own.project.owner.username == "sahiplik_alice"


def test_anonymous_request_is_401_with_standard_body(delay_spy):
    before = run_count()
    resp = APIClient().post(LIST, {"project": 1, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 401
    assert resp.json() == {"code": "not_authenticated", "detail": "Giriş bilgileri verilmedi."}
    assert run_count() == before and delay_spy.calls == []


def test_invalid_jwt_keeps_simplejwt_code_for_frontend_refresh(delay_spy):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer gecersiz.token.degeri")
    resp = client.post(LIST, {"project": 1, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 401
    assert resp.json()["code"] == "token_not_valid"  # frontend refresh mantığı bu koda bağlıdır (H5-03)
    assert delay_spy.calls == []


def test_two_users_can_each_run_generation_on_their_own_projects(alice, bob, delay_spy):
    pa, pb = make_project(alice), make_project(bob)
    ra = client_for(alice).post(LIST, {"project": pa.id, "method": "RULE_BASED"}, format="json")
    rb = client_for(bob).post(LIST, {"project": pb.id, "method": "DIRECT_LLM", "llm_provider": "GROQ",
                                     "llm_model": ALLOWED_GROQ}, format="json")
    assert ra.status_code == rb.status_code == 201
    assert AnalysisRun.objects.get(pk=ra.json()["id"]).project.owner == alice
    assert AnalysisRun.objects.get(pk=rb.json()["id"]).project.owner == bob
    assert sorted(delay_spy.calls) == sorted([ra.json()["id"], rb.json()["id"]])

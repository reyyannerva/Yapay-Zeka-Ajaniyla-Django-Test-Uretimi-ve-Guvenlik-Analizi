"""Üretilen test sorgulama API'si testleri — H6-03 / Issue #47.

Salt-okunur ``/api/generated-tests/``: sahiplik, ``?analysis_run=`` / ``?validation_status=`` filtreleri,
liste/detay alanları ve sır sızmaması."""
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import GeneratedTest
from core.tests.conftest import make_project, make_run, make_test

_other_seq = iter(range(1000, 9999))


def _other_user():
    return get_user_model().objects.create_user(username=f"other_{next(_other_seq)}", password="x-Y-123456")


def _items(resp):
    """Sayfalı (``results``) veya düz liste yanıtından öğeleri döndürür."""
    return resp.data["results"] if isinstance(resp.data, dict) and "results" in resp.data else resp.data

pytestmark = pytest.mark.django_db
LIST = reverse("generated-test-list")


def detail(pk):
    return reverse("generated-test-detail", args=[pk])


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _seed(run, name, **kw):
    kw.setdefault("generation_metadata", {"http_method": "GET", "engine": "RULE_BASED"})
    return make_test(run, test_name=name, **kw)


def test_list_returns_only_owner_tests(api, user, project):
    run = make_run(project)
    _seed(run, "test_mine")
    other_run = make_run(make_project(_other_user()))
    _seed(other_run, "test_theirs")
    resp = api.get(LIST)
    assert resp.status_code == 200
    names = {t["test_name"] for t in _items(resp)}
    assert "test_mine" in names
    assert "test_theirs" not in names


def test_filter_by_analysis_run(api, project):
    run1 = make_run(project)
    run2 = make_run(project, status="GENERATED", started_at=timezone.now(), finished_at=timezone.now())
    _seed(run1, "test_a")
    _seed(run2, "test_b")
    resp = api.get(LIST, {"analysis_run": run1.id})
    items = _items(resp)
    assert {t["test_name"] for t in items} == {"test_a"}


def test_filter_by_validation_status(api, project):
    run = make_run(project)
    _seed(run, "test_valid", validation_status=GeneratedTest.ValidationStatus.VALID)
    _seed(run, "test_bad", validation_status=GeneratedTest.ValidationStatus.INVALID_SYNTAX)
    resp = api.get(LIST, {"validation_status": "INVALID_SYNTAX"})
    items = _items(resp)
    assert {t["test_name"] for t in items} == {"test_bad"}


def test_list_exposes_metadata_without_source(api, project):
    run = make_run(project)
    _seed(run, "test_meta", validation_status=GeneratedTest.ValidationStatus.VALID, repair_count=1,
          requirement_code="SC-AUT-001")
    items_resp = api.get(LIST, {"analysis_run": run.id})
    item = _items(items_resp)[0]
    assert item["http_method"] == "GET"
    assert item["validation_status"] == "VALID"
    assert item["requirement_code"] == "SC-AUT-001"
    assert item["latest_execution_status"] is None  # yürütme yok -> yanıltıcı sonuç yok
    assert "source_code" not in item  # liste ağır kaynağı taşımaz


def test_detail_includes_source_and_executions(api, project):
    run = make_run(project)
    t = _seed(run, "test_detail", original_source_code="ILK KOD", repair_count=1,
              source_code="def test_detail():\n    assert True\n")
    resp = api.get(detail(t.id))
    assert resp.status_code == 200
    assert resp.data["source_code"].startswith("def test_detail")
    assert resp.data["original_source_code"] == "ILK KOD"
    assert resp.data["executions"] == []


def test_detail_of_other_users_test_is_404(api, project):
    other = make_project(_other_user())
    t = _seed(make_run(other), "test_hidden")
    assert api.get(detail(t.id)).status_code == 404


def test_requires_authentication(project):
    run = make_run(project)
    _seed(run, "test_x")
    assert APIClient().get(LIST).status_code == 401

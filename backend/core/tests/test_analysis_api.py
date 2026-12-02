"""AnalysisRun API testleri — H4-04 / Issue #36."""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import AnalysisRun, ReferenceRequirement

from .conftest import make_execution, make_project, make_requirement, make_run, make_test

pytestmark = pytest.mark.django_db

LIST = reverse("analysis-run-list")


def detail(pk):
    return reverse("analysis-run-detail", args=[pk])


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# H6-01: create artık görevi kuyruğa gönderir. Celery `.delay` stub'ı conftest'te global autouse'tur
# (bkz. _stub_generation_enqueue); bu modül API sözleşmesini (QUEUED + kuyruğa alma) test eder.


# --- Oluşturma ---
def test_create_rule_based_queued(api, project):
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 201
    assert resp.data["status"] == "QUEUED"
    assert resp.data["celery_task_id"] is None  # gerçek görev başlatılmaz
    assert AnalysisRun.objects.filter(project=project, status="QUEUED").count() == 1


def test_create_llm_requires_provider_and_model(api, project):
    resp = api.post(LIST, {"project": project.id, "method": "DIRECT_LLM"}, format="json")
    assert resp.status_code == 400


def test_create_llm_with_provider_and_model(api, project):
    resp = api.post(LIST, {"project": project.id, "method": "DIRECT_LLM",
                           "llm_provider": "GROQ", "llm_model": "openai/gpt-oss-120b"}, format="json")
    assert resp.status_code == 201 and resp.data["llm_provider"] == "GROQ"


def test_create_rule_based_rejects_llm_fields(api, project):
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED", "llm_provider": "GROQ"}, format="json")
    assert resp.status_code == 400


def test_create_rejects_other_users_project(api, django_user_model):
    others = make_project(django_user_model.objects.create_user(username="o1", password="x"))
    resp = api.post(LIST, {"project": others.id, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 400  # queryset dışı; varlık ifşa edilmez


def test_create_rejects_second_active_run(api, project):
    assert api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json").status_code == 201
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    # proje başına tek aktif analiz. H6-02 / #46: çakışma artık 409 `active_run_exists` (önceden 400 + DRF'nin
    # otomatik benzersizlik mesajı; bkz. docs/integration/h6-02 "davranış değişiklikleri").
    assert resp.status_code == 409 and resp.data["code"] == "active_run_exists"


def test_create_snapshots_active_requirements(api, project):
    make_requirement(project, requirement_code="ACC-SNAP")
    resp = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    run = AnalysisRun.objects.get(id=resp.data["id"])
    assert any(r["requirement_code"] == "ACC-SNAP" for r in run.requirements_snapshot)


# --- Listeleme / detay / sahiplik ---
def test_list_only_own_runs(api, user, project, django_user_model):
    mine = make_run(project)
    others = make_run(make_project(django_user_model.objects.create_user(username="o2", password="x")))
    ids = {r["id"] for r in api.get(LIST).data}
    assert mine.id in ids and others.id not in ids


def test_detail_has_progress_without_misleading_zero(api, project):
    run = make_run(project)  # yürütme kaydı yok
    resp = api.get(detail(run.id))
    assert resp.status_code == 200
    assert resp.data["progress"]["total"] == 0
    assert resp.data["progress"]["percent"] is None  # yanıltıcı %0 değil
    assert "requirements_snapshot" in resp.data


def test_detail_progress_counts_executions(api, project):
    run = make_run(project)
    make_execution(make_test(run))  # bir yürütme (PENDING)
    resp = api.get(detail(run.id))
    assert resp.data["progress"]["total"] == 1


def test_detail_includes_generated_test_count(api, project):
    run = make_run(project)
    make_test(run)
    make_test(run)  # yürütülmemiş üretilmiş testler de sayılır
    resp = api.get(detail(run.id))
    assert resp.data["generated_test_count"] == 2


def test_snapshots_independent_across_runs(api, project):
    """Farklı analizlerin referans anlık görüntüleri birbirinden bağımsızdır (madde 9)."""
    make_requirement(project, requirement_code="SNAP-A")
    r1 = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    run1 = AnalysisRun.objects.get(id=r1.data["id"])
    # run1'i sonlandır (proje başına tek aktif analiz kısıtı) ve referans kümesini değiştir.
    run1.started_at = timezone.now() - timedelta(seconds=5)
    run1.finished_at = timezone.now()
    run1.status = AnalysisRun.Status.COMPLETED
    run1.save()
    ReferenceRequirement.objects.filter(project=project, requirement_code="SNAP-A").update(is_active=False)
    make_requirement(project, requirement_code="SNAP-B")
    r2 = api.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json")
    run2 = AnalysisRun.objects.get(id=r2.data["id"])
    codes1 = {r["requirement_code"] for r in run1.requirements_snapshot}
    codes2 = {r["requirement_code"] for r in run2.requirements_snapshot}
    assert codes1 == {"SNAP-A"}  # run1 kendi anlık görüntüsünü korur
    assert codes2 == {"SNAP-B"}  # run2 güncel kümeyi alır; analizler karışmaz


def test_retrieve_others_run_404(api, django_user_model):
    others = make_run(make_project(django_user_model.objects.create_user(username="o3", password="x")))
    assert api.get(detail(others.id)).status_code == 404


def test_requires_authentication(project):
    anon = APIClient()
    assert anon.get(LIST).status_code == 401
    assert anon.post(LIST, {"project": project.id, "method": "RULE_BASED"}, format="json").status_code == 401

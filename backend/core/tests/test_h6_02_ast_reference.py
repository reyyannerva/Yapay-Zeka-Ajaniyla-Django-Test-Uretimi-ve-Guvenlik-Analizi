"""H6-02 / Issue #46 — AST/endpoint özeti ve bağımsız referans gereksinim JSON doğrulaması.

Endpoint özeti testleri depodaki **gerçek** kontrollü fixture özetini (H3-04 ``endpoint_summary.json``)
temel alır ve onu bozarak sınıflandırmayı doğrular. Bu özetin kaynağı ``manual_fixture_metadata``dır;
gerçek AST analizi (#76) tamamlanmadığı için hiçbir test bunu gerçek kaynak kod analizi olarak sunmaz.
"""
import copy
import json

import pytest

from core.generation.fixtures import PATHS
from core.generation.inputs import find_reference_conflicts, validate_endpoint_summary
from core.models import AnalysisRun, GeneratedTest, ReferenceRequirement

from .conftest import make_project, make_requirement
from .h6_02_helpers import LIST, REQS, access_rule, client_for, delay_spy, make_user, run_count  # noqa: F401

FIVE = ["GET", "POST", "PUT", "PATCH", "DELETE"]


@pytest.fixture(scope="module")
def summary():
    return json.loads(PATHS["endpoints"].read_text(encoding="utf-8"))


# ---------------------------------------------------------------- AST / endpoint özeti

def test_real_fixture_summary_is_valid_and_covers_all_five_methods(summary):
    report = validate_endpoint_summary(summary)
    assert report.ok, report.issues
    assert set(report.operations) == set(FIVE)
    assert report.source_kind == "manual_fixture_metadata"  # elle hazırlanmış: gerçek AST olarak sunulmaz


def test_missing_summary_is_not_available():
    assert validate_endpoint_summary(None).status == "AST_NOT_AVAILABLE"
    assert validate_endpoint_summary({}).status == "AST_NOT_AVAILABLE"


def test_non_object_summary_is_invalid():
    assert validate_endpoint_summary(["endpoints"]).status == "AST_INVALID"


def test_empty_endpoint_list_is_no_endpoints_not_invalid(summary):
    data = {**copy.deepcopy(summary), "endpoints": []}
    assert validate_endpoint_summary(data).status == "AST_NO_ENDPOINTS"


def test_missing_auth_info_is_rejected_not_defaulted(summary):
    data = copy.deepcopy(summary)
    op = next(iter(data["endpoints"][0]["operations"].values()))
    del op["authentication_required"]
    report = validate_endpoint_summary(data)
    assert report.status == "AST_INVALID" and any("authentication_required" in i for i in report.issues)


def test_missing_permission_info_is_rejected(summary):
    data = copy.deepcopy(summary)
    next(iter(data["endpoints"][0]["operations"].values()))["object_permission"] = None
    assert validate_endpoint_summary(data).status == "AST_INVALID"


def test_duplicate_endpoint_ids_are_invalid(summary):
    data = copy.deepcopy(summary)
    data["endpoints"].append(copy.deepcopy(data["endpoints"][0]))
    report = validate_endpoint_summary(data)
    assert report.status == "AST_INVALID" and any("Yinelenen" in i for i in report.issues)


def test_same_path_and_method_on_two_endpoints_is_invalid(summary):
    data = copy.deepcopy(summary)
    clone = copy.deepcopy(data["endpoints"][0])
    clone["endpoint_id"] = "EP-CLONE"
    data["endpoints"].append(clone)
    report = validate_endpoint_summary(data)
    assert report.status == "AST_INVALID" and any("iki endpoint" in i for i in report.issues)


def test_route_param_mismatch_is_invalid(summary):
    data = copy.deepcopy(summary)
    ep = next(e for e in data["endpoints"] if "{" in e["path"])
    ep["route_params"] = []
    assert validate_endpoint_summary(data).status == "AST_INVALID"


def test_only_unsupported_methods_means_no_endpoints(summary):
    data = copy.deepcopy(summary)
    data["endpoints"] = [copy.deepcopy(data["endpoints"][0])]
    op = next(iter(data["endpoints"][0]["operations"].values()))
    data["endpoints"][0]["operations"] = {"HEAD": op, "OPTIONS": op}
    report = validate_endpoint_summary(data)
    assert report.status == "AST_NO_ENDPOINTS" and len(report.warnings) == 2


def test_project_mismatch_is_detected(summary):
    report = validate_endpoint_summary(summary, expected_project_id=1, summary_project_id=2)
    assert report.status == "AST_PROJECT_MISMATCH"


def test_bad_http_method_value_is_invalid(summary):
    data = copy.deepcopy(summary)
    ops = data["endpoints"][0]["operations"]
    ops["FETCH"] = next(iter(ops.values()))
    assert validate_endpoint_summary(data).status == "AST_INVALID"


@pytest.mark.django_db
def test_task_fails_with_ast_invalid_when_summary_is_broken(tmp_path, monkeypatch, summary, settings):
    from core import tasks
    from core.generation import fixtures

    # H6-07: görev varsayılan olarak gerçek AST kullanır; bu test açıkça ayrılmış kontrollü fixture modunu sınar.
    settings.GENERATION_INPUT_SOURCE = "controlled_fixture"

    broken = copy.deepcopy(summary)
    broken["endpoints"][0]["path"] = "yol-slash-ile-baslamiyor"
    bad_file = tmp_path / "endpoint_summary.json"
    bad_file.write_text(json.dumps(broken), encoding="utf-8")
    monkeypatch.setitem(fixtures.PATHS, "endpoints", bad_file)
    run = AnalysisRun.objects.create(project=make_project(make_user("ast_sahibi")), method="RULE_BASED")
    out = tasks.run_test_generation.apply(args=[run.id]).get()
    run.refresh_from_db()
    assert out["error_code"] == "AST_INVALID"
    assert run.status == "FAILED" and run.error_code == "AST_INVALID"
    assert run.error_message == "Endpoint/AST analizi çıktısı geçersiz veya tutarsız."
    assert str(tmp_path) not in run.error_message  # dosya yolu kullanıcıya sızmaz
    assert GeneratedTest.objects.filter(analysis_run=run).count() == 0


@pytest.mark.django_db
def test_successful_generation_records_input_source_kind():
    from core import tasks

    run = AnalysisRun.objects.create(project=make_project(make_user("kaynak_sahibi")), method="RULE_BASED")
    tasks.run_test_generation.apply(args=[run.id]).get()
    run.refresh_from_db()
    inputs = run.processing_metadata["generation"]["inputs"]["endpoint_summary"]
    assert run.status == "GENERATED" and inputs["status"] == "OK"
    # H6-07 / #76: varsayılan görev yolu gerçek statik AST analizidir (elle hazırlanmış özet değil).
    assert inputs["source_kind"] == "ast_analysis" and set(inputs["operations"]) == set(FIVE)
    assert run.processing_metadata["generation"]["inputs"]["input_source"] == "ast_analysis"


# ---------------------------------------------------------------- bağımsız referans JSON (API)

@pytest.fixture
def owner(db):
    return make_user("referans_sahibi")


@pytest.fixture
def api(owner):
    return client_for(owner)


@pytest.fixture
def pid(owner):
    return make_project(owner).id


@pytest.mark.django_db
@pytest.mark.parametrize("method", FIVE)
def test_all_five_methods_are_accepted(api, pid, method):
    resp = api.post(REQS, access_rule(pid, f"ACC-{method}", method=method), format="json")
    assert resp.status_code == 201 and resp.json()["http_method"] == method
    saved = ReferenceRequirement.objects.get(project_id=pid, requirement_code=f"ACC-{method}")
    assert saved.http_method == method and saved.specification["method"] == method


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["HEAD", "OPTIONS", "TRACE", "get", "CONNECT"])
def test_other_methods_are_rejected(api, pid, method):
    resp = api.post(REQS, access_rule(pid, f"ACC-X-{method}", method=method), format="json")
    assert resp.status_code == 400 and "method" in resp.json()["errors"]["specification"]
    assert not ReferenceRequirement.objects.filter(project_id=pid).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("spec_patch,key", [
    ({"endpoint": "api/orders/"}, "endpoint"),                 # '/' ile başlamıyor
    ({"endpoint": "https://evil.example/api/"}, "endpoint"),
    ({"endpoint": "/api/or ders/"}, "endpoint"),
    ({"expected_status_by_role": {"": 200}}, "expected_status_by_role"),
    ({"expected_status_by_role": {"anonymous": 99}}, "expected_status_by_role"),
    ({"expected_status_by_role": {"anonymous": 600}}, "expected_status_by_role"),
    ({"expected_status_by_role": {"anonymous": "200x"}}, "expected_status_by_role"),
    ({"expected_status_by_role": {}}, "expected_status_by_role"),
    ({"notlar": "tanımsız alan"}, "notlar"),
])
def test_access_rule_specification_is_validated(api, pid, spec_patch, key):
    payload = access_rule(pid, "ACC-SPEC")
    payload["specification"] = {**payload["specification"], **spec_patch}
    resp = api.post(REQS, payload, format="json")
    assert resp.status_code == 400
    assert key in resp.json()["errors"]["specification"]


@pytest.mark.django_db
def test_conflicting_expected_status_for_same_role_is_rejected(api, pid):
    assert api.post(REQS, access_rule(pid, "ACC-A", statuses={"user": 200}), format="json").status_code == 201
    resp = api.post(REQS, access_rule(pid, "ACC-B", statuses={"user": 403}), format="json")
    assert resp.status_code == 400
    assert "çelişkili" in resp.json()["errors"]["specification"][0]
    assert ReferenceRequirement.objects.filter(project_id=pid).count() == 1


@pytest.mark.django_db
def test_exact_duplicate_rule_is_rejected(api, pid):
    assert api.post(REQS, access_rule(pid, "ACC-1"), format="json").status_code == 201
    resp = api.post(REQS, access_rule(pid, "ACC-2"), format="json")
    assert resp.status_code == 400 and "birden fazla" in resp.json()["errors"]["specification"][0]


@pytest.mark.django_db
def test_complementary_roles_and_inactive_rules_are_allowed(api, pid):
    assert api.post(REQS, access_rule(pid, "ACC-ANON", statuses={"anonymous": 401}), format="json").status_code == 201
    assert api.post(REQS, access_rule(pid, "ACC-USER", statuses={"user": 200}), format="json").status_code == 201
    inactive = access_rule(pid, "ACC-OLD", statuses={"user": 500}, is_active=False)
    assert api.post(REQS, inactive, format="json").status_code == 201


@pytest.mark.django_db
def test_update_that_creates_conflict_is_rejected_and_revision_unchanged(api, pid):
    api.post(REQS, access_rule(pid, "ACC-A", statuses={"user": 200}), format="json")
    b = api.post(REQS, access_rule(pid, "ACC-B", endpoint="/api/other/", statuses={"user": 403}), format="json").json()
    resp = api.patch(f"{REQS}{b['id']}/", {"specification": access_rule(pid, "x", statuses={"user": 403})
                                           ["specification"]}, format="json")
    assert resp.status_code == 400
    assert ReferenceRequirement.objects.get(pk=b["id"]).revision == 1


@pytest.mark.django_db
def test_generation_refused_when_existing_references_conflict(api, pid, delay_spy):
    # API çelişkiyi engeller; ancak H6-02 öncesinden kalmış çelişkili kayıtlar da üretimi durdurmalı.
    from core.models import Project
    project = Project.objects.get(pk=pid)
    make_requirement(project, requirement_code="OLD-1")
    make_requirement(project, requirement_code="OLD-2", specification={
        "schema_version": 1, "endpoint": "/api/orders/<int:pk>/", "method": "DELETE",
        "expected_status_by_role": {"anonymous": 200, "staff": 204}})
    before = run_count()
    resp = api.post(LIST, {"project": pid, "method": "RULE_BASED"}, format="json")
    assert resp.status_code == 400 and "çelişkili" in resp.json()["errors"]["project"][0]
    assert run_count() == before and delay_spy.calls == []


def test_find_reference_conflicts_unit():
    def rule(code, role, status, method="PUT", active=True):
        return {"requirement_code": code, "category": "ACCESS_RULE", "is_active": active,
                "specification": {"endpoint": "/api/x/1", "method": method, "expected_status_by_role": {role: status}}}
    assert find_reference_conflicts([rule("A", "user", 403), rule("B", "admin", 200)]) == []
    assert len(find_reference_conflicts([rule("A", "user", 403), rule("B", "user", 200)])) == 1
    assert find_reference_conflicts([rule("A", "user", 403), rule("B", "user", 200, method="PATCH")]) == []
    assert find_reference_conflicts([rule("A", "user", 403), rule("B", "user", 200, active=False)]) == []
    # sondaki '/' farkı aynı uç noktadır
    a, b = rule("A", "user", 403), rule("B", "user", 200)
    b["specification"]["endpoint"] = "/api/x/1/"
    assert len(find_reference_conflicts([a, b])) == 1


def test_find_reference_conflicts_request_body():
    def rule(code, status, body=None):
        spec = {"endpoint": "/api/x/", "method": "POST", "expected_status_by_role": {"user": status}}
        if body is not None:
            spec["request_body"] = body
        return {"requirement_code": code, "category": "ACCESS_RULE", "is_active": True, "specification": spec}
    # farklı gövdeler farklı isteklerdir: geçerli 201, geçersiz 400 çelişki değildir
    assert find_reference_conflicts([rule("A", 201, {"n": 1}), rule("B", 400, {"n": 0})]) == []
    # aynı gövde (anahtar sırası farklı olsa da) hâlâ çelişkidir
    assert len(find_reference_conflicts([rule("A", 201, {"n": 1, "m": 2}), rule("B", 400, {"m": 2, "n": 1})])) == 1
    # gövdesiz ve boş gövde aynı istektir
    assert len(find_reference_conflicts([rule("A", 201), rule("B", 400, {})])) == 1
    # aynı gövdeli birebir tekrar hâlâ tekrar olarak raporlanır
    assert len(find_reference_conflicts([rule("A", 400, {"n": 0}), rule("B", 400, {"n": 0})])) == 1
    assert find_reference_conflicts([rule("A", 400, {"n": 0}), rule("B", 400, {"n": -1})]) == []

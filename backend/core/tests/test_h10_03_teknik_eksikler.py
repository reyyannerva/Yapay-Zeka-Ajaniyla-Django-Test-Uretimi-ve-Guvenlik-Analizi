"""H10-03 / #72 regresyonları: G-18 (analiz kaydında uygulama sürümü) ve G-11 (BOLA/BFLA ayrımı)."""
from __future__ import annotations

import pytest

from core.models import AnalysisRun, GeneratedTest, TestExecution

from .h6_02_helpers import LIST
from .test_h6_06_end_to_end import _execute, _start
from .test_h7_05_regressions import _dir_project, _h703_sources  # noqa: F401 (autouse fixture)

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------------------------------ G-18

def _sample_run(name):
    _o, api, project = _dir_project(name, "destek_api")
    run_id = _start(api, project.pk)
    _execute(run_id)
    return api, run_id


def test_g18_build_version_and_commit_are_recorded_and_exposed(settings):
    settings.APP_VERSION, settings.APP_COMMIT = "1.0.0", "0123456789abcdef0123456789abcdef01234567"
    api, run_id = _sample_run("h1003_ver")
    stored = AnalysisRun.objects.get(pk=run_id).processing_metadata["generation"]["app"]
    assert stored == {"version": "1.0.0", "commit": "0123456789abcdef0123456789abcdef01234567"}
    assert api.get(f"{LIST}{run_id}/").json()["generation"]["app_version"] == stored


def test_g18_missing_build_info_is_dev_and_null_commit_not_guessed(settings):
    settings.APP_VERSION, settings.APP_COMMIT = "", "  "
    api, run_id = _sample_run("h1003_ver_dev")
    assert api.get(f"{LIST}{run_id}/").json()["generation"]["app_version"] == {"version": "dev", "commit": None}


def test_g18_records_from_before_the_field_report_null():
    from core.api.presenters import _app_version
    assert _app_version(None) is None and _app_version({}) is None


# ------------------------------------------------------------------------------------------ G-11

def _bypass(run, requirement, expected, observed=200):
    gt = GeneratedTest.objects.get(analysis_run=run, requirement_code=requirement)
    TestExecution.objects.create(
        generated_test=gt, attempt_number=1, status="FAIL",
        error_summary=f"AssertionError: [H304] scenario={requirement} check=status expected={expected} "
                      f"observed={observed} | x",
        started_at=run.finished_at, finished_at=run.finished_at, duration_ms=5)


@pytest.mark.parametrize("requirement, expected, rule, owasp, basis", [
    # Sahip erişebiliyor → nesne sahipliğine bağlı erişim: BOLA (değişmedi).
    ("DST-04-USER", 403, "AUTHZ_OBJECT_ACCESS", "API1:2023", "reference_roles"),
    # Yalnızca yönetici (personel) erişebiliyor → işlev düzeyi: BFLA. Önceden nesne rotasında BOLA sayılıyordu.
    ("DST-06-USER", 403, "AUTHZ_FUNCTION_ACCESS", "API5:2023", "reference_roles"),
    ("DST-07-USER", 403, "AUTHZ_FUNCTION_ACCESS", "API5:2023", "reference_roles"),
])
def test_g11_access_violation_type_follows_reference_role_table(requirement, expected, rule, owasp, basis):
    from core.security_analysis import behavioural_candidates
    _o, api, project = _dir_project(f"h1003_g11_{requirement[:6]}", "destek_api")
    _out, run = _execute(_start(api, project.pk))
    _bypass(run, requirement, expected)
    got = [(c.rule_id, c.owasp, c.classification, c.details["classification_basis"])
           for c in behavioural_candidates(run, 1)]
    assert got == [(rule, owasp, "VERIFIED", basis)]


@pytest.mark.parametrize("role, expected, relation, allowed, rule", [
    # Kaynağın sahibi kendi nesnesinde yetkisiz işlem yaptı → BFLA (BOLA tanım gereği olamaz).
    ("owner", 403, "kaynak_sahibi", frozenset({"admin"}), "AUTHZ_FUNCTION_ACCESS"),
    ("owner", 403, None, None, "AUTHZ_FUNCTION_ACCESS"),
    # Yönetici sahibe ait nesnede (yalnızca sahip izinli) → BOLA.
    ("admin", 403, "sahip_olmayan", frozenset({"owner"}), "AUTHZ_OBJECT_ACCESS"),
    # Referans bilgisi yok → önceki kural korunur.
    ("user", 404, None, None, "AUTHZ_OBJECT_ACCESS"),
    ("user", 403, "sahip_olmayan", None, "AUTHZ_OBJECT_ACCESS"),
    ("user", 403, None, frozenset(), "AUTHZ_FUNCTION_ACCESS"),
    ("other_user", 403, None, None, "AUTHZ_OBJECT_ACCESS"),
])
def test_g11_rule_table(role, expected, relation, allowed, rule):
    from core.security_analysis import access_violation_rule
    assert access_violation_rule(role, expected, relation, allowed)[0] == rule


def test_g11_scenario_ids_match_generation():
    """Referans eşlemesi üretimin senaryo kimliğiyle aynı anahtarı kullanır (Türkçe rol adları dahil)."""
    from core.security_analysis import allowed_roles_by_scenario
    run = AnalysisRun(requirements_snapshot=[
        {"requirement_code": "DST-06", "category": "ACCESS_RULE", "is_active": True,
         "specification": {"endpoint": "/x/1/kapat/", "method": "POST",
                           "expected_status_by_role": {"kullanici": 403, "yonetici": 200}}},
        {"requirement_code": "R-2", "category": "ROLE", "specification": {}},
    ])
    assert allowed_roles_by_scenario(run) == {"DST-06-USER": frozenset({"admin"}),
                                              "DST-06-ADMIN": frozenset({"admin"})}

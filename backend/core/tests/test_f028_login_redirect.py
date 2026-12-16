"""F-028: Django oturum görünümlerinde giriş yönlendirmesi (302) anonim GET için erişim reddidir.

before: yalnızca 401/403/404 red sayılıyordu; ``login_required`` görünümünde anonim GET 302 yerine 200 dönse de
(kimliksiz erişim) davranışsal bulgu üretilmiyordu ve test ``is_security_test=False`` işaretleniyordu.
"""
import pytest

from core.access_semantics import login_redirect_denial
from core.generation.engines import access_denial_expected
from core.models import GeneratedTest, TestExecution

from .test_h7_05_regressions import _dir_project  # noqa: F401  (aynı H7-03 fixture kaynağı)
from .test_h7_05_regressions import _h703_sources  # noqa: F401
from .test_h6_06_end_to_end import _execute, _start


@pytest.mark.parametrize("status, role, method, expected", [
    (302, "anonymous", "GET", True),
    (301, "anonymous", "HEAD", True),
    (302, "anonymous", "POST", False),   # anonim form POST'unun 302'si başarıyı da gösterebilir
    (302, "user", "GET", False),        # kimlikli kullanıcının yönlendirmesi red anlamına gelmez
    (200, "anonymous", "GET", False),
])
def test_login_redirect_denial_semantics(status, role, method, expected):
    assert login_redirect_denial(status, role, method) is expected
    assert access_denial_expected(status, role, method=method) is expected


def test_existing_denial_semantics_unchanged():
    assert access_denial_expected(401, "anonymous") and access_denial_expected(403, "user")
    assert not access_denial_expected(400, "user") and not access_denial_expected(405, "user")
    assert not access_denial_expected(302, "anonymous")   # metot bilinmiyorsa yönlendirme red sayılmaz


@pytest.mark.django_db
@pytest.mark.parametrize("method, expected_rule", [("GET", "AUTHN_MISSING"), ("POST", None)])
def test_anonymous_get_served_instead_of_login_redirect_is_verified_authn_finding(method, expected_rule):
    from core.security_analysis import behavioural_candidates
    _o, api, project = _dir_project(f"f028_{method}", "destek_api")
    _out, run = _execute(_start(api, project.pk))
    gt = GeneratedTest.objects.filter(analysis_run=run).order_by("id").first()
    gt.role, gt.expected_status, gt.is_security_test = "anonymous", 302, True
    gt.generation_metadata = {**(gt.generation_metadata or {}), "http_method": method}
    gt.save()
    TestExecution.objects.create(
        generated_test=gt, attempt_number=1, status="FAIL", started_at=run.finished_at, finished_at=run.finished_at,
        duration_ms=5,
        error_summary=f"AssertionError: [H304] scenario={gt.requirement_code} check=status expected=302 observed=200 | x")
    got = [(c.rule_id, c.classification) for c in behavioural_candidates(run, 1)]
    assert got == ([(expected_rule, "VERIFIED")] if expected_rule else [])

"""PDQ-AI: LLM üretimi (H3-04 işaretsiz) testlerin FAIL'inden davranışsal güvenlik bulgusu.

Kök neden (CI 47644562265, qwen2.5-coder:1.5b, pytest_v6): KRS-12-USER ve SIP-16-USER LLM testleri açığı gerçekten
yakaladı ("assert 204 == 403", "assert 200 == 403") ama davranışsal tarayıcı yalnızca kural tabanlı testin
"check=status expected=X observed=Y" işaretini okuduğundan bulgu üretilmedi; LLM yöntemlerinin güvenlik
recall'u yapısal olarak 0 ölçülüyordu.
"""
from __future__ import annotations

import pytest

from core.models import GeneratedTest, TestExecution
from core.security_analysis import behavioural_candidates, observed_status_from_failure

from .test_h7_05_regressions import _dir_project, _execute, _h703_sources, _start  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db

DRF_204 = "assert 204 == 403\n +  where 204 = <Response status_code=204>.status_code"
JSON_200 = ('assert 200 == 403\n +  where 200 = <Response status_code=200, "application/json">.status_code')


@pytest.mark.parametrize("summary,expected,result", [
    ("AssertionError: [H304] scenario=X check=status expected=403 observed=200 | x", 403, (403, 200, True)),
    (DRF_204, 403, (403, 204, False)),
    (JSON_200, 403, (403, 200, False)),
    ("assert 200 == 403\n +  where 200 = <HttpResponse status_code=200, \"text/html\">.status_code", 403,
     (403, 200, False)),
    (DRF_204, 401, None),                             # assert'teki değer referansın beklediği durum değil
    ("assert 200 == 403", 403, None),                 # sol işlenenin yanıt durum kodu olduğu kanıtlanamıyor
    ("assert 200 == 403\n +  where 200 = len(items)", 403, None),
    (DRF_204, None, None),                            # referans beklentisi yoksa çıkarım yok
    ("", 403, None),
])
def test_observed_status_from_failure(summary, expected, result):
    assert observed_status_from_failure(summary, expected) == result


def _llm_failure(run, requirement: str, summary: str, consistency: str | None):
    gt = GeneratedTest.objects.get(analysis_run=run, requirement_code=requirement)
    meta = dict(gt.generation_metadata or {})
    validation = dict(meta.get("validation") or {})
    if consistency is None:
        validation.pop("reference_alignment", None)
    else:
        validation["reference_alignment"] = {"status_consistency": consistency}
    meta["validation"] = validation
    gt.generation_metadata = meta
    gt.save(update_fields=["generation_metadata"])
    TestExecution.objects.create(generated_test=gt, attempt_number=1, status="FAIL", error_summary=summary,
                                 started_at=run.finished_at, finished_at=run.finished_at, duration_ms=5)


@pytest.mark.parametrize("consistency,classification", [("certain", "VERIFIED"), ("partial", "POSSIBLE"),
                                                        ("mismatch", "POSSIBLE"), (None, "POSSIBLE")])
def test_unmarked_llm_failure_yields_finding_with_alignment_based_confidence(consistency, classification):
    _o, api, project = _dir_project(f"pdq_llm_b_{consistency}", "destek_api")
    _out, run = _execute(_start(api, project.pk))
    _llm_failure(run, "DST-04-USER", JSON_200, consistency)
    got = [(c.rule_id, c.classification, c.details["observed_status"]) for c in behavioural_candidates(run, 1)]
    assert got == [("AUTHZ_OBJECT_ACCESS", classification, 200)]
    ex = TestExecution.objects.get(generated_test__analysis_run=run, generated_test__requirement_code="DST-04-USER")
    assert ex.observed_status == 200


def test_unmarked_functional_or_non_bypass_failures_yield_nothing():
    _o, api, project = _dir_project("pdq_llm_b_none", "destek_api")
    _out, run = _execute(_start(api, project.pk))
    # İşlevsel senaryo (400 beklenir) ve reddi bekleyen senaryoda 5xx: bulgu yok.
    _llm_failure(run, "DST-01-USER", "assert 201 == 400\n +  where 201 = <Response status_code=201>.status_code",
                 "certain")
    _llm_failure(run, "DST-04-USER", "assert 500 == 403\n +  where 500 = <Response status_code=500>.status_code",
                 "certain")
    assert behavioural_candidates(run, 1) == []

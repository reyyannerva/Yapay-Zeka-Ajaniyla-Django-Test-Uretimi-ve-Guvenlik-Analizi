"""Liste ve ayrıntı uçlarında satır başına ek sorgu (N+1) olmadığının ölçümü — deploy öncesi kalite (PDQ-PERF).

Her uç, aynı veri şekliyle iki boyutta (küçük / büyük) çağrılır; sorgu sayısı satır sayısıyla büyümemelidir. Mutlak
sayı değil **büyüme** denetlenir: serileştiricideki bir alan satır başına sorgu açarsa test kırmızıya döner.
"""
from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from core.models import SecurityFinding

from .conftest import at, make_endpoint, make_execution, make_project, make_requirement, make_run, make_test, sha

pytestmark = pytest.mark.django_db

SMALL, LARGE = 2, 12


def _client(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def _run_with(project, n: int, tag: str):
    """n uç nokta, n test (her birinde yürütme) ve n bulgu içeren tamamlanmış analiz."""
    run = make_run(project, status="COMPLETED", started_at=at(0), finished_at=at(60))
    for i in range(n):
        ep = make_endpoint(run, path=f"/api/{tag}/{i}/", http_method="GET")
        t = make_test(run, endpoint=ep, requirement_code=f"REQ-{i}-USER", role="user", expected_status=403,
                      validation_status="VALID")
        ex = make_execution(t, status="FAIL", observed_status=200, started_at=at(1), finished_at=at(2), duration_ms=5)
        SecurityFinding.objects.create(
            analysis_run=run, endpoint=ep, test_execution=ex, source="AUTH_TEST", rule_id="AUTHZ_OBJECT_ACCESS",
            severity="HIGH", classification="VERIFIED", owasp_category="API1:2023", confidence="HIGH",
            title=f"bulgu {tag} {i}", fingerprint=sha(f"{tag}-{run.pk}-{i}"), evidence_excerpt="GET → 200")
    return run


def _dataset(n: int):
    user = get_user_model().objects.create_user(username=f"olcum_{n}", password="Gizli-Parola-123")
    projects = [make_project(user, name=f"proje {n}-{i}") for i in range(n)]
    for p in projects:
        make_run(p, status="COMPLETED", started_at=at(0), finished_at=at(30))
    main = projects[0]
    runs = [_run_with(main, n, f"r{n}x{i}") for i in range(n)]
    for _ in range(n):
        make_requirement(main)
    return user, main, runs[-1]


def _queries(client, url: str) -> int:
    with CaptureQueriesContext(connection) as ctx:
        resp = client.get(url)
    assert resp.status_code == 200, (url, resp.status_code)
    return len(ctx.captured_queries)


URLS = {
    "projeler": lambda p, r: "/api/projects/",
    "proje_detay": lambda p, r: f"/api/projects/{p.pk}/",
    "analizler": lambda p, r: "/api/analysis-runs/",
    "proje_analizleri": lambda p, r: f"/api/analysis-runs/?project={p.pk}",
    "analiz_detay": lambda p, r: f"/api/analysis-runs/{r.pk}/",
    "analiz_ast": lambda p, r: f"/api/analysis-runs/{r.pk}/ast/",
    "yurutmeler": lambda p, r: f"/api/analysis-runs/{r.pk}/executions/",
    "bulgular": lambda p, r: f"/api/analysis-runs/{r.pk}/findings/",
    "uretilen_testler": lambda p, r: f"/api/generated-tests/?analysis_run={r.pk}",
    "referanslar": lambda p, r: f"/api/reference-requirements/?project={p.pk}",
}


@pytest.mark.parametrize("name", sorted(URLS))
def test_query_count_does_not_grow_with_rows(name):
    counts = {}
    for n in (SMALL, LARGE):
        user, project, run = _dataset(n)
        counts[n] = _queries(_client(user), URLS[name](project, run))
    print(f"PDQ-PERF {name} n={SMALL}:{counts[SMALL]} n={LARGE}:{counts[LARGE]}")
    assert counts[LARGE] == counts[SMALL], f"{name}: {counts} — satır başına ek sorgu"

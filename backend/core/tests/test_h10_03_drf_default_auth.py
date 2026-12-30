"""H10-03: REST_FRAMEWORK tanımlı ama DEFAULT_AUTHENTICATION_CLASSES yokken DRF varsayılan kimlik doğrulaması.

DRF bu durumda SessionAuthentication + BasicAuthentication uygular. Uç nokta düzeyi (routes.py) bunu doğru
çıkarıyordu; üretim özeti (summary.py) ise mekanizmayı ``unknown`` yazıyordu ve kural tabanlı planlayıcı kimliği
doğrulanmış bütün vakaları UNSUPPORTED_AUTH ile iz bırakmadan reddediyordu (geliştirme: rota_api ROT-01-USER).
Veritabanı gerektirmez."""
from __future__ import annotations

import pytest

from core.ast_analysis import analyze_files, analyze_source, to_endpoint_summary
from core.generation import _agentpath  # noqa: F401  (depo kökünü sys.path'e ekler)
from agent.test_generation.rule_based.contracts import SUPPORTED_AUTH_MECHANISMS  # noqa: E402
from core.ast_analysis.source import read_directory  # noqa: E402

from .h6_07_helpers import BASE, REPO_ROOT, ep  # noqa: E402

URLS = ('from django.urls import path\nfrom app.views import v\nurlpatterns = [path("v/", v)]\n')
VIEWS = ('from rest_framework.decorators import api_view\n@api_view(["GET"])\ndef v(request):\n    pass\n')


def _summary(settings_py: str) -> tuple[dict, dict]:
    files = {**BASE, "proj/settings.py": settings_py, "proj/urls.py": URLS, "app/views.py": VIEWS}
    report = analyze_files(files)
    summary, _ = to_endpoint_summary(report, {}, "proj")
    return report, summary


@pytest.mark.parametrize("settings_py, expected", [
    # Anahtar yok: DRF varsayılanı (hata buydu: ["unknown"]).
    ('ROOT_URLCONF = "proj.urls"\n'
     'REST_FRAMEWORK = {"DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"]}\n',
     ["BasicAuthentication", "SessionAuthentication"]),
    # REST_FRAMEWORK hiç yok: DRF varsayılanı (önceki davranış korunur).
    ('ROOT_URLCONF = "proj.urls"\n', ["BasicAuthentication", "SessionAuthentication"]),
    # Açıkça verilmiş sınıflar olduğu gibi alınır.
    ('ROOT_URLCONF = "proj.urls"\nREST_FRAMEWORK = {"DEFAULT_AUTHENTICATION_CLASSES": '
     '["rest_framework.authentication.TokenAuthentication"]}\n', ["TokenAuthentication"]),
])
def test_summary_mechanisms_follow_drf_defaults_like_endpoint_level(settings_py, expected):
    report, summary = _summary(settings_py)
    assert summary["authentication"]["mechanisms"] == expected
    # Özet ile uç nokta düzeyi aynı kuralı izler.
    assert sorted(ep(report, "/v/")["operations"]["GET"]["authentication"]["classes"]) == expected


def test_dynamic_rest_framework_setting_stays_unknown_not_guessed():
    _, summary = _summary('ROOT_URLCONF = "proj.urls"\nREST_FRAMEWORK = build_settings()\n')
    assert summary["authentication"]["mechanisms"] == ["unknown"]


def test_rota_api_mechanisms_are_supported_by_rule_based_planner():
    # Geliştirme regresyonu: rota_api REST_FRAMEWORK'ü yalnızca izin sınıfıyla tanımlar.
    tree = read_directory(REPO_ROOT / "experiments/audit_llm_diag/fixtures", "rota_api")
    summary, _ = to_endpoint_summary(analyze_source(tree), tree.fixtures, "rota_api")
    mechanisms = summary["authentication"]["mechanisms"]
    assert mechanisms == ["BasicAuthentication", "SessionAuthentication"]
    assert set(mechanisms) <= SUPPORTED_AUTH_MECHANISMS

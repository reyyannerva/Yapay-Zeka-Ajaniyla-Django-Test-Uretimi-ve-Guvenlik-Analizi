"""Hafta 1–7 denetimi: proje referansı LLM vakaları gerçek rota parametrelerini ve oturum bilgisini taşır."""
import pytest

from agent.test_generation.llm.prompt import render
from core.generation.ast_input import prepare_ast_input
from core.models import AnalysisRun, Project

from .conftest import make_project
from .h6_02_helpers import client_for, make_user
from .h6_06_helpers import upload_references
from .test_h6_06_end_to_end import _start
from .test_h7_05_regressions import _refs

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _env(settings, monkeypatch):
    from pathlib import Path
    settings.PROJECT_SOURCE_DIRECTORY_ROOT = str(Path(__file__).resolve().parents[3]
                                                 / "experiments/h7_03_surprise_inputs/fixtures")
    monkeypatch.setattr("core.tasks.run_test_generation.delay", lambda *a, **k: type("R", (), {"id": "t"})())


def test_llm_cases_carry_route_kwargs_and_prompt_is_valid_for_pk_free_routes():
    owner = make_user("audit_route")
    api = client_for(owner)
    project = make_project(owner, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory="destek_api")
    upload_references(api, project.pk, _refs("destek_api"))
    bundle, _inputs, _ids = prepare_ast_input(AnalysisRun.objects.get(pk=_start(api, project.pk)))
    by = {c.scenario_id: c for c in bundle.llm_cases}
    summary_case, detail_case = by["DST-07-USER"], by["DST-02-USER"]
    assert summary_case.url_kwargs == {} and detail_case.url_kwargs == {"pk": 1}
    assert "url = reverse('talep-ozet')" in render(summary_case)
    assert "kwargs={'pk': 1}" in render(detail_case)

"""Faz C: referans istek gövdesi (girdi doğrulama) ve slug kaynak eşleme (F-009) regresyonları."""
import json
from pathlib import Path

import pytest

from core.generation.ast_input import prepare_ast_input
from core.generation.project_reference import resource_key
from core.models import AnalysisRun, Project
from core.serializers import AccessRuleSpecificationSerializer

from .conftest import make_project
from .h6_02_helpers import client_for, make_user
from .h6_06_helpers import upload_references
from .test_h6_06_end_to_end import _start

pytestmark = pytest.mark.django_db
CORPUS = Path(__file__).resolve().parents[3] / "experiments/phase2_dev_corpus"


@pytest.fixture(autouse=True)
def _env(settings, monkeypatch):
    settings.PROJECT_SOURCE_DIRECTORY_ROOT = str(CORPUS / "fixtures")
    monkeypatch.setattr("core.tasks.run_test_generation.delay", lambda *a, **k: type("R", (), {"id": "t"})())


def _bundle(name):
    owner = make_user(f"p2_{name}")
    api = client_for(owner)
    project = make_project(owner, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory=name)
    upload_references(api, project.pk, json.loads((CORPUS / "references" / f"{name}.json").read_text(encoding="utf-8")))
    bundle, inputs, _ids = prepare_ast_input(AnalysisRun.objects.get(pk=_start(api, project.pk)))
    return bundle, inputs


def test_request_body_reaches_both_generators_and_is_not_skipped():
    bundle, _ = _bundle("siparis_api")
    rb = {c.scenario_id: c for c in bundle.rb_cases}
    llm = {c.scenario_id: c for c in bundle.llm_cases}
    assert rb["SIP-01-USER"].request_input == {"urun": "Kalem", "adet": 2}
    assert llm["SIP-03-USER"].request_input == {"urun": "Kalem", "adet": "iki"}
    assert "SIP-05-USER" in rb  # 2xx POST artık gövde verildiği için atlanmaz


def test_slug_detail_route_matches_fixture_resource():
    bundle, inputs = _bundle("kurs_api")
    rb = {c.scenario_id: c for c in bundle.rb_cases}
    assert "KRS-09-ADMIN" in rb and rb["KRS-09-ADMIN"].fixture_resource == "MAT101"
    skipped = {e["scenario_id"] for e in inputs["reference"]["entries"] if e["status"] == "SKIPPED"}
    assert "KRS-09-ADMIN" not in skipped and "KRS-12-ADMIN" not in skipped


def test_resource_key_uses_lookup_field():
    rec = {"pk": 1, "fields": {"kod": "MAT101"}}
    assert resource_key(rec, "kod") == "MAT101" and resource_key(rec, "pk") == 1 and resource_key(rec, None) == 1


@pytest.mark.parametrize("body, ok", [({"a": 1}, True), ([1, 2], False), ("x", False),
                                      ({"a": "x" * 5000}, False), ({"a": {"b": {"c": {"d": {"e": 1}}}}}, False)])
def test_request_body_schema_limits(body, ok):
    s = AccessRuleSpecificationSerializer(data={"schema_version": 1, "endpoint": "/api/x/", "method": "POST",
                                                "expected_status_by_role": {"kullanici": 400}, "request_body": body})
    assert s.is_valid() is ok

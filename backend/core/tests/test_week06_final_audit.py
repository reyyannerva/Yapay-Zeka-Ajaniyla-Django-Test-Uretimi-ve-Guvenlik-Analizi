"""Hafta 6 nihai denetimi — referans sözleşmesi ön koşulları (§11–12) regresyon testleri.

Referans kaydı istek gövdesi taşımaz; gövde, kullanıcı veya kaynak uydurulmaz. Karşılanamayan ön koşulda test
üretilmez ve gerekçe ``inputs["reference"]["entries"]`` içinde ``SKIPPED`` olarak raporlanır. Ön koşul
gerektirmeyen beklentiler (anonim 401, 405, var olmayan kaynak için 404) engellenmez."""
from __future__ import annotations

import io
import json

import pytest

from core.ast_analysis import analyze_source, to_endpoint_summary
from core.ast_analysis.source import read_archive, read_directory
from core.generation.ast_input import build_ast_bundle
from core.generation.inputs import GenerationInputError

from .h6_06_helpers import KUTUPHANE
from .h6_07_helpers import DRF_FIXTURES

DEMO = DRF_FIXTURES.parents[1] / "docs/demo/h5-06/demo-verileri"


def _rule(code, endpoint, method, roles):
    return {"requirement_code": code, "category": "ACCESS_RULE", "is_active": True, "title": code,
            "expected_result": code, "specification": {"schema_version": 1, "endpoint": endpoint, "method": method,
                                                      "expected_status_by_role": roles}}


def _bundle(tree, root, rules):
    report = analyze_source(tree, {"project_id": 7})
    summary, _ = to_endpoint_summary(report, tree.fixtures, root)
    return build_ast_bundle(summary, tree.fixtures, expected_project_id=7, summary_project_id=7, references=rules)


def _kutuphane(rules):
    return _bundle(read_directory(KUTUPHANE.parent, "kutuphane_api"), "kutuphane_api", rules)


def _entries(inputs):
    return {e["scenario_id"]: e for e in inputs["reference"]["entries"]}


def test_positive_post_with_required_fields_is_skipped_not_invented():
    bundle, inputs = _kutuphane([_rule("K-POST", "/api/kitaplar/", "POST",
                                       {"anonim": 401, "kullanici": 201, "yonetici": 201})])
    entries = _entries(inputs)
    assert [c.scenario_id for c in bundle.rb_cases] == ["K-POST-ANONYMOUS"]
    for sid in ("K-POST-USER", "K-POST-ADMIN"):
        assert entries[sid]["status"] == "SKIPPED" and entries[sid]["code"] == "MISSING_SCENARIO_DATA"
        assert "baslik" in entries[sid]["detail"] and "yazar" in entries[sid]["detail"]
    assert all(c.request_input is None for c in bundle.rb_cases)  # gövde uydurulmadı


def test_put_success_needs_payload_but_rejections_and_patch_are_generated():
    bundle, inputs = _kutuphane([
        _rule("K-PUT", "/api/kitaplar/1/", "PUT", {"anonim": 401, "kullanici": 403, "sahip": 200}),
        _rule("K-PATCH", "/api/kitaplar/1/", "PATCH", {"sahip": 200})])
    planned = sorted(c.scenario_id for c in bundle.rb_cases)
    assert planned == ["K-PATCH-OWNER", "K-PUT-ANONYMOUS", "K-PUT-USER"]
    assert _entries(inputs)["K-PUT-OWNER"]["code"] == "MISSING_SCENARIO_DATA"


def test_resource_absent_from_fixture_only_allows_precondition_free_expectations():
    bundle, inputs = _kutuphane([
        _rule("K-YOK", "/api/kitaplar/99/", "GET", {"anonim": 200, "kullanici": 404}),
        _rule("K-YOK-SIL", "/api/kitaplar/99/", "DELETE", {"anonim": 401, "kullanici": 403})])
    planned = sorted(c.scenario_id for c in bundle.rb_cases)
    assert planned == ["K-YOK-SIL-ANONYMOUS", "K-YOK-USER"]
    entries = _entries(inputs)
    assert entries["K-YOK-ANONYMOUS"]["code"] == entries["K-YOK-SIL-USER"]["code"] == "MISSING_SCENARIO_DATA"
    assert "99" in entries["K-YOK-ANONYMOUS"]["detail"]


def test_only_unsatisfiable_rules_still_fail_reference_invalid():
    with pytest.raises(GenerationInputError) as exc:
        _kutuphane([_rule("K-POST", "/api/kitaplar/", "POST", {"kullanici": 201})])
    assert exc.value.code == "REFERENCE_INVALID"
    assert "MISSING_SCENARIO_DATA" in " ".join(exc.value.issues)


def test_h5_06_demo_reference_skips_positive_create_and_replace():
    tree = read_archive(io.BytesIO((DEMO / "ornek-proje.zip").read_bytes()))
    rules = [dict(i, is_active=True) for i in json.loads((DEMO / "referans-gereksinimler.json").read_text("utf-8"))]
    bundle, inputs = _bundle(tree, "ornek-proje", rules)
    skipped = sorted(sid for sid, e in _entries(inputs).items() if e["status"] == "SKIPPED")
    assert skipped == ["REQ-ART-CREATE-ADMIN", "REQ-ART-CREATE-OWNER", "REQ-ART-CREATE-USER",
                       "REQ-ART-REPLACE-ADMIN", "REQ-ART-REPLACE-OWNER"]
    assert len(bundle.rb_cases) == 15 and inputs["reference"]["skipped"] == 5

"""H6-07 / Issue #76 — güvenli kaynak erişimi, import/çalıştırma yasağı, hata/belirsizlik kayıtları, sınırlar,
determinizm ve sözleşme dönüşümü (H3-04 özeti)."""
import json
import os
import sys
from pathlib import Path

import pytest

from core.ast_analysis import AstLimits, SourceError, SummaryError, analyze_files, analyze_source, to_endpoint_summary
from core.ast_analysis.source import read_archive, read_directory, read_memory

from .h6_07_helpers import AST_PROJECTS, BASE, DRF_FIXTURES, SAMPLE_APP, ep, issue_codes, lab, mini, zip_dir
from .zipkit import SYMLINK, build_zip

URLS_OK = ('from django.urls import path\nfrom app.views import ok\n'
           'urlpatterns = [path("ok/", ok, name="ok")]\n')
VIEWS_OK = 'from django.views.decorators.http import require_GET\n@require_GET\ndef ok(request):\n    pass\n'


# ------------------------------------------------------------------ import / çalıştırma yok

def test_target_code_is_never_imported_or_executed(tmp_path):
    sentinel = tmp_path / "EXECUTED"
    hostile = (f"open({str(sentinel)!r}, 'w').write('x')\nraise SystemExit('çalıştırıldı')\n"
               "from django.views.decorators.http import require_POST\n@require_POST\ndef ok(request):\n    pass\n")
    files = {**BASE, "proj/urls.py": URLS_OK, "app/views.py": hostile,
             "app/__init__.py": f"open({str(sentinel)!r}, 'w')\n"}
    before = set(sys.modules)
    r = analyze_files(files)
    assert not sentinel.exists()
    assert set(ep(r, "/ok/")["operations"]) == {"POST"}
    assert not {m for m in set(sys.modules) - before if m.split(".")[0] in ("app", "proj")}


def test_engine_source_has_no_dynamic_execution_primitives():
    pkg = Path(__file__).resolve().parents[1] / "ast_analysis"
    text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(pkg.glob("*.py")))
    assert not __import__("re").search(r"(?<!literal_)eval\(", text)
    assert not __import__("re").search(r"(?<!re\.)compile\(", text)
    for banned in ("exec(", "importlib", "__import__", "subprocess", "runpy",
                   "execute_from_command_line", "django.setup"):
        assert banned not in text, banned


def test_analysis_does_not_modify_source_files():
    before = {p: p.read_bytes() for p in SAMPLE_APP.rglob("*.py") if "__pycache__" not in p.parts}
    analyze_source(read_directory(DRF_FIXTURES, "sample_app"))
    after = {p: p.read_bytes() for p in SAMPLE_APP.rglob("*.py") if "__pycache__" not in p.parts}
    assert before == after


# ------------------------------------------------------------------ kaynak erişimi (ZIP / dizin)

def test_zip_and_directory_sources_give_identical_endpoints():
    z = analyze_source(read_archive(__import__("io").BytesIO(zip_dir(SAMPLE_APP))))
    d = lab("sample_app")
    assert z["endpoints"] == d["endpoints"] and z["source"]["sha256"] == d["source"]["sha256"]


def test_zip_with_top_level_folder_detects_project_root():
    r = analyze_source(read_archive(__import__("io").BytesIO(zip_dir(SAMPLE_APP, "proje-v1/"))))
    assert r["project_root"] == "proje-v1" and r["stats"]["endpoints"] == 5


def test_zip_traversal_and_symlink_members_are_skipped():
    data = build_zip({"proj/urls.py": URLS_OK}, raw=[("../evil.py", "x=1", None), ("/abs.py", "x=1", None),
                                                    ("app/link.py", "/etc/passwd", SYMLINK)])
    tree = read_archive(__import__("io").BytesIO(data))
    reasons = {s["reason"] for s in tree.skipped}
    assert "SYMLINK" in reasons and len(tree.skipped) == 3
    assert set(tree.python) == {"proj/urls.py"}


def test_invalid_archive_is_controlled_error():
    with pytest.raises(SourceError) as exc:
        read_archive(__import__("io").BytesIO(b"zip degil"))
    assert (exc.value.code, exc.value.reason) == ("AST_NOT_AVAILABLE", "ARCHIVE_UNREADABLE")


def test_directory_outside_allowed_root_is_rejected(tmp_path):
    (tmp_path / "root").mkdir()
    with pytest.raises(SourceError) as exc:
        read_directory(tmp_path / "root", "../")
    assert exc.value.reason == "PATH_OUTSIDE_ROOT"


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="sembolik bağ desteklenmiyor")
def test_directory_symlinks_are_not_followed(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("GIZLI = 1\n")
    proj = tmp_path / "root" / "p"
    proj.mkdir(parents=True)
    (proj / "urls.py").write_text("urlpatterns = []\n")
    os.symlink(outside, proj / "leak.py")
    os.symlink(tmp_path, proj / "loopdir")
    tree = read_directory(tmp_path / "root", "p")
    assert set(tree.python) == {"urls.py"} and {s["reason"] for s in tree.skipped} == {"SYMLINK"}


def test_excluded_directories_and_test_modules_are_not_analyzed():
    tree = read_memory({"app/views.py": "x=1", "venv/lib/x.py": "x=1", "node_modules/a.py": "x=1",
                        "app/migrations/0001.py": "x=1", "app/tests/test_x.py": "x=1", "conftest.py": "x=1",
                        "app/test_views.py": "x=1", "app/fixtures/data.json": "[]", ".git/hooks/h.py": "x=1"})
    assert set(tree.python) == {"app/views.py"} and set(tree.fixtures) == {"app/fixtures/data.json"}


def test_limits_file_count_total_size_and_large_file():
    files = {f"m{i}.py": "x = 1\n" for i in range(5)}
    with pytest.raises(SourceError) as exc:
        read_memory(files, AstLimits(max_python_files=3))
    assert exc.value.reason == "LIMIT_FILE_COUNT"
    with pytest.raises(SourceError) as exc:
        read_memory({"a.py": "x" * 600, "b.py": "x" * 600}, AstLimits(max_total_bytes=1000))
    assert exc.value.reason == "LIMIT_TOTAL_BYTES"
    tree = read_memory({"big.py": "x" * 2000, "small.py": "x=1"}, AstLimits(max_file_bytes=1024))
    assert set(tree.python) == {"small.py"} and tree.skipped == [{"path": "big.py", "reason": "FILE_TOO_LARGE"}]


def test_limits_come_from_django_settings(settings):
    settings.AST_ANALYSIS_LIMITS = {"max_python_files": 7}
    assert AstLimits.from_settings().max_python_files == 7


# ------------------------------------------------------------------ bozuk / eksik / dinamik yapılar

def test_syntax_error_in_view_module_gives_partial_result_with_issue():
    files = {**BASE, "proj/urls.py": URLS_OK + 'from app.broken import b\nurlpatterns += [path("b/", b)]\n',
             "app/views.py": VIEWS_OK, "app/broken.py": "def b(request:\n    pass\n"}
    r = analyze_files(files)
    assert r["status"] == "partial" and "PARSE_ERROR" in issue_codes(r)
    assert [e["path"] for e in r["endpoints"]] == ["/ok/"]
    parse = next(i for i in r["issues"] if i["code"] == "PARSE_ERROR")
    assert parse["file"] == "app/broken.py" and parse["line"] == 1
    assert any(u["kind"] == "UNRESOLVED_VIEW" for u in r["unresolved"])


def test_syntax_error_in_root_urlconf_fails_and_maps_to_ast_invalid():
    r = mini("urlpatterns = [\n", VIEWS_OK)
    assert r["status"] == "failed" and "ROOT_URLCONF_UNPARSEABLE" in issue_codes(r)
    with pytest.raises(SummaryError) as exc:
        to_endpoint_summary(r, {}, "x")
    assert exc.value.code == "AST_INVALID"


def test_undecodable_file_is_encoding_error():
    r = analyze_files({**BASE, "proj/urls.py": URLS_OK, "app/views.py": VIEWS_OK, "app/bad.py": b'x = "\xff\xfe"\n'})
    assert "ENCODING_ERROR" in issue_codes(r) and r["status"] == "partial"


def test_missing_include_target_is_recorded():
    r = mini('from django.urls import include, path\nurlpatterns = [path("x/", include("yok.urls"))]\n')
    assert r["unresolved"][0]["kind"] == "INCLUDE_TARGET_NOT_FOUND" and r["endpoints"] == []
    assert r["unresolved"][0]["route_prefix"] == "x/"


def test_unresolved_third_party_view_import_is_not_guessed():
    r = mini('from django.urls import path\nfrom thirdparty.views import magic\n'
             'urlpatterns = [path("m/", magic)]\n')
    assert r["endpoints"] == [] and r["unresolved"][0]["kind"] == "UNRESOLVED_VIEW"


def test_circular_include_is_detected_without_recursion_error():
    r = mini('from django.urls import include, path\nurlpatterns = [path("a/", include("app.urls"))]\n',
             extra={"app/urls.py": 'from django.urls import include, path\n'
                                   'urlpatterns = [path("b/", include("app.urls"))]\n'})
    assert any(u["kind"] == "CIRCULAR_INCLUDE" for u in r["unresolved"])


def test_dynamic_route_loop_and_non_literal_pattern_are_uncertain():
    r = mini('from django.urls import path\nfrom app.views import ok\nR = "x" + str(1)\n'
             'urlpatterns = [path(R, ok)]\nfor n in range(2):\n    urlpatterns.append(path(f"r{n}/", ok))\n',
             VIEWS_OK)
    kinds = [u["kind"] for u in r["unresolved"]]
    assert kinds.count("DYNAMIC_ROUTE") == 2 and r["endpoints"] == []


def test_unconvertible_regex_route_is_not_turned_into_fake_path():
    r = mini('from django.urls import re_path\nfrom app.views import ok\n'
             'urlpatterns = [re_path(r"^(a|b)/ok/$", ok)]\n', VIEWS_OK)
    assert r["endpoints"] == [] and r["unresolved"][0]["kind"] == "DYNAMIC_ROUTE"


def test_shadowed_duplicate_route_keeps_first_match():
    r = mini('from django.urls import path\nfrom app.views import ok, other\n'
             'urlpatterns = [path("ok/", ok), path("ok/", other)]\n',
             VIEWS_OK + '@require_GET\ndef other(request):\n    pass\n')
    assert ep(r, "/ok/")["view"]["name"] == "ok" and "SHADOWED_ROUTE" in issue_codes(r)


def test_dynamic_rest_framework_setting_makes_auth_unknown():
    r = mini('from django.urls import path\nfrom app.views import v\nurlpatterns = [path("v/", v)]\n',
             'from rest_framework.decorators import api_view\n@api_view(["GET"])\ndef v(request):\n    pass\n',
             settings=SETTINGS_DYNAMIC)
    op = ep(r, "/v/")["operations"]["GET"]
    assert op["authentication"]["required_safe"] is None and "DYNAMIC_SETTINGS" in op["uncertainties"]


SETTINGS_DYNAMIC = 'ROOT_URLCONF = "proj.urls"\nREST_FRAMEWORK = load_config()\n'


def test_ambiguous_root_urlconf_is_not_guessed():
    files = {"a/urls.py": "urlpatterns = []\n", "b/urls.py": "urlpatterns = []\n", "a/__init__.py": "",
             "b/__init__.py": ""}
    r = analyze_files(files)
    assert r["status"] == "failed" and r["root_urlconf"] is None and "ROOT_URLCONF_AMBIGUOUS" in issue_codes(r)
    with pytest.raises(SummaryError) as exc:
        to_endpoint_summary(r, {}, "x")
    assert exc.value.code == "AST_NOT_AVAILABLE"


def test_single_urls_module_is_inferred_when_settings_missing():
    r = analyze_files({"p/__init__.py": "", "p/urls.py": URLS_OK.replace("app.views", "p.views"),
                       "p/views.py": VIEWS_OK})
    assert r["root_urlconf"] == "p.urls" and r["root_urlconf_source"] == "inferred"


def test_empty_project_fails_cleanly():
    r = analyze_files({})
    assert r["status"] == "failed" and r["endpoints"] == [] and r["stats"]["parsed_modules"] == 0


def test_project_without_endpoints_maps_to_ast_no_endpoints():
    r = mini("urlpatterns = []\n")
    assert r["status"] == "complete" and r["endpoints"] == []
    with pytest.raises(SummaryError) as exc:
        to_endpoint_summary(r, {}, "x")
    assert exc.value.code == "AST_NO_ENDPOINTS"


def test_missing_fixture_data_is_reported_not_faked():
    # H7-05 (#56, H703-D01): fixture yokluğu artık özet aşamasında tüm projeyi düşürmez. Dosya yoksa null kalır
    # (uydurulmaz); fixture gerektiren vakalar üretimde gerekçeli atlanır, hiç vaka kalmazsa FIXTURE_DATA_MISSING
    # raporlanır (test_h7_05_regressions). Önceki beklenti fonksiyon view'lı projeleri tamamen düşürüyordu.
    r = lab("drf_lab")
    summary, _ex = to_endpoint_summary(r, {}, "drf_lab")
    assert summary["target_app"]["fixture_files"] == {"users": None, "resources": None}
    assert summary["target_app"]["fixtures"] == ["unknown"]


# ------------------------------------------------------------------ determinizm ve sözleşme

def test_report_is_deterministic_and_order_independent():
    files = {p.relative_to(SAMPLE_APP).as_posix(): p.read_bytes() for p in SAMPLE_APP.rglob("*")
             if p.is_file() and p.suffix in (".py", ".json") and "__pycache__" not in p.parts}
    a = json.dumps(analyze_files(files), sort_keys=True)
    b = json.dumps(analyze_files(dict(reversed(list(files.items())))), sort_keys=True)
    assert a == b


def test_report_contains_no_numeric_confidence_score():
    text = json.dumps(lab("drf_lab"))
    assert "confidence" not in text and "score" not in text


def test_report_contract_top_level_keys():
    r = lab("sample_app")
    assert set(r) == {"schema_version", "analyzer", "context", "source", "project_root", "settings_module",
                      "settings_module_source", "root_urlconf", "root_urlconf_source", "status", "stats",
                      "endpoints", "unresolved", "settings", "issues"}
    assert r["analyzer"]["mode"] == "static_ast_no_import_no_execution" and r["context"] == {"project_id": 1}
    e = r["endpoints"][0]
    assert set(e) == {"endpoint_id", "path", "url_name", "route_params", "route_source", "view", "operations",
                      "resource", "uncertainties"}
    assert set(next(iter(e["operations"].values()))) == {
        "action", "action_evidence", "handler", "method_evidence", "authentication", "authorization",
        "csrf_exempt", "uncertainties"}


def _summary(name):
    r = lab(name)
    root = DRF_FIXTURES if name == "sample_app" else AST_PROJECTS
    tree = read_directory(root, name)
    return to_endpoint_summary(r, tree.fixtures, name)


def test_sample_app_summary_passes_h3_04_schema_and_matches_manual_structure():
    from agent.test_generation.rule_based.loaders import parse_endpoint_summary
    summary, excluded = _summary("sample_app")
    parsed = parse_endpoint_summary(summary)
    assert summary["source"]["kind"] == "ast_analysis" and summary["source"]["ast_integration"] is True
    assert excluded == [] and len(parsed.endpoints) == 5 and all(e.supported for e in parsed.endpoints)
    assert summary["target_app"]["fixture_files"] == {"users": "catalog/fixtures/users.json",
                                                      "resources": "catalog/fixtures/articles.json"}
    detail = next(e for e in summary["endpoints"] if e["path"] == "/api/articles/{pk}/")
    assert detail["route_params"] == [{"name": "pk", "type": "int", "source": "fixture_ref.article"}]


def test_summary_never_leaks_flaw_labels():
    summary, _ = _summary("sample_app")
    assert all(e["intentionally_insecure"] is False for e in summary["endpoints"])
    assert "is_known_flaw" not in json.dumps(summary) and "deviation" not in json.dumps(summary)


def test_summary_uses_null_and_unknown_for_uncertain_auth():
    summary, _ = _summary("sample_app")
    op = next(e for e in summary["endpoints"] if e["path"] == "/api/articles/")["operations"]["GET"]
    assert op["authentication_required"] is None and op["object_permission"] == "unknown"
    insecure = next(e for e in summary["endpoints"] if e["path"] == "/api/insecure/articles/")
    assert insecure["operations"]["GET"] == {"action": "list", "authentication_required": False,
                                            "object_permission": "none"}


def test_drf_lab_summary_marks_unsupported_and_excludes_methodless():
    from agent.test_generation.rule_based.loaders import parse_endpoint_summary
    summary, excluded = _summary("drf_lab")
    parse_endpoint_summary(summary)  # şema + yol/parametre tutarlılığı
    by_path = {e["path"]: e for e in summary["endpoints"]}
    assert by_path["/api/v1/"]["supported"] is False and "kök" in by_path["/api/v1/"]["unsupported_reason"]
    # H7-05 (#56, H703-D04): modeli olmayan uç artık desteklenir (kaynak gerektirmeyen erişim kuralları sınanır);
    # model bilgisi uydurulmaz.
    assert by_path["/api/v1/stats/"]["supported"] is True and by_path["/api/v1/stats/"]["resource"]["model"] is None
    assert by_path["/api/v1/products/{pk}/"]["supported"] is True
    assert excluded == []
    ids = [e["endpoint_id"] for e in summary["endpoints"]]
    assert len(ids) == len(set(ids))


def test_django_views_are_supported_and_missing_resources_are_not_faked():
    # H7-05 (#56, H703-D04): Django view'ları ve modeli çözümlenemeyen uçlar artık kendiliğinden desteklenmeyen
    # değildir (önceki beklenti: "Django view ... yalnızca DRF"). Kaynak fixture'ı yine uydurulmaz: null kalır.
    from core.ast_analysis.summary import _unsupported_reason
    r = lab("django_lab")
    reasons = {e["path"]: _unsupported_reason(e) for e in r["endpoints"] if e["operations"]}
    assert reasons and all(v is None for v in reasons.values())
    users_only = {"x/fixtures/u.json": json.dumps([{"model": "auth.user", "pk": 1, "fields": {}}]).encode()}
    summary, _ex = to_endpoint_summary(r, users_only, "django_lab")
    assert summary["target_app"]["fixture_files"]["users"] == "x/fixtures/u.json"
    assert summary["target_app"]["fixture_files"]["resources"] is None


def test_ground_truth_and_scenarios_are_not_touched_by_analysis():
    import hashlib
    paths = [DRF_FIXTURES.parent / "reference_cases/ground_truth.json", DRF_FIXTURES / "scenarios/scenarios.json"]
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    _summary("sample_app")
    analyze_source(read_directory(DRF_FIXTURES, "sample_app"))
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths] == before
    from core.ast_analysis import summary as summary_mod
    src = Path(summary_mod.__file__).read_text(encoding="utf-8")
    assert "ground_truth" not in src.replace("Ground truth", "")  # adaptör referans verisini okumaz

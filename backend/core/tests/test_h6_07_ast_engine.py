"""H6-07 / Issue #76 — Django/DRF statik AST çıkarımı (URL, view, HTTP metodu, kimlik/izin, ayarlar).

Girdiler gerçek kaynak dosyalarıdır: ``benchmarks/drf_fixtures/sample_app`` (H3-01 kontrollü hedef) ile
``core/tests/ast_projects/{drf_lab,django_lab}``. Beklenen değerler kaynak koddan elle belirlenmiştir.
"""
import json

import pytest

from .h6_07_helpers import REPO_ROOT, ep, issue_codes, lab, mini

FIVE = {"GET", "POST", "PUT", "PATCH", "DELETE"}


# ------------------------------------------------------------------ sample_app (H3-01 kontrollü hedef)

def test_sample_app_paths_match_the_independent_manual_summary():
    """H3-04 elle hazırlanmış özetle aynı 5 yol şablonu — gerçek kaynaktan, otomatik."""
    manual = json.loads((REPO_ROOT / "experiments/h3_04_rule_based_baseline/"
                         "endpoint_summary.json").read_text(encoding="utf-8"))
    assert {e["path"] for e in lab("sample_app")["endpoints"]} == {e["path"] for e in manual["endpoints"]}


def test_sample_app_extracts_all_five_methods_with_expected_operations():
    r = lab("sample_app")
    assert r["status"] == "complete" and r["root_urlconf"] == "config.urls"
    assert {m for e in r["endpoints"] for m in e["operations"]} == FIVE
    assert set(ep(r, "/api/articles/")["operations"]) == {"GET", "POST"}
    assert set(ep(r, "/api/articles/{pk}/")["operations"]) == {"GET", "PUT", "PATCH", "DELETE"}
    assert set(ep(r, "/api/articles/{pk}/publish/")["operations"]) == {"POST"}
    assert set(ep(r, "/api/insecure/articles/")["operations"]) == {"GET"}
    assert set(ep(r, "/api/insecure/articles/{pk}/")["operations"]) == {"GET", "PUT", "PATCH", "DELETE"}


def test_sample_app_view_types_and_modules():
    r = lab("sample_app")
    assert ep(r, "/api/articles/")["view"].items() >= {"name": "ArticleViewSet", "module": "catalog.views",
                                                       "type": "ViewSet"}.items()
    assert ep(r, "/api/articles/{pk}/publish/")["view"]["type"] == "APIView"
    assert ep(r, "/api/insecure/articles/")["view"]["type"] == "GenericAPIView"
    assert ep(r, "/api/insecure/articles/")["view"]["module"] == "catalog.insecure"


def test_sample_app_router_actions_follow_drf_rules():
    ops = ep(lab("sample_app"), "/api/articles/{pk}/")["operations"]
    assert {m: o["action"] for m, o in ops.items()} == {"GET": "retrieve", "PUT": "update",
                                                        "PATCH": "partial_update", "DELETE": "destroy"}
    assert all(o["method_evidence"] == "framework_rule" for o in ops.values())


def test_sample_app_explicit_handler_is_observed_with_location():
    op = ep(lab("sample_app"), "/api/articles/{pk}/publish/")["operations"]["POST"]
    assert op["method_evidence"] == "observed"
    assert op["handler"]["name"] == "post" and op["handler"]["file"] == "catalog/views.py" and op["handler"]["line"]


def test_sample_app_custom_permission_is_marked_uncertain_not_guessed():
    e = ep(lab("sample_app"), "/api/articles/")
    op = e["operations"]["GET"]
    assert op["authorization"]["permission_classes"] == ["IsOwnerOrAdminOrReadOnly"]
    assert op["authentication"]["required_safe"] is None and op["authentication"]["evidence"] == "unknown"
    assert op["authorization"]["object_level"] == "custom_unverified"
    assert "CUSTOM_PERMISSION" in e["uncertainties"]


def test_sample_app_known_permissions_resolve_to_definite_requirements():
    r = lab("sample_app")
    anon = ep(r, "/api/insecure/articles/")["operations"]["GET"]
    authd = ep(r, "/api/insecure/articles/{pk}/")["operations"]["DELETE"]
    assert anon["authorization"]["permission_classes"] == ["AllowAny"]
    assert anon["authentication"]["required_safe"] is False and anon["authorization"]["source"] == "view_attribute"
    assert authd["authorization"]["permission_classes"] == ["IsAuthenticated"]
    assert authd["authentication"]["required_unsafe"] is True


def test_sample_app_authentication_comes_from_settings():
    auth = ep(lab("sample_app"), "/api/articles/")["operations"]["POST"]["authentication"]
    assert sorted(auth["classes"]) == ["BasicAuthentication", "SessionAuthentication"]
    assert auth["classes_source"] == "settings"


def test_sample_app_resource_owner_and_writable_fields():
    res = ep(lab("sample_app"), "/api/articles/")["resource"]
    assert res["model"] == "catalog.Article" and res["model_evidence"] == "observed"
    assert res["owner_field"] == "owner" and res["owner_evidence"] == "observed"  # perform_create save(owner=...)
    assert res["writable_fields"] == {
        "title": {"type": "string", "required": True, "allow_blank": False, "max_length": 200},
        "body": {"type": "string", "required": False, "allow_blank": True},
        "is_published": {"type": "boolean", "required": False}}


def test_sample_app_model_inferred_from_get_object_or_404():
    res = ep(lab("sample_app"), "/api/articles/{pk}/publish/")["resource"]
    assert res["model"] == "catalog.Article" and res["model_evidence"] == "inferred"


def test_route_and_view_source_locations_are_relative_paths():
    e = ep(lab("sample_app"), "/api/articles/{pk}/publish/")
    assert e["route_source"]["file"] == "catalog/urls.py" and isinstance(e["route_source"]["line"], int)
    assert e["view"]["file"] == "catalog/views.py"
    assert not e["route_source"]["file"].startswith("/") and ".." not in e["view"]["file"]


# ------------------------------------------------------------------ DRF: router, ViewSet, action

def test_default_router_root_is_reported_as_framework_generated():
    root = ep(lab("drf_lab"), "/api/v1/")
    assert root["view"]["kind"] == "drf_router_root" and "FRAMEWORK_GENERATED_ROOT" in root["uncertainties"]


def test_model_viewset_produces_list_and_detail_routes():
    r = lab("drf_lab")
    assert set(ep(r, "/api/v1/products/")["operations"]) == {"GET", "POST"}
    assert set(ep(r, "/api/v1/products/{pk}/")["operations"]) == {"GET", "PUT", "PATCH", "DELETE"}
    assert ep(r, "/api/v1/products/{pk}/")["url_name"] == "product-detail"


def test_readonly_model_viewset_has_only_get_and_custom_lookup():
    r = lab("drf_lab")
    assert set(ep(r, "/api/v1/catalog/")["operations"]) == {"GET"}
    detail = ep(r, "/api/v1/catalog/{slug}/")
    assert set(detail["operations"]) == {"GET"} and detail["route_params"][0]["name"] == "slug"
    assert detail["route_params"][0]["type"] == "str"


def test_router_basename_derived_from_queryset_model():
    assert ep(lab("drf_lab"), "/api/v1/catalog/")["url_name"] == "product-list"


def test_generic_viewset_with_mixins_exposes_only_mixin_actions():
    r = lab("drf_lab")
    assert {m: o["action"] for m, o in ep(r, "/api/v1/coupons/")["operations"].items()} == {
        "GET": "list", "POST": "create"}
    assert {m: o["action"] for m, o in ep(r, "/api/v1/coupons/{pk}/")["operations"].items()} == {
        "DELETE": "destroy"}


def test_action_decorator_detail_methods_and_url_path():
    r = lab("drf_lab")
    restock = ep(r, "/api/v1/products/{pk}/restock/")
    featured = ep(r, "/api/v1/products/featured/")
    assert set(restock["operations"]) == {"POST"} and restock["url_name"] == "product-restock"
    assert restock["operations"]["POST"]["action"] == "custom_action"
    assert set(featured["operations"]) == {"GET"} and featured["route_params"] == []


def test_action_level_permission_override_takes_precedence():
    op = ep(lab("drf_lab"), "/api/v1/products/{pk}/restock/")["operations"]["POST"]
    assert op["authorization"]["permission_classes"] == ["IsAdminUser"]
    assert op["authorization"]["source"] == "action" and op["authorization"]["staff_only"] is True


def test_viewset_as_view_mapping_assigned_to_variable():
    e = ep(lab("drf_lab"), "/api/v1/manual/{pk}/")
    assert {m: o["action"] for m, o in e["operations"].items()} == {"GET": "retrieve", "DELETE": "destroy"}


def test_get_permissions_override_is_dynamic_and_not_presented_as_certain():
    for path in ("/api/v1/dynamic/", "/api/v1/dynamic/{pk}/"):
        e = ep(lab("drf_lab"), path)
        assert "DYNAMIC_PERMISSIONS" in e["uncertainties"]
        for op in e["operations"].values():
            assert op["authentication"]["required_safe"] is None and op["authentication"]["required_unsafe"] is None
            assert op["authorization"]["evidence"] == "unknown"


def test_object_only_custom_permission_combined_with_known_permission():
    op = ep(lab("drf_lab"), "/api/v1/products/{pk}/")["operations"]
    assert op["GET"]["authentication"]["required_safe"] is False
    assert op["DELETE"]["authentication"]["required_unsafe"] is True
    assert op["DELETE"]["authorization"]["object_level"] == "custom_unverified"


def test_composite_permission_expression_is_evaluated():
    op = ep(lab("drf_lab"), "/api/v1/coupons/")["operations"]["GET"]
    assert op["authorization"]["permission_classes"] == ["(IsAuthenticated | IsAdminUser)"]
    assert op["authentication"]["required_safe"] is True


# ------------------------------------------------------------------ DRF: APIView, generic, api_view

def test_apiview_handlers_and_authentication_override():
    e = ep(lab("drf_lab"), "/api/v1/stats/")
    assert set(e["operations"]) == {"GET", "DELETE"}
    auth = e["operations"]["GET"]["authentication"]
    assert auth["classes"] == ["TokenAuthentication"] and auth["classes_source"] == "view_attribute"


@pytest.mark.parametrize("path,methods", [
    ("/api/v1/products-new/", {"POST"}),
    ("/api/v1/products-edit/{pk}/", {"PUT", "PATCH"}),
    ("/api/v1/products-remove/{pk}/", {"DELETE"}),
    ("/api/v1/products-view/{pk}/", {"GET"}),
])
def test_generic_views_map_to_framework_methods(path, methods):
    e = ep(lab("drf_lab"), path)
    assert set(e["operations"]) == methods and e["view"]["type"] == "GenericAPIView"
    assert all(o["method_evidence"] == "framework_rule" for o in e["operations"].values())


def test_http_method_names_restricts_generic_view():
    assert set(ep(lab("drf_lab"), "/api/v1/limited/")["operations"]) == {"GET"}


def test_settings_default_permission_applies_when_view_has_none():
    op = ep(lab("drf_lab"), "/api/v1/products-new/")["operations"]["POST"]
    assert op["authorization"]["permission_classes"] == ["IsAuthenticated"]
    assert op["authorization"]["source"] == "settings"


def test_permission_inherited_from_project_base_class():
    op = ep(lab("drf_lab"), "/api/v1/admin-report/")["operations"]["GET"]
    assert op["authorization"]["permission_classes"] == ["IsAdminUser"] and op["method_evidence"] == "observed"


def test_subclass_of_known_permission_without_override_uses_framework_rule():
    op = ep(lab("drf_lab"), "/api/v1/products-edit/{pk}/")["operations"]["PUT"]
    assert op["authorization"]["permission_classes"] == ["PlainReadOnly"]
    assert op["authentication"]["required_unsafe"] is True and op["authentication"]["required_safe"] is False


def test_api_view_decorator_methods_and_permission_decorator():
    e = ep(lab("drf_lab"), "/api/v1/ping/")
    assert set(e["operations"]) == {"GET", "POST"} and e["view"]["kind"] == "drf_function_view"
    assert e["operations"]["POST"]["authorization"]["source"] == "decorator"
    assert e["operations"]["POST"]["authentication"]["required_unsafe"] is False


def test_api_view_without_arguments_defaults_to_get_by_framework_rule():
    op = ep(lab("drf_lab"), "/api/v1/health/")["operations"]
    assert set(op) == {"GET"} and op["GET"]["method_evidence"] == "framework_rule"


def test_re_path_named_group_with_put_patch_delete():
    e = ep(lab("drf_lab"), "/api/v1/bulk/{batch_id}/")
    assert set(e["operations"]) == {"PUT", "PATCH", "DELETE"}
    assert e["route_params"][0] == {"name": "batch_id", "type": "int", "evidence": "inferred"}


def test_include_with_tuple_namespace_and_relative_import():
    e = ep(lab("drf_lab"), "/api/v1/extra/items/{slug}/")
    assert e["url_name"] == "extra:item" and set(e["operations"]) == {"PATCH"}
    assert e["view"]["module"] == "shop.api.views" and e["route_params"][0]["type"] == "slug"


def test_drf_lab_covers_five_methods_and_is_complete():
    r = lab("drf_lab")
    assert r["status"] == "complete" and not r["unresolved"]
    assert all(r["stats"]["methods"][m] > 0 for m in FIVE)


# ------------------------------------------------------------------ Django FBV / CBV

def test_require_http_methods_and_login_required():
    e = ep(lab("django_lab"), "/blog/posts/{pk}/")
    assert set(e["operations"]) == {"GET", "PUT", "DELETE"} and e["view"]["type"] == "DjangoFunctionView"
    auth = e["operations"]["PUT"]["authentication"]
    assert auth["required_unsafe"] is True and e["operations"]["PUT"]["authorization"]["source"] == "django_decorator"


def test_require_post_permission_required_and_csrf_exempt():
    op = ep(lab("django_lab"), "/blog/posts/new/")["operations"]
    assert set(op) == {"POST"}
    assert op["POST"]["authorization"]["django_permissions"] == ["blog.add_post"] and op["POST"]["csrf_exempt"]


def test_require_get_and_require_safe():
    r = lab("django_lab")
    assert set(ep(r, "/archive/{year}/")["operations"]) == {"GET"}
    assert set(ep(r, "/blog/sub/leaf/{item_id}/")["operations"]) == {"GET"}


def test_request_method_branches_are_inferred_with_uncertainty():
    e = ep(lab("django_lab"), "/legacy/{slug}/")
    assert set(e["operations"]) == {"GET", "POST"}
    assert all(o["method_evidence"] == "inferred" for o in e["operations"].values())
    assert "PLAIN_VIEW_ACCEPTS_ANY_METHOD" in e["uncertainties"]


def test_plain_function_view_reports_get_as_framework_rule_with_uncertainty():
    # H7-05 (#56, H703-D05): önceki beklenti "metot kanıtı yoksa işlem yok" idi; bu, uç noktanın analiz
    # sonucundan sessizce kaybolmasına yol açtı (H7-03 AST-A, R=0,875). Kısıtsız düz Django view'ı Django
    # tarafından her metotla çağrılır; GET kesin olarak işlenir. GET kanıt türüyle (framework_rule) raporlanır,
    # diğer metotlar sıralanmaz ve belirsizlik açıkça yazılır: bilgi kesinmiş gibi sunulmaz.
    e = ep(lab("django_lab"), "/")
    assert set(e["operations"]) == {"GET"} and e["operations"]["GET"]["method_evidence"] == "framework_rule"
    assert "PLAIN_VIEW_ACCEPTS_ANY_METHOD" in e["uncertainties"]


def test_django_class_views_handlers_and_mixins():
    r = lab("django_lab")
    comments = ep(r, "/blog/posts/{pk}/comments/")
    assert set(comments["operations"]) == {"GET", "PATCH"}
    assert comments["operations"]["PATCH"]["authorization"]["django_permissions"] == ["blog.change_comment"]
    posts = ep(r, "/blog/posts/")
    assert set(posts["operations"]) == {"GET"} and posts["operations"]["GET"]["authentication"]["required_safe"]
    assert set(ep(r, "/blog/about/")["operations"]) == {"GET"}


def test_django_cbv_http_method_names_excludes_defined_handler():
    assert set(ep(lab("django_lab"), "/blog/readonly/")["operations"]) == {"GET"}


def test_django_view_without_access_control_is_unknown_not_public():
    op = ep(lab("django_lab"), "/blog/about/")["operations"]["GET"]
    assert op["authentication"]["required_safe"] is None and "NO_STATIC_ACCESS_CONTROL" in op["uncertainties"]


def test_nested_include_prefix_namespace_and_aliases():
    e = ep(lab("django_lab"), "/blog/sub/leaf/{item_id}/")
    assert e["url_name"] == "blog:leaf" and e["route_params"][0] == {"name": "item_id", "type": "uuid",
                                                                     "evidence": "observed"}


def test_quantified_regex_group_is_typed_int():
    assert ep(lab("django_lab"), "/archive/{year}/")["route_params"][0]["type"] == "int"


# ------------------------------------------------------------------ settings.py

def test_insecure_settings_are_reported_as_observations_not_vulnerabilities():
    findings = lab("django_lab")["settings"]["findings"]
    rules = {f["rule"] for f in findings}
    assert {"DEBUG_ENABLED", "SECRET_KEY_HARDCODED", "ALLOWED_HOSTS_WILDCARD", "SESSION_COOKIE_SECURE_DISABLED",
            "CSRF_COOKIE_SECURE_DISABLED", "SECURE_SSL_REDIRECT_DISABLED", "SECRET_SETTING_HARDCODED",
            "MIDDLEWARE_MISSING"} <= rules
    assert all(f["verified_vulnerability"] is False for f in findings)
    assert all(f["evidence"] is None or f["evidence"]["file"] == "site_cfg/settings.py" for f in findings)


def test_secret_values_never_appear_in_report():
    text = json.dumps(lab("django_lab"), ensure_ascii=False)
    assert "fixture-not-a-real-secret" not in text and "fixture-not-a-real-password" not in text
    assert "dev-insecure-h3-01" not in json.dumps(lab("sample_app"), ensure_ascii=False)


def test_secret_key_definition_kinds():
    assert lab("django_lab")["settings"]["values"]["SECRET_KEY"] == {"kind": "hardcoded_literal"}
    assert lab("drf_lab")["settings"]["values"]["SECRET_KEY"] == {"kind": "environment"}
    assert lab("sample_app")["settings"]["values"]["SECRET_KEY"] == {"kind": "environment_with_hardcoded_fallback"}


def test_hardened_settings_produce_no_findings():
    s = lab("drf_lab")["settings"]
    assert s["findings"] == [] and s["values"]["DEBUG"] == {"kind": "literal", "value": False}
    assert all(s["middleware"]["security_middleware"].values())


def test_rest_framework_defaults_extracted():
    rf = lab("drf_lab")["settings"]["rest_framework"]
    assert rf == {"default_authentication_classes": ["SessionAuthentication", "BasicAuthentication"],
                  "default_permission_classes": ["IsAuthenticated"], "source": "observed"}


def test_settings_module_detected_from_manage_py():
    r = lab("django_lab")
    assert r["settings_module"] == "site_cfg.settings" and r["settings_module_source"] == "observed"


def test_missing_rest_framework_setting_uses_drf_defaults():
    r = mini('from django.urls import path\nfrom rest_framework.decorators import api_view\n'
             'from app.views import v\nurlpatterns = [path("v/", v)]\n',
             'from rest_framework.decorators import api_view\n@api_view(["DELETE"])\ndef v(request):\n    pass\n')
    op = ep(r, "/v/")["operations"]["DELETE"]
    assert op["authorization"]["source"] == "framework_default" and op["authorization"]["permission_classes"] == [
        "AllowAny"]
    assert op["authentication"]["classes"] == ["SessionAuthentication", "BasicAuthentication"]


def test_issue_list_empty_for_clean_fixture():
    assert issue_codes(lab("drf_lab")) == set()

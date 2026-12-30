"""H10-07 — nihai koşudan sonra bulunan B1–B5 ürün hataları için regresyon testleri.

Her test, `v1.0-rc1` (c7d1a0b) ürününde gözlenen hatalı davranışı ``before:`` notuyla belirtir ve düzeltilmiş
davranışı doğrular. İki kaynak kullanılır:

* Bu dosyada tanımlanan sentetik bir Django/DRF projesi (slug ve sayısal anahtar, FBV, APIView, generic view, iç içe
  rota, sahiplik durumları). Düzeltmelerin nihai kümeye özgü olmadığını gösterir.
* Protokol §8 gereği koşudan sonra açılan nihai kümenin uygulamaları (``docs/evaluation/h10-02/nihai-kume``),
  yalnızca OKUNUR. Bu testler **teknik regresyon** amaçlıdır; bağımsız değerlendirme sonucu değildir.

Hedef kod hiçbir koşulda import edilmez veya çalıştırılmaz (yalnızca AST).
"""
import json
from pathlib import Path

import pytest

from core.ast_analysis.report import analyze_source
from core.ast_analysis.source import read_directory, read_memory
from core.ast_analysis.summary import to_endpoint_summary

REPO = Path(__file__).resolve().parents[3]
NIHAI = REPO / "docs" / "evaluation" / "h10-02" / "nihai-kume"


# ------------------------------------------------------------------------------------------ yardımcılar

def _pipeline(tree, references):
    """AST raporu → endpoint özeti → proje referansı vakaları (ürünün üretim yoluyla aynı adımlar)."""
    from agent.test_generation.rule_based.loaders import parse_endpoint_summary
    from core.generation.project_reference import access_rules, build_cases
    report = analyze_source(tree)
    summary, _ = to_endpoint_summary(report, tree.fixtures, "proje")
    parsed = parse_endpoint_summary(summary)
    users = json.loads(tree.fixtures[parsed.users_fixture]) if parsed.users_fixture else []
    resources = json.loads(tree.fixtures[parsed.resources_fixture]) if parsed.resources_fixture else []
    rb, llm, _diags, rep = build_cases(access_rules(references), summary, parsed, users, resources)
    return {
        "report": report, "summary": summary, "parsed": parsed,
        "entries": {e["scenario_id"]: e for e in rep["entries"]},
        "rb": {c.scenario_id: c for c in rb}, "llm": {c.scenario_id: c for c in llm},
        "users": users, "resources": resources, "coverage": rep["coverage"],
    }


def _ep(result, path):
    return next(e for e in result["report"]["endpoints"] if e["path"] == path)


def _sum_ep(result, path):
    return next(e for e in result["summary"]["endpoints"] if e["path"] == path)


def _rule(code, method, endpoint, roles):
    return {"requirement_code": code, "category": "ACCESS_RULE", "title": code, "expected_result": "",
            "specification": {"schema_version": 1, "endpoint": endpoint, "method": method,
                              "expected_status_by_role": roles}}


# Sentetik proje: blog. Post (sahip: yazar, slug), Yorum (Post'a bağlı, sahip: yazan), Etiket (kullanıcısız).
_SETTINGS = '''
SECRET_KEY = "test-only"
ROOT_URLCONF = "blog.urls"
INSTALLED_APPS = ["django.contrib.auth", "django.contrib.contenttypes", "rest_framework", "yazilar"]
REST_FRAMEWORK = {"DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
                  "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"]}
'''
_ROOT_URLS = '''
from django.urls import include, path
urlpatterns = [path("api/", include("yazilar.urls"))]
'''
_MODELS = '''
from django.conf import settings
from django.db import models


class Yazi(models.Model):
    yazar = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    slug = models.SlugField(unique=True)
    baslik = models.CharField(max_length=80)


class Yorum(models.Model):
    yazi = models.ForeignKey(Yazi, on_delete=models.CASCADE, related_name="yorumlar")
    yazan = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    metin = models.TextField()


class Etiket(models.Model):
    ad = models.CharField(max_length=30)


class Begeni(models.Model):
    yazi = models.ForeignKey(Yazi, on_delete=models.CASCADE)
    kullanici = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    onaylayan = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
'''
_SERIALIZERS = '''
from rest_framework import serializers
from .models import Yorum


class YorumSerializer(serializers.ModelSerializer):
    class Meta:
        model = Yorum
        fields = ["id", "metin"]
'''
_VIEWS = '''
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Begeni, Etiket, Yazi, Yorum
from .serializers import YorumSerializer


@api_view(["GET", "DELETE"])
def yazi_detay(request, slug):
    yazi = get_object_or_404(Yazi.objects.select_related("yazar"), slug=slug)
    return Response({"slug": yazi.slug})


@api_view(["GET"])
def etiket_detay(request, pk):
    etiket = get_object_or_404(Etiket, pk=pk)
    return Response({"ad": etiket.ad})


@api_view(["GET"])
def serbest(request, pk):
    return Response({"pk": pk})


class YaziDuzenle(APIView):
    def get_object(self, pk):
        return get_object_or_404(Yazi.objects.all(), pk=pk)

    def put(self, request, pk):
        return Response({"pk": self.get_object(pk).pk})


class YorumListesi(generics.ListCreateAPIView):
    serializer_class = YorumSerializer

    def get_queryset(self):
        yazi = get_object_or_404(Yazi, slug=self.kwargs["slug"])
        return yazi.yorumlar.all()


class YorumDetay(generics.RetrieveDestroyAPIView):
    serializer_class = YorumSerializer

    def get_queryset(self):
        return Yorum.objects.filter(yazi__slug=self.kwargs["slug"])


@api_view(["GET"])
def begeni_detay(request, slug, pk):
    begeni = get_object_or_404(Begeni, pk=pk, yazi__slug=slug)
    return Response({"pk": begeni.pk})
'''
_APP_URLS = '''
from django.urls import path
from . import views

urlpatterns = [
    path("yazilar/<slug:slug>/", views.yazi_detay, name="yazi-detay"),
    path("yazilar/<int:pk>/duzenle/", views.YaziDuzenle.as_view(), name="yazi-duzenle"),
    path("yazilar/<slug:slug>/yorumlar/", views.YorumListesi.as_view(), name="yorum-listesi"),
    path("yazilar/<slug:slug>/yorumlar/<int:pk>/", views.YorumDetay.as_view(), name="yorum-detay"),
    path("yazilar/<slug:slug>/begeniler/<int:pk>/", views.begeni_detay, name="begeni-detay"),
    path("etiketler/<int:pk>/", views.etiket_detay, name="etiket-detay"),
    path("serbest/<int:pk>/", views.serbest, name="serbest"),
]
'''
_USERS = [
    {"model": "auth.user", "pk": 1, "fields": {"username": "yonetici", "is_staff": True}},
    {"model": "auth.user", "pk": 2, "fields": {"username": "ayse", "is_staff": False}},
    {"model": "auth.user", "pk": 3, "fields": {"username": "can", "is_staff": False}},
    {"model": "auth.user", "pk": 4, "fields": {"username": "ece", "is_staff": False}},
]
_DATA = [
    {"model": "yazilar.yazi", "pk": 10, "fields": {"yazar": 2, "slug": "ilk-yazi", "baslik": "İlk"}},
    {"model": "yazilar.yazi", "pk": 11, "fields": {"yazar": 3, "slug": "ikinci-yazi", "baslik": "İkinci"}},
    {"model": "yazilar.yorum", "pk": 5, "fields": {"yazi": 10, "yazan": 3, "metin": "güzel"}},
    {"model": "yazilar.yorum", "pk": 6, "fields": {"yazi": 11, "yazan": 4, "metin": "katılıyorum"}},
    {"model": "yazilar.etiket", "pk": 1, "fields": {"ad": "django"}},
    {"model": "yazilar.begeni", "pk": 7, "fields": {"yazi": 10, "kullanici": 4, "onaylayan": 1}},
]


@pytest.fixture(scope="module")
def blog():
    files = {
        "manage.py": 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "blog.settings")\n',
        "blog/__init__.py": "", "blog/settings.py": _SETTINGS, "blog/urls.py": _ROOT_URLS,
        "yazilar/__init__.py": "", "yazilar/models.py": _MODELS, "yazilar/serializers.py": _SERIALIZERS,
        "yazilar/views.py": _VIEWS, "yazilar/urls.py": _APP_URLS,
        "yazilar/fixtures/kullanicilar.json": json.dumps(_USERS),
        "yazilar/fixtures/veri.json": json.dumps(_DATA),
    }
    refs = [
        _rule("YZ-01", "GET", "/api/yazilar/ilk-yazi/", {"anonim": 401, "kullanici": 404, "sahip": 200}),
        _rule("YZ-02", "PUT", "/api/yazilar/10/duzenle/", {"kullanici": 403, "sahip": 200}),
        _rule("YZ-03", "GET", "/api/yazilar/ilk-yazi/yorumlar/", {"kullanici": 403, "sahip": 200}),
        _rule("YZ-04", "DELETE", "/api/yazilar/ilk-yazi/yorumlar/5/", {"kullanici": 404, "sahip": 204}),
        _rule("YZ-05", "DELETE", "/api/yazilar/ikinci-yazi/yorumlar/5/", {"kullanici": 404, "sahip": 204}),
        _rule("YZ-06", "GET", "/api/yazilar/yok-boyle/yorumlar/", {"kullanici": 404, "sahip": 200}),
        _rule("YZ-07", "GET", "/api/etiketler/1/", {"kullanici": 200, "yonetici": 200}),
        _rule("YZ-08", "GET", "/api/serbest/1/", {"kullanici": 403, "sahip": 200, "yonetici": 200}),
        _rule("YZ-09", "GET", "/api/yazilar/ilk-yazi/begeniler/7/", {"kullanici": 404, "sahip": 200}),
        _rule("YZ-10", "PUT", "/api/yazilar/10/duzenle/", {"sahip": 409}),
        _rule("YZ-11", "PUT", "/api/yazilar/10/duzenle/", {"sahip": 418}),
    ]
    return _pipeline(read_memory(files), refs)


# ------------------------------------------------------------------------------------------ B1

def test_b1_function_view_resource_model_from_get_object_or_404_queryset(blog):
    """before: @api_view FBV'de kaynak hiç çözümlenmiyordu (resource=None); get_object_or_404'ün ilk argümanı
    ``Model.objects…`` olduğunda model bulunmuyordu. after: model, arama alanı (slug) ve sahip alanı çıkarılır."""
    res = _ep(blog, "/api/yazilar/{slug}/")["resource"]
    assert (res["model"], res["lookup_field"], res["lookup_url_kwarg"], res["owner_field"]) == \
        ("yazilar.Yazi", "slug", "slug", "yazar")
    assert _ep(blog, "/api/etiketler/{pk}/")["resource"]["model"] == "yazilar.Etiket"  # çıplak sınıf argümanı


def test_b1_class_view_helper_method_with_queryset_argument(blog):
    """before: APIView'in yardımcı metodundaki get_object_or_404(Yazi.objects.all(), pk=pk) çözümlenmiyordu."""
    res = _ep(blog, "/api/yazilar/{pk}/duzenle/")["resource"]
    assert (res["model"], res["lookup_field"], res["owner_field"]) == ("yazilar.Yazi", "pk", "yazar")


def test_b1_function_view_without_evidence_stays_unresolved_and_is_not_guessed(blog):
    """Negatif: kanıt yoksa model ``None`` kalır; sahip ve sahip olmayan kullanıcı vakaları tahmin edilmez."""
    assert _ep(blog, "/api/serbest/{pk}/")["resource"]["model"] is None
    for sid in ("YZ-08-USER", "YZ-08-OWNER"):
        assert blog["entries"][sid]["status"] == "SKIPPED"
        assert "sahiplik bilgisi" in blog["entries"][sid]["detail"]
    assert blog["entries"]["YZ-08-ADMIN"]["status"] == "PLANNED"  # sahiplik gerektirmeyen rol üretilir


def test_b1_fbv_ownership_drives_actor_selection(blog):
    """FBV'de çözülen sahiplik: sahip = yazar (ayse), sahip olmayan = ilk diğer kullanıcı (can)."""
    assert blog["entries"]["YZ-01-OWNER"]["user"] == "ayse"
    assert blog["entries"]["YZ-01-USER"]["user"] == "can"
    assert blog["entries"]["YZ-01-USER"]["actor_relation"] == "sahip_olmayan"
    assert blog["entries"]["YZ-02-OWNER"]["user"] == "ayse"  # sayısal anahtar


def test_b1_resource_without_user_fk_has_no_owner(blog):
    res = _ep(blog, "/api/etiketler/{pk}/")["resource"]
    assert res["owner_field"] is None
    assert blog["entries"]["YZ-07-USER"]["status"] == "PLANNED"


# ------------------------------------------------------------------------------------------ B2

def test_b2_nested_route_params_marked_as_parent_and_child(blog):
    """before: iç içe rotada ilk parametre (üst kaynağın slug'ı) çocuk modelde aranıyordu. after: üst parametre
    ``parent_ref``, nesne parametresi ``fixture_ref`` olarak işaretlenir; üst kaynak özetle taşınır."""
    ep = _sum_ep(blog, "/api/yazilar/{slug}/yorumlar/{pk}/")
    assert [(p["name"], p["source"]) for p in ep["route_params"]] == \
        [("slug", "parent_ref.yazi"), ("pk", "fixture_ref.yorum")]
    assert ep["resource"]["parent"] == {"model": "yazilar.Yazi", "lookup_field": "slug", "url_kwarg": "slug",
                                        "owner_field": "yazar", "link_field": "yazi"}
    coll = _sum_ep(blog, "/api/yazilar/{slug}/yorumlar/")
    assert [(p["name"], p["source"]) for p in coll["route_params"]] == [("slug", "parent_ref.yazi")]


def test_b2_nested_detail_uses_child_lookup_and_child_owner(blog):
    """before: ETK-07 türü vaka 'kaynak=kodlama-bulusmasi … fixture kaydı (uydurulmadı)' ile atlanıyordu;
    kural tabanlı motor ROUTE_PARAM_MISMATCH veriyordu. after: nesne = yorum 5, sahibi = yazan (can)."""
    owner, user = blog["entries"]["YZ-04-OWNER"], blog["entries"]["YZ-04-USER"]
    assert owner["status"] == user["status"] == "PLANNED"
    assert owner["user"] == "can" and owner["actor_relation"] == "kaynak_sahibi"
    assert user["user"] != "can" and user["actor_relation"] == "sahip_olmayan"
    assert blog["rb"]["YZ-04-OWNER"].fixture_resource == 5
    assert blog["llm"]["YZ-04-USER"].resource_exists is True


def test_b2_child_under_wrong_parent_is_absent(blog):
    """Yorum 5 'ikinci-yazi' altında değildir: yalnızca 404 doğrulanabilir; 2xx beklentisi uydurulmaz."""
    assert blog["entries"]["YZ-05-OWNER"]["status"] == "SKIPPED"
    assert "fixture kaydı" in blog["entries"]["YZ-05-OWNER"]["detail"]
    assert blog["entries"]["YZ-05-USER"]["status"] == "PLANNED"
    assert blog["llm"]["YZ-05-USER"].resource_exists is False


def test_b2_nested_collection_ownership_comes_from_parent(blog):
    """before: üst kaynak altındaki koleksiyonda sahiplik bilinmeden ilk kullanıcı seçiliyordu (tahmin).
    after: sahip = üst kaynağın sahibi (ayse), sahip olmayan = başka kullanıcı."""
    assert blog["entries"]["YZ-03-OWNER"]["user"] == "ayse"
    assert blog["entries"]["YZ-03-OWNER"]["actor_relation"] == "kaynak_sahibi"
    assert blog["entries"]["YZ-03-USER"]["user"] != "ayse"
    assert blog["entries"]["YZ-03-USER"]["actor_relation"] == "sahip_olmayan"


def test_b2_nested_collection_missing_parent_only_404(blog):
    assert blog["entries"]["YZ-06-OWNER"]["status"] == "SKIPPED"
    assert "üst" in blog["entries"]["YZ-06-OWNER"]["detail"] or "fixture" in blog["entries"]["YZ-06-OWNER"]["detail"]
    assert blog["entries"]["YZ-06-USER"]["status"] == "PLANNED"


def test_b2_parent_from_relation_path_in_get_object_or_404(blog):
    """get_object_or_404(Begeni, pk=pk, yazi__slug=slug): nesne Begeni(pk), üst kaynak Yazi(slug). Begeni'nin iki
    kullanıcı FK'si olduğu için sahip belirsizdir: sahip/sahip olmayan vakaları TAHMİN EDİLMEZ."""
    ep = _sum_ep(blog, "/api/yazilar/{slug}/begeniler/{pk}/")
    assert ep["resource"]["model"] == "yazilar.Begeni" and ep["resource"]["owner_field"] is None
    assert ep["resource"]["parent"]["model"] == "yazilar.Yazi"
    assert blog["entries"]["YZ-09-OWNER"]["status"] == "SKIPPED"


def test_b2_rule_based_planner_accepts_nested_child_lookup(blog):
    """before: kural tabanlı planlayıcı ROUTE_PARAM_MISMATCH (pk=5, …='kodlama-bulusmasi') veriyordu."""
    from agent.test_generation.rule_based.planner import plan_case
    from agent.test_generation.rule_based.contracts import Status
    out = plan_case(blog["rb"]["YZ-04-USER"], blog["parsed"], blog["users"], blog["resources"])
    assert out.status == Status.GENERATED, out.diagnostics
    assert out.plan.resource_exists is True and out.plan.actor_relation == "sahip_olmayan"


def test_b2_single_param_handwritten_summary_behaviour_unchanged():
    """Geriye uyumluluk: tek parametreli, elle yazılmış özet (H3-04) için hedef aynıdır."""
    from agent.test_generation.rule_based.contracts import Endpoint, RouteParam
    from agent.test_generation.rule_based.planner import resolve_target
    ep = Endpoint("EP", "/api/articles/{pk}/", "article-detail", (RouteParam("pk", "int", "fixture_ref.article"),),
                  "V", "m", "ViewSet", {}, (), "blog.Article", "pk", "author", (), True, None, False)
    res = [{"model": "blog.article", "pk": 1, "fields": {"author": 2}}]
    t = resolve_target(ep, {"pk": 1}, res)
    assert (t.lookup, t.resource, t.nested_collection, t.exists) == (1, res[0], False, True)
    assert resolve_target(ep, {"pk": 9}, res).exists is False


# ------------------------------------------------------------------------------------------ B3

@pytest.mark.parametrize("sid,expected", [("YZ-01-USER", True), ("YZ-05-USER", False), ("YZ-04-USER", True)])
def test_b3_slug_404_security_classification_for_llm_cases(blog, sid, expected):
    """before: LLM vakasında pk yalnızca sayısal anahtarlarda dolduğu için slug'lı 404 nesne gizleme testi
    ``is_security_test=False`` oluyor ve doğrulanmış açıklık raporlanmıyordu (ETK-01-USER). after: kural tabanlıyla
    aynı tanım — hedef varsa güvenlik testi, yoksa değil."""
    from core.generation.engines import access_denial_expected
    case = blog["llm"][sid]
    assert access_denial_expected(case.expected_secure_status, case.user_role, resource_exists=case.resource_exists,
                                  has_lookup=bool(case.route_kwargs()), method=case.http_method) is expected


def test_b3_llm_artifact_flag_uses_resource_existence(blog, monkeypatch):
    """Üretim motoru düzeyinde: LLM artefaktının is_security_test bayrağı slug'lı hedefte doğru konur."""
    from core.generation import engines
    case = blog["llm"]["YZ-01-USER"]
    assert case.pk is None  # slug: sayısal pk yok (hatanın tetikleyicisi)
    source = Path(engines.__file__).read_text(encoding="utf-8")
    assert "resource_exists=case.resource_exists" in source


# ------------------------------------------------------------------------------------------ B4

@pytest.mark.parametrize("status,summary,expected,observed", [
    ("FAIL", "AssertionError: [H304] scenario=X check=status expected=400 observed=201 | x", 400, 201),
    ("FAIL", "assert 200 == 400\n +  where 200 = <Response status_code=200, \"application/json\">.status_code",
     400, 200),
    ("FAIL", "assert 204 == 404\n +  where 204 = <Response status_code=204>.status_code", 404, 204),
    # Negatifler: kanıt yok / diğer taraf beklenen durum değil / FAIL değil → kaydedilmez (tahmin yok)
    ("FAIL", "assert 'a' == 'b'", 400, None),
    ("FAIL", "assert 200 == 403\n +  where 200 = <Response status_code=200>.status_code", 400, None),
    ("PASS", "assert 200 == 400\n +  where 200 = <Response status_code=200>.status_code", 400, None),
    ("ERROR", "django.urls.exceptions.NoReverseMatch", 200, None),
])
def test_b4_observed_status_parser(status, summary, expected, observed):
    from core.test_execution import observed_status_of
    assert observed_status_of(status, summary, expected) == observed


@pytest.mark.django_db
def test_b4_fail_with_input_validation_expectation_records_observed_status():
    """before: gözlenen durum yalnızca güvenlik bulgusu adayında (beklenen 401/403/404 + 2xx) yazılıyordu; beklenen
    400 olan FAIL'de mesajda 201 olduğu hâlde ``observed_status`` boş kalıyordu. after: her FAIL'de kaydedilir."""
    from types import SimpleNamespace

    from core.models import TestExecution
    from core.test_execution import _Recorder
    from .conftest import make_project
    from .h6_02_helpers import make_user
    from .h7_02_helpers import generated_run
    run, tests = generated_run(make_project(make_user("b4-sahip")), n_tests=1)
    gt = tests[0]
    gt.expected_status, gt.is_security_test = 400, False
    gt.save(update_fields=["expected_status", "is_security_test"])
    TestExecution.objects.create(generated_test=gt, attempt_number=1)
    rec = _Recorder(run_id=run.pk, attempt=1, ids={"tk_tests/t.py::t": gt.pk})
    rec.event(SimpleNamespace(nodeid="tk_tests/t.py::t", kind="result", received_at=None, data={
        "status": "FAIL", "duration_ms": 5, "error_type": None, "error_origin": None,
        "summary": "assert 201 == 400\n +  where 201 = <Response status_code=201, \"application/json\">.status_code",
        "pytest_outcome": "failed", "skip_reason": None, "phase": "call"}))
    ex = TestExecution.objects.get(generated_test=gt, attempt_number=1)
    assert (ex.status, ex.observed_status) == ("FAIL", 201)


# ------------------------------------------------------------------------------------------ B5

# ------------------------------------------------------------------------------------------ B6

def test_b6_rule_based_generates_409_state_conflict_with_unchanged_resource(blog):
    """before: SUPPORTED_STATUSES 409 içermiyordu; referanstaki "sahip 409" (ör. taslak dışı kayıt düzenleme)
    INVALID_INPUT ile üretilemiyordu. after: test üretilir, durum 409 ve kaynağın değişmediği doğrulanır."""
    from agent.test_generation.rule_based.codegen import build_module
    from agent.test_generation.rule_based.contracts import Status
    from agent.test_generation.rule_based.planner import plan_case
    out = plan_case(blog["rb"]["YZ-10-OWNER"], blog["parsed"], blog["users"], blog["resources"])
    assert out.status == Status.GENERATED, out.diagnostics
    plan = out.plan
    assert (plan.expected_status, plan.side_effect_check, plan.actor_relation) == (409, "resource_unchanged",
                                                                                  "kaynak_sahibi")
    src = build_module("PUT", [plan], {})
    assert "409" in src and "side_effect_message" in src and "snapshot(" in src


def test_b6_status_outside_supported_set_is_still_rejected(blog):
    """Olumsuz durum: desteklenmeyen durum kodu (418) tahminle üretilmez; INVALID_INPUT olarak kalır."""
    from agent.test_generation.rule_based.contracts import Status
    from agent.test_generation.rule_based.planner import plan_case
    out = plan_case(blog["rb"]["YZ-11-OWNER"], blog["parsed"], blog["users"], blog["resources"])
    assert out.status == Status.INVALID_INPUT
    assert "secure_status=418" in out.diagnostics[0].detail


# ------------------------------------------------------------------------------------------ kapsam denetimi

def test_reference_coverage_reports_ast_operations_without_rules(blog):
    """AST'nin bulduğu ama referansta kuralı olmayan işlemler raporlanır; onlar için vaka veya beklenen durum
    üretilmez. Kuralı olan işlemler (vakaları atlanmış olsa da) kapsanmış sayılır."""
    cov = blog["coverage"]
    uncovered = {(u["path"], u["method"]) for u in cov["uncovered"]}
    assert uncovered == {("/api/yazilar/{slug}/", "DELETE"), ("/api/yazilar/{slug}/yorumlar/", "POST"),
                         ("/api/yazilar/{slug}/yorumlar/{pk}/", "GET")}
    assert (cov["operations"], cov["covered"], cov["unmatched_rules"]) == (10, 7, 0)
    # Kuralı olmayan işlem için vaka üretilmez (beklenen davranış uydurulmaz).
    planned = {(c.endpoint, c.http_method) for c in blog["rb"].values()}
    assert not any(m == "DELETE" and p.startswith("/api/yazilar/") and p.count("/") == 4 for p, m in planned)


def test_reference_coverage_counts_unresolvable_rules_separately(blog):
    from core.generation.project_reference import reference_coverage
    rules = [_rule("X-1", "GET", "/api/yok/1/", {"kullanici": 200}), _rule("X-2", "GET", "/api/{pk}/", {})]
    cov = reference_coverage(rules, blog["parsed"].endpoints)
    assert (cov["covered"], cov["unmatched_rules"], len(cov["uncovered"])) == (0, 2, cov["operations"])


@pytest.mark.parametrize("role,relation,allowed,denied,rule", [
    # MSR-09 türü: "yalnızca yönetici onaylar; sahip DAHİL diğerleri 403" — referans izinli rolü yazmasa da BFLA
    ("user", "sahip_olmayan", frozenset(), frozenset({"user", "owner"}), "AUTHZ_FUNCTION_ACCESS"),
    # Sahip izinliyse nesne düzeyi (BOLA) korunur
    ("user", "sahip_olmayan", frozenset({"owner"}), frozenset({"user"}), "AUTHZ_OBJECT_ACCESS"),
    # Sahip hakkında bilgi yoksa önceki geri dönüş kuralı (BOLA) korunur
    ("user", "sahip_olmayan", frozenset(), frozenset({"user"}), "AUTHZ_OBJECT_ACCESS"),
    ("user", "sahip_olmayan", None, None, "AUTHZ_OBJECT_ACCESS"),
])
def test_b5_owner_denied_means_function_level(role, relation, allowed, denied, rule):
    """before: MSR-09-USER (etiket API5/BFLA) ``fallback`` ile BOLA sınıflanıyordu."""
    from core.security_analysis import access_violation_rule
    assert access_violation_rule(role, 403, relation, allowed, denied)[0] == rule


@pytest.mark.django_db
def test_b5_denied_roles_from_reference_snapshot():
    from core.security_analysis import denied_roles_by_scenario
    run = type("R", (), {"requirements_snapshot": [
        _rule("MSR-09", "POST", "/api/beyanlar/4/onayla/", {"kullanici": 403, "sahip": 403}),
        _rule("MSR-10", "POST", "/api/beyanlar/1/gonder/", {"kullanici": 404, "sahip": 200, "yonetici": 403})]})()
    out = denied_roles_by_scenario(run)
    assert out["MSR-09-USER"] == frozenset({"user", "owner"})
    assert out["MSR-10-USER"] == frozenset({"user", "admin"})


# ------------------------------------------------------------------------------------------ açık nihai küme (regresyon)

def _nihai(app):
    root = NIHAI / app
    if not (root / "proje").is_dir():
        pytest.skip("açık nihai küme bulunamadı")
    refs = json.loads((root / "reference.json").read_text(encoding="utf-8"))
    return _pipeline(read_directory(root, "proje"), refs)


def test_nihai_uygulama_3_function_views_no_longer_skipped_for_ownership():
    """before (rc1): SHP-03…09'un 10 vakası 'sahiplik bilgisi (tahmin edilmedi)' ile atlanıyordu."""
    r = _nihai("uygulama_3")
    skipped = {sid: e["detail"] for sid, e in r["entries"].items() if e["status"] == "SKIPPED"}
    assert not [s for s, d in skipped.items() if "sahiplik bilgisi" in d], skipped
    assert r["entries"]["SHP-03-OWNER"]["user"] and r["entries"]["SHP-03-OWNER"]["actor_relation"] == "kaynak_sahibi"


def test_nihai_uygulama_2_nested_routes_resolved():
    """before (rc1): ETK-06-USER ve ETK-07-OWNER atlanıyor, kural tabanlı ETK-07-USER üretilmiyordu."""
    r = _nihai("uygulama_2")
    for sid in ("ETK-06-USER", "ETK-07-OWNER", "ETK-07-USER"):
        assert r["entries"][sid]["status"] == "PLANNED", r["entries"][sid]
    assert r["rb"]["ETK-07-USER"].fixture_resource == 5
    assert r["entries"]["ETK-07-OWNER"]["actor_relation"] == "kaynak_sahibi"
    assert r["llm"]["ETK-01-USER"].resource_exists is True  # B3: slug'lı taslak etkinlik


def test_reference_coverage_presented_and_null_for_older_records():
    from core.api.presenters import _reference_coverage
    assert _reference_coverage(None) is None and _reference_coverage({"covered": 1}) is None
    raw = {"operations": 3, "covered": 2, "unmatched_rules": 1,
           "uncovered": [{"endpoint_id": "EP-X", "path": "/api/x/", "method": "POST", "action": "create"}, "bozuk"]}
    assert _reference_coverage(raw) == {"operations": 3, "covered": 2, "unmatched_rules": 1, "uncovered": [
        {"endpoint_id": "EP-X", "path": "/api/x/", "method": "POST", "action": "create"}]}

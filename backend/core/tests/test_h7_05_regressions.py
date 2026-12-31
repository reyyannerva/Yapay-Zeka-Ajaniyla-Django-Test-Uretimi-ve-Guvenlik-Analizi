"""H7-05 / Issue #56 — H7-03 kusurları ve önceki devir maddeleri için regresyon testleri.

Hedef projeler dondurulmuş H7-03 fixture'larıdır (``experiments/h7_03_surprise_inputs/fixtures``); yalnızca OKUNUR,
değiştirilmez. Her test, ilgili kusurun H7-03'te gözlenen davranışını (``before``) ve düzeltilmiş davranışı
belirtir. LLM yolu yalnızca kontrollü çiftle sınanır (gerçek sağlayıcı çağrısı değildir).
"""
import io
import json
import re
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.models import AnalysisRun, GeneratedTest, SecurityFinding, TestExecution

from .conftest import make_project
from .h6_02_helpers import client_for, make_user
from .h6_06_helpers import archive_project, upload_references
from .test_h6_06_end_to_end import _execute, _start

H703 = Path(__file__).resolve().parents[3] / "experiments" / "h7_03_surprise_inputs"
pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _h703_sources(settings, tmp_path, monkeypatch):
    settings.PROJECT_SOURCE_DIRECTORY_ROOT = str(H703 / "fixtures")
    settings.PROJECT_ARCHIVE_ROOT = tmp_path / "arsiv"
    from core import tasks
    monkeypatch.setattr(tasks.run_test_generation, "delay", lambda run_id, **kw: type("R", (), {"id": f"t-{run_id}"})())


def _refs(name):
    return json.loads((H703 / "references" / f"{name}.json").read_text(encoding="utf-8"))


def _dir_project(name, source_dir):
    owner = make_user(name)
    api = client_for(owner)
    from core.models import Project
    project = make_project(owner, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory=source_dir)
    upload_references(api, project.pk, _refs(source_dir))
    return owner, api, project


def _entries(run):
    return run.processing_metadata["generation"]["inputs"]["reference"]["entries"]


# ------------------------------------------------------------------------------------------ D05 / D04 / D01

def test_d05_plain_django_function_view_is_discovered_with_uncertainty():
    """before: /api/durum/ AST'de yoktu (HTTP_METHODS_UNRESOLVED → işlem yok). after: GET + belirsizlik."""
    from core.ast_analysis.report import analyze_source
    from core.ast_analysis.source import read_directory
    report = analyze_source(read_directory(H703 / "fixtures", "randevu_api"))
    ep = next(e for e in report["endpoints"] if e["path"] == "/api/durum/")
    assert set(ep["operations"]) == {"GET"}
    assert "PLAIN_VIEW_ACCEPTS_ANY_METHOD" in ep["uncertainties"]
    assert ep["operations"]["GET"]["method_evidence"] == "framework_rule"


def test_d04_modelless_apiview_and_django_cbv_are_supported_in_summary():
    """before: BakimRaporu (APIView, model yok) ve SaglikView (Django CBV) UNSUPPORTED_ENDPOINT."""
    from core.ast_analysis.report import analyze_source
    from core.ast_analysis.source import read_directory
    from core.ast_analysis.summary import to_endpoint_summary
    for project, path in (("ekipman_api", "/api/bakim-raporu/"), ("etkinlik_api", "/saglik/")):
        tree = read_directory(H703 / "fixtures", project)
        summary, _ex = to_endpoint_summary(analyze_source(tree), tree.fixtures, project)
        ep = next(e for e in summary["endpoints"] if e["path"] == path)
        assert ep["supported"] is True and "unsupported_reason" not in ep


def test_d01_function_view_project_generates_instead_of_failing():
    """before: randevu_api → FAILED / FIXTURE_DATA_MISSING (0 test). after: anonim ve kaynaksız vakalar üretilir;
    modeli bilinmeyen nesne uçlarında kaynak gerektiren beklentiler gerekçeli atlanır (kayıt uydurulmaz)."""
    _o, api, project = _dir_project("h705_d01", "randevu_api")
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "GENERATED", run.error_code
    codes = set(GeneratedTest.objects.filter(analysis_run=run).values_list("requirement_code", flat=True))
    assert {"RDV-01-ANONYMOUS", "RDV-01-USER", "RDV-07-ANONYMOUS", "RDV-08-ANONYMOUS"} <= codes
    # Sahiplik (owner) modeli bilinmeyen uçta fixture'dan belirlenemez; gövde gerektiren başarı beklentisi de
    # uydurulmaz. Bu vakalar gerekçeli atlanır; RDV-07 (anonim, somut yol) atlanmaz.
    skipped = {e["scenario_id"]: e["code"] for e in _entries(run) if e["status"] == "SKIPPED"}
    assert "RDV-07-ANONYMOUS" not in skipped
    assert set(skipped.values()) <= {"MISSING_SCENARIO_DATA", "MISSING_FIXTURE_USER"}


def test_function_view_object_endpoint_takes_actors_only_from_fixture_ownership():
    """H7-05 yeniden ölçümünde bulundu: /api/randevular/{pk}/ ucunda model bilinmezken tahmin edilen aktör sahte FAIL
    ve sahte VERIFIED bulgu üretti (RDV-03-USER, RDV-04-USER); o sürüm bu vakaları atladı.

    H10-07 B1 sonrası: fonksiyon view'ındaki ``get_object_or_404(Randevu, pk=pk)`` ve tek kullanıcı FK'sı
    (``Randevu.hasta``) statik kanıttır. Aktörler bu kanıtla fixture'dan seçilir; tahmin yoktur. Her aktör, hedef
    kaydın fixture'daki sahibine göre tam olarak doğrulanır (randevu 1 → hasta_deniz, randevu 2 → hasta_irmak)."""
    _o, api, project = _dir_project("h705_own", "randevu_api")
    _out, run = _execute(_start(api, project.pk))
    tests = GeneratedTest.objects.filter(analysis_run=run, endpoint__path="/api/randevular/{pk}/")
    actors = {}
    for t in tests:
        for sid, path, who, rel in re.findall(
                r'"""(RDV-\S+) · \S+ (/api/randevular/\d+/) · \w+ \((\w+); fixture ilişkisi: (\w+)\)', t.source_code):
            actors[sid] = (path, who, rel)
    assert actors == {
        "RDV-03-OWNER": ("/api/randevular/1/", "hasta_deniz", "kaynak_sahibi"),
        "RDV-03-USER": ("/api/randevular/1/", "hasta_irmak", "sahip_olmayan"),
        "RDV-04-OWNER": ("/api/randevular/1/", "hasta_deniz", "kaynak_sahibi"),
        "RDV-04-USER": ("/api/randevular/1/", "hasta_irmak", "sahip_olmayan"),
        "RDV-05-OWNER": ("/api/randevular/2/", "hasta_irmak", "kaynak_sahibi"),
        "RDV-06-OWNER": ("/api/randevular/2/", "hasta_irmak", "kaynak_sahibi"),
        "RDV-06-USER": ("/api/randevular/2/", "hasta_deniz", "sahip_olmayan"),
    }
    skipped = {e["scenario_id"] for e in _entries(run) if e["status"] == "SKIPPED"}
    assert not skipped & set(actors)


def test_d01_project_without_fixtures_generates_anonymous_and_skips_user_roles():
    """before (INV-12): FAILED / FIXTURE_DATA_MISSING. after: anonim vakalar üretilir, kimlikli roller
    MISSING_FIXTURE_USER ile atlanır."""
    owner = make_user("h705_nofx")
    api = client_for(owner)
    root = H703 / "fixtures" / "ekipman_api"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and "/fixtures/" not in f"/{rel}" and "__pycache__" not in rel:
                z.writestr("ekipman_api/" + rel, p.read_bytes())
    project = archive_project(owner, buf.getvalue())
    upload_references(api, project.pk, _refs("ekipman_api"))
    _out, run = _execute(_start(api, project.pk))
    assert run.status == "GENERATED"
    roles = set(GeneratedTest.objects.filter(analysis_run=run).values_list("role", flat=True))
    assert roles == {"anonymous"}
    # Kullanıcı fixture'ı hiç yoksa kimlikli rollerin tümü aynı temel nedenle atlanır (H703-INV-12).
    skipped = {e["scenario_id"]: e["code"] for e in _entries(run) if e["status"] == "SKIPPED"}
    authed = {sid: c for sid, c in skipped.items() if not sid.endswith("-ANONYMOUS")}
    assert authed and set(authed.values()) == {"MISSING_FIXTURE_USER"}


def test_d01_django_view_uses_session_login_for_authenticated_roles():
    """DRF dışı Django view'ında force_authenticate etkisizdir; üretilen test force_login kullanmalı."""
    from agent.test_generation.rule_based.codegen import build_test_function
    from agent.test_generation.rule_based.contracts import TestPlan
    import ast
    plan = TestPlan(scenario_id="X-1", test_name="test_x", module="test_get_generated.py", http_method="GET",
                    endpoint_id="EP", url_name="durum", url_kwargs={}, path="/api/durum/", action="list",
                    method_allowed=True, user_role="user", username="u1", actor_relation="kimligi_dogrulanmis",
                    payload=None, expected_status=200, expected_behavior="", reference_source="PROJECT_REFERENCE",
                    validation_status="project_reference", category="ACCESS_CONTROL", model=None, lookup_value=None,
                    resource_exists=False, writable_fields=(), is_known_flaw=False, security_finding=None,
                    intentionally_insecure_endpoint=False, side_effect_check="none", session_login=True)
    code = ast.unparse(ast.fix_missing_locations(build_test_function(plan)))
    assert "force_login" in code and "force_authenticate" not in code


# ------------------------------------------------------------------------------------------ D07

@pytest.mark.parametrize("codes, expected", [
    ({"UNRESOLVED_ROUTE"}, "REFERENCE_INVALID"),
    ({"UNKNOWN_ROLE", "MISSING_ROUTE_PARAM"}, "REFERENCE_INVALID"),
    ({"MISSING_FIXTURE_USER", "MISSING_SCENARIO_DATA"}, "FIXTURE_DATA_MISSING"),
    ({"MISSING_SCENARIO_DATA"}, "REFERENCE_INVALID"),  # Hafta 6 denetimi: karşılanamayan kural
    ({"UNSUPPORTED_ENDPOINT"}, "NO_APPLICABLE_CASES"),
    ({"UNSUPPORTED_ENDPOINT", "MISSING_FIXTURE_USER"}, "NO_APPLICABLE_CASES"),
])
def test_d07_empty_plan_reports_the_real_reason(codes, expected):
    """before: boş planda her zaman REFERENCE_INVALID ("referans geçersiz"), referans geçerliyken de."""
    from core.generation.ast_input import empty_plan_reason
    from core.generation.failures import FAILURE_MESSAGES
    code, _msg = empty_plan_reason([{"status": "SKIPPED", "code": c} for c in codes])
    assert code == expected and code in FAILURE_MESSAGES


# ------------------------------------------------------------------------------------------ D02

def test_d02_reference_denials_are_security_tests_but_functional_cases_are_not():
    """before: proje referansı testlerinde is_security_test her zaman False → davranışsal bulgu hiç üretilmez."""
    _o, api, project = _dir_project("h705_d02", "destek_api")
    _out, run = _execute(_start(api, project.pk))
    flags = dict(GeneratedTest.objects.filter(analysis_run=run).values_list("requirement_code", "is_security_test"))
    assert flags["DST-04-USER"] is True        # sahip olmayan → 403 (nesne düzeyi)
    assert flags["DST-06-USER"] is True        # personel olmayan → 403 (işlev düzeyi)
    assert flags["DST-01-ANONYMOUS"] is True   # anonim → 401
    assert flags["DST-01-USER"] is False       # 400 girdi doğrulaması
    assert flags["DST-08-USER"] is False       # olmayan kaynak için 404
    assert flags["DST-09-USER"] is False       # 405
    assert flags["DST-02-OWNER"] is False      # 200 olumlu vaka


@pytest.mark.parametrize("requirement, summary, expected", [
    ("DST-04-USER", "AssertionError: [H304] scenario=DST-04-USER check=status expected=403 observed=200 | x",
     ("AUTHZ_OBJECT_ACCESS", "API1:2023")),
    ("DST-01-ANONYMOUS", "AssertionError: [H304] scenario=DST-01-ANONYMOUS check=status expected=401 observed=201 | x",
     ("AUTHN_MISSING", "API2:2023")),
    ("DST-01-USER", "AssertionError: [H304] scenario=DST-01-USER check=status expected=400 observed=201 | x", None),
    ("DST-04-USER", "AssertionError: [H304] scenario=DST-04-USER check=status expected=403 observed=500 | x", None),
])
def test_d02_behavioural_finding_only_for_observed_bypass(requirement, summary, expected):
    """FAIL + gözlenen 2xx + reddi bekleyen referans → VERIFIED; işlevsel FAIL ve 5xx → bulgu YOK."""
    from core.security_analysis import behavioural_candidates
    _o, api, project = _dir_project(f"h705_b_{requirement[:6]}_{len(summary)}", "destek_api")
    _out, run = _execute(_start(api, project.pk))
    gt = GeneratedTest.objects.get(analysis_run=run, requirement_code=requirement)
    TestExecution.objects.create(generated_test=gt, attempt_number=1, status="FAIL", error_summary=summary,
                                 started_at=run.finished_at, finished_at=run.finished_at, duration_ms=5)
    cands = behavioural_candidates(run, 1)
    got = [(c.rule_id, c.owasp, c.classification) for c in cands]
    if expected is None:
        assert got == []
    else:
        assert got == [(*expected, "VERIFIED")]


def test_d02_untrusted_event_stream_never_yields_verified_behavioural_finding(settings, tmp_path):
    """Şüpheli olay akışında davranışsal bulgu POSSIBLE'a düşer (H7-02 kuralı korunur)."""
    from core.security_analysis import post_execution_scan
    _o, api, project = _dir_project("h705_trust", "destek_api")
    _out, run = _execute(_start(api, project.pk))
    gt = GeneratedTest.objects.get(analysis_run=run, requirement_code="DST-04-USER")
    TestExecution.objects.create(generated_test=gt, attempt_number=1, status="FAIL",
                                 error_summary="check=status expected=403 observed=200",
                                 started_at=run.finished_at, finished_at=run.finished_at, duration_ms=5)

    class _NoDocker:
        def run_command(self, **kw):
            return 0, ["System check identified no issues (0 silenced)."], {"executor": "test"}
    post_execution_scan(run.pk, attempt=1, runner=_NoDocker(), workspace=SimpleNamespace(root=tmp_path,
                        settings_module="x"), events_trusted=False)
    f = SecurityFinding.objects.get(analysis_run=run, source="AUTH_TEST")
    assert f.classification == "POSSIBLE"


# ------------------------------------------------------------------------------------------ D08

def test_d08_hybrid_replaces_unverifiable_llm_candidate_and_keeps_history(monkeypatch):
    """before: UNVERIFIABLE LLM adayı execution_ready=True olduğu için tutuluyor ama yürütülmüyordu."""
    from core.generation import service
    from core.generation.contracts import GeneratedArtifact, GenerationEngine

    def art(req, engine, outcome, code="x"):
        a = GeneratedArtifact(test_module="test_m.py", test_name=f"test_{req}", http_method="GET", source_code=code,
                              engine=engine, requirement_code=req)
        a.validation = SimpleNamespace(outcome=SimpleNamespace(value=outcome), execution_ready=outcome != "INVALID")
        return a
    rb = {"R1": art("R1", GenerationEngine.RULE_BASED, "VALID"), "R2": art("R2", GenerationEngine.RULE_BASED, "VALID")}
    monkeypatch.setattr(service, "run_rule_based", lambda bundle: list(rb.values()))
    monkeypatch.setattr(service, "_validate", lambda a: a)
    result = SimpleNamespace(diagnostics=[])
    llm = [art("R1", GenerationEngine.LLM, "UNVERIFIABLE", "llm-1"), art("R2", GenerationEngine.LLM, "VALID"),
           art("R3", GenerationEngine.LLM, "INVALID", "llm-3")]
    out = service._apply_hybrid_policy(llm, None, result)
    by = {a.requirement_code: a for a in out}
    assert by["R1"].engine is GenerationEngine.RULE_BASED
    assert by["R1"].hybrid_replaced["validation_outcome"] == "UNVERIFIABLE" and len(by["R1"].hybrid_replaced["code_sha256"]) == 64
    assert by["R2"].engine is GenerationEngine.LLM and by["R2"].hybrid_replaced is None
    assert by["R3"].engine is GenerationEngine.LLM  # eşdeğer yok: aday korunur ama yürütülmez (INVALID)


# ------------------------------------------------------------------------------------------ D03 / D06 / güven

def test_d03_sandbox_client_uses_https_only_when_target_redirects(settings, monkeypatch):
    """before (INV-15): SECURE_SSL_REDIRECT=True hedefte tüm testler 301 ile FAIL. after: istek HTTPS sayılır;
    test açıkça secure=False verirse korunur. Hedef ayarı değişmez."""
    import pytest as _pytest
    from rest_framework.test import APIClient

    from core.test_execution import SANDBOX_HTTPS_CLIENT
    ns = {"APIClient": APIClient, "pytest": _pytest}
    exec(SANDBOX_HTTPS_CLIENT, ns)  # noqa: S102 — sunucu sabiti
    seen = []
    monkeypatch.setattr(APIClient, "generic", lambda self, m, p, d="", ct=None, secure=False, **e: seen.append(secure))
    client = ns["_TkHttpsAwareClient"]()
    settings.SECURE_SSL_REDIRECT = True
    client.generic("GET", "/x/")
    client.generic("GET", "/x/", secure=False)
    settings.SECURE_SSL_REDIRECT = False
    client.generic("GET", "/x/")
    assert seen == [True, False, False]


def test_d06_fixture_loading_failure_is_attributed_to_target_app():
    """before (INV-13): loaddata IntegrityError → köken TEST_CODE."""
    from core.sandbox.plugin.tk_pytest_plugin import _origin

    def report(*paths):
        entries = [SimpleNamespace(reprfileloc=SimpleNamespace(path=p)) for p in paths]
        return SimpleNamespace(longrepr=SimpleNamespace(reprtraceback=SimpleNamespace(reprentries=entries)))
    loaddata = "/usr/local/lib/python3.13/site-packages/django/core/management/commands/loaddata.py"
    assert _origin(report("tk_tests/conftest.py", loaddata)) == "TARGET_APP"
    assert _origin(report("/sandbox/work/tk_tests/test_x.py")) == "TEST_CODE"


@pytest.mark.parametrize("exit_code, statuses, collect_errors, violated", [
    (0, ["PASS", "FAIL"], [], True),        # FAIL varken çıkış 0 → çelişki
    (1, ["PASS", "PASS"], [], True),        # yalnız PASS varken çıkış 1 → çelişki
    (1, ["PASS"], [{"nodeid": "x"}], False),  # toplama hatası 1'i açıklar
    (1, ["PASS", "FAIL"], [], False),
    (0, ["PASS", "SKIPPED"], [], False),
])
def test_trust_exit_code_must_match_reported_results(exit_code, statuses, collect_errors, violated):
    from core.sandbox.protocol import ProtocolState, check_exit_result_consistency
    st = ProtocolState(nonce="n", expected=frozenset(), max_duration_ms=1000)
    st.session_end = {"exitstatus": exit_code}
    st.finished = {f"t::{i}": {"status": s} for i, s in enumerate(statuses)}
    st.collect_errors = collect_errors
    check_exit_result_consistency(st, exit_code, killed=False)
    assert ("EXIT_RESULT_MISMATCH" in st.violations) is violated and st.tamper_suspected is violated


# ------------------------------------------------------------------------------------------ D09

def test_d09_project_and_run_list_filters_are_applied_and_owner_scoped():
    """before: ?project= yok sayılıyordu (sahibe tüm kayıtlar). after: filtre uygulanır; yabancı/olmayan proje veya
    analiz ile filtreleme 404 (ayrıntı uçlarıyla aynı yalıtım, H703-OWN-01); geçersiz değer 400 validation_error."""
    a, b = make_user("h705_fa"), make_user("h705_fb")
    api_a, api_b = client_for(a), client_for(b)
    from core.models import Project
    p1 = make_project(a, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory="destek_api")
    p2 = make_project(a, source_type=Project.SourceType.ALLOWED_DIRECTORY, source_directory="ekipman_api")
    upload_references(api_a, p1.pk, _refs("destek_api"))
    upload_references(api_a, p2.pk, _refs("ekipman_api"))
    r1 = _start(api_a, p1.pk)
    _start(api_a, p2.pk)

    def items(resp):
        body = resp.json()
        return body["results"] if isinstance(body, dict) and "results" in body else body
    refs1 = items(api_a.get(f"/api/reference-requirements/?project={p1.pk}"))
    assert refs1 and {x["project"] for x in refs1} == {p1.pk}
    assert len(items(api_a.get("/api/reference-requirements/"))) == len(_refs("destek_api")) + len(_refs("ekipman_api"))
    runs1 = items(api_a.get(f"/api/analysis-runs/?project={p1.pk}"))
    assert [x["id"] for x in runs1] == [r1]
    for url in (f"/api/reference-requirements/?project={p1.pk}", f"/api/analysis-runs/?project={p1.pk}",
                f"/api/generated-tests/?analysis_run={r1}", "/api/analysis-runs/?project=999999"):
        resp = api_b.get(url)
        assert resp.status_code == 404 and resp.json()["code"] == "not_found", url
    assert api_a.get(f"/api/generated-tests/?analysis_run={r1}").status_code == 200
    for url in ("/api/reference-requirements/?project=abc", "/api/analysis-runs/?project=0",
                "/api/generated-tests/?analysis_run=x"):
        resp = api_a.get(url)
        assert resp.status_code == 400 and resp.json()["code"] == "validation_error", url


# ------------------------------------------------------------------------------------------ JWT yenileme yarışı

def _tokens(client, user="h705_jwt"):
    from django.contrib.auth import get_user_model
    get_user_model().objects.create_user(username=user, password="Gizli-Parola-123")
    resp = client.post("/api/auth/login/", {"username": user, "password": "Gizli-Parola-123"}, format="json")
    assert resp.status_code == 200
    return resp.json()


def test_jwt_rotated_refresh_without_grace_reproduces_session_loss(settings):
    """Kök neden yeniden üretimi: tolerans 0 iken, yanıtı kaybolan rotasyondan sonra eski token reddedilir."""
    from rest_framework.test import APIClient
    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 0
    c = APIClient()
    r1 = _tokens(c, "h705_jwt0")["refresh"]
    assert c.post("/api/auth/refresh/", {"refresh": r1}, format="json").status_code == 200
    assert c.post("/api/auth/refresh/", {"refresh": r1}, format="json").status_code == 401


def test_jwt_rotated_refresh_replay_within_grace_returns_same_pair_and_logout_is_final(settings):
    from django.core.cache import cache
    from rest_framework.test import APIClient
    settings.JWT_REFRESH_REUSE_GRACE_SECONDS = 10
    cache.clear()
    c = APIClient()
    r1 = _tokens(c, "h705_jwt1")["refresh"]
    first = c.post("/api/auth/refresh/", {"refresh": r1}, format="json")
    replay = c.post("/api/auth/refresh/", {"refresh": r1}, format="json")
    assert first.status_code == replay.status_code == 200
    assert replay.json()["refresh"] == first.json()["refresh"]          # yeni zincir üretilmez
    r2 = first.json()["refresh"]
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {first.json()['access']}")
    assert c.post("/api/auth/logout/", {"refresh": r2}, format="json").status_code in (200, 205)
    c.credentials()
    assert c.post("/api/auth/refresh/", {"refresh": r1}, format="json").status_code == 401   # diriltme yok
    assert c.post("/api/auth/refresh/", {"refresh": r1[:-4] + "abcd"}, format="json").status_code == 401

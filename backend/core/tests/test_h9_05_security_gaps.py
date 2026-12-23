"""H9-05 / Issue #68 — önceki güvenlik testlerinde bulunmayan durumlar.

Mevcut kapsam yeniden yazılmaz (eşleme: docs/testing/h9-05/README.md). Bu dosya yalnızca şunları ekler:

1. Sahiplik matrisi: ikinci kullanıcı, birincinin bütün nesnelerine (proje, referans, analiz, AST, yürütme, bulgu,
   üretilen test, rapor, rapor indirme) her uygulanabilir metotla erişemez; nesneler değişmez.
2. JWT: token türü karışıklığı, başka anahtarla imzalanmış token ve bozuk ``Authorization`` başlıkları.
3. Hesap kilidinin alternatif giriş yolu (Django admin) ile atlatılamaması.
4. Şifre sıfırlamada istek sınırı ve token/parolanın loglara yazılmaması.
5. ``manage.py check --deploy``: üretim varsayılanları temiz, geliştirme ve yerel HTTP profilleri ayrı.
6. G-17: hedef projedeki her Bandit kuralı ve her Django güvenlik denetimi için bulguya özgü öneri (genel metin
   yalnızca araçların ileride ekleyeceği bilinmeyen kimlikler için).

Bütün kullanıcılar, parolalar ve anahtarlar sentetiktir.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import jwt
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from core.auth.serializers import make_reset_uid_token
from core.models import AnalysisRun, GeneratedTest, Project, ReferenceRequirement, Report

from .test_pdq_reports import _report_root, full_run, owner  # noqa: F401  (fixture'lar)

pytestmark = pytest.mark.django_db(transaction=True)

PASSWORD = "Gizli-Parola-123"
BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def _client(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user=user)
    return c


# ----------------------------------------------------------------- 1. sahiplik matrisi

@pytest.fixture
def owned(owner, full_run):
    """Sahibin bütün nesne türlerinden birer kayıt: proje, referans, analiz, test, bulgu, rapor."""
    c = _client(owner)
    req = c.post("/api/reference-requirements/", {
        "project": full_run.project_id, "requirement_code": "SIP-01", "category": "ACCESS_RULE",
        "title": "Sipariş güncelleme", "expected_result": "Sahip olmayan güncelleyemez.", "source": "JSON_UPLOAD",
        "specification": {"schema_version": 1, "endpoint": "/api/siparisler/1/", "method": "PATCH",
                          "expected_status_by_role": {"owner": 200, "user": 403}}}, format="json")
    assert req.status_code == 201, req.json()
    rep = c.post(f"/api/analysis-runs/{full_run.pk}/reports/", {"format": "JSON", "sections": ["ANALYSIS_SUMMARY"]},
                 format="json")
    assert rep.status_code == 201, rep.json()
    test = GeneratedTest.objects.filter(analysis_run=full_run).first()
    return {"project": full_run.project_id, "run": full_run.pk, "req": req.json()["id"], "test": test.pk,
            "report": rep.json()["id"]}


def _intruder_requests(o):
    p, r, q, t, rep = o["project"], o["run"], o["req"], o["test"], o["report"]
    patch_project = {"name": "ele-gecirildi"}
    patch_req = {"title": "ele-gecirildi"}
    return [
        ("get", f"/api/projects/{p}/", None), ("put", f"/api/projects/{p}/", patch_project),
        ("patch", f"/api/projects/{p}/", patch_project), ("delete", f"/api/projects/{p}/", None),
        ("get", f"/api/reference-requirements/{q}/", None), ("put", f"/api/reference-requirements/{q}/", patch_req),
        ("patch", f"/api/reference-requirements/{q}/", patch_req),
        ("delete", f"/api/reference-requirements/{q}/", None),
        ("get", f"/api/analysis-runs/{r}/", None), ("get", f"/api/analysis-runs/{r}/ast/", None),
        ("get", f"/api/analysis-runs/{r}/executions/", None), ("get", f"/api/analysis-runs/{r}/findings/", None),
        ("get", f"/api/analysis-runs/{r}/reports/", None),
        ("post", f"/api/analysis-runs/{r}/reports/", {"format": "PDF", "sections": ["ANALYSIS_SUMMARY"]}),
        ("post", f"/api/analysis-runs/{r}/execute/", None),
        ("get", f"/api/generated-tests/{t}/", None),
        ("get", f"/api/reports/{rep}/", None), ("get", f"/api/reports/{rep}/download/", None),
        ("delete", f"/api/reports/{rep}/", None),
    ]


def test_other_user_cannot_reach_any_owned_object_with_any_method(owner, owned):
    intruder = _client(get_user_model().objects.create_user(username="yabanci", password=PASSWORD))
    before = (Project.objects.get(pk=owned["project"]).name, ReferenceRequirement.objects.get(pk=owned["req"]).title,
              AnalysisRun.objects.get(pk=owned["run"]).status)
    results = {}
    for method, path, body in _intruder_requests(owned):
        resp = getattr(intruder, method)(path, body, format="json") if body else getattr(intruder, method)(path)
        results[(method, path)] = resp.status_code
        # Varlık ifşa edilmez: başka kullanıcının nesnesi "yok" gibi görünür (403 değil 404).
        assert resp.status_code == 404, (method, path, resp.status_code)
        assert b"Traceback" not in resp.content
    assert len(results) == 19
    after = (Project.objects.get(pk=owned["project"]).name, ReferenceRequirement.objects.get(pk=owned["req"]).title,
             AnalysisRun.objects.get(pk=owned["run"]).status)
    assert after == before and Report.objects.filter(pk=owned["report"]).exists()


def test_other_user_lists_and_filters_never_contain_owned_ids(owner, owned):
    intruder = _client(get_user_model().objects.create_user(username="yabanci2", password=PASSWORD))
    for path, key in (("/api/projects/", "project"), ("/api/analysis-runs/", "run"),
                      ("/api/generated-tests/", "test"), ("/api/reference-requirements/", "req"),
                      ("/api/reports/", "report")):
        resp = intruder.get(path)
        assert resp.status_code == 200
        body = resp.json()
        items = body["results"] if isinstance(body, dict) else body
        assert owned[key] not in {i["id"] for i in items}, path
    filtered = intruder.get(f"/api/generated-tests/?analysis_run={owned['run']}")
    assert filtered.status_code in (200, 404)
    if filtered.status_code == 200:
        body = filtered.json()
        assert not (body["results"] if isinstance(body, dict) else body)


def test_other_user_cannot_create_into_owned_project(owner, owned):
    intruder = _client(get_user_model().objects.create_user(username="yabanci3", password=PASSWORD))
    run = intruder.post("/api/analysis-runs/", {"project": owned["project"], "method": "RULE_BASED"}, format="json")
    req = intruder.post("/api/reference-requirements/", {
        "project": owned["project"], "requirement_code": "X-1", "category": "ACCESS_RULE", "title": "x",
        "source": "JSON_UPLOAD", "specification": {"schema_version": 1, "endpoint": "/api/x/", "method": "GET",
                                                   "expected_status_by_role": {"anonim": 401}}}, format="json")
    assert run.status_code == 400 and req.status_code == 400
    assert AnalysisRun.objects.filter(project_id=owned["project"]).count() == 1
    assert not ReferenceRequirement.objects.filter(requirement_code="X-1").exists()


# ----------------------------------------------------------------- 2. JWT uç durumları

@pytest.fixture
def account():
    return get_user_model().objects.create_user(username="jwt_kullanici", password=PASSWORD,
                                                email="jwt@example.test")


def _tokens(account) -> dict:
    resp = APIClient().post(reverse("auth:login"), {"username": account.username, "password": PASSWORD},
                            format="json")
    assert resp.status_code == 200
    return resp.json()


def _me(header: str | None):
    c = APIClient()
    if header is not None:
        c.credentials(HTTP_AUTHORIZATION=header)
    return c.get(reverse("auth:me"))


def test_refresh_token_is_not_accepted_as_access_token(account):
    tokens = _tokens(account)
    assert _me(f"Bearer {tokens['access']}").status_code == 200
    resp = _me(f"Bearer {tokens['refresh']}")
    assert resp.status_code == 401 and tokens["refresh"] not in resp.content.decode()


def test_access_token_is_not_accepted_by_refresh_endpoint(account):
    tokens = _tokens(account)
    resp = APIClient().post(reverse("auth:refresh"), {"refresh": tokens["access"]}, format="json")
    assert resp.status_code == 401


def test_token_signed_with_another_key_is_rejected(account, settings):
    tokens = _tokens(account)
    claims = jwt.decode(tokens["access"], options={"verify_signature": False})
    forged = jwt.encode(claims, "sentetik-baska-anahtar-" + "x" * 40, algorithm="HS256")
    assert _me(f"Bearer {forged}").status_code == 401
    # Süre uzatma girişimi de imza bozulduğu için reddedilir.
    claims["exp"] = claims["exp"] + int(timedelta(days=365).total_seconds())
    tampered = jwt.encode(claims, "yanlis", algorithm="HS256")
    assert _me(f"Bearer {tampered}").status_code == 401
    # İmzasız ("alg": "none") belirteç kabul edilmez.
    unsigned = jwt.encode(claims, None, algorithm="none")
    assert jwt.get_unverified_header(unsigned)["alg"] == "none"
    assert _me(f"Bearer {unsigned}").status_code == 401


@pytest.mark.parametrize("make_header", [
    lambda t: None, lambda t: "", lambda t: "Bearer", lambda t: "Bearer ", lambda t: f"Bearer {t} fazla",
    lambda t: f"Token {t}", lambda t: f"Basic {t}", lambda t: f"bearer{t}", lambda t: "Bearer a.b.c",
    lambda t: "Bearer " + "A" * 5000,
], ids=["yok", "bos", "tur-yalniz", "bosluk", "fazla-parca", "token-turu", "basic", "ayiricisiz", "bozuk-jwt",
        "asiri-uzun"])
def test_malformed_authorization_headers_are_401_without_details(account, make_header):
    access = _tokens(account)["access"]
    resp = _me(make_header(access))
    assert resp.status_code == 401
    text = resp.content.decode()
    assert "Traceback" not in text and access not in text


# ----------------------------------------------------------------- 3. kilit alternatif yolla atlatılamaz

def test_lockout_cannot_be_bypassed_through_admin_login(settings):
    staff = get_user_model().objects.create_user(username="yonetici_k", password=PASSWORD, is_staff=True,
                                                 is_superuser=True)
    api = APIClient()
    codes = [api.post(reverse("auth:login"), {"username": staff.username, "password": "yanlis"},
                      format="json").status_code for _ in range(3)]
    assert codes == [401, 401, 429]
    web = APIClient()
    resp = web.post("/admin/login/?next=/admin/", {"username": staff.username, "password": PASSWORD})
    # Doğru parola, kilitliyken admin oturum açma formundan da oturum açtırmaz.
    assert resp.status_code != 302 and "_auth_user_id" not in web.session
    assert web.get("/admin/").status_code == 302  # giriş sayfasına yönlendirilir
    # API'de de doğru parola reddedilmeye devam eder.
    assert api.post(reverse("auth:login"), {"username": staff.username, "password": PASSWORD},
                    format="json").status_code == 429


# ----------------------------------------------------------------- 4. şifre sıfırlama

@pytest.mark.parametrize("name,payload", [
    ("password-reset", {"email": "yok@example.test"}),
    ("password-reset-confirm", {"uid": "x", "token": "y", "new_password": "Yeni-Gizli-456"}),
])
def test_password_reset_endpoints_are_rate_limited(name, payload):
    api = APIClient()
    codes = [api.post(reverse(f"auth:{name}"), payload, format="json").status_code for _ in range(11)]
    assert codes[-1] == 429 and 429 not in codes[:10]


def test_reset_token_and_passwords_never_reach_logs(account, caplog, mailoutbox):
    caplog.set_level(logging.DEBUG)
    api = APIClient()
    assert api.post(reverse("auth:password-reset"), {"email": account.email}, format="json").status_code == 200
    uid, token = make_reset_uid_token(account)
    new_password = "Yeni-Gizli-Kanarya-456"
    assert api.post(reverse("auth:password-reset-confirm"), {"uid": uid, "token": token, "new_password": new_password},
                    format="json").status_code == 200
    bad = api.post(reverse("auth:password-reset-confirm"), {"uid": uid, "token": token, "new_password": "Z-9-x" * 3},
                   format="json")
    assert bad.status_code == 400
    logged = caplog.text + "".join(str(r.__dict__) for r in caplog.records)
    for secret in (token, new_password, PASSWORD):
        assert secret not in logged
    mail_token = mailoutbox[0].body
    assert PASSWORD not in mail_token


# ----------------------------------------------------------------- 5. check --deploy profilleri

def _check_deploy(**env) -> subprocess.CompletedProcess:
    base = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "SECURE_", "SESSION_", "CSRF_"))}
    base.pop("CACHE_URL", None)
    base.update({"DJANGO_SECRET_KEY": "sentetik-" + "k" * 60, **env})
    return subprocess.run([sys.executable, "manage.py", "check", "--deploy"], cwd=BACKEND, env=base,
                          capture_output=True, text=True, timeout=120)


def test_production_defaults_pass_check_deploy():
    out = _check_deploy(DJANGO_DEBUG="false", CACHE_URL="redis://redis:6379/1")
    assert out.returncode == 0, out.stderr[-2000:]
    assert "no issues (1 silenced)" in out.stdout + out.stderr


def test_local_http_profile_only_relaxes_transport_settings():
    out = _check_deploy(DJANGO_DEBUG="false", CACHE_URL="redis://redis:6379/1", SECURE_SSL_REDIRECT="false",
                        SESSION_COOKIE_SECURE="false", CSRF_COOKIE_SECURE="false", SECURE_HSTS_SECONDS="0",
                        SECURE_PROXY_SSL_HEADER="false")
    text = out.stdout + out.stderr
    assert out.returncode == 0
    found = {w for w in ("W004", "W008", "W012", "W016", "W018", "W009", "W020") if f"security.{w}" in text}
    assert found == {"W004", "W008", "W012", "W016"}  # DEBUG, SECRET_KEY ve ALLOWED_HOSTS uyarısı yok


def test_production_without_shared_cache_or_secret_key_refuses_to_start():
    no_cache = _check_deploy(DJANGO_DEBUG="false")
    assert no_cache.returncode != 0 and "core.E001" in no_cache.stdout + no_cache.stderr
    no_key = _check_deploy(DJANGO_DEBUG="false", CACHE_URL="redis://redis:6379/1", DJANGO_SECRET_KEY="")
    assert no_key.returncode != 0 and "DJANGO_SECRET_KEY" in no_key.stderr


def test_debug_profile_is_flagged_by_check_deploy():
    out = _check_deploy(DJANGO_DEBUG="true")
    assert "security.W018" in out.stdout + out.stderr


# ------------------------------------------------- 6. G-17: bulguya özgü öneriler (hedef proje analizi)

#: Bandit 1.8.6 eklenti ve kara liste kimlikleri (extension_loader.MANAGER; sürüm requirements-runtime.txt).
BANDIT_1_8_RULES = (
    "B101 B102 B103 B104 B105 B106 B107 B108 B110 B112 B113 B201 B202 B301 B302 B303 B304 B305 B306 B307 B308 B310 "
    "B311 B312 B313 B314 B315 B316 B317 B318 B319 B321 B323 B324 B401 B402 B403 B404 B405 B406 B407 B408 B409 B411 "
    "B412 B413 B415 B501 B502 B503 B504 B505 B506 B507 B508 B509 B601 B602 B603 B604 B605 B606 B607 B608 B609 B610 "
    "B611 B612 B613 B614 B615 B701 B702 B703 B704").split()


def _installed_bandit_rules() -> set[str]:
    try:
        from bandit.core import extension_loader
    except ImportError:  # yerel ortamda bandit kurulu olmayabilir; CI imajında kuruludur
        return set()
    m = extension_loader.MANAGER
    return set(m.plugins_by_id) | set(m.blacklist_by_id)


def _django_security_check_ids() -> set[str]:
    import re

    import django
    root = Path(django.__file__).parent / "core" / "checks" / "security"
    ids: set[str] = set()
    for f in root.glob("*.py"):
        ids |= set(re.findall(r"""["'](security\.[EW]\d{3})["']""", f.read_text(encoding="utf-8")))
    return ids


@pytest.mark.django_db(transaction=False)
def test_every_bandit_rule_gets_a_rule_specific_recommendation():
    from core.security_analysis import _BANDIT_REC, RECOMMENDATIONS

    rules = set(BANDIT_1_8_RULES) | _installed_bandit_rules()
    assert len(rules) >= 75
    for rule in sorted(rules):
        key = _BANDIT_REC.get(rule)
        assert key and key != "BANDIT_GENERIC", rule
        assert key in RECOMMENDATIONS and len(key) <= 50 and len(RECOMMENDATIONS[key]) > 30, rule
    # Bilinmeyen (gelecek) kural için yedek korunur ve yine de boş kalmaz.
    assert _BANDIT_REC.get("B999", "BANDIT_GENERIC") == "BANDIT_GENERIC"


@pytest.mark.django_db(transaction=False)
def test_every_django_security_check_gets_a_specific_recommendation():
    from core.security_analysis import RECOMMENDATIONS, check_deploy_candidates

    ids = _django_security_check_ids()
    assert {"security.W004", "security.W018", "security.W020"} <= ids
    for cid in sorted(ids):
        cand = check_deploy_candidates([(cid, "sentetik mesaj")])[0]
        assert cand.recommendation_key != "CHECK_DEPLOY", cid
        assert cand.recommendation_key in RECOMMENDATIONS and len(cand.recommendation_key) <= 50, cid
        assert cand.owasp == "API8:2023"
    assert check_deploy_candidates([("security.W999", "x")])[0].recommendation_key == "CHECK_DEPLOY"
    # Aynı ayarın checklist bulgusuyla birleşen kimlikler o anahtarı korur (ör. W018 → DEBUG_ENABLED).
    assert check_deploy_candidates([("security.W018", "x")])[0].recommendation_key == "DEBUG_ENABLED"

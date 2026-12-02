"""H6-02 / Issue #46 — standart hata formatı, istek kimliği ve hassas bilgi sızıntısı.

Gerçek gizli değer kullanılmaz; sentetik canary değerlerin yanıt, ``AnalysisRun`` ve loglarda bulunmadığı
otomatik doğrulanır.
"""
import io
import logging

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from core.api.errors import ERROR_CATALOG, standardize_error_body
from core.security.logging import RedactingFilter
from core.security.redaction import redact, redact_data

from .conftest import make_project
from .h6_02_helpers import (ALL_CANARIES, CANARY_DB_URL, CANARY_GEMINI, CANARY_GROQ, CANARY_JWT, CANARY_PASSWORD,
                            CANARY_PATH, LIST, assert_no_canary, client_for, delay_spy, make_user,
                            run_count)  # noqa: F401


# ---------------------------------------------------------------- maskeleme (birim)

@pytest.mark.parametrize("text", [
    f"key={CANARY_GROQ}", f"google {CANARY_GEMINI}", f"Authorization: Bearer {CANARY_JWT}",
    f"token {CANARY_JWT}", f"password={CANARY_PASSWORD}", f"parola: {CANARY_PASSWORD}",
    f"DATABASE_URL={CANARY_DB_URL}", f'{{"api_key": "{CANARY_GROQ}"}}', "sk-CANARYabcdefghijklmnopqrstuv",
])
def test_redact_masks_known_secret_shapes(text):
    out = redact(text)
    assert "***" in out
    assert_no_canary(out)
    assert "sk-CANARY" not in out


def test_redact_masks_configured_secret_values_of_unknown_shape(settings):
    settings.LLM_PROVIDERS = {**settings.LLM_PROVIDERS, "gemini": {**settings.LLM_PROVIDERS["gemini"],
                                                                   "api_key": "bicimi-bilinmeyen-anahtar-123"}}
    settings.EMAIL_HOST_PASSWORD = "smtp-parolasi-xyz"
    out = redact("hata: bicimi-bilinmeyen-anahtar-123 ve smtp-parolasi-xyz reddedildi")
    assert "bicimi-bilinmeyen" not in out and "smtp-parolasi" not in out


def test_redact_keeps_normal_messages_intact():
    msg = "LLM yöntemlerinde llm_provider ve llm_model zorunludur."
    assert redact(msg) == msg


def test_redact_data_walks_nested_structures():
    data = {"a": [{"b": f"Bearer {CANARY_JWT}"}], "c": (f"x {CANARY_GROQ}",), "n": 5}
    out = redact_data(data)
    assert_no_canary(str(out))
    assert out["n"] == 5


def test_logging_filter_redacts_message_args_and_traceback():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RedactingFilter())
    handler.setFormatter(logging.Formatter("%(request_id)s %(message)s"))
    log = logging.getLogger("h6_02.redaction_test")
    log.addHandler(handler)
    log.propagate = False
    try:
        try:
            raise ValueError(f"bağlantı {CANARY_DB_URL} anahtar {CANARY_GROQ}")
        except ValueError:
            log.exception("sağlayıcı hatası %s", CANARY_GEMINI)
    finally:
        log.removeHandler(handler)
    out = stream.getvalue()
    assert "ValueError" in out and "Traceback" in out  # teşhis bilgisi korunur
    assert_no_canary(out)


# ---------------------------------------------------------------- standart gövde (birim)

def test_standardize_keeps_legacy_field_keys_and_adds_code_detail_errors():
    body = standardize_error_body({"name": ["Bu alan zorunlu."]}, 400)
    assert body == {"name": ["Bu alan zorunlu."], "code": "validation_error",
                    "detail": ERROR_CATALOG["validation_error"][1], "errors": {"name": ["Bu alan zorunlu."]}}


def test_standardize_preserves_existing_codes():
    assert standardize_error_body({"detail": "x", "code": "token_not_valid"}, 401)["code"] == "token_not_valid"
    assert standardize_error_body({"detail": "x", "code": "account_locked"}, 429)["code"] == "account_locked"


def test_standardize_masks_secrets_echoed_in_messages():
    body = standardize_error_body({"llm_model": [f'"{CANARY_GROQ}" geçerli değil']}, 400)
    assert_no_canary(str(body))


def test_every_catalog_code_has_status_and_message():
    for code, (status, msg) in ERROR_CATALOG.items():
        assert 400 <= status <= 599 and msg and code == code.lower()


# ---------------------------------------------------------------- API düzeyi

@pytest.fixture
def owner(db):
    return make_user("format_sahibi")


@pytest.fixture
def api(owner):
    return client_for(owner)


@pytest.mark.django_db
def test_user_supplied_secret_is_not_echoed_back(api, owner, delay_spy):
    pid = make_project(owner).id
    before = run_count()
    resp = api.post(LIST, {"project": pid, "method": CANARY_GROQ}, format="json")
    assert resp.status_code == 400 and "method" in resp.json()["errors"]
    assert_no_canary(resp.content.decode())
    assert run_count() == before and delay_spy.calls == []


@pytest.mark.django_db
def test_every_api_response_carries_request_id_header(api):
    ok = api.get(LIST)
    err = api.get(f"{LIST}999999/")
    assert ok.status_code == 200 and err.status_code == 404
    assert len(ok["X-Request-ID"]) == 32 and ok["X-Request-ID"] != err["X-Request-ID"]


@pytest.mark.django_db
def test_valid_incoming_request_id_is_echoed_and_malformed_one_replaced(api):
    assert api.get(LIST, HTTP_X_REQUEST_ID="istemci-iz-12345")["X-Request-ID"] == "istemci-iz-12345"
    replaced = api.get(LIST, HTTP_X_REQUEST_ID="kötü<script>")["X-Request-ID"]
    assert replaced != "kötü<script>" and len(replaced) == 32


@pytest.mark.django_db
def test_unexpected_exception_returns_safe_500_with_request_id(api, owner, monkeypatch, caplog):
    from core.api import views

    def explode(self, request, *a, **k):
        raise RuntimeError(f"dahili {CANARY_DB_URL} {CANARY_PATH}")
    monkeypatch.setattr(views.AnalysisRunViewSet, "list", explode)
    with caplog.at_level(logging.ERROR, logger="core.api.errors"):
        resp = api.get(LIST, HTTP_X_REQUEST_ID="iz-500-test-abc")
    assert resp.status_code == 500
    body = resp.json()
    assert body == {"code": "internal_error", "detail": ERROR_CATALOG["internal_error"][1],
                    "request_id": "iz-500-test-abc"}
    text = resp.content.decode()
    assert "Traceback" not in text and CANARY_PATH not in text and "RuntimeError" not in text
    assert_no_canary(text)
    assert any("RuntimeError" in m for m in caplog.messages)  # teşhis sunucu logunda


@pytest.mark.django_db
def test_unknown_api_path_returns_json_404_and_non_api_path_unchanged(client):
    resp = client.get("/api/boyle-bir-yol-yok/")
    assert resp.status_code == 404 and resp.json() == {"code": "not_found", "detail": "Kayıt bulunamadı."}
    other = client.get("/boyle-bir-sayfa-yok/")
    assert other.status_code == 404 and "json" not in other.get("Content-Type", "")


@pytest.mark.django_db
def test_throttled_analysis_create_returns_429_with_retry_after(api, owner, settings, delay_spy):
    from rest_framework.throttling import ScopedRateThrottle
    original_rates = ScopedRateThrottle.THROTTLE_RATES  # settings fixture geri almadan önce saklanır
    cache.clear()
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "analysis_create": "2/hour"}}
    ScopedRateThrottle.THROTTLE_RATES = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
    try:
        codes = [api.post(LIST, {"project": 0, "method": "RULE_BASED"}, format="json").status_code for _ in range(3)]
        assert codes == [400, 400, 429]
        resp = api.post(LIST, {"project": 0, "method": "RULE_BASED"}, format="json")
        body = resp.json()
        assert body["code"] == "throttled" and body["retry_after_seconds"] > 0
        assert int(resp["Retry-After"]) > 0 and delay_spy.calls == []
    finally:
        ScopedRateThrottle.THROTTLE_RATES = original_rates
        cache.clear()


@pytest.mark.django_db
def test_project_crud_and_auth_errors_keep_h5_03_contract(api):
    # H5-03 frontend sözleşmesi: üst düzey alan anahtarları ve `detail` korunur, yalnızca code/errors eklenir.
    resp = api.post("/api/projects/", {}, format="multipart")
    assert resp.status_code == 400 and "name" in resp.json() and resp.json()["code"] == "validation_error"
    login = APIClient().post("/api/auth/login/", {"username": "yok", "password": "yanlis"}, format="json")
    assert login.status_code == 401 and isinstance(login.json()["detail"], str)
    assert login.json()["code"] == "authentication_failed"
    logout = api.post("/api/auth/logout/", {}, format="json")
    assert logout.status_code == 400 and logout.json() == {"detail": "refresh alanı zorunludur.", "code": "bad_request"}


@pytest.mark.django_db
def test_failed_run_detail_never_exposes_raw_exception(api, owner):
    from core import tasks
    from core.models import AnalysisRun
    run = AnalysisRun.objects.create(project=make_project(owner), method="RULE_BASED")
    tasks.mark_run_failed(run.id, "TASK_ERROR", technical=f"psycopg hata {CANARY_DB_URL} {CANARY_PATH}")
    resp = api.get(f"{LIST}{run.id}/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["error_code"] == "TASK_ERROR"
    assert data["error_message"] == "Test üretimi beklenmeyen bir hata nedeniyle tamamlanamadı."
    assert "processing_metadata" not in data  # teknik ayrıntı API'de yok
    assert CANARY_PATH not in resp.content.decode()
    assert_no_canary(resp.content.decode())


def test_all_canaries_are_distinct_synthetic_values():
    assert len(set(ALL_CANARIES)) == len(ALL_CANARIES)


@pytest.mark.django_db
def test_permission_denied_403_uses_standard_body(settings, owner):
    # API dokümanı personele kısıtlıyken normal kullanıcı 403 alır (nesne bazlı 403 yerine sahiplik 404'tür).
    settings.API_DOCS_PUBLIC = False
    resp = client_for(owner).get("/api/schema/", HTTP_ACCEPT="application/json")
    assert resp.status_code == 403
    body = resp.json()
    assert body["code"] == "permission_denied" and isinstance(body["detail"], str)

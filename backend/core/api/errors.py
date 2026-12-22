"""Standart API hata formatı, DRF exception handler ve istek kimliği — H6-02 / Issue #46.

Bütün ``/api/`` hata yanıtları (HTTP ≥ 400) aynı mantıksal yapıyı taşır:

    {
      "code":   "validation_error",            # makine tarafından okunabilir kod (her zaman)
      "detail": "Gönderilen veriler doğrulanamadı.",   # kullanıcıya gösterilebilir güvenli mesaj (her zaman)
      "errors": {"llm_model": ["..."]},         # yalnızca alan bazlı doğrulama hatalarında
      "request_id": "3f2c…"                     # yalnızca 5xx yanıtlarında (destek/izleme için)
    }

**Geriye dönük uyumluluk (H5-03 frontend sözleşmesi):** mevcut alanlar korunur ve yalnızca eksik olanlar
eklenir. DRF'nin alan hataları gövdenin üst düzeyinde (``{"name": [...]}``) kalmaya devam eder; ``errors``
aynı bilgiyi ayrı bir anahtarda taşır. SimpleJWT (``token_not_valid``) ve hesap kilidi
(``account_locked``) yanıtlarındaki ``code`` değerleri değiştirilmez.

İstek kimliği her ``/api/`` yanıtında ``X-Request-ID`` başlığıyla döner; sunucu loglarında da aynı
kimlik bulunur. İstemci geçerli biçimde bir ``X-Request-ID`` gönderirse o kullanılır.

Yanıta girecek her metin ``core.security.redaction`` ile maskelenir; ham istisna metni (``str(exc)``),
yığın izi veya sunucu yolu kullanıcıya dönmez.
"""
from __future__ import annotations

import contextvars
import json
import logging
import re
import time
import uuid

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import RequestDataTooBig
from django.http import Http404, JsonResponse
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler
from rest_framework.views import set_rollback

from ..security.redaction import redact, redact_data

logger = logging.getLogger("core.api.errors")
access_logger = logging.getLogger("core.api.access")

REQUEST_ID_HEADER = "X-Request-ID"
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9\-]{8,64}$")
_request_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)

#: Yanıt gövdesinde ayrılmış (alan adı olarak yorumlanmayan) anahtarlar.
RESERVED_KEYS = frozenset({"code", "detail", "errors", "request_id"})

#: Hata kodu → HTTP durumu ve varsayılan güvenli mesaj (dokümantasyon ve testlerde tek kaynak).
ERROR_CATALOG: dict[str, tuple[int, str]] = {
    "validation_error": (400, "Gönderilen veriler doğrulanamadı."),
    "parse_error": (400, "İstek gövdesi geçerli bir JSON değil."),
    "bad_request": (400, "İstek geçersiz."),
    "not_authenticated": (401, "Giriş bilgileri verilmedi."),
    "authentication_failed": (401, "Kimlik doğrulama başarısız."),
    "permission_denied": (403, "Bu işlem için yetkiniz yok."),
    "not_found": (404, "Kayıt bulunamadı."),
    "method_not_allowed": (405, "Bu HTTP yöntemi desteklenmiyor."),
    "conflict": (409, "İstek mevcut kaynak durumuyla çakışıyor."),
    "active_run_exists": (409, "Bu proje için zaten aktif (sonlanmamış) bir analiz var."),
    # H7-02 / #53: test yürütme başlatma.
    "execution_not_allowed": (409, "Yalnızca üretimi tamamlanmış (GENERATED) analiz yürütülebilir."),
    "no_executable_tests": (409, "Yürütmeye uygun (doğrulanmış) üretilmiş test yok."),
    "report_not_ready": (409, "Rapor yalnızca üretimi tamamlanmış ya da sonuçlanmış analiz için hazırlanabilir."),
    "report_limit_reached": (409, "Bu analiz için saklanabilecek rapor sayısına ulaşıldı."),
    "report_too_large": (413, "Rapor izin verilen dosya boyutunu aşıyor."),
    "sandbox_unavailable": (503, "Test yürütme sandbox'ı (Docker) bu ortamda kullanılamıyor."),
    "payload_too_large": (413, "İstek gövdesi izin verilen boyutu aşıyor."),
    "unsupported_media_type": (415, "İstek içerik türü desteklenmiyor."),
    "throttled": (429, "Kısa sürede çok fazla istek gönderildi."),
    "internal_error": (500, "Beklenmeyen bir sunucu hatası oluştu."),
    "service_unavailable": (503, "Servis şu anda kullanılamıyor."),
    "queue_unavailable": (503, "Test üretimi görevi kuyruğa alınamadı; lütfen daha sonra tekrar deneyin."),
    "llm_provider_unavailable": (503, "Seçilen LLM sağlayıcısı sunucuda yapılandırılmamış."),
}

_STATUS_DEFAULT_CODE = {
    400: "bad_request", 401: "not_authenticated", 403: "permission_denied", 404: "not_found",
    405: "method_not_allowed", 409: "conflict", 413: "payload_too_large", 415: "unsupported_media_type",
    429: "throttled", 500: "internal_error", 503: "service_unavailable",
}
# DRF istisna sınıfı → standart kod (istisnanın kendi kodu yerine okunur adlar)
_EXCEPTION_CODE = (
    (exceptions.ValidationError, "validation_error"),
    (exceptions.ParseError, "parse_error"),
    (exceptions.NotAuthenticated, "not_authenticated"),
    (exceptions.AuthenticationFailed, "authentication_failed"),
    (exceptions.PermissionDenied, "permission_denied"),
    (exceptions.NotFound, "not_found"),
    (exceptions.MethodNotAllowed, "method_not_allowed"),
    (exceptions.UnsupportedMediaType, "unsupported_media_type"),
    (exceptions.Throttled, "throttled"),
)


class ApiError(exceptions.APIException):
    """Kodu ve durumu katalogdan gelen kontrollü API hatası (ör. ``ApiError("active_run_exists")``)."""

    def __init__(self, code: str, detail: str | None = None, *, extra: dict | None = None):
        status_code, default = ERROR_CATALOG[code]
        self.status_code = status_code
        self.error_code = code
        self.extra = extra or {}
        super().__init__(detail or default, code)


# ---------------------------------------------------------------------------- istek kimliği

def current_request_id() -> str | None:
    return _request_id.get()


def _new_request_id(request) -> str:
    incoming = request.META.get("HTTP_X_REQUEST_ID", "")
    return incoming if _REQUEST_ID_RE.match(incoming or "") else uuid.uuid4().hex


def _is_api(request) -> bool:
    return request.path.startswith("/api/")


# ---------------------------------------------------------------------------- standart gövde

def standardize_error_body(data, status_code: int, code: str | None = None, *, request_id: str | None = None):
    """Hata gövdesini standart biçime getirir (mevcut alanları koruyarak). Saf fonksiyondur."""
    if isinstance(data, list):
        data = {"non_field_errors": data}
    elif isinstance(data, str):
        data = {"detail": data}
    elif not isinstance(data, dict):
        data = {}
    body = dict(data)

    field_errors = {k: v for k, v in body.items() if k not in RESERVED_KEYS}
    existing_code = body.get("code") if isinstance(body.get("code"), str) else None
    if existing_code:
        final_code = existing_code
    elif code:
        final_code = code
    elif status_code == 400 and field_errors and "detail" not in body:
        final_code = "validation_error"
    else:
        final_code = _STATUS_DEFAULT_CODE.get(status_code, "internal_error" if status_code >= 500 else "bad_request")
    body["code"] = final_code

    if not isinstance(body.get("detail"), str):
        default = ERROR_CATALOG.get(final_code, (status_code, ""))[1]
        body["detail"] = default or ERROR_CATALOG[_STATUS_DEFAULT_CODE.get(status_code, "bad_request")][1]
    if status_code == 400 and field_errors and "detail" not in data:
        body["errors"] = field_errors
    if status_code >= 500 and request_id:
        body["request_id"] = request_id
    return redact_data(body)


def _exception_code(exc) -> str | None:
    if isinstance(exc, ApiError):
        return exc.error_code
    for cls, code in _EXCEPTION_CODE:
        if isinstance(exc, cls):
            return code
    return None


def _is_backing_service_outage(exc) -> bool:
    """Redis (önbellek/aracı) bağlantı veya zaman aşımı hatası mı? redis kurulu değilse her zaman False."""
    try:
        from redis.exceptions import ConnectionError as RedisConnectionError
        from redis.exceptions import TimeoutError as RedisTimeoutError
    except ImportError:  # pragma: no cover
        return False
    return isinstance(exc, (RedisConnectionError, RedisTimeoutError))


def api_exception_handler(exc, context):
    """DRF ``EXCEPTION_HANDLER``: DRF hatalarını standartlaştırır, beklenmeyen hataları 500 JSON'a çevirir."""
    request = context.get("request")
    if isinstance(exc, RequestDataTooBig):
        exc = ApiError("payload_too_large")
    elif _is_backing_service_outage(exc):
        # Paylaşılan önbellek/aracı (Redis) erişilemiyor: ör. hız sınırı geçmişi okunamadı. İstek reddedilir
        # (hız sınırı atlanmaz); istemci 500 yerine geçici kullanılamazlık (503) alır. Ayrıntı yalnızca logda.
        logger.warning("Arka servis kullanılamıyor (%s %s): %s", getattr(request, "method", "?"),
                       getattr(request, "path", "?"), type(exc).__name__)
        exc = ApiError("service_unavailable")
    response = drf_exception_handler(exc, context)
    request_id = current_request_id()

    if response is None:
        if isinstance(exc, (Http404, DjangoPermissionDenied)):  # pragma: no cover — DRF bunları zaten çevirir
            return None
        # Beklenmeyen hata: ayrıntı yalnızca sunucu loguna (maskelenmiş) yazılır.
        logger.error("Beklenmeyen API hatası (%s %s): %s", getattr(request, "method", "?"),
                     getattr(request, "path", "?"), type(exc).__name__, exc_info=exc)
        set_rollback()
        body = standardize_error_body({}, 500, "internal_error", request_id=request_id)
        return Response(body, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    code = _exception_code(exc)
    data = response.data
    if isinstance(exc, exceptions.ParseError):
        data = {"detail": ERROR_CATALOG["parse_error"][1]}  # ayrıştırıcı ayrıntısı (satır/sütun) döndürülmez
    if isinstance(exc, exceptions.Throttled) and isinstance(data, dict) and exc.wait is not None:
        data = {**data, "retry_after_seconds": int(exc.wait)}
    if isinstance(exc, ApiError) and exc.extra:
        data = {**(data if isinstance(data, dict) else {"detail": data}), **exc.extra}
    response.data = standardize_error_body(data, response.status_code, code, request_id=request_id)
    if response.status_code >= 500:
        logger.warning("API %s yanıtı: %s (%s)", response.status_code, code, type(exc).__name__)
    return response


# ---------------------------------------------------------------------------- middleware

def _log_request(request, status_code: int, started: float) -> None:
    """H8-04 / #61: API isteği erişim olayı (``http.request``). Sorgu dizesi, başlıklar ve gövde yazılmaz; sağlık
    denetimleri (her 10 sn) yalnızca DEBUG seviyesinde yazılır. 5xx ERROR, 4xx WARNING, diğerleri INFO."""
    from ..observability import log_event
    path = request.path
    if status_code >= 500:
        level = logging.ERROR
    elif status_code >= 400:
        level = logging.WARNING
    else:
        level = logging.DEBUG if path.startswith("/api/health/") else logging.INFO
    user = getattr(request, "user", None)
    log_event(access_logger, level, "http.request", f"{request.method} {path} {status_code}",
              method=request.method, path=path, status=status_code,
              duration_ms=int((time.monotonic() - started) * 1000),
              user_id=getattr(user, "pk", None) if getattr(user, "is_authenticated", False) else None)


class StandardErrorMiddleware:
    """``/api/`` istekleri için istek kimliği atar ve view'ların doğrudan döndürdüğü hata yanıtlarını da
    (exception handler'dan geçmeyenler) standart biçime getirir."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not _is_api(request):
            return self.get_response(request)
        rid = _new_request_id(request)
        request.request_id = rid
        token = _request_id.set(rid)
        started = time.monotonic()
        try:
            response = self.get_response(request)
            response[REQUEST_ID_HEADER] = rid
            if response.status_code >= 400 and "json" in response.get("Content-Type", ""):
                self._standardize(response, rid)
            _log_request(request, response.status_code, started)
        finally:
            _request_id.reset(token)
        return response

    @staticmethod
    def _standardize(response, rid: str) -> None:
        data = getattr(response, "data", None)
        if data is None:
            try:
                data = json.loads(response.content or b"{}")
            except ValueError:
                return
        body = standardize_error_body(data, response.status_code, request_id=rid)
        if body == data:
            return
        if hasattr(response, "data"):
            response.data = body
        response.content = json.dumps(body, ensure_ascii=False).encode("utf-8")
        if response.has_header("Content-Length"):
            response["Content-Length"] = str(len(response.content))


# ---------------------------------------------------------------------------- Django seviyesindeki 404/500

def json_not_found(request, exception=None):
    """``handler404``: ``/api/`` altında eşleşmeyen yollar için JSON; diğer yollarda Django varsayılanı."""
    if _is_api(request):
        return JsonResponse(standardize_error_body({}, 404, "not_found"), status=404,
                            json_dumps_params={"ensure_ascii": False})
    from django.views.defaults import page_not_found
    return page_not_found(request, exception)


def json_server_error(request):
    """``handler500``: DRF dışı beklenmeyen hatalarda ``/api/`` için JSON (yığın izi olmadan)."""
    if _is_api(request):
        body = standardize_error_body({}, 500, "internal_error", request_id=getattr(request, "request_id", None))
        return JsonResponse(body, status=500, json_dumps_params={"ensure_ascii": False})
    from django.views.defaults import server_error
    return server_error(request)


def safe_detail(text: str) -> str:
    """Kullanıcıya dönecek serbest metni maskeler (yardımcı)."""
    return redact(text)

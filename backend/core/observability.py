"""Yapılandırılmış uygulama logları ve kayıt ilişkilendirme — H8-04 / Issue #61.

Backend (gunicorn/Django), Celery worker, AI üretim servisi ve sandbox yürütmesi aynı log biçimini kullanır.
Her kayıtta şu alanlar bulunur (yoksa ``null``):

* ``ts`` (UTC, ISO-8601, milisaniye), ``level``, ``service`` (``SERVICE_NAME``: backend, worker, migrate…),
  ``logger``, ``event`` (olay türü; ör. ``analysis.status_changed``), ``message``,
* ``request_id`` (API isteği; ``X-Request-ID``), ``analysis_run_id`` ve ``task_id`` (Celery görevi),
* ``fields`` (olaya özgü güvenli alanlar) ve varsa ``exc`` (maskelenmiş yığın izi).

İlişkilendirme kimlikleri ``contextvars`` ile taşınır: API isteğinde ``request_id`` (``StandardErrorMiddleware``),
Celery görevinde ``task_id`` + ``analysis_run_id`` (görev sinyalleri, bkz. ``core.apps``). Kayıtlar Docker'ın
stdout/stderr akışına gider; maskeleme ``core.security.logging.RedactingFilter`` ile yapılır (``fields`` dahil).

Bu modül Django ayarları yüklenmeden de içe aktarılabilir (gunicorn ``logconfig_dict`` biçimlendiriciyi kullanır).
"""
from __future__ import annotations

import contextvars
import json
import logging
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

LOG_FORMATS = ("json", "text")

_analysis_run_id: contextvars.ContextVar[int | None] = contextvars.ContextVar("analysis_run_id", default=None)
_task_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("task_id", default=None)


def service_name() -> str:
    return (os.environ.get("SERVICE_NAME") or "backend").strip() or "backend"


def current_analysis_run_id() -> int | None:
    return _analysis_run_id.get()


def current_task_id() -> str | None:
    return _task_id.get()


def bind(*, analysis_run_id: int | None = None, task_id: str | None = None) -> list:
    """Bağlam kimliklerini ayarlar; ``unbind`` ile geri alınacak belirteçleri döndürür."""
    tokens = []
    if analysis_run_id is not None:
        tokens.append((_analysis_run_id, _analysis_run_id.set(analysis_run_id)))
    if task_id is not None:
        tokens.append((_task_id, _task_id.set(task_id)))
    return tokens


def unbind(tokens: list) -> None:
    for var, token in reversed(tokens):
        try:
            var.reset(token)
        except ValueError:  # farklı bağlamda oluşturulmuş belirteç: değeri yine de temizle
            var.set(None)


@contextmanager
def log_context(*, analysis_run_id: int | None = None, task_id: str | None = None) -> Iterator[None]:
    tokens = bind(analysis_run_id=analysis_run_id, task_id=task_id)
    try:
        yield
    finally:
        unbind(tokens)


def log_event(logger: logging.Logger, level: int, event: str, message: str, *,
              analysis_run_id: int | None = None, exc_info: Any = None, **fields: Any) -> None:
    """Olay türü ve güvenli alanlarla yapılandırılmış log kaydı yazar.

    ``fields`` yalnızca teşhis için gereken güvenli değerleri taşımalıdır (kimlik, sayaç, kod, süre). İstem
    (prompt), kaynak kod, model çıktısı, ham sağlayıcı mesajı ve kimlik bilgisi buraya **konmaz**; yine de
    tüm alanlar yazılmadan önce maskelenir."""
    extra: dict[str, Any] = {"event": event, "fields": fields}
    if analysis_run_id is not None:
        extra["analysis_run_id"] = analysis_run_id
    logger.log(level, message, extra=extra, exc_info=exc_info)


class ContextFilter(logging.Filter):
    """Her kayda servis adı, olay türü ve ilişkilendirme kimliklerini ekler (açıkça verilenler korunur)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.service = service_name()
        if not getattr(record, "event", None):
            record.event = "log"
        if getattr(record, "analysis_run_id", None) is None:
            record.analysis_run_id = current_analysis_run_id()
        if getattr(record, "task_id", None) is None:
            record.task_id = current_task_id()
        if not isinstance(getattr(record, "fields", None), dict):
            record.fields = {}
        if not hasattr(record, "request_id"):
            record.request_id = None
        return True


def _norm(value: Any) -> Any:
    return None if value in (None, "", "-") else value


def _iso(created: float) -> str:
    return datetime.fromtimestamp(created, tz=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class JsonFormatter(logging.Formatter):
    """Satır başına bir JSON nesnesi (``docker compose logs`` + ``jq`` ile süzülebilir)."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": _iso(record.created),
            "level": record.levelname,
            "service": getattr(record, "service", None) or service_name(),
            "logger": record.name,
            "event": getattr(record, "event", None) or "log",
            "message": record.getMessage(),
            "request_id": _norm(getattr(record, "request_id", None)),
            "analysis_run_id": _norm(getattr(record, "analysis_run_id", None)),
            "task_id": _norm(getattr(record, "task_id", None)),
            "fields": getattr(record, "fields", None) or {},
        }
        exc = record.exc_text or (self.formatException(record.exc_info) if record.exc_info else None)
        if exc:
            payload["exc"] = exc
        return json.dumps(payload, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    """Geliştirme için okunur tek satır; JSON ile aynı alanları ``anahtar=değer`` olarak taşır."""

    def format(self, record: logging.LogRecord) -> str:
        head = (f"{_iso(record.created)} {record.levelname} {getattr(record, 'service', None) or service_name()} "
                f"{record.name} event={getattr(record, 'event', None) or 'log'} "
                f"req={_norm(getattr(record, 'request_id', None)) or '-'} "
                f"run={_norm(getattr(record, 'analysis_run_id', None)) or '-'} "
                f"task={_norm(getattr(record, 'task_id', None)) or '-'} {record.getMessage()}")
        fields = getattr(record, "fields", None) or {}
        if fields:
            head += " " + " ".join(f"{k}={json.dumps(v, ensure_ascii=False, default=str)}" for k, v in fields.items())
        exc = record.exc_text or (self.formatException(record.exc_info) if record.exc_info else None)
        return f"{head}\n{exc}" if exc else head


def build_logging_config(*, log_format: str, root_level: str, core_level: str,
                         extra_loggers: dict[str, str] | None = None) -> dict:
    """``LOGGING`` sözlüğü: tek konsol işleyicisi, maskeleme + bağlam filtreleri, seçilen biçim.

    Akış stderr'dir (Python/Django/gunicorn geleneği; Docker iki akışı da toplar, Celery'nin "ready." satırını
    bekleyen araçlar onu stderr'de arar)."""
    formatter = "json" if log_format == "json" else "text"
    loggers = {"core": {"level": core_level, "propagate": True}}
    for name, level in (extra_loggers or {}).items():
        loggers[name] = {"level": level, "propagate": True}
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "redact": {"()": "core.security.logging.RedactingFilter"},
            "context": {"()": "core.observability.ContextFilter"},
        },
        "formatters": {
            "json": {"()": "core.observability.JsonFormatter"},
            "text": {"()": "core.observability.TextFormatter"},
        },
        "handlers": {
            "console": {"class": "logging.StreamHandler", "stream": "ext://sys.stderr",
                        "filters": ["redact", "context"], "formatter": formatter},
        },
        "root": {"handlers": ["console"], "level": root_level},
        "loggers": loggers,
    }

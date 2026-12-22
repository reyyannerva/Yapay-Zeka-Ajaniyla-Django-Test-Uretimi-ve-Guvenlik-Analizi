"""Sinyal tabanlı uygulama olay logları — H8-04 / Issue #61.

Merkezi kancalar (iş akışı kodunu dağınık log çağrılarıyla doldurmadan):

* **Celery görevleri:** başlatma / tamamlanma / başarısızlık / yeniden deneme. Görev süresince ``task_id`` ve
  ``analysis_run_id`` log bağlamına bağlanır; böylece görevin içindeki her kayıt (AI üretimi, sandbox, güvenlik
  analizi) aynı kimliklerle ilişkilendirilir.
* **AnalysisRun durum geçişleri:** her kaydetmede önceki ve yeni durum karşılaştırılır (``analysis.created``,
  ``analysis.status_changed``). FAILED geçişi ``error_code`` ile WARNING seviyesindedir.
* **Kimlik doğrulama:** başarılı giriş, başarısız giriş, hesap kilitleme. Kullanıcı adı yazılmaz (parola yanlışlıkla
  kullanıcı adı alanına girilebilir); yalnızca kısa, tuzlu bir özet (``username_hash``) ve istemci IP'si yazılır.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import time

from django.conf import settings

from .observability import bind, log_event, unbind

logger = logging.getLogger("core.events")

_TASK_STATE: dict[str, tuple[list, float]] = {}


# ------------------------------------------------------------------------------------------------ yardımcılar

def username_hash(username: str | None) -> str | None:
    """Kullanıcı adının ``SECRET_KEY`` ile HMAC özeti (12 karakter): aynı hesabın denemeleri ilişkilendirilir,
    kullanıcı adı (veya yanlışlıkla yazılmış parola) loga düşmez."""
    if not username:
        return None
    key = (getattr(settings, "SECRET_KEY", "") or "testkalkan").encode()
    return hmac.new(key, str(username).strip().lower().encode(), hashlib.sha256).hexdigest()[:12]


def _client_ip(request) -> str | None:
    if request is None:
        return None
    try:
        from .auth.client_ip import client_ip
        return client_ip(request)
    except Exception:  # noqa: BLE001 — IP çözülemezse olay yine yazılır
        return getattr(request, "META", {}).get("REMOTE_ADDR")


def _run_id_from(args, kwargs) -> int | None:
    value = kwargs.get("analysis_run_id", kwargs.get("run_id")) if kwargs else None
    if value is None and args:
        value = args[0]
    return value if isinstance(value, int) and not isinstance(value, bool) else None


# ------------------------------------------------------------------------------------------------ Celery

def _task_prerun(sender=None, task_id=None, task=None, args=None, kwargs=None, **_):
    run_id = _run_id_from(args or (), kwargs or {})
    tokens = bind(analysis_run_id=run_id, task_id=task_id)
    _TASK_STATE[task_id] = (tokens, time.monotonic())
    log_event(logger, logging.INFO, "celery.task.started", "Celery görevi başladı.",
              task=getattr(task, "name", None), attempt=_attempt_from(args or (), kwargs or {}))


def _attempt_from(args, kwargs) -> int | None:
    value = (kwargs or {}).get("attempt")
    if value is None and len(args) > 1:
        value = args[1]
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _task_postrun(sender=None, task_id=None, task=None, retval=None, state=None, **_):
    tokens, started = _TASK_STATE.pop(task_id, ([], None))
    try:
        if state == "SUCCESS":
            result = retval if isinstance(retval, dict) else {}
            log_event(logger, logging.INFO, "celery.task.completed", "Celery görevi tamamlandı.",
                      task=getattr(task, "name", None), state=state,
                      duration_ms=int((time.monotonic() - started) * 1000) if started else None,
                      result_status=result.get("status"), error_code=result.get("error_code"),
                      skipped=bool(result.get("skipped")))
    finally:
        unbind(tokens)


def _task_failure(sender=None, task_id=None, exception=None, **_):
    entry = _TASK_STATE.get(task_id)
    log_event(logger, logging.ERROR, "celery.task.failed", "Celery görevi başarısız oldu.",
              task=getattr(sender, "name", None), exception_type=type(exception).__name__ if exception else None,
              duration_ms=int((time.monotonic() - entry[1]) * 1000) if entry else None)


def _task_retry(sender=None, request=None, reason=None, **_):
    log_event(logger, logging.WARNING, "celery.task.retry", "Celery görevi yeniden denenecek.",
              task=getattr(sender, "name", None), reason_type=type(reason).__name__ if reason else None)


# ------------------------------------------------------------------------------------------------ AnalysisRun

def _run_post_init(sender, instance, **_):
    # Ertelenmiş (``.only()``) alanı okumak ek sorgu açar: yalnızca yüklenmiş değer kullanılır.
    instance._tk_logged_status = instance.__dict__.get("status") if instance.pk else None


def _run_post_save(sender, instance, created, **kwargs):
    update_fields = kwargs.get("update_fields")
    previous = getattr(instance, "_tk_logged_status", None)
    if created:
        log_event(logger, logging.INFO, "analysis.created", "Analiz oluşturuldu.", analysis_run_id=instance.pk,
                  status=instance.status, project_id=instance.project_id, method=instance.method,
                  llm_provider=instance.llm_provider or None, llm_model=instance.llm_model or None,
                  fallback_enabled=instance.fallback_enabled)
    elif instance.status != previous and (
            ("status" in update_fields) if update_fields is not None else previous is not None):
        failed = instance.status == "FAILED"
        log_event(logger, logging.WARNING if failed else logging.INFO, "analysis.status_changed",
                  "Analiz durumu değişti.", analysis_run_id=instance.pk, from_status=previous,
                  to_status=instance.status, error_code=instance.error_code if failed else None)
    instance._tk_logged_status = instance.status


# ------------------------------------------------------------------------------------------------ kimlik doğrulama

def _user_logged_in(sender, request=None, user=None, **_):
    log_event(logger, logging.INFO, "auth.login.succeeded", "Giriş başarılı.",
              user_id=getattr(user, "pk", None), client_ip=_client_ip(request))


def _user_login_failed(sender, credentials=None, request=None, **_):
    username = (credentials or {}).get("username")
    log_event(logger, logging.WARNING, "auth.login.failed", "Başarısız giriş denemesi.",
              username_hash=username_hash(username), client_ip=_client_ip(request))


def _user_locked_out(sender=None, request=None, username=None, ip_address=None, **_):
    log_event(logger, logging.WARNING, "auth.account.locked", "Hesap geçici olarak kilitlendi.",
              username_hash=username_hash(username), client_ip=ip_address or _client_ip(request),
              failure_limit=getattr(settings, "AXES_FAILURE_LIMIT", None))


def connect() -> None:
    from celery import signals as celery_signals
    from django.contrib.auth import signals as auth_signals
    from django.db.models.signals import post_init, post_save

    from .models import AnalysisRun

    celery_signals.task_prerun.connect(_task_prerun, weak=False, dispatch_uid="tk_log_task_prerun")
    celery_signals.task_postrun.connect(_task_postrun, weak=False, dispatch_uid="tk_log_task_postrun")
    celery_signals.task_failure.connect(_task_failure, weak=False, dispatch_uid="tk_log_task_failure")
    celery_signals.task_retry.connect(_task_retry, weak=False, dispatch_uid="tk_log_task_retry")
    post_init.connect(_run_post_init, sender=AnalysisRun, dispatch_uid="tk_log_run_init")
    post_save.connect(_run_post_save, sender=AnalysisRun, dispatch_uid="tk_log_run_save")
    auth_signals.user_logged_in.connect(_user_logged_in, dispatch_uid="tk_log_login")
    auth_signals.user_login_failed.connect(_user_login_failed, dispatch_uid="tk_log_login_failed")
    try:
        from axes.signals import user_locked_out
    except ImportError:  # pragma: no cover — axes INSTALLED_APPS'te
        return
    user_locked_out.connect(_user_locked_out, dispatch_uid="tk_log_locked_out")

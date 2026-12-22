"""Gunicorn yapılandırması — H8-01 / Issue #58. Değerler ortamdan ayarlanabilir; gizli bilgi içermez."""
import multiprocessing
import os


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


bind = f"0.0.0.0:{_int('GUNICORN_PORT', 8000)}"
# Varsayılan: 2 × CPU + 1, en fazla 4 (MVP yükü; ağır işler Celery worker'dadır).
workers = _int("GUNICORN_WORKERS", min(4, multiprocessing.cpu_count() * 2 + 1))
threads = _int("GUNICORN_THREADS", 1)
# Yükleme (≤ 50 MB ZIP) ve AST ön denetimi tek istekte yapılır; LLM üretimi asenkron olduğundan 60 sn yeterlidir.
timeout = _int("GUNICORN_TIMEOUT", 60)
graceful_timeout = _int("GUNICORN_GRACEFUL_TIMEOUT", 30)
keepalive = 5
# Bellek sızıntısına karşı işçileri periyodik yenile.
max_requests = _int("GUNICORN_MAX_REQUESTS", 1000)
max_requests_jitter = _int("GUNICORN_MAX_REQUESTS_JITTER", 100)
# Salt okunur kök dosya sisteminde işçi kalp atışı dosyaları bellekte tutulur.
worker_tmp_dir = "/dev/shm"
# Loglar stdout'a (docker logs). H8-04 / #61: API erişim kayıtları Django'da istek kimliğiyle ``http.request``
# olayı olarak yazılır; gunicorn erişim logu bu yüzden varsayılan olarak kapalıdır (GUNICORN_ACCESS_LOG=true açar;
# sorgu dizesi ve başlıklar yazılmaz). Gunicorn'un kendi kayıtları da uygulamayla aynı biçimdedir (LOG_FORMAT).
accesslog = "-" if os.environ.get("GUNICORN_ACCESS_LOG", "false").strip().lower() in ("1", "true", "yes", "on") else None
errorlog = "-"
loglevel = os.environ.get("GUNICORN_LOG_LEVEL", "info")
access_log_format = '%(h)s "%(m)s %(U)s %(H)s" %(s)s %(b)s %(D)sus'
_log_format = "text" if os.environ.get("LOG_FORMAT", "json").strip().lower() == "text" else "json"
logconfig_dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"context": {"()": "core.observability.ContextFilter"}},
    "formatters": {"json": {"()": "core.observability.JsonFormatter"},
                   "text": {"()": "core.observability.TextFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout",
                             "filters": ["context"], "formatter": _log_format}},
    "root": {"level": "WARNING", "handlers": ["console"]},
    "loggers": {
        "gunicorn.error": {"level": loglevel.upper(), "handlers": ["console"], "propagate": False},
        # logconfig_dict tanımlıyken gunicorn erişim kayıtlarını accesslog=None olsa da üretir; kapalıyken susturulur.
        "gunicorn.access": {"level": "INFO" if accesslog else "CRITICAL", "handlers": ["console"] if accesslog else [],
                            "propagate": False},
    },
}
# X-Forwarded-* yalnızca güvenilen ters vekil adreslerinden kabul edilir (H8-02 frontend/nginx ayarlar).
forwarded_allow_ips = os.environ.get("GUNICORN_FORWARDED_ALLOW_IPS", "127.0.0.1")
# İstek satırı/başlık sınırları (gunicorn varsayılanları; açıkça belgelenir).
limit_request_line = 4094
limit_request_fields = 100


def on_starting(server):
    """İşçiler açılmadan önce Django sistem kontrolleri (PDQ-AUTH): ör. üretimde paylaşılan önbellek yoksa
    (core.E001) sunucu hiç başlamaz; sessiz ve tutarsız bir yapılandırmayla trafik kabul edilmez."""
    import io
    import logging

    import django
    from django.core.management import call_command

    django.setup()
    out = io.StringIO()
    call_command("check", stdout=out)  # hata varsa SystemCheckError yükselir ve sunucu başlamaz
    logging.getLogger("gunicorn.error").info("Django sistem kontrolleri: %s", out.getvalue().strip())

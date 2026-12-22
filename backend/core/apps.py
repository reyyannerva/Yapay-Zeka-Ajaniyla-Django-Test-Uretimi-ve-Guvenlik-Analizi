from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "Analiz çekirdeği"

    def ready(self):
        # H4-05: drf-spectacular görünüm uzantılarını kaydet (yalnızca şema üretimini etkiler).
        from .api import schema  # noqa: F401
        # PDQ-REPORT: rapor kaydı silinince dosyası da silinir.
        from .reporting import signals  # noqa: F401
        from . import checks  # noqa: F401  (sistem kontrolleri kaydı)
        # H8-04 / #61: Celery görevi, AnalysisRun durum geçişi ve kimlik doğrulama olay logları.
        from .log_signals import connect
        connect()

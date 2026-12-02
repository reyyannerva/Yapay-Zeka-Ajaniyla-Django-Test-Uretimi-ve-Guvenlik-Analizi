"""Django başlarken Celery uygulamasını yükler — H6-01 / Issue #45."""
from .celery import app as celery_app

__all__ = ["celery_app"]

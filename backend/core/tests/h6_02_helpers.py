"""H6-02 / Issue #46 test yardımcıları: görev çağrısı casusu, iki kullanıcı ve sentetik gizli değerler (canary).

Gerçek gizli değer kullanılmaz; canary'ler yanıt ve loglarda geçmediğini doğrulamak içindir.
"""
from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from core.models import AnalysisRun

LIST = "/api/analysis-runs/"
REQS = "/api/reference-requirements/"
ALLOWED_GROQ = "openai/gpt-oss-120b"

# Sentetik "gizli değerler" — biçimleri gerçek anahtarlara benzer, değerleri uydurmadır.
CANARY_GROQ = "gsk_CANARYcanary0123456789abcdefXYZ"
CANARY_GEMINI = "AIzaCANARY0123456789abcdefghijklmnop"
CANARY_JWT = "eyJhbGciOiJIUzI1NiJ9.eyJjYW5hcnkiOiJ5ZXMifQ.c2lnbmF0dXJlLWNhbmFyeQ"
CANARY_PASSWORD = "Canary-Parola-9876"
CANARY_DB_URL = "postgres://dbuser:CanaryDbSecret42@db.internal:5432/app"
CANARY_PATH = "/home/deploy/secret/app/settings.py"
ALL_CANARIES = (CANARY_GROQ, CANARY_GEMINI, CANARY_JWT, CANARY_PASSWORD, "CanaryDbSecret42")


class DelaySpy:
    """``run_test_generation.delay`` yerine geçer; çağrıları kaydeder, isteğe bağlı hata fırlatır."""

    def __init__(self, raises: BaseException | None = None, task_id: str | None = "task-spy-1"):
        self.calls: list[int] = []
        self.raises = raises
        self.task_id = task_id

    def __call__(self, run_id, **kwargs):
        self.calls.append(run_id)
        if self.raises is not None:
            raise self.raises
        return type("Result", (), {"id": f"{self.task_id}-{run_id}" if self.task_id else None})()


@pytest.fixture
def delay_spy(monkeypatch):
    from core import tasks

    spy = DelaySpy()
    monkeypatch.setattr(tasks.run_test_generation, "delay", spy)
    return spy


def make_user(name: str):
    return get_user_model().objects.create_user(username=name, password="Gizli-Parola-123",
                                                email=f"{name}@example.test")


def client_for(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def run_count() -> int:
    return AnalysisRun.objects.count()


def body_text(resp) -> str:
    return resp.content.decode("utf-8", "replace")


def assert_no_canary(text: str) -> None:
    for canary in ALL_CANARIES:
        assert canary not in text, f"gizli değer sızdı: {canary[:12]}…"


def access_rule(project_id: int, code: str, *, endpoint="/api/orders/", method="GET",
                statuses=None, **extra) -> dict:
    return {"project": project_id, "requirement_code": code, "category": "ACCESS_RULE",
            "title": f"{method} {endpoint}", "expected_result": "beklenen davranış",
            "specification": {"schema_version": 1, "endpoint": endpoint, "method": method,
                              "expected_status_by_role": statuses or {"anonymous": 401, "user": 200}}, **extra}

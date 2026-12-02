"""Ortak test yardımcıları — H4-01 / Issue #33. Testler geçici PostgreSQL test veritabanında çalışır."""
import hashlib
from datetime import timedelta
from itertools import count

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.models import AnalysisRun, Endpoint, GeneratedTest, Project, ReferenceRequirement, TestExecution

_seq = count(1)
T0 = timezone.now().replace(microsecond=0)


#: H6-07 / #76: testlerde izinli dizin kökü; varsayılan proje gerçek kontrollü DRF fixture'ıdır (sample_app),
#: böylece görev testleri ANALYZING aşamasında gerçek statik AST analizinden geçer.
SOURCE_ROOT = __import__("pathlib").Path(__file__).resolve().parents[3] / "benchmarks" / "drf_fixtures"


@pytest.fixture(autouse=True)
def _ast_source_root(settings):
    settings.PROJECT_SOURCE_DIRECTORY_ROOT = str(SOURCE_ROOT)
    settings.GENERATION_INPUT_SOURCE = "ast"


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    """H6-02 / #46: istek sınırı sayaçları (locmem önbellek) testler arasında taşınmasın. transaction=True
    testleri dizileri sıfırladığından kullanıcı kimlikleri yeniden kullanılabilir; temizlenmezse ilgisiz bir
    test 429 alabilir."""
    from django.core.cache import cache
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _stub_generation_enqueue(request, monkeypatch):
    """H6-01/#45: AnalysisRun create artık test üretimini Celery'ye gönderir (``.delay``). Testlerde
    broker (Redis) yoktur; varsayılan olarak ``.delay`` no-op yapılır — create, #45 öncesindeki gibi
    QUEUED döner ve senkron üretim/ağ tetiklenmez. Gerçek kuyruğa alma/eager davranışı isteyen testler
    ``@pytest.mark.real_enqueue`` ile muaftır (ör. uçtan uca eager endpoint testi). Üretim/kalıcılık
    doğrudan görevle (``.apply()``) ``test_generation_task.py``'de doğrulanır."""
    if request.node.get_closest_marker("real_enqueue"):
        return
    try:
        from core import tasks
    except Exception:  # Django hazır değilse (çok nadir) sessiz geç
        return
    monkeypatch.setattr(tasks.run_test_generation, "delay", lambda *a, **k: None)


def sha(text: str = "x") -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def at(seconds: int):
    """Sabit başlangıca göre zaman damgası (duvar saatine bağımlı olmayan testler)."""
    return T0 + timedelta(seconds=seconds)


def assert_integrity(callable_, constraint: str | None = None):
    """Veritabanının işlemi reddettiğini doğrular; full_clean() kullanılmaz (kısıt veritabanındadır)."""
    with pytest.raises(IntegrityError) as exc:
        with transaction.atomic():
            callable_()
    if constraint:
        assert constraint in str(exc.value), str(exc.value)


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(username=f"u{next(_seq)}", password="Gizli-Parola-123")


@pytest.fixture
def project(user):
    return make_project(user)


def make_project(user, **kw):
    data = dict(owner=user, name=f"proje-{next(_seq)}", source_type=Project.SourceType.ALLOWED_DIRECTORY,
                source_directory="sample_app")
    data.update(kw)
    return Project.objects.create(**data)


@pytest.fixture
def run(project):
    return make_run(project)


def make_run(project, **kw):
    data = dict(project=project, method=AnalysisRun.Method.RULE_BASED)
    data.update(kw)
    return AnalysisRun.objects.create(**data)


def make_requirement(project, **kw):
    data = dict(project=project, requirement_code=f"ACC-{next(_seq)}", category="ACCESS_RULE",
                title="Sipariş silme", expected_result="anonim 401, staff 204",
                specification={"schema_version": 1, "endpoint": "/api/orders/<int:pk>/", "method": "DELETE",
                               "expected_status_by_role": {"anonymous": 401, "staff": 204}})
    data.update(kw)
    return ReferenceRequirement.objects.create(**data)


def make_endpoint(run, **kw):
    data = dict(analysis_run=run, path=f"/api/items/{next(_seq)}/", http_method="GET", view_name="items.views.Item")
    data.update(kw)
    return Endpoint.objects.create(**data)


def make_test(run, **kw):
    n = next(_seq)
    data = dict(analysis_run=run, test_module=f"test_mod_{n}.py", test_name=f"test_case_{n}",
                generation_method=GenerationMethod.RULE_BASED, source_code="def test_x():\n    assert True\n",
                code_sha256=sha(str(n)))
    data.update(kw)
    return GeneratedTest.objects.create(**data)


GenerationMethod = GeneratedTest.GenerationMethod


def make_execution(test, **kw):
    data = dict(generated_test=test, attempt_number=1)
    data.update(kw)
    return TestExecution.objects.create(**data)

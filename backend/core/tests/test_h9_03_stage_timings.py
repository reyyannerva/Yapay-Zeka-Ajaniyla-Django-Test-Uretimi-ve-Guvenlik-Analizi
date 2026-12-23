"""H9-03 / #66 — analiz hattı aşama sürelerinin kaydı (performans ölçümü için küçük enstrümantasyon).

Süreler monotonik saatle ölçülür ve ``processing_metadata`` içine milisaniye olarak yazılır:
``timings`` (AST, statik tarama, üretim, LLM, doğrulama, kayıt) ve ``execution`` (sandbox hazırlığı, yürütme,
güvenlik analizi). Ürün davranışı değişmez; testler alanların gerçekten ölçüldüğünü ve tutarlı olduğunu denetler.
"""
from __future__ import annotations

import time

import pytest

from core import tasks
from core.generation import service
from core.generation.contracts import GenerationMethod
from core.generation.providers import LLMCompletion

from .conftest import make_run
from .h7_02_helpers import FakeExecutor, generated_run, nodeid, sandbox_on, script

GENERATION_KEYS = {"ast_ms", "static_scan_ms", "generation_ms", "llm_ms", "validation_ms", "persist_ms"}


@pytest.mark.django_db
def test_rule_based_run_records_every_generation_stage(project, settings):
    settings.SANDBOX = {**settings.SANDBOX, "ENABLED": False}
    run = make_run(project)
    tasks.run_test_generation.apply(args=[run.id]).get()
    run.refresh_from_db()
    assert run.status == "GENERATED"
    t = run.processing_metadata["timings"]
    assert set(t) == GENERATION_KEYS
    assert all(isinstance(v, int) and v >= 0 for v in t.values()), t
    assert t["llm_ms"] == 0  # kural tabanlı yöntemde model çağrısı yoktur
    assert t["validation_ms"] <= t["generation_ms"]


class _SlowClient:
    """Sabit gecikme bildiren sahte LLM istemcisi (mock; gerçek çağrı değildir)."""

    model = "groq/fake-model"

    def complete(self, system, user):
        return LLMCompletion(text="```python\nimport pytest\n\ndef test_x():\n    assert True\n```",
                             provider="GROQ", model=self.model, prompt_tokens=1, completion_tokens=1, latency_ms=7)


def test_llm_and_validation_durations_are_measured_not_estimated(monkeypatch):
    monkeypatch.setattr(service, "build_client", lambda provider, model=None: _SlowClient())
    real_validate = service._validate

    def slow_validate(a, reference_filtering=True):
        time.sleep(0.1)
        return real_validate(a, reference_filtering)
    monkeypatch.setattr(service, "_validate", slow_validate)

    started = time.monotonic()
    result = service.generate_tests(method=GenerationMethod.HYBRID, provider="GROQ", model="x", limit=2)
    timings = tasks._generation_timings(result, started, {})
    validations = len(result.artifacts) + sum(1 for a in result.artifacts if getattr(a, "hybrid_replaced", None))
    assert timings["llm_ms"] == 7 * len(result.llm_calls) and result.llm_calls
    # Her doğrulama 100 ms uyur; saat çözünürlüğü payı (Windows ~16 ms) için alt sınır %80.
    assert timings["validation_ms"] >= 80 * validations
    assert timings["generation_ms"] >= timings["validation_ms"]


@pytest.mark.django_db
def test_execution_records_sandbox_prepare_and_security_durations(project, settings, tmp_path):
    from core.sandbox import config
    from core.sandbox.runner import SandboxRunner
    from core.test_execution import execute_run, prepare_execution
    sandbox_on(settings)
    settings.SANDBOX = {**settings.SANDBOX, "WORK_ROOT": str(tmp_path / "work")}
    run, tests = generated_run(project, n_tests=2)
    executor = FakeExecutor(script({nodeid(t): {"status": "PASS"} for t in tests}),
                            inspect={"HostConfig": {"NetworkMode": "none"}, "State": {}})
    _, attempt = prepare_execution(run.pk, sandbox_enabled=True)
    out = execute_run(run.pk, attempt, runner=SandboxRunner(config.SandboxSettings.from_settings(), executor))
    assert out["status"] == "COMPLETED"
    run.refresh_from_db()
    ex = run.processing_metadata["execution"]
    for key in ("prepare_ms", "wall_ms", "security_ms"):
        assert isinstance(ex[key], int) and ex[key] >= 0, (key, ex.get(key))

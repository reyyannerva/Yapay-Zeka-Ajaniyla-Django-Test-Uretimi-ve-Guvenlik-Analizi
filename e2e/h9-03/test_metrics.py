"""H9-03 metrik hesaplarının regresyon testleri (``python -m pytest e2e/h9-03/test_metrics.py``)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("h903_metrics", Path(__file__).with_name("metrics.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def test_percentile_is_nearest_rank_on_raw_samples():
    v = list(range(1, 101))  # 1..100
    assert m.percentile(v, 50) == 50 and m.percentile(v, 95) == 95 and m.percentile(v, 99) == 99
    assert m.percentile(v, 100) == 100 and m.percentile([7], 95) == 7 and m.percentile([], 95) is None
    assert m.percentile([10, 1, 5], 50) == 5  # sıralama içeride yapılır; dönen değer gözlenmiş örnektir
    with pytest.raises(ValueError):
        m.percentile(v, 0)


def test_pooled_p95_is_not_the_mean_of_rep_p95s():
    a, b = [10.0] * 95 + [100.0] * 5, [10.0] * 100
    pooled = m.percentile(a + b, 95)
    mean_of = (m.percentile(a, 95) + m.percentile(b, 95)) / 2
    assert pooled == 10.0 and mean_of == 10.0
    c = [10.0] * 90 + [200.0] * 10
    assert m.percentile(c + b, 95) == 10.0 and m.percentile(c, 95) == 200.0  # birleşik ≠ ortalama (105)


def test_classification_separates_expected_contract_responses_from_failures():
    assert m.classify(200) == "ok" and m.classify(201, expected_ok=(201,)) == "ok"
    assert m.classify(409, expected_ok=(201,), expected_other=(409,)) == "expected"
    assert m.classify(429, expected_other=(429,)) == "expected" and m.classify(429) == "unexpected_http"
    assert m.classify(502) == "http_5xx" and m.classify(0, error="timeout") == "timeout"
    assert m.classify(None, error="ConnectionResetError") == "connection_error"


def test_summary_rates_and_throughput_use_the_window():
    rows = ([{"latency_ms": 10.0, "outcome": "ok", "status": 200}] * 8
            + [{"latency_ms": 5.0, "outcome": "expected", "status": 429}]
            + [{"latency_ms": 30000.0, "outcome": "timeout", "status": 0}])
    s = m.summarize(rows, 5.0)
    assert s["requests"] == 10 and s["ok_2xx"] == 8 and s["http_429"] == 1 and s["timeouts"] == 1
    assert s["success_rate"] == 0.8 and s["contract_conformance_rate"] == 0.9 and s["unexpected_error_rate"] == 0.1
    assert s["throughput_rps"] == 2.0
    assert s["latency_ms"]["n"] == 9 and s["latency_ms"]["max"] == 10.0  # zaman aşımı gecikmeye karışmaz
    assert s["latency_ms"]["p99"] is None  # n < 100
    assert m.summarize([], 5.0)["success_rate"] is None


def test_rep_variability_and_series():
    reps = [{"latency_ms": {"p95": 10}}, {"latency_ms": {"p95": 14}}, {"latency_ms": {"p95": None}}]
    v = m.rep_variability(reps, ("latency_ms", "p95"))
    assert v["n"] == 2 and v["mean"] == 12.0 and v["sd"] == pytest.approx(2.828, abs=1e-3)
    assert m.series_stats([1, 2, 3, None])["max"] == 3 and m.series_stats([])["n"] == 0


def test_docker_stats_parsing():
    assert m.parse_size("12.5MiB") == int(12.5 * 1024 ** 2) and m.parse_size("1.5GB") == 1_500_000_000
    assert m.parse_size("0B") == 0 and m.parse_size("--") is None and m.parse_size("abc") is None
    assert m.parse_pct("123.45%") == 123.45 and m.parse_pct("--") is None


def test_max_concurrency_and_transitions():
    assert m.max_concurrency([(0, 10), (5, 15), (10, 20)]) == 2  # 10'da biten, 10'da başlayanla çakışmaz
    assert m.max_concurrency([]) == 0
    ok = [("QUEUED", "ANALYZING"), ("ANALYZING", "GENERATING"), ("GENERATING", "GENERATED"),
          ("GENERATED", "EXECUTING"), ("EXECUTING", "SCANNING"), ("SCANNING", "COMPLETED")]
    assert m.invalid_transitions(ok) == []
    assert m.invalid_transitions([("COMPLETED", "EXECUTING"), ("QUEUED", "COMPLETED")]) == [
        ("COMPLETED", "EXECUTING"), ("QUEUED", "COMPLETED")]

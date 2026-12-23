"""H9-03 / #66 — ham ölçümlerden metrik hesabı (yalnızca standart kütüphane; deterministik).

Kurallar (rapor §2 ile aynı):
* Yüzdelikler **en yakın sıra** (nearest-rank) yöntemiyle ham örneklemden alınır: sıralı ``n`` değerin
  ``ceil(p/100·n)``'inci elemanı. Ortalamadan tahmin edilmez; ara değer üretilmez (dönen değer gözlenmiş bir örnektir).
* Birden çok tekrarın birleşik yüzdeliği, tekrarların yüzdeliklerinin ortalaması DEĞİL, birleştirilmiş ham örneklemin
  yüzdeliğidir (``pooled``). Tekrarlar arası değişkenlik ayrıca (tekrar başına değerlerin ortalaması ve standart sapması)
  verilir.
* P99 yalnızca örneklem ≥ 100 ise raporlanır; aksi hâlde ``None`` (ölçülmedi değil, istatistiksel olarak anlamsız).
* Throughput = ölçüm penceresi içinde BAŞLAYAN ve tamamlanan istek sayısı / pencere süresi (s).
* Sonuç sınıfları: ``ok`` (beklenen 2xx), ``expected`` (sözleşmede beklenen 2xx-dışı yanıt: ör. 409, 429),
  ``unexpected_http`` (diğer 4xx), ``http_5xx``, ``timeout``, ``connection_error``. Başarı oranı yalnızca ``ok``;
  sözleşmeye uygunluk ``ok + expected``; beklenmeyen hata oranı = 1 − sözleşmeye uygunluk.
"""
from __future__ import annotations

import math
import statistics
from collections.abc import Iterable

OUTCOMES = ("ok", "expected", "unexpected_http", "http_5xx", "timeout", "connection_error")


def percentile(values: Iterable[float], p: float) -> float | None:
    s = sorted(values)
    if not s:
        return None
    if not 0 < p <= 100:
        raise ValueError("p (0, 100] aralığında olmalı")
    return s[max(1, math.ceil(p / 100 * len(s))) - 1]


def classify(status: int | None, *, expected_ok: Iterable[int] = (200,), expected_other: Iterable[int] = (),
             error: str | None = None) -> str:
    """Tek isteğin sonuç sınıfı. ``status`` None/0 ise ``error`` (timeout / connection_error) belirleyicidir."""
    if not status:
        return "timeout" if error == "timeout" else "connection_error"
    if status in tuple(expected_ok):
        return "ok"
    if status in tuple(expected_other):
        return "expected"
    if status >= 500:
        return "http_5xx"
    return "unexpected_http"


def summarize(rows: list[dict], window_s: float | None) -> dict:
    """``rows``: {latency_ms, outcome, status} sözlükleri (yalnızca ölçüm penceresindekiler)."""
    n = len(rows)
    lat = [r["latency_ms"] for r in rows if r["outcome"] in ("ok", "expected")]
    by = {k: sum(1 for r in rows if r["outcome"] == k) for k in OUTCOMES}
    conform = by["ok"] + by["expected"]
    out = {
        "requests": n,
        "ok_2xx": by["ok"],
        "expected_non_2xx": by["expected"],
        "failed": n - by["ok"],
        "unexpected": n - conform,
        "by_outcome": by,
        "http_429": sum(1 for r in rows if r.get("status") == 429),
        "http_5xx": by["http_5xx"],
        "timeouts": by["timeout"],
        "connection_errors": by["connection_error"],
        "success_rate": round(by["ok"] / n, 6) if n else None,
        "contract_conformance_rate": round(conform / n, 6) if n else None,
        "unexpected_error_rate": round((n - conform) / n, 6) if n else None,
        "timeout_rate": round(by["timeout"] / n, 6) if n else None,
        "throughput_rps": round(n / window_s, 3) if (window_s and n) else (0.0 if window_s else None),
        "window_s": window_s,
        "latency_ms": latency_stats(lat),
    }
    return out


def latency_stats(lat: list[float]) -> dict:
    """Gecikme istatistikleri (ms). Gecikme yalnızca sözleşmeye uygun yanıtlardan hesaplanır (hata gecikmeleri ayrı)."""
    if not lat:
        return {"n": 0, "mean": None, "p50": None, "p95": None, "p99": None, "min": None, "max": None}
    return {"n": len(lat), "mean": round(statistics.fmean(lat), 2), "p50": round(percentile(lat, 50), 2),
            "p95": round(percentile(lat, 95), 2),
            "p99": round(percentile(lat, 99), 2) if len(lat) >= 100 else None,
            "min": round(min(lat), 2), "max": round(max(lat), 2)}


def rep_variability(per_rep: list[dict], key_path: tuple[str, ...]) -> dict:
    """Tekrar başına değerlerin ortalaması/standart sapması (ör. ("latency_ms", "p95"))."""
    vals = []
    for d in per_rep:
        v = d
        for k in key_path:
            v = (v or {}).get(k)
        if isinstance(v, (int, float)):
            vals.append(float(v))
    if not vals:
        return {"n": 0, "mean": None, "sd": None, "values": []}
    return {"n": len(vals), "mean": round(statistics.fmean(vals), 3),
            "sd": round(statistics.stdev(vals), 3) if len(vals) > 1 else None, "values": [round(v, 3) for v in vals]}


def series_stats(values: list[float]) -> dict:
    """Kaynak veya süre serileri için ortalama/tepe/medyan/P95 (aynı yüzdelik kuralı)."""
    v = [x for x in values if isinstance(x, (int, float))]
    if not v:
        return {"n": 0, "mean": None, "p50": None, "p95": None, "max": None, "min": None}
    return {"n": len(v), "mean": round(statistics.fmean(v), 3), "p50": round(percentile(v, 50), 3),
            "p95": round(percentile(v, 95), 3), "max": round(max(v), 3), "min": round(min(v), 3)}


_UNITS = {"b": 1, "kb": 1000, "mb": 1000 ** 2, "gb": 1000 ** 3, "tb": 1000 ** 4,
          "kib": 1024, "mib": 1024 ** 2, "gib": 1024 ** 3, "tib": 1024 ** 4}


def parse_size(text: str) -> int | None:
    """``docker stats`` boyutu (``12.5MiB``, ``1.2GB``, ``0B``) → bayt. Tanınmazsa None."""
    t = (text or "").strip().lower().replace(" ", "")
    if not t or t in ("--", "n/a"):
        return None
    num = "".join(ch for ch in t if ch.isdigit() or ch == ".")
    unit = t[len(num):]
    if not num or unit not in _UNITS:
        return None
    return int(float(num) * _UNITS[unit])


def parse_pct(text: str) -> float | None:
    t = (text or "").strip().rstrip("%")
    try:
        return float(t)
    except ValueError:
        return None


def max_concurrency(intervals: list[tuple[float, float]]) -> int:
    """Aynı anda açık aralıkların en büyük sayısı (bitiş başlangıçtan önce işlenir)."""
    events = sorted([(s, 1) for s, _ in intervals] + [(e, -1) for _, e in intervals], key=lambda x: (x[0], x[1]))
    cur = best = 0
    for _, d in events:
        cur += d
        best = max(best, cur)
    return best


ALLOWED_TRANSITIONS = {
    ("QUEUED", "ANALYZING"), ("ANALYZING", "GENERATING"), ("GENERATING", "GENERATED"),
    ("GENERATED", "EXECUTING"), ("EXECUTING", "SCANNING"), ("SCANNING", "COMPLETED"),
    # Kontrollü hata yolları (core.tasks.mark_run_failed / core.test_execution._fail).
    ("QUEUED", "FAILED"), ("ANALYZING", "FAILED"), ("GENERATING", "FAILED"), ("EXECUTING", "FAILED"),
    ("SCANNING", "FAILED"),
    # Yürütme kuyruğa alınamazsa kayıt GENERATED'e döner (revert_unqueued).
    ("EXECUTING", "GENERATED"),
}


def invalid_transitions(seq: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return [t for t in seq if t not in ALLOWED_TRANSITIONS]

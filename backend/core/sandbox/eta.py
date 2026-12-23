"""Gerçek sürelerden kalan süre tahmini — H7-02 / Issue #53.

Tahmin yalnızca bu yürütmede **gözlenen** test sürelerinden üretilir. Yeterli örnek yoksa (``MIN_SAMPLES``)
veya kalan test yoksa ``None`` döner; uydurma ilerleme/süre gösterilmez."""
from __future__ import annotations

from statistics import median

MIN_SAMPLES = 3


def estimate_remaining_seconds(durations_ms: list[int], remaining: int, *, running_elapsed_ms: int = 0) -> int | None:
    if remaining <= 0:
        return 0
    samples = [d for d in durations_ms if isinstance(d, int) and d >= 0]
    if len(samples) < MIN_SAMPLES:
        return None
    per_test = max(median(samples), sum(samples) / len(samples))  # iyimser olmamak için büyük olanı
    if running_elapsed_ms > per_test:
        # H8-06 / #63: çalışan test gözlenen süreleri aştı; ne zaman biteceği (ör. zaman aşımına kadar) bilinmez.
        # Sabit "~1 sn" göstermek yerine belirsiz döner.
        return None
    total_ms = per_test * remaining - min(running_elapsed_ms, per_test)
    return max(1, int(round(total_ms / 1000)))

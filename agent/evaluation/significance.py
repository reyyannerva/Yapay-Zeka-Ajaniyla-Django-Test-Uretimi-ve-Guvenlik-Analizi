"""Makale istatistikleri (H10-02, #71): oranlar için güven aralığı ve eşleştirilmiş yöntem karşılaştırması.

* **Wilson aralığı:** ilk geçiş çalıştırılabilirliği, recall, precision gibi oranlar için. Küçük örneklemde ve 0/1
  sınırında normal yaklaşımdan güvenilirdir.
* **Bootstrap F1 aralığı:** F1 bir oran olmadığı için senaryolar yerine konarak yeniden örneklenir (yüzdelik
  yöntemi). Tohum sabittir; aynı girdi aynı aralığı verir.
* **Kesin McNemar testi:** iki yöntem *aynı* senaryolarda değerlendirildiğinde, yalnız birinin doğru olduğu
  senaryo sayıları (b, c) üzerinden iki yönlü binom testi.

Senaryo sonucu kodları ``scenario_scoring.score_v2`` ile aynıdır: TP, FP, FN, TN ve MISMATCH (açıklı senaryoda
yanlış türde/beklentide tespit; hem FP hem FN sayılır). Bağımlılık yoktur (yalnızca standart kütüphane).
"""
from __future__ import annotations

import math
import random
from collections.abc import Iterable, Mapping, Sequence

Z_95 = 1.959963984540054
CORRECT = frozenset({"TP", "TN"})


def wilson_interval(successes: int, trials: int, z: float = Z_95) -> tuple[float, float] | None:
    """İki yönlü Wilson skor aralığı. Deneme yoksa ``None`` (oran tanımsız)."""
    if trials == 0:
        return None
    if not 0 <= successes <= trials:
        raise ValueError(f"Geçersiz sayım: {successes}/{trials}")
    p = successes / trials
    denom = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denom
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def mcnemar_exact(b: int, c: int) -> float:
    """Kesin McNemar testinin iki yönlü p değeri (b + c deneme, p = 0,5 binom)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def counts_from_outcomes(outcomes: Iterable[str]) -> dict[str, int]:
    counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for o in outcomes:
        if o == "MISMATCH":
            counts["fp"] += 1
            counts["fn"] += 1
        else:
            counts[o.lower()] += 1
    return counts


def f1_from_counts(tp: int, fp: int, fn: int) -> float | None:
    """F1 = 2·TP / (2·TP + FP + FN) (metrik-tanimlari.md §3); yalnızca bu payda 0 ise ``None``.

    Precision ya da recall tanımsız olsa da F1 tanımlıdır: açıklar varken hiçbir şey tespit etmeyen yöntem 0 alır.
    Bunu tanımsız saymak, o tekrarı ortalamadan düşürüp sonucu yapay olarak yükseltirdi."""
    denominator = 2 * tp + fp + fn
    return None if denominator == 0 else 2 * tp / denominator


def bootstrap_f1_interval(outcomes: list[str], n_boot: int = 10_000, seed: int = 0,
                          level: float = 0.95) -> tuple[float, float] | None:
    """Senaryo düzeyinde yeniden örneklemeyle F1 yüzdelik aralığı. F1'i tanımsız örneklemler atlanır."""
    if not outcomes:
        return None
    rng = random.Random(seed)
    n = len(outcomes)
    values = []
    for _ in range(n_boot):
        c = counts_from_outcomes(outcomes[rng.randrange(n)] for _ in range(n))
        f1 = f1_from_counts(c["tp"], c["fp"], c["fn"])
        if f1 is not None:
            values.append(f1)
    if not values:
        return None
    values.sort()
    alpha = (1 - level) / 2
    lo = values[int(math.floor(alpha * (len(values) - 1)))]
    hi = values[int(math.ceil((1 - alpha) * (len(values) - 1)))]
    return lo, hi


def paired_discordance(a: Mapping[str, str], b: Mapping[str, str]) -> dict[str, int]:
    """İki yöntemin ortak senaryolardaki doğru/yanlış eşleşmesi (McNemar girdisi). Doğru = TP veya TN."""
    shared = sorted(set(a) & set(b))
    out = {"only_a_correct": 0, "only_b_correct": 0, "both_correct": 0, "both_wrong": 0, "shared": len(shared)}
    for sid in shared:
        ca, cb = a[sid] in CORRECT, b[sid] in CORRECT
        key = ("both_correct" if cb else "only_a_correct") if ca else ("only_b_correct" if cb else "both_wrong")
        out[key] += 1
    return out


def holm_adjust(p_values: Sequence[float]) -> list[float]:
    """Holm (1979) adım adım düzeltilmiş p değerleri; özgün sırayla döner, 1'de kesilir.

    Önceden belirlenmiş bütün ikili karşılaştırmalar tek aile sayılır (aile bazlı hata oranı kontrolü)."""
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted

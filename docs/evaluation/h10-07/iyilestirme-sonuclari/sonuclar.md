<!-- experiments/final_eval/final_stats.py tarafından üretilir; elle düzenlemeyin. -->

# H10-07 — Sonradan iyileştirme değerlendirmesi (bağımsız değil)

**Bağımsız sonuç değildir.** Küme, nihai koşudan sonra açılmış ve düzeltmelerin kök neden analizinde kullanılmıştır (protokol §8). Sonuçlar makaledeki önceden kayıtlı sonuçların yerine geçmez.
Tanımlar: [metrik-tanimlari.md](metrik-tanimlari.md). Bootstrap: 10000 örneklem, tohum 0. Aralıklar %95. Karar 1. tekrara göredir (önceden belirlendi); ortalama ve en küçük–en büyük aralık ayrıca verilir.

## Model: `qwen2.5-coder:1.5b`

### Güvenlik tespiti (birincil: türden bağımsız)

| Yöntem | Tekrar | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | F1, tür eşleşmeli | Tür doğruluğu |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| Kural tabanlı | 1 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| İskelet destekli LLM (v5) | 1 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| İskelet destekli LLM (v5) | 2 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| İskelet destekli LLM (v5) | 3 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Doğrudan LLM (direct-v2) | 1 | 6 | 0 | 1 | 7 | 10 | 0,923 [0,667; 1,000] | 0,923 | 1,000 (n=6) |
| Doğrudan LLM (direct-v2) | 2 | 6 | 0 | 1 | 7 | 10 | 0,923 [0,667; 1,000] | 0,923 | 1,000 (n=6) |
| Doğrudan LLM (direct-v2) | 3 | 6 | 0 | 1 | 6 | 11 | 0,923 [0,714; 1,000] | 0,923 | 1,000 (n=6) |
| Doğrudan LLM, bilimsel protokol | 1 | 7 | 0 | 2 | 9 | 6 | 0,875 [0,632; 1,000] | 0,875 | 1,000 (n=7) |
| Doğrudan LLM, bilimsel protokol | 2 | 7 | 0 | 2 | 9 | 6 | 0,875 [0,632; 1,000] | 0,875 | 1,000 (n=7) |
| Doğrudan LLM, bilimsel protokol | 3 | 7 | 0 | 2 | 9 | 6 | 0,875 [0,632; 1,000] | 0,875 | 1,000 (n=7) |
| Hibrit (hybrid-v2) | 1 | 13 | 0 | 1 | 9 | 1 | 0,963 [0,870; 1,000] | 0,963 | 1,000 (n=13) |
| Hibrit (hybrid-v2) | 2 | 13 | 0 | 1 | 9 | 1 | 0,963 [0,870; 1,000] | 0,963 | 1,000 (n=13) |
| Hibrit (hybrid-v2) | 3 | 13 | 0 | 1 | 9 | 1 | 0,963 [0,870; 1,000] | 0,963 | 1,000 (n=13) |

Tekrar özeti (F1, türden bağımsız): Kural tabanlı ort. 1,000 [1,000–1,000]; İskelet destekli LLM (v5) ort. 1,000 [1,000–1,000]; Doğrudan LLM (direct-v2) ort. 0,923 [0,923–0,923]; Doğrudan LLM, bilimsel protokol ort. 0,875 [0,875–0,875]; Hibrit (hybrid-v2) ort. 0,963 [0,963–0,963]

### Doğru sonuç ve ilk geçiş

| Yöntem | Tekrar | Doğru sonuç [%95 GA] | Planlı | Ham ilk geçiş [%95 GA] | Aktör düzeltmeli ilk geçiş | Yedek (kural tabanlı) test | Gerekçesiz eksik |
|---|---|---|---:|---|---|---:|---|
| Kural tabanlı | 1 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | — | — |
| İskelet destekli LLM (v5) | 1 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| İskelet destekli LLM (v5) | 2 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| İskelet destekli LLM (v5) | 3 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Doğrudan LLM (direct-v2) | 1 | 24/45 = 0,533 [0,391; 0,671] | 45 | 0,622 [0,476; 0,749] | 0,622 | 0 | — |
| Doğrudan LLM (direct-v2) | 2 | 24/45 = 0,533 [0,391; 0,671] | 45 | 0,622 [0,476; 0,749] | 0,622 | 0 | — |
| Doğrudan LLM (direct-v2) | 3 | 24/45 = 0,533 [0,391; 0,671] | 45 | 0,622 [0,476; 0,749] | 0,622 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 1 | 27/45 = 0,600 [0,455; 0,730] | 45 | 0,778 [0,637; 0,875] | 0,667 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 2 | 27/45 = 0,600 [0,455; 0,730] | 45 | 0,778 [0,637; 0,875] | 0,667 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 3 | 27/45 = 0,600 [0,455; 0,730] | 45 | 0,778 [0,637; 0,875] | 0,667 | 0 | — |
| Hibrit (hybrid-v2) | 1 | 41/45 = 0,911 [0,793; 0,965] | 45 | 1,000 [0,921; 1,000] | 1,000 | 17 | — |
| Hibrit (hybrid-v2) | 2 | 41/45 = 0,911 [0,793; 0,965] | 45 | 1,000 [0,921; 1,000] | 1,000 | 17 | — |
| Hibrit (hybrid-v2) | 3 | 41/45 = 0,911 [0,793; 0,965] | 45 | 1,000 [0,921; 1,000] | 1,000 | 17 | — |

### Eşleştirilmiş karşılaştırma — 1. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 10, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 18 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 1. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 10, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 18 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 10, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 18 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 10, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 14 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 14 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 18 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 11, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 13 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 13 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 13 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 13 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 18 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 11, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 13 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 13 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 18 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 23 | 1 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 13 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 13 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 18 | 0 | 1 | 1,000 | 1,000 |

## Model: `qwen2.5-coder:3b`

### Güvenlik tespiti (birincil: türden bağımsız)

| Yöntem | Tekrar | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | F1, tür eşleşmeli | Tür doğruluğu |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| Kural tabanlı | 1 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| İskelet destekli LLM (v5) | 1 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| İskelet destekli LLM (v5) | 2 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| İskelet destekli LLM (v5) | 3 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Doğrudan LLM (direct-v2) | 1 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Doğrudan LLM (direct-v2) | 2 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Doğrudan LLM (direct-v2) | 3 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Doğrudan LLM, bilimsel protokol | 1 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Doğrudan LLM, bilimsel protokol | 2 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Doğrudan LLM, bilimsel protokol | 3 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Hibrit (hybrid-v2) | 1 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Hibrit (hybrid-v2) | 2 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |
| Hibrit (hybrid-v2) | 3 | 15 | 0 | 0 | 9 | 0 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=15) |

Tekrar özeti (F1, türden bağımsız): Kural tabanlı ort. 1,000 [1,000–1,000]; İskelet destekli LLM (v5) ort. 1,000 [1,000–1,000]; Doğrudan LLM (direct-v2) ort. 1,000 [1,000–1,000]; Doğrudan LLM, bilimsel protokol ort. 1,000 [1,000–1,000]; Hibrit (hybrid-v2) ort. 1,000 [1,000–1,000]

### Doğru sonuç ve ilk geçiş

| Yöntem | Tekrar | Doğru sonuç [%95 GA] | Planlı | Ham ilk geçiş [%95 GA] | Aktör düzeltmeli ilk geçiş | Yedek (kural tabanlı) test | Gerekçesiz eksik |
|---|---|---|---:|---|---|---:|---|
| Kural tabanlı | 1 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | — | — |
| İskelet destekli LLM (v5) | 1 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| İskelet destekli LLM (v5) | 2 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| İskelet destekli LLM (v5) | 3 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Doğrudan LLM (direct-v2) | 1 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Doğrudan LLM (direct-v2) | 2 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Doğrudan LLM (direct-v2) | 3 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 1 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 2 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 3 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Hibrit (hybrid-v2) | 1 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Hibrit (hybrid-v2) | 2 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |
| Hibrit (hybrid-v2) | 3 | 45/45 = 1,000 [0,921; 1,000] | 45 | 1,000 [0,921; 1,000] | 1,000 | 0 | — |

### Eşleştirilmiş karşılaştırma — 1. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 0, Doğrudan LLM, bilimsel protokol 0, Hibrit (hybrid-v2) 0.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 1. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 0, Doğrudan LLM, bilimsel protokol 0, Hibrit (hybrid-v2) 0.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 0, Doğrudan LLM, bilimsel protokol 0, Hibrit (hybrid-v2) 0.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 0, Doğrudan LLM, bilimsel protokol 0, Hibrit (hybrid-v2) 0.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 0, Doğrudan LLM, bilimsel protokol 0, Hibrit (hybrid-v2) 0.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 24. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 0, Doğrudan LLM, bilimsel protokol 0, Hibrit (hybrid-v2) 0.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 24 | 0 | 0 | 1,000 | 1,000 |

## Kaynaklar

| Klasör | Dosya | SHA-256 | Yöntem | Tekrar | Model | Commit |
|---|---|---|---|---:|---|---|
| nihai-qwen25-coder-15b-direct-v2-r1-52858892128 | diagnostic.json | `bf42dd8f4d1be5734e37c98f0f1b9f0629cd5a6f5ae17d34ff36e4639fdc1b56` | Doğrudan LLM (direct-v2) | 1 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-direct-v2-r2-52858892128 | diagnostic.json | `311abf8dd47c51b0c6607e595e510066805a206e1dc1b24c4b6546101b4f9a39` | Doğrudan LLM (direct-v2) | 2 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-direct-v2-r3-52858892128 | diagnostic.json | `9b9c2f152fcf341691460fe7a160922f6874202dd2aa612c70a4f08f234cc2c1` | Doğrudan LLM (direct-v2) | 3 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-direct-v2-scientific-r1-52858892128 | diagnostic.json | `d74b40e9de59491b9a84f8cb8e782506c457258b91dabdb48cfdeb333b515a08` | Doğrudan LLM, bilimsel protokol | 1 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-direct-v2-scientific-r2-52858892128 | diagnostic.json | `1dc36868a316a02e2abde72f7709afce0780b6e92a8855dbcbd071e1c0132777` | Doğrudan LLM, bilimsel protokol | 2 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-direct-v2-scientific-r3-52858892128 | diagnostic.json | `428cbecaa5a9b96ea12e9261452f082ce71ce64f5c04053c3cc14c12ace19a80` | Doğrudan LLM, bilimsel protokol | 3 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-hybrid-v2-r1-52858892128 | diagnostic.json | `38a2be013c4e49ee6fbf78c6f62c43bf885bc364f04dcb9cb6c0594de71af88f` | Hibrit (hybrid-v2) | 1 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-hybrid-v2-r2-52858892128 | diagnostic.json | `39c3a46f182b78be58fa657b88fb7ab3833d03a192470c9080fe768ecce5fae4` | Hibrit (hybrid-v2) | 2 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-hybrid-v2-r3-52858892128 | diagnostic.json | `cd209c6a452f896c91424e1ba9bda5acdcd34d7c357b1e2e8af7b07525e7815a` | Hibrit (hybrid-v2) | 3 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-scaffold-v5r-r1-52858892128 | diagnostic.json | `517721ff9ae9a0582535833672f547701b7947ad9e87bcf717fbaeba6d088ae6` | İskelet destekli LLM (v5) | 1 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-scaffold-v5r-r2-52858892128 | diagnostic.json | `06fd1535b8db2c7e1f44c107f4b23e0df98f97e38608bf7589e62bae6de8a02f` | İskelet destekli LLM (v5) | 2 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-15b-scaffold-v5r-r3-52858892128 | diagnostic.json | `579640988abece31acf5cc4818ce15371f6c32bc55c657b5aec9fef09e268a88` | İskelet destekli LLM (v5) | 3 | OLLAMA/qwen2.5-coder:1.5b | 826d9f6 |
| nihai-qwen25-coder-3b-direct-v2-r1-52858892128 | diagnostic.json | `b4852b2f0a37ccc40c1ec5b53ec524f346bf1e8cf26bcec3949725974955563f` | Doğrudan LLM (direct-v2) | 1 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-direct-v2-r2-52858892128 | diagnostic.json | `1ce6b4828bdb8f0381ef6194efb15777ed1305ef4d0c440d01aedf41c242326f` | Doğrudan LLM (direct-v2) | 2 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-direct-v2-r3-52858892128 | diagnostic.json | `f4659f4278aec1e3c91ebfc127aadaa1cbb24d88971ac93c65f413a14eb53366` | Doğrudan LLM (direct-v2) | 3 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-direct-v2-scientific-r1-52858892128 | diagnostic.json | `74f1d546717022b7de02eccc2f28a5e08c25c61ec5c18730cb981eff9c28a50c` | Doğrudan LLM, bilimsel protokol | 1 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-direct-v2-scientific-r2-52858892128 | diagnostic.json | `9b76d96cbb475a1d350ccffaa676189d5b8d4a49928a71bb334aa4a09fc92ec3` | Doğrudan LLM, bilimsel protokol | 2 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-direct-v2-scientific-r3-52858892128 | diagnostic.json | `d50eabfdfb2b8078192d227a2fcd7caf1d29b93b8d55e793ea51cc6fd5a9102a` | Doğrudan LLM, bilimsel protokol | 3 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-hybrid-v2-r1-52858892128 | diagnostic.json | `bdf553fb94b24bbe62ecbddeba95103434fb43e387d33f4903a5843387d676df` | Hibrit (hybrid-v2) | 1 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-hybrid-v2-r2-52858892128 | diagnostic.json | `0da17f880cc2a99fd8376ee55bb13cb387b28e58b1dc8e379f9a1268a0d0549b` | Hibrit (hybrid-v2) | 2 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-hybrid-v2-r3-52858892128 | diagnostic.json | `7575c14810da577a13dffcee0ca89c581fce6129fcf6fd83a51cae070e22c02a` | Hibrit (hybrid-v2) | 3 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-scaffold-v5r-r1-52858892128 | diagnostic.json | `304bb288afa0ba799fd06f966f11ed77fbf70479b63df347fb3d5fb05529f5df` | İskelet destekli LLM (v5) | 1 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-scaffold-v5r-r2-52858892128 | diagnostic.json | `c97296800a1010737cc948edc910b7b8a4ca6fcfc4a896ed86fe82175788cc19` | İskelet destekli LLM (v5) | 2 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-qwen25-coder-3b-scaffold-v5r-r3-52858892128 | diagnostic.json | `14e0964536b9e62ac7a513dcde733f4280c67f2d7d461c4e6bf7199831a4f01d` | İskelet destekli LLM (v5) | 3 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |
| nihai-rule-based-52858892128 | diagnostic.json | `01da3d4abd61de72b2b2d34c50cb6ed26c76ee0471f92f36b325018330426698` | Kural tabanlı | 1 | OLLAMA/qwen2.5-coder:3b | 826d9f6 |

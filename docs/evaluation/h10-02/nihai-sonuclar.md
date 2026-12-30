<!-- experiments/final_eval/final_stats.py tarafından üretilir; elle düzenlemeyin. -->

# H10-02 — Nihai bağımsız küme sonuçları

**Bağımsız nihai kümedir.**
Tanımlar: [metrik-tanimlari.md](metrik-tanimlari.md). Bootstrap: 10000 örneklem, tohum 0. Aralıklar %95. Karar 1. tekrara göredir (önceden belirlendi); ortalama ve en küçük–en büyük aralık ayrıca verilir.

## Model: `qwen2.5-coder:1.5b`

### Güvenlik tespiti (birincil: türden bağımsız)

| Yöntem | Tekrar | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | F1, tür eşleşmeli | Tür doğruluğu |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| Kural tabanlı | 1 | 10 | 0 | 0 | 7 | 7 | 1,000 [1,000; 1,000] | 0,900 | 0,900 (n=10) |
| İskelet destekli LLM (v5) | 1 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| İskelet destekli LLM (v5) | 2 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| İskelet destekli LLM (v5) | 3 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Doğrudan LLM (direct-v2) | 1 | 4 | 0 | 0 | 5 | 15 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=4) |
| Doğrudan LLM (direct-v2) | 2 | 4 | 0 | 0 | 5 | 15 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=4) |
| Doğrudan LLM (direct-v2) | 3 | 4 | 0 | 0 | 5 | 15 | 1,000 [1,000; 1,000] | 1,000 | 1,000 (n=4) |
| Doğrudan LLM, bilimsel protokol | 1 | 5 | 0 | 1 | 5 | 13 | 0,909 [0,667; 1,000] | 0,909 | 1,000 (n=5) |
| Doğrudan LLM, bilimsel protokol | 2 | 5 | 0 | 2 | 6 | 11 | 0,833 [0,500; 1,000] | 0,833 | 1,000 (n=5) |
| Doğrudan LLM, bilimsel protokol | 3 | 5 | 0 | 1 | 5 | 13 | 0,909 [0,667; 1,000] | 0,909 | 1,000 (n=5) |
| Hibrit (hybrid-v2) | 1 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Hibrit (hybrid-v2) | 2 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Hibrit (hybrid-v2) | 3 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |

Tekrar özeti (F1, türden bağımsız): Kural tabanlı ort. 1,000 [1,000–1,000]; İskelet destekli LLM (v5) ort. 1,000 [1,000–1,000]; Doğrudan LLM (direct-v2) ort. 1,000 [1,000–1,000]; Doğrudan LLM, bilimsel protokol ort. 0,884 [0,833–0,909]; Hibrit (hybrid-v2) ort. 1,000 [1,000–1,000]

### Doğru sonuç ve ilk geçiş

| Yöntem | Tekrar | Doğru sonuç [%95 GA] | Planlı | Ham ilk geçiş [%95 GA] | Aktör düzeltmeli ilk geçiş | Yedek (kural tabanlı) test | Gerekçesiz eksik |
|---|---|---|---:|---|---|---:|---|
| Kural tabanlı | 1 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,689 [0,543; 0,805] | 0,689 | — | uygulama_1 / MSR-11-OWNER, uygulama_2 / ETK-07-USER |
| İskelet destekli LLM (v5) | 1 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| İskelet destekli LLM (v5) | 2 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| İskelet destekli LLM (v5) | 3 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Doğrudan LLM (direct-v2) | 1 | 17/45 = 0,378 [0,251; 0,524] | 45 | 0,422 [0,290; 0,567] | 0,422 | 0 | — |
| Doğrudan LLM (direct-v2) | 2 | 17/45 = 0,378 [0,251; 0,524] | 45 | 0,422 [0,290; 0,567] | 0,422 | 0 | — |
| Doğrudan LLM (direct-v2) | 3 | 17/45 = 0,378 [0,251; 0,524] | 45 | 0,422 [0,290; 0,567] | 0,422 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 1 | 19/45 = 0,422 [0,290; 0,567] | 45 | 0,556 [0,412; 0,691] | 0,467 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 2 | 19/45 = 0,422 [0,290; 0,567] | 45 | 0,556 [0,412; 0,691] | 0,489 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 3 | 19/45 = 0,422 [0,290; 0,567] | 45 | 0,556 [0,412; 0,691] | 0,467 | 0 | — |
| Hibrit (hybrid-v2) | 1 | 28/45 = 0,622 [0,476; 0,749] | 45 | 0,711 [0,566; 0,823] | 0,711 | 13 | — |
| Hibrit (hybrid-v2) | 2 | 27/45 = 0,600 [0,455; 0,730] | 45 | 0,689 [0,543; 0,805] | 0,689 | 12 | — |
| Hibrit (hybrid-v2) | 3 | 28/45 = 0,622 [0,476; 0,749] | 45 | 0,711 [0,566; 0,823] | 0,711 | 13 | — |

### Eşleştirilmiş karşılaştırma — 1. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 8, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 11 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 10 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 11 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 1. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 8, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 11 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 10 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 11 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 8, Doğrudan LLM, bilimsel protokol 4, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 13 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 12 | 1 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 13 | 0 | 2 | 0,500 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 8, Doğrudan LLM, bilimsel protokol 4, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 13 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 12 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 13 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 8, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 11 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 10 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 11 | 0 | 1 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 8, Doğrudan LLM, bilimsel protokol 6, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 11 | 1 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 10 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 9 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 11 | 0 | 1 | 1,000 | 1,000 |

## Model: `qwen2.5-coder:3b`

### Güvenlik tespiti (birincil: türden bağımsız)

| Yöntem | Tekrar | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | F1, tür eşleşmeli | Tür doğruluğu |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| Kural tabanlı | 1 | 10 | 0 | 0 | 7 | 7 | 1,000 [1,000; 1,000] | 0,900 | 0,900 (n=10) |
| İskelet destekli LLM (v5) | 1 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| İskelet destekli LLM (v5) | 2 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| İskelet destekli LLM (v5) | 3 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Doğrudan LLM (direct-v2) | 1 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Doğrudan LLM (direct-v2) | 2 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Doğrudan LLM (direct-v2) | 3 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Doğrudan LLM, bilimsel protokol | 1 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Doğrudan LLM, bilimsel protokol | 2 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Doğrudan LLM, bilimsel protokol | 3 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Hibrit (hybrid-v2) | 1 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Hibrit (hybrid-v2) | 2 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |
| Hibrit (hybrid-v2) | 3 | 9 | 0 | 0 | 7 | 8 | 1,000 [1,000; 1,000] | 0,889 | 0,889 (n=9) |

Tekrar özeti (F1, türden bağımsız): Kural tabanlı ort. 1,000 [1,000–1,000]; İskelet destekli LLM (v5) ort. 1,000 [1,000–1,000]; Doğrudan LLM (direct-v2) ort. 1,000 [1,000–1,000]; Doğrudan LLM, bilimsel protokol ort. 1,000 [1,000–1,000]; Hibrit (hybrid-v2) ort. 1,000 [1,000–1,000]

### Doğru sonuç ve ilk geçiş

| Yöntem | Tekrar | Doğru sonuç [%95 GA] | Planlı | Ham ilk geçiş [%95 GA] | Aktör düzeltmeli ilk geçiş | Yedek (kural tabanlı) test | Gerekçesiz eksik |
|---|---|---|---:|---|---|---:|---|
| Kural tabanlı | 1 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,689 [0,543; 0,805] | 0,689 | — | uygulama_1 / MSR-11-OWNER, uygulama_2 / ETK-07-USER |
| İskelet destekli LLM (v5) | 1 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| İskelet destekli LLM (v5) | 2 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| İskelet destekli LLM (v5) | 3 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Doğrudan LLM (direct-v2) | 1 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Doğrudan LLM (direct-v2) | 2 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Doğrudan LLM (direct-v2) | 3 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 1 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 2 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Doğrudan LLM, bilimsel protokol | 3 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Hibrit (hybrid-v2) | 1 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Hibrit (hybrid-v2) | 2 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |
| Hibrit (hybrid-v2) | 3 | 29/45 = 0,644 [0,498; 0,768] | 45 | 0,733 [0,590; 0,840] | 0,733 | 0 | — |

### Eşleştirilmiş karşılaştırma — 1. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 1, Doğrudan LLM, bilimsel protokol 1, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 1. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 1, Doğrudan LLM, bilimsel protokol 1, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 1, Doğrudan LLM, bilimsel protokol 1, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 2. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 1, Doğrudan LLM, bilimsel protokol 1, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, türden bağımsız (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 1, Doğrudan LLM, bilimsel protokol 1, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |

### Eşleştirilmiş karşılaştırma — 3. tekrar, tür eşleşmeli (kesin McNemar, Holm)

Birim: 17. Denenmediği için çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 1, Doğrudan LLM (direct-v2) 1, Doğrudan LLM, bilimsel protokol 1, Hibrit (hybrid-v2) 1.

| A | B | Ortak | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 16 | 0 | 0 | 1,000 | 1,000 |

## Kaynaklar

| Klasör | Dosya | SHA-256 | Yöntem | Tekrar | Model | Commit |
|---|---|---|---|---:|---|---|
| nihai-qwen25-coder-15b-direct-v2-r1-52833939609 | diagnostic.json | `05b980086021188697e0f959db48cc9d014d7c006256008be951f555aa8660b3` | Doğrudan LLM (direct-v2) | 1 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-direct-v2-r2-52833939609 | diagnostic.json | `f742e8c15ca53f01fb3b2896dd6f13611954b51584aa44f1dcf483ed221ef205` | Doğrudan LLM (direct-v2) | 2 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-direct-v2-r3-52833939609 | diagnostic.json | `b0191ad7287f66a2633bb7eab347fadef4e801b7fc25d3ae3fd868239afcbf3d` | Doğrudan LLM (direct-v2) | 3 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-direct-v2-scientific-r1-52833939609 | diagnostic.json | `1319411f94650d02f17d8de4198d54e8dc10557cdff0f209974eb8d91e3675b3` | Doğrudan LLM, bilimsel protokol | 1 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-direct-v2-scientific-r2-52833939609 | diagnostic.json | `0329a40281543b752bd9de0b8edec4d9a864708735eecfff0a9fd2cef38c0f38` | Doğrudan LLM, bilimsel protokol | 2 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-direct-v2-scientific-r3-52833939609 | diagnostic.json | `d0a76d75e0b26674571ec148770ebb42a7b76e375f5cecd6bed786fb1c208bc1` | Doğrudan LLM, bilimsel protokol | 3 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-hybrid-v2-r1-52833939609 | diagnostic.json | `531bd76d38e02cbf9f0eb1d18c41d1f23050b5d8b7f3ba60436c94921ef16cba` | Hibrit (hybrid-v2) | 1 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-hybrid-v2-r2-52833939609 | diagnostic.json | `bab1403c4a6672535ec5d104227102744bf39a9a6aad911f65f55a9b3dd8360a` | Hibrit (hybrid-v2) | 2 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-hybrid-v2-r3-52833939609 | diagnostic.json | `e93e50931ff0cfca883bb99e09f4e56cfdf6256ff2fe8766916f52b4ed359fe2` | Hibrit (hybrid-v2) | 3 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-scaffold-v5r-r1-52833939609 | diagnostic.json | `673c0b5250ccae5433f9f99449b0d62560afc47c6c9653a8fda5c30cd725c549` | İskelet destekli LLM (v5) | 1 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-scaffold-v5r-r2-52833939609 | diagnostic.json | `d47e746ab2e0fce0a9d9c769138a58bbe10ff404ab7972ca582d35ba710ac5d1` | İskelet destekli LLM (v5) | 2 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-15b-scaffold-v5r-r3-52833939609 | diagnostic.json | `b108196088fc32a545548e327f613846a84ff4d8919935443fc8fae1f885d9f0` | İskelet destekli LLM (v5) | 3 | OLLAMA/qwen2.5-coder:1.5b | 77d247f |
| nihai-qwen25-coder-3b-direct-v2-r1-52833939609 | diagnostic.json | `ba325b7a34cfc9a788a8b9fa327d8eedbcc2c1e60bdd2fcf5cfa5a84c14e0ad1` | Doğrudan LLM (direct-v2) | 1 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-direct-v2-r2-52833939609 | diagnostic.json | `1c2c2064f059a570dddc21ef3de03f390e7209beee437a1c626890ba3de4367f` | Doğrudan LLM (direct-v2) | 2 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-direct-v2-r3-52833939609 | diagnostic.json | `65626f6f259eacfb06073352ec90b1a63f357e75275160def4765fcda31ef0fa` | Doğrudan LLM (direct-v2) | 3 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-direct-v2-scientific-r1-52833939609 | diagnostic.json | `6a18225b895f327f65f6a3aa45be54117556a63f471ff6abc5c5b882e9259bc7` | Doğrudan LLM, bilimsel protokol | 1 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-direct-v2-scientific-r2-52833939609 | diagnostic.json | `4949f22c40aadfa79e6fac367150a0d4e7a8a4c88f180a250251ca27674fbbfd` | Doğrudan LLM, bilimsel protokol | 2 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-direct-v2-scientific-r3-52833939609 | diagnostic.json | `45626da5269e6c8d7fc2979fd2881b6b4d7b3f8de5b872b57da39a3292402391` | Doğrudan LLM, bilimsel protokol | 3 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-hybrid-v2-r1-52833939609 | diagnostic.json | `44ffa7a4126992bb362e572fa34fb9edcb7b6c4ac21e394d5489551176cc24ef` | Hibrit (hybrid-v2) | 1 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-hybrid-v2-r2-52833939609 | diagnostic.json | `bd453142c46e097727378ed33937e0c5dd43aeca987e4a0c517809980aee0141` | Hibrit (hybrid-v2) | 2 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-hybrid-v2-r3-52833939609 | diagnostic.json | `2122214288c5b6e44e9b642191a25b9faf39a27a2a82d904b51e8874dc964d39` | Hibrit (hybrid-v2) | 3 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-scaffold-v5r-r1-52833939609 | diagnostic.json | `a7623a3ddcc2c91e6ada954fd868bc9041d10c2d69ce01ce9999e80276877be4` | İskelet destekli LLM (v5) | 1 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-scaffold-v5r-r2-52833939609 | diagnostic.json | `e7f8ab0234d967ae8a862d361753e83532815e82c8cab8e3d0598182d98d018d` | İskelet destekli LLM (v5) | 2 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-qwen25-coder-3b-scaffold-v5r-r3-52833939609 | diagnostic.json | `6ccc022da5180384fbb6c761a77a0330df54814974eac4484ec4b8ddbe2348aa` | İskelet destekli LLM (v5) | 3 | OLLAMA/qwen2.5-coder:3b | 77d247f |
| nihai-rule-based-52833939609 | diagnostic.json | `154e5783c02186bbd1f15b291446e16bb91e46c456fdcd005c0244b175f16239` | Kural tabanlı | 1 | OLLAMA/qwen2.5-coder:3b | 77d247f |

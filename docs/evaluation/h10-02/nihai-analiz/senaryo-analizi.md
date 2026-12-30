<!-- experiments/final_analysis/senaryo_tablosu.py tarafından üretilir; elle düzenlemeyin. -->

# H10-02 — Nihai koşu: senaryo düzeyi analiz ve kapsam duyarlılığı

**Keşifsel analizdir.** Ön kayıtlı birincil sonuçlar [nihai-sonuclar.md](../nihai-sonuclar.md) dosyasındadır; bu dosya onları değiştirmez. Aynı kanıt ve aynı puanlayıcı kullanılır. Duyarlılık F1'inde denenmeyen açıklı senaryolar FN sayılır; denenmeyen güvenli senaryolar dışarıda kalır. Bootstrap 10000 örneklem, tohum 0.

## 1. Senaryoların kaldığı aşama (planlı senaryolar)

| Koşu | Planlı | Atlandı (gerekçeli) | İzsiz | Yürütülmedi | Yürütme hatası | Yürütüldü |
|---|---:|---:|---:|---:|---:|---:|
| Kural tabanlı | 45 | 12 | 2 | 0 | 2 | 29 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 45 | 12 | 0 | 0 | 4 | 29 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 45 | 12 | 0 | 0 | 4 | 29 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 45 | 12 | 0 | 0 | 4 | 29 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 45 | 12 | 0 | 14 | 2 | 17 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 45 | 12 | 0 | 14 | 2 | 17 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 45 | 12 | 0 | 14 | 2 | 17 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 45 | 12 | 0 | 8 | 5 | 20 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 45 | 12 | 0 | 8 | 4 | 21 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 45 | 12 | 0 | 8 | 5 | 20 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 45 | 12 | 0 | 1 | 4 | 28 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 45 | 12 | 0 | 2 | 4 | 27 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 45 | 12 | 0 | 1 | 4 | 28 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 45 | 12 | 0 | 0 | 4 | 29 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 45 | 12 | 0 | 0 | 4 | 29 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 45 | 12 | 0 | 0 | 4 | 29 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 45 | 12 | 0 | 0 | 4 | 29 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 45 | 12 | 0 | 0 | 4 | 29 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 45 | 12 | 0 | 0 | 4 | 29 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 45 | 12 | 0 | 0 | 4 | 29 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 45 | 12 | 0 | 0 | 4 | 29 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 45 | 12 | 0 | 0 | 4 | 29 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 45 | 12 | 0 | 0 | 4 | 29 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 45 | 12 | 0 | 0 | 4 | 29 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 45 | 12 | 0 | 0 | 4 | 29 |

## 2. Kapsam duyarlılığı (türden bağımsız tespit)

| Koşu | Tespit kümesi | Denenen | Kapsam | Denenmeyen açıklı / güvenli | TP | FP | FN | F1 ön kayıtlı [%95] | F1 duyarlılık [%95] | Recall duyarlılık |
|---|---:|---:|---:|---|---:|---:|---:|---|---|---:|
| Kural tabanlı | 24 | 17 | 0,708 | 5 / 2 | 10 | 0 | 0 | 1,000 [1,000; 1,000] | 0,800 [0,588; 0,947] | 0,667 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 24 | 9 | 0,375 | 11 / 4 | 4 | 0 | 0 | 1,000 [1,000; 1,000] | 0,421 [0,118; 0,667] | 0,267 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 24 | 9 | 0,375 | 11 / 4 | 4 | 0 | 0 | 1,000 [1,000; 1,000] | 0,421 [0,118; 0,667] | 0,267 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 24 | 9 | 0,375 | 11 / 4 | 4 | 0 | 0 | 1,000 [1,000; 1,000] | 0,421 [0,118; 0,667] | 0,267 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 24 | 11 | 0,458 | 9 / 4 | 5 | 0 | 1 | 0,909 [0,667; 1,000] | 0,500 [0,200; 0,741] | 0,333 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 24 | 13 | 0,542 | 8 / 3 | 5 | 0 | 2 | 0,833 [0,500; 1,000] | 0,500 [0,200; 0,741] | 0,333 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 24 | 11 | 0,458 | 9 / 4 | 5 | 0 | 1 | 0,909 [0,667; 1,000] | 0,500 [0,200; 0,741] | 0,333 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 24 | 16 | 0,667 | 6 / 2 | 9 | 0 | 0 | 1,000 [1,000; 1,000] | 0,750 [0,522; 0,917] | 0,600 |

Tür eşleşmeli puanlamada aynı analiz:

| Koşu | TP | FP | FN | F1 ön kayıtlı | F1 duyarlılık |
|---|---:|---:|---:|---|---|
| Kural tabanlı | 9 | 1 | 1 | 0,900 | 0,720 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 8 | 1 | 1 | 0,889 | 0,667 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 8 | 1 | 1 | 0,889 | 0,667 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 8 | 1 | 1 | 0,889 | 0,667 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 4 | 0 | 0 | 1,000 | 0,421 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 4 | 0 | 0 | 1,000 | 0,421 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 4 | 0 | 0 | 1,000 | 0,421 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 5 | 0 | 1 | 0,909 | 0,500 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 5 | 0 | 2 | 0,833 | 0,500 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 5 | 0 | 1 | 0,909 | 0,500 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 8 | 1 | 1 | 0,889 | 0,667 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 8 | 1 | 1 | 0,889 | 0,667 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 8 | 1 | 1 | 0,889 | 0,667 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 8 | 1 | 1 | 0,889 | 0,667 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 8 | 1 | 1 | 0,889 | 0,667 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 8 | 1 | 1 | 0,889 | 0,667 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 8 | 1 | 1 | 0,889 | 0,667 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 8 | 1 | 1 | 0,889 | 0,667 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 8 | 1 | 1 | 0,889 | 0,667 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 8 | 1 | 1 | 0,889 | 0,667 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 8 | 1 | 1 | 0,889 | 0,667 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 8 | 1 | 1 | 0,889 | 0,667 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 8 | 1 | 1 | 0,889 | 0,667 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 8 | 1 | 1 | 0,889 | 0,667 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 8 | 1 | 1 | 0,889 | 0,667 |

## 3. Kayıt düzeltmeli analiz (gözlenen durum hata mesajından kurtarıldı)

Ürün gözlenen durumu yalnızca davranışsal güvenlik bulgusu üretirken kaydeder. Gözlenen durumu boş olan FAIL'lerde durum, ürünün kendi ayrıştırma kuralıyla hata mesajından okunur ve aynı puanlayıcı yeniden çalıştırılır. Bulgular değiştirilmez: açığı gösteren ama ürünün bulgu üretmediği test FN olur.

| Koşu | Tamamlanan test | TP | FP | FN | Denenmeyen açıklı | F1 (denenmeyen dışarıda) | F1 duyarlılık [%95] | Doğru sonuç: ön kayıtlı → düzeltmeli |
|---|---:|---:|---:|---:|---:|---|---|---|
| Kural tabanlı | 2 | 10 | 0 | 0 | 5 | 1,000 | 0,800 [0,588; 0,947] | 29/45 → 31/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 1 | 4 | 0 | 1 | 10 | 0,889 | 0,421 [0,118; 0,667] | 17/45 → 17/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 1 | 4 | 0 | 1 | 10 | 0,889 | 0,421 [0,118; 0,667] | 17/45 → 17/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 1 | 4 | 0 | 1 | 10 | 0,889 | 0,421 [0,118; 0,667] | 17/45 → 17/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 4 | 5 | 0 | 2 | 8 | 0,833 | 0,500 [0,182; 0,737] | 19/45 → 19/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 3 | 5 | 0 | 3 | 7 | 0,769 | 0,500 [0,167; 0,741] | 19/45 → 20/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 4 | 5 | 0 | 2 | 8 | 0,833 | 0,500 [0,182; 0,737] | 19/45 → 19/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 3 | 9 | 0 | 1 | 5 | 0,947 | 0,750 [0,500; 0,917] | 28/45 → 30/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 3 | 9 | 0 | 1 | 5 | 0,947 | 0,750 [0,500; 0,917] | 27/45 → 29/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 3 | 9 | 0 | 1 | 5 | 0,947 | 0,750 [0,500; 0,917] | 28/45 → 30/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 4 | 9 | 0 | 2 | 4 | 0,900 | 0,750 [0,522; 0,917] | 29/45 → 33/45 |

## 4. Test üretilmeme nedenleri (ürün kaydı)

| Koşu | Neden kodu | Senaryo |
|---|---|---:|
| Kural tabanlı | `INVALID_STATUS` | 1 |
| Kural tabanlı | `MISSING_SCENARIO_DATA` | 12 |
| Kural tabanlı | `ROUTE_PARAM_MISMATCH` | 1 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | `MISSING_SCENARIO_DATA` | 12 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | `MISSING_SCENARIO_DATA` | 12 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | `MISSING_SCENARIO_DATA` | 12 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | `MISSING_SCENARIO_DATA` | 12 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | `MISSING_SCENARIO_DATA` | 12 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | `MISSING_SCENARIO_DATA` | 12 |

## 5. Betimsel maliyet (çıkarımsal test yapılmaz)

| Koşu | Üretilen test | Yedek test | LLM çağrısı | LLM süresi (dk) | Prompt token | Completion token | Test yürütme (s) | Teşhis adımı (dk) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Kural tabanlı | 31 | 0 | 0 | 0,0 | 0 | 0 | 1,1 | 0,2 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 33 | 0 | 33 | 5,1 | 12677 | 2438 | 1,2 | 5,3 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 33 | 0 | 33 | 3,9 | 12677 | 2156 | 0,9 | 4,2 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 33 | 0 | 33 | 3,0 | 12677 | 2156 | 0,7 | 3,2 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 33 | 0 | 33 | 13,8 | 24421 | 5441 | 0,9 | 14,0 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 33 | 0 | 33 | 13,9 | 24421 | 5441 | 0,9 | 14,1 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 33 | 0 | 33 | 6,9 | 24421 | 5441 | 0,5 | 7,0 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 33 | 0 | 33 | 12,7 | 24421 | 5441 | 0,7 | 12,9 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 33 | 0 | 33 | 11,3 | 24421 | 5655 | 1,0 | 11,6 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 33 | 0 | 33 | 8,9 | 24421 | 5441 | 0,8 | 9,1 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 33 | 13 | 33 | 7,1 | 24421 | 5441 | 0,7 | 7,3 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 33 | 12 | 33 | 11,4 | 24421 | 5655 | 1,2 | 11,7 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 33 | 13 | 33 | 8,9 | 24421 | 5441 | 0,8 | 9,1 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 33 | 0 | 33 | 8,7 | 12677 | 795 | 1,1 | 9,0 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 33 | 0 | 33 | 8,5 | 12677 | 795 | 1,1 | 8,7 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 33 | 0 | 33 | 6,1 | 12677 | 795 | 0,9 | 6,3 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 33 | 0 | 33 | 22,3 | 24421 | 5344 | 1,1 | 22,5 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 33 | 0 | 33 | 24,9 | 24421 | 5355 | 0,8 | 25,1 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 33 | 0 | 33 | 24,9 | 24421 | 5355 | 0,8 | 25,1 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 33 | 0 | 33 | 25,4 | 24421 | 5355 | 0,8 | 25,6 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 33 | 0 | 33 | 25,4 | 24421 | 5355 | 1,1 | 25,6 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 33 | 0 | 33 | 25,9 | 24421 | 5355 | 1,1 | 26,1 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 33 | 0 | 33 | 17,6 | 24421 | 5355 | 0,8 | 17,8 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 33 | 0 | 33 | 21,7 | 24421 | 5344 | 1,1 | 22,0 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 33 | 0 | 33 | 21,6 | 24421 | 5344 | 1,2 | 21,8 |

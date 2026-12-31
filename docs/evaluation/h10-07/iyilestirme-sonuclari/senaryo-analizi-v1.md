<!-- experiments/final_analysis/senaryo_tablosu.py tarafından üretilir; elle düzenlemeyin. -->

# H10-02 — Nihai koşu: senaryo düzeyi analiz ve kapsam duyarlılığı

**Keşifsel analizdir.** Ön kayıtlı birincil sonuçlar [nihai-sonuclar.md](../nihai-sonuclar.md) dosyasındadır; bu dosya onları değiştirmez. Aynı kanıt ve aynı puanlayıcı kullanılır. Duyarlılık F1'inde denenmeyen açıklı senaryolar FN sayılır; denenmeyen güvenli senaryolar dışarıda kalır. Bootstrap 10000 örneklem, tohum 0.

## 1. Senaryoların kaldığı aşama (planlı senaryolar)

| Koşu | Planlı | Atlandı (gerekçeli) | İzsiz | Yürütülmedi | Yürütme hatası | Yürütüldü |
|---|---:|---:|---:|---:|---:|---:|
| Kural tabanlı | 45 | 0 | 0 | 0 | 0 | 45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 45 | 0 | 0 | 0 | 0 | 45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 45 | 0 | 0 | 0 | 0 | 45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 45 | 0 | 0 | 0 | 0 | 45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 45 | 0 | 0 | 17 | 3 | 25 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 45 | 0 | 0 | 17 | 3 | 25 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 45 | 0 | 0 | 17 | 3 | 25 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 45 | 0 | 0 | 10 | 3 | 32 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 45 | 0 | 0 | 10 | 3 | 32 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 45 | 0 | 0 | 10 | 3 | 32 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 45 | 0 | 0 | 0 | 3 | 42 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 45 | 0 | 0 | 0 | 3 | 42 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 45 | 0 | 0 | 0 | 3 | 42 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 45 | 0 | 0 | 0 | 0 | 45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 45 | 0 | 0 | 0 | 0 | 45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 45 | 0 | 0 | 0 | 0 | 45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 45 | 0 | 0 | 0 | 0 | 45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 45 | 0 | 0 | 0 | 0 | 45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 45 | 0 | 0 | 0 | 0 | 45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 45 | 0 | 0 | 0 | 0 | 45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 45 | 0 | 0 | 0 | 0 | 45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 45 | 0 | 0 | 0 | 0 | 45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 45 | 0 | 0 | 0 | 0 | 45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 45 | 0 | 0 | 0 | 0 | 45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 45 | 0 | 0 | 0 | 0 | 45 |

## 2. Kapsam duyarlılığı (türden bağımsız tespit)

| Koşu | Tespit kümesi | Denenen | Kapsam | Denenmeyen açıklı / güvenli | TP | FP | FN | F1 ön kayıtlı [%95] | F1 duyarlılık [%95] | Recall duyarlılık |
|---|---:|---:|---:|---|---:|---:|---:|---|---|---:|
| Kural tabanlı | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 24 | 14 | 0,583 | 8 / 2 | 6 | 0 | 1 | 0,923 [0,667; 1,000] | 0,571 [0,267; 0,800] | 0,400 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 24 | 14 | 0,583 | 8 / 2 | 6 | 0 | 1 | 0,923 [0,667; 1,000] | 0,571 [0,267; 0,800] | 0,400 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 24 | 13 | 0,542 | 8 / 3 | 6 | 0 | 1 | 0,923 [0,714; 1,000] | 0,571 [0,286; 0,786] | 0,400 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 24 | 18 | 0,750 | 6 / 0 | 7 | 0 | 2 | 0,875 [0,632; 1,000] | 0,636 [0,353; 0,842] | 0,467 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 24 | 18 | 0,750 | 6 / 0 | 7 | 0 | 2 | 0,875 [0,632; 1,000] | 0,636 [0,353; 0,842] | 0,467 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 24 | 18 | 0,750 | 6 / 0 | 7 | 0 | 2 | 0,875 [0,632; 1,000] | 0,636 [0,353; 0,842] | 0,467 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 24 | 23 | 0,958 | 1 / 0 | 13 | 0 | 1 | 0,963 [0,870; 1,000] | 0,929 [0,800; 1,000] | 0,867 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 24 | 23 | 0,958 | 1 / 0 | 13 | 0 | 1 | 0,963 [0,870; 1,000] | 0,929 [0,800; 1,000] | 0,867 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 24 | 23 | 0,958 | 1 / 0 | 13 | 0 | 1 | 0,963 [0,870; 1,000] | 0,929 [0,800; 1,000] | 0,867 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 24 | 24 | 1,000 | 0 / 0 | 15 | 0 | 0 | 1,000 [1,000; 1,000] | 1,000 [1,000; 1,000] | 1,000 |

Tür eşleşmeli puanlamada aynı analiz:

| Koşu | TP | FP | FN | F1 ön kayıtlı | F1 duyarlılık |
|---|---:|---:|---:|---|---|
| Kural tabanlı | 15 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 15 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 15 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 6 | 0 | 1 | 0,923 | 0,571 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 6 | 0 | 1 | 0,923 | 0,571 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 6 | 0 | 1 | 0,923 | 0,571 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 7 | 0 | 2 | 0,875 | 0,636 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 7 | 0 | 2 | 0,875 | 0,636 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 7 | 0 | 2 | 0,875 | 0,636 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 13 | 0 | 1 | 0,963 | 0,929 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 13 | 0 | 1 | 0,963 | 0,929 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 13 | 0 | 1 | 0,963 | 0,929 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 15 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 15 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 15 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 15 | 0 | 0 | 1,000 | 1,000 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 15 | 0 | 0 | 1,000 | 1,000 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 15 | 0 | 0 | 1,000 | 1,000 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 15 | 0 | 0 | 1,000 | 1,000 |

## 3. Kayıt düzeltmeli analiz (gözlenen durum hata mesajından kurtarıldı)

Ürün gözlenen durumu yalnızca davranışsal güvenlik bulgusu üretirken kaydeder. Gözlenen durumu boş olan FAIL'lerde durum, ürünün kendi ayrıştırma kuralıyla hata mesajından okunur ve aynı puanlayıcı yeniden çalıştırılır. Bulgular değiştirilmez: açığı gösteren ama ürünün bulgu üretmediği test FN olur.

| Koşu | Tamamlanan test | TP | FP | FN | Denenmeyen açıklı | F1 (denenmeyen dışarıda) | F1 duyarlılık [%95] | Doğru sonuç: ön kayıtlı → düzeltmeli |
|---|---:|---:|---:|---:|---:|---|---|---|
| Kural tabanlı | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 0 | 6 | 0 | 1 | 8 | 0,923 | 0,571 [0,267; 0,800] | 24/45 → 24/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 0 | 6 | 0 | 1 | 8 | 0,923 | 0,571 [0,267; 0,800] | 24/45 → 24/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 0 | 6 | 0 | 1 | 8 | 0,923 | 0,571 [0,286; 0,786] | 24/45 → 24/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 0 | 7 | 0 | 2 | 6 | 0,875 | 0,636 [0,353; 0,842] | 27/45 → 27/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 0 | 7 | 0 | 2 | 6 | 0,875 | 0,636 [0,353; 0,842] | 27/45 → 27/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 0 | 7 | 0 | 2 | 6 | 0,875 | 0,636 [0,353; 0,842] | 27/45 → 27/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 0 | 13 | 0 | 1 | 1 | 0,963 | 0,929 [0,800; 1,000] | 41/45 → 41/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 0 | 13 | 0 | 1 | 1 | 0,963 | 0,929 [0,800; 1,000] | 41/45 → 41/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 0 | 13 | 0 | 1 | 1 | 0,963 | 0,929 [0,800; 1,000] | 41/45 → 41/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 0 | 15 | 0 | 0 | 0 | 1,000 | 1,000 [1,000; 1,000] | 45/45 → 45/45 |

## 4. Test üretilmeme nedenleri (ürün kaydı)

| Koşu | Neden kodu | Senaryo |
|---|---|---:|

## 5. Betimsel maliyet (çıkarımsal test yapılmaz)

| Koşu | Üretilen test | Yedek test | LLM çağrısı | LLM süresi (dk) | Prompt token | Completion token | Test yürütme (s) | Teşhis adımı (dk) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Kural tabanlı | 45 | 0 | 0 | 0,0 | 0 | 0 | 1,1 | 0,2 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 45 | 0 | 45 | 6,8 | 17202 | 3177 | 1,4 | 7,1 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 45 | 0 | 45 | 5,1 | 17202 | 2899 | 1,0 | 5,3 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 45 | 0 | 45 | 7,4 | 17202 | 2899 | 1,2 | 7,6 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 45 | 0 | 45 | 12,0 | 32611 | 7374 | 0,8 | 12,2 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 45 | 0 | 45 | 11,8 | 32611 | 7374 | 0,8 | 12,0 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 45 | 0 | 45 | 15,0 | 32611 | 7588 | 1,2 | 15,3 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 45 | 0 | 45 | 11,8 | 32611 | 7374 | 0,9 | 12,0 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 45 | 0 | 45 | 9,2 | 32611 | 7374 | 0,7 | 9,4 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 45 | 0 | 45 | 16,5 | 32611 | 7374 | 1,1 | 16,8 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 45 | 17 | 45 | 15,0 | 32611 | 7588 | 1,4 | 15,3 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 45 | 17 | 45 | 11,7 | 32611 | 7374 | 1,0 | 11,9 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 45 | 17 | 45 | 14,9 | 32611 | 7588 | 1,3 | 15,1 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 45 | 0 | 45 | 10,4 | 17202 | 1038 | 1,4 | 10,6 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 45 | 0 | 45 | 10,4 | 17202 | 1038 | 1,4 | 10,7 |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 45 | 0 | 45 | 10,3 | 17202 | 1038 | 1,3 | 10,5 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 45 | 0 | 45 | 37,4 | 32611 | 7257 | 1,1 | 37,6 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 45 | 0 | 45 | 33,8 | 32611 | 7257 | 1,0 | 34,0 |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 45 | 0 | 45 | 34,7 | 32611 | 7257 | 1,3 | 35,0 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 45 | 0 | 45 | 23,4 | 32611 | 7257 | 1,0 | 23,6 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 45 | 0 | 45 | 29,0 | 32611 | 7202 | 1,5 | 29,3 |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 45 | 0 | 45 | 33,6 | 32611 | 7257 | 1,2 | 33,9 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 45 | 0 | 45 | 28,9 | 32611 | 7202 | 1,3 | 29,2 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 45 | 0 | 45 | 23,3 | 32611 | 7257 | 1,0 | 23,5 |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 45 | 0 | 45 | 33,3 | 32611 | 7257 | 0,9 | 33,5 |

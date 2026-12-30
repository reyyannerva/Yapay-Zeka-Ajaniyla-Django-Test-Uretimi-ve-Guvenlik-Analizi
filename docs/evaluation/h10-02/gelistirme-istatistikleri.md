<!-- experiments/paper_stats/dev_stats.py tarafından üretilir; elle düzenlemeyin. -->

# H10-02 — Geliştirme verisi istatistikleri

**Geliştirme verisidir; bağımsız nihai sonuç değildir.** Tanımlar: [metrik-tanimlari.md](metrik-tanimlari.md). Bootstrap: 10000 örneklem, tohum 0. Aralıklar %95.

## 1. Güvenlik tespiti (birincil: türden bağımsız)

| Yöntem | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | Precision GA | Recall GA | F1, tür eşleşmeli [%95 GA] | Tür doğruluğu |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| Kural tabanlı | 53 | 0 | 0 | 45 | 0 | 1,000 [1,000; 1,000] | [0,932; 1,000] | [0,932; 1,000] | 1,000 [1,000; 1,000] | 1,000 (n=53) |
| İskelet destekli LLM (v5) | 53 | 0 | 0 | 45 | 0 | 1,000 [1,000; 1,000] | [0,932; 1,000] | [0,932; 1,000] | 1,000 [1,000; 1,000] | 1,000 (n=53) |
| Doğrudan LLM (direct-v2) | 37 | 0 | 0 | 37 | 24 | 1,000 [1,000; 1,000] | [0,906; 1,000] | [0,906; 1,000] | 1,000 [1,000; 1,000] | 1,000 (n=37) |
| Doğrudan LLM, bilimsel protokol | 40 | 2 | 0 | 39 | 19 | 0,976 [0,935; 1,000] | [0,842; 0,987] | [0,912; 1,000] | 0,976 [0,935; 1,000] | 1,000 (n=40) |
| Hibrit (hybrid-v2) | 53 | 0 | 0 | 45 | 0 | 1,000 [1,000; 1,000] | [0,932; 1,000] | [0,932; 1,000] | 1,000 [1,000; 1,000] | 1,000 (n=53) |

## 2. Mutasyon skoru

| Yöntem | Öldürülen / eşdeğer olmayan | Skor [%95 GA] |
|---|---|---|
| Kural tabanlı | 59/64 | 0,922 [0,830; 0,966] |
| İskelet destekli LLM (v5) | 59/64 | 0,922 [0,830; 0,966] |
| Doğrudan LLM (direct-v2) | 57/64 | 0,891 [0,791; 0,946] |
| Doğrudan LLM, bilimsel protokol | 59/64 | 0,922 [0,830; 0,966] |
| Hibrit (hybrid-v2) | 59/64 | 0,922 [0,830; 0,966] |

## 3. İlk geçiş çalıştırılabilirliği (payda: referanstaki planlı senaryolar)

| Yöntem | Planlı | Üretilen | İlk geçişte VALID | Ham [%95 GA] | Yanlış aktör | Karar verilemeyen | Aktör düzeltmeli [%95 GA] | Gerekçesiz eksik |
|---|---:|---:|---:|---|---:|---:|---|---|
| Kural tabanlı | 102 | 98 | 98 | 0,961 [0,903; 0,985] | 0 | 0 | 0,961 [0,903; 0,985] | — |
| İskelet destekli LLM (v5) | 102 | 98 | 98 | 0,961 [0,903; 0,985] | 0 | 0 | 0,961 [0,903; 0,985] | — |
| Doğrudan LLM (direct-v2) | 102 | 98 | 79 | 0,775 [0,684; 0,845] | 0 | 0 | 0,775 [0,684; 0,845] | — |
| Doğrudan LLM, bilimsel protokol | 102 | 98 | 89 | 0,873 [0,794; 0,924] | 11 | 0 | 0,765 [0,674; 0,836] | — |
| Hibrit (hybrid-v2) | 102 | 98 | 98 | 0,961 [0,903; 0,985] | 0 | 0 | 0,961 [0,903; 0,985] | — |

## 4. Eşleştirilmiş karşılaştırma — kesin McNemar (türden bağımsız tespit)

Birim kümesi: bütün yöntemlerin puanlanan birimlerinin birleşimi (100 birim; birim = proje × varyant × senaryo). Yöntemin denediği ama puanlayıcının yazmadığı birim örtük TN sayılır; denemediği birim o yöntemin karşılaştırmalarından çıkarılır (çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 26, Doğrudan LLM, bilimsel protokol 19, Hibrit (hybrid-v2) 0). Doğru = TP veya TN.

| A | B | Ortak birim | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 100 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 74 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 81 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 100 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 74 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 81 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 100 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 74 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 74 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 81 | 0 | 2 | 0,500 | 1,000 |

## 5. Eşleştirilmiş karşılaştırma — kesin McNemar (tür eşleşmeli tespit)

Birim kümesi: bütün yöntemlerin puanlanan birimlerinin birleşimi (100 birim; birim = proje × varyant × senaryo). Yöntemin denediği ama puanlayıcının yazmadığı birim örtük TN sayılır; denemediği birim o yöntemin karşılaştırmalarından çıkarılır (çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 26, Doğrudan LLM, bilimsel protokol 19, Hibrit (hybrid-v2) 0). Doğru = TP veya TN.

| A | B | Ortak birim | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 100 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 74 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 81 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 100 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 74 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 81 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 100 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 74 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 74 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 81 | 0 | 2 | 0,500 | 1,000 |

## Kaynaklar

Girdiler CI artefaktlarıdır (depoda değil); SHA-256 özetleri arşiv kopyasının bozulmadığını doğrulamak içindir.

| Dosya | Varyant | CI koşusu | Commit | Model | SHA-256 |
|---|---|---|---|---|---|
| `mutation-mut6-direct-v2-52790413698/mutation.json` | mut6-direct-v2 | 52790413698 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `9f1963f2281aeead…` |
| `mutation-mut6-direct-v2-scientific-52790413698/mutation.json` | mut6-direct-v2-scientific | 52790413698 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `97d25202c68b343f…` |
| `mutation-mut6-hybrid-v2-52790413698/mutation.json` | mut6-hybrid-v2 | 52790413698 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `076f8885570279d9…` |
| `mutation-mut6-rule-based-52790413698/mutation.json` | mut6-rule-based | 52790413698 | `e40afd0` | — | `0713c23f63f9a556…` |
| `mutation-mut6-scaffold-v5r-52790413698/mutation.json` | mut6-scaffold-v5r | 52790413698 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `d5f77742e96f0add…` |
| `llm-diagnostic-cov-direct-v2-52790391879/diagnostic.json` | cov-direct-v2 | 52790391879 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `ea7356f9fe2cb1a5…` |
| `llm-diagnostic-cov-direct-v2-scientific-52790391879/diagnostic.json` | cov-direct-v2-scientific | 52790391879 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `8442ff593a04e5d5…` |
| `llm-diagnostic-cov-hybrid-v2-52790391879/diagnostic.json` | cov-hybrid-v2 | 52790391879 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `cdf8f4c78465f464…` |
| `llm-diagnostic-cov-rule-based-52790391879/diagnostic.json` | cov-rule-based | 52790391879 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `c8ddd35fa6cde0dd…` |
| `llm-diagnostic-cov-scaffold-v5r-52790391879/diagnostic.json` | cov-scaffold-v5r | 52790391879 | `e40afd0` | OLLAMA/qwen2.5-coder:1.5b | `533ca70f96415a01…` |

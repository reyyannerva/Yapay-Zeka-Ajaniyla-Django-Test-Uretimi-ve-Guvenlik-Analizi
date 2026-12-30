<!-- experiments/paper_stats/dev_stats.py tarafından üretilir; elle düzenlemeyin. -->

# H10-02 — Geliştirme verisi istatistikleri

**Geliştirme verisidir; bağımsız nihai sonuç değildir.** Tanımlar: [metrik-tanimlari.md](metrik-tanimlari.md). Bootstrap: 10000 örneklem, tohum 0. Aralıklar %95.

## 1. Güvenlik tespiti (birincil: türden bağımsız)

| Yöntem | TP | FP | FN | TN | Denenmemiş | F1 [%95 GA] | Precision GA | Recall GA | F1, tür eşleşmeli [%95 GA] | Tür doğruluğu |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| Kural tabanlı | 53 | 0 | 0 | 45 | 0 | 1,000 [1,000; 1,000] | [0,932; 1,000] | [0,932; 1,000] | 0,962 [0,902; 1,000] | 0,962 (n=53) |
| İskelet destekli LLM (v5) | 53 | 0 | 0 | 45 | 0 | 1,000 [1,000; 1,000] | [0,932; 1,000] | [0,932; 1,000] | 0,962 [0,902; 1,000] | 0,962 (n=53) |
| Doğrudan LLM (direct-v2) | 38 | 2 | 0 | 37 | 23 | 0,974 [0,933; 1,000] | [0,835; 0,986] | [0,908; 1,000] | 0,923 [0,833; 0,988] | 0,947 (n=38) |
| Doğrudan LLM, bilimsel protokol | 40 | 0 | 0 | 40 | 18 | 1,000 [1,000; 1,000] | [0,912; 1,000] | [0,912; 1,000] | 0,950 [0,872; 1,000] | 0,950 (n=40) |
| Hibrit (hybrid-v2) | 53 | 2 | 0 | 44 | 1 | 0,981 [0,951; 1,000] | [0,877; 0,990] | [0,932; 1,000] | 0,944 [0,881; 0,991] | 0,962 (n=53) |

## 2. Mutasyon skoru

| Yöntem | Öldürülen / eşdeğer olmayan | Skor [%95 GA] |
|---|---|---|
| Kural tabanlı | 59/64 | 0,922 [0,830; 0,966] |
| İskelet destekli LLM (v5) | 59/64 | 0,922 [0,830; 0,966] |
| Doğrudan LLM (direct-v2) | 57/64 | 0,891 [0,791; 0,946] |
| Doğrudan LLM, bilimsel protokol | 56/64 | 0,875 [0,772; 0,935] |
| Hibrit (hybrid-v2) | 59/64 | 0,922 [0,830; 0,966] |

## 3. İlk geçiş çalıştırılabilirliği (payda: referanstaki planlı senaryolar)

| Yöntem | Planlı | Üretilen | İlk geçişte VALID | Ham [%95 GA] | Yanlış aktör | Karar verilemeyen | Aktör düzeltmeli [%95 GA] | Gerekçesiz eksik |
|---|---:|---:|---:|---|---:|---:|---|---|
| Kural tabanlı | 99 | 94 | 94 | 0,949 [0,887; 0,978] | 0 | 0 | 0,949 [0,887; 0,978] | rota_api / ROT-01-USER |
| İskelet destekli LLM (v5) | 99 | 95 | 95 | 0,960 [0,901; 0,984] | 0 | 0 | 0,960 [0,901; 0,984] | — |
| Doğrudan LLM (direct-v2) | 99 | 95 | 83 | 0,838 [0,753; 0,898] | 7 | 0 | 0,768 [0,675; 0,840] | — |
| Doğrudan LLM, bilimsel protokol | 99 | 95 | 85 | 0,859 [0,777; 0,914] | 7 | 0 | 0,788 [0,697; 0,857] | — |
| Hibrit (hybrid-v2) | 99 | 95 | 95 | 0,960 [0,901; 0,984] | 8 | 0 | 0,879 [0,800; 0,929] | — |

## 4. Eşleştirilmiş karşılaştırma — kesin McNemar (türden bağımsız tespit)

Birim kümesi: bütün yöntemlerin puanlanan birimlerinin birleşimi (100 birim; birim = proje × varyant × senaryo). Yöntemin denediği ama puanlayıcının yazmadığı birim örtük TN sayılır; denemediği birim o yöntemin karşılaştırmalarından çıkarılır (çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 23, Doğrudan LLM, bilimsel protokol 18, Hibrit (hybrid-v2) 1). Doğru = TP veya TN.

| A | B | Ortak birim | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 100 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 77 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 82 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 99 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 77 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 82 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 99 | 2 | 0 | 0,500 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 77 | 0 | 2 | 0,500 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 77 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 81 | 2 | 0 | 0,500 | 1,000 |

## 5. Eşleştirilmiş karşılaştırma — kesin McNemar (tür eşleşmeli tespit)

Birim kümesi: bütün yöntemlerin puanlanan birimlerinin birleşimi (100 birim; birim = proje × varyant × senaryo). Yöntemin denediği ama puanlayıcının yazmadığı birim örtük TN sayılır; denemediği birim o yöntemin karşılaştırmalarından çıkarılır (çıkarılan: Kural tabanlı 0, İskelet destekli LLM (v5) 0, Doğrudan LLM (direct-v2) 23, Doğrudan LLM, bilimsel protokol 18, Hibrit (hybrid-v2) 1). Doğru = TP veya TN.

| A | B | Ortak birim | Yalnız A doğru | Yalnız B doğru | p | p (Holm) |
|---|---|---:|---:|---:|---:|---:|
| Kural tabanlı | İskelet destekli LLM (v5) | 100 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Doğrudan LLM (direct-v2) | 77 | 2 | 0 | 0,500 | 1,000 |
| Kural tabanlı | Doğrudan LLM, bilimsel protokol | 82 | 0 | 0 | 1,000 | 1,000 |
| Kural tabanlı | Hibrit (hybrid-v2) | 99 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM (direct-v2) | 77 | 2 | 0 | 0,500 | 1,000 |
| İskelet destekli LLM (v5) | Doğrudan LLM, bilimsel protokol | 82 | 0 | 0 | 1,000 | 1,000 |
| İskelet destekli LLM (v5) | Hibrit (hybrid-v2) | 99 | 2 | 0 | 0,500 | 1,000 |
| Doğrudan LLM (direct-v2) | Doğrudan LLM, bilimsel protokol | 77 | 0 | 2 | 0,500 | 1,000 |
| Doğrudan LLM (direct-v2) | Hibrit (hybrid-v2) | 77 | 0 | 0 | 1,000 | 1,000 |
| Doğrudan LLM, bilimsel protokol | Hibrit (hybrid-v2) | 81 | 2 | 0 | 0,500 | 1,000 |

## Kaynaklar

Girdiler CI artefaktlarıdır (depoda değil); SHA-256 özetleri arşiv kopyasının bozulmadığını doğrulamak içindir.

| Dosya | Varyant | CI koşusu | Commit | Model | SHA-256 |
|---|---|---|---|---|---|
| `mutation-mut5-rule-based-49760319601/mutation.json` | mut5-rule-based | 49760319601 | `b3d484c` | — | `2d2952c100318834…` |
| `mutation-mut5-scaffold-v5r-49760319601/mutation.json` | mut5-scaffold-v5r | 49760319601 | `b3d484c` | OLLAMA/qwen2.5-coder:1.5b | `66e0a077c84f3b92…` |
| `mutation-mut6-direct-v2-49766345575/mutation.json` | mut6-direct-v2 | 49766345575 | `1549f4c` | OLLAMA/qwen2.5-coder:1.5b | `4d8f0d31bc5c0ec7…` |
| `mutation-mut6-direct-v2-scientific-49766345575/mutation.json` | mut6-direct-v2-scientific | 49766345575 | `1549f4c` | OLLAMA/qwen2.5-coder:1.5b | `64ffa9ed775cbd96…` |
| `mutation-mut6-hybrid-v2-49766345575/mutation.json` | mut6-hybrid-v2 | 49766345575 | `1549f4c` | OLLAMA/qwen2.5-coder:1.5b | `8827cc6df9d6ec43…` |
| `llm-diagnostic-cov-direct-v2-49752394942/diagnostic.json` | cov-direct-v2 | 49752394942 | `d8c9f83` | OLLAMA/qwen2.5-coder:1.5b | `206ab27b73499256…` |
| `llm-diagnostic-cov-direct-v2-scientific-49752394942/diagnostic.json` | cov-direct-v2-scientific | 49752394942 | `d8c9f83` | OLLAMA/qwen2.5-coder:1.5b | `bd0eab65a7f43163…` |
| `llm-diagnostic-cov-hybrid-v2-49752394942/diagnostic.json` | cov-hybrid-v2 | 49752394942 | `d8c9f83` | OLLAMA/qwen2.5-coder:1.5b | `9ed4defb31bf3f38…` |
| `llm-diagnostic-cov-rule-based-49752394942/diagnostic.json` | cov-rule-based | 49752394942 | `d8c9f83` | OLLAMA/qwen2.5-coder:1.5b | `a1782190c7fa9ebc…` |
| `llm-diagnostic-cov-scaffold-v5r-49752394942/diagnostic.json` | cov-scaffold-v5r | 49752394942 | `d8c9f83` | OLLAMA/qwen2.5-coder:1.5b | `4f36f4eadffe2d9d…` |

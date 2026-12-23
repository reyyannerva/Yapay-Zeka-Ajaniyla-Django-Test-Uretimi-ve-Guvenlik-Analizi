# H9-06 tablolar (betikle üretildi: `araclar/metrikler.py`)

**Veri türü: geliştirme verisi.** Bağımsız nihai değerlendirme yapılmadı; hedef karşılaştırmaları kabul kriteri kanıtı değildir (README §6).

## 1. Güvenlik tespiti: senaryo düzeyi (1.5B, 64 mutant, `scenario_score_v2`)

| Yöntem | Koşu | TP | FP | FN | TN | Denenmemiş | Precision | Recall | F1 | F1 ≥ 0,80 | Mutasyon skoru |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| Kural tabanlı | mut5 49760319601 (`b3d484c`) | 51 | 2 | 2 | 45 | 0 | 0,962 | 0,962 | **0,962** | evet (geliştirme) | 59/64 = 0,922 |
| İskelet destekli LLM (v5) | mut5 49760319601 (`b3d484c`) | 51 | 2 | 2 | 45 | 0 | 0,962 | 0,962 | **0,962** | evet (geliştirme) | 59/64 = 0,922 |
| Doğrudan LLM (direct-v2) | mut6 49766345575 (`1549f4c`) | 36 | 4 | 2 | 37 | 23 | 0,900 | 0,947 | **0,923** | evet (geliştirme) | 57/64 = 0,891 |
| Doğrudan LLM, bilimsel | mut6 49766345575 (`1549f4c`) | 38 | 2 | 2 | 40 | 18 | 0,950 | 0,950 | **0,950** | evet (geliştirme) | 56/64 = 0,875 |
| Hibrit (hybrid-v2) | mut6 49766345575 (`1549f4c`) | 51 | 4 | 2 | 44 | 1 | 0,927 | 0,962 | **0,944** | evet (geliştirme) | 59/64 = 0,922 |

## 2. Üretim kalitesi: ilk geçiş ve düzeltme sonrası (payda: tüm planlı senaryolar)

| Yöntem | Model | Koşu | Planlı | İlk geçiş çalıştırılabilir | ≥ %70 | Düzeltme sonrası | Senaryo doğruluğu | Yanlış | Yedek |
|---|---|---|---:|---:|---|---:|---:|---:|---:|
| Kural tabanlı | — | 49752394942 (`d8c9f83`) | 99 | 0,949 | evet (geliştirme) | 0,949 | 0,949 | 0 | — |
| İskelet destekli LLM (v5) | qwen2.5-coder:1.5b | 49752394942 (`d8c9f83`) | 99 | 0,960 | evet (geliştirme) | 0,960 | 0,960 | 0 | — |
| Doğrudan LLM (direct-v2) | qwen2.5-coder:1.5b | 49752394942 (`d8c9f83`) | 99 | 0,838 | evet (geliştirme) | 0,838 | 0,768 | 7 | — |
| Doğrudan LLM, bilimsel | qwen2.5-coder:1.5b | 49752394942 (`d8c9f83`) | 99 | 0,859 | evet (geliştirme) | 0,859 | 0,788 | 7 | — |
| Hibrit (hybrid-v2) | qwen2.5-coder:1.5b | 49752394942 (`d8c9f83`) | 99 | 0,960 | evet (geliştirme) | 0,960 | 0,879 | 8 | 13 |
| Doğrudan LLM (direct-v2) | qwen2.5-coder:3b | 49761211780 (`a69f417`) | 102 | 0,961 | evet (geliştirme) | 0,961 | 0,961 | 0 | — |
| Hibrit (hybrid-v2) | qwen2.5-coder:3b | 49761211780 (`a69f417`) | 102 | 0,961 | evet (geliştirme) | 0,961 | 0,961 | 0 | 0 |

## 3. İlk geçiş ayrıntısı (gerçek koşular, test düzeyi)

| Kaynak | Yöntem | Sağlayıcı | Üretilen | Sözdizimi geçerli | İlk geçişte VALID | Oran | Düzeltme/ikame sonrası VALID | İkame | Yürütülen | PASS | FAIL (geçerli assertion) | ERROR |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H8-03 Koşu 1 (docs/deployment/h8-03/evidence/kosu-1) | Kural tabanlı | — | 17 | — | 17 | 1,000 | 17 | 0 | 17 | 16 | 1 | 0 |
| H8-03 Koşu 1 | Doğrudan LLM | Ollama qwen2.5-coder:1.5b | 17 | — | 13 | 0,765 | 13 | 0 | 13 | 12 | 1 | 0 |
| H8-03 Koşu 1 | Hibrit | Ollama qwen2.5-coder:1.5b | 17 | — | 13 | 0,765 | 13 | 4 | 17 | 16 | 1 | 0 |
| H8-03 Koşu 1 | Doğrudan LLM | Groq openai/gpt-oss-120b | 17 | — | 17 | 1,000 | 17 | 0 | 17 | 16 | 1 | 0 |
| H8-03 Koşu 1 | Doğrudan LLM | Gemini gemini-3.1-flash-lite | 17 | — | 17 | 1,000 | 17 | 0 | 17 | 16 | 1 | 0 |
| H9-02 arayüz koşusu (CI 51322891617, 7463f63) | Doğrudan LLM | Ollama qwen2.5-coder:1.5b | 17 | 14 | 13 | 0,765 | 13 | 0 | 13 | 12 | 1 | 0 |
| H9-02 arayüz koşusu (CI 51322891617, 7463f63) | Hibrit | Ollama qwen2.5-coder:1.5b | 17 | — | 13 | 0,765 | 17 | 4 | 17 | 16 | 1 | 0 |

## 4. Tarihsel karşılaştırma (farklı kümeler; eşdeğer deney değil)

| Hafta | Küme | Yöntem | F1 | İlk geçiş | Kaynak |
|---|---|---|---:|---:|---|
| Hafta 3 (H3-06) | H3-03 mühürlü küme, 18 senaryo (üretici girdisi; bağımsız değil) | Kural tabanlı | 0,800 | 1,000 | `experiments/h3_06_baseline_evaluation/results/metrics.csv` |
| Hafta 3 (H3-06) | H3-03 mühürlü küme, 18 senaryo (üretici girdisi; bağımsız değil) | LLM | 0,800 | 1,000 | `experiments/h3_06_baseline_evaluation/results/metrics.csv` |
| Hafta 5 (H5-04) | 20 senaryo, katman A | Kural tabanlı | — | 1,000 | `experiments/h5_04_generation_experiment/results/metrics.csv` |
| Hafta 5 (H5-04) | 20 senaryo, katman A | LLM | — | 1,000 | `experiments/h5_04_generation_experiment/results/metrics.csv` |
| Hafta 5 (H5-05) | Katman B, 17 senaryo (3 pozitif) | Kural tabanlı | 1,000 | 1,000 | `experiments/h5_05_hybrid_experiment/results/comparison_table.csv` |
| Hafta 5 (H5-05) | Katman B, 17 senaryo (3 pozitif) | LLM | 1,000 | 1,000 | `experiments/h5_05_hybrid_experiment/results/comparison_table.csv` |
| Hafta 5 (H5-05) | Katman B, 17 senaryo (3 pozitif) | Hibrit | 1,000 | 1,000 | `experiments/h5_05_hybrid_experiment/results/comparison_table.csv` |
| Hafta 7 (H7-03/H7-05) | Sürpriz girdiler, 34 eşleştirilmiş senaryo; geliştirme ve dayanıklılık kümesi | Kural tabanlı | — | 1,000 | `docs/testing/h9-04/README.md §4.2 (experiments/h7_03_surprise_inputs/evaluation/metrics.json)` |
| Hafta 7 (H7-03/H7-05) | Sürpriz girdiler, 34 eşleştirilmiş senaryo; geliştirme ve dayanıklılık kümesi | LLM | — | 0,600 | `docs/testing/h9-04/README.md §4.2 (experiments/h7_03_surprise_inputs/evaluation/metrics.json)` |
| Hafta 7 (H7-03/H7-05) | Sürpriz girdiler, 34 eşleştirilmiş senaryo; geliştirme ve dayanıklılık kümesi | Hibrit | — | 0,600 | `docs/testing/h9-04/README.md §4.2 (experiments/h7_03_surprise_inputs/evaluation/metrics.json)` |
| Hafta 8 (denetim PR #118, H8-03) | 5 geliştirme uygulaması, 99 planlı senaryo + 64 mutant | Kural tabanlı | 0,962 | 0,949 | `docs/audit/week-01-07/MODEL_SELECTION_DECISION.md` |
| Hafta 8 (denetim PR #118, H8-03) | 5 geliştirme uygulaması, 99 planlı senaryo + 64 mutant | Doğrudan LLM | 0,923 | 0,838 | `docs/audit/week-01-07/MODEL_SELECTION_DECISION.md` |
| Hafta 8 (denetim PR #118, H8-03) | 5 geliştirme uygulaması, 99 planlı senaryo + 64 mutant | Hibrit | 0,944 | 0,960 | `docs/audit/week-01-07/MODEL_SELECTION_DECISION.md` |
| Hafta 9 (H9-02, H9-03) | destek_api 17 senaryo (arayüz, gerçek Ollama); yük altında 85 gerçek çağrı | Kural tabanlı | — | 1,000 | `docs/testing/h9-02/README.md §8, docs/testing/h9-03/README.md §4.5/§7.6` |
| Hafta 9 (H9-02, H9-03) | destek_api 17 senaryo (arayüz, gerçek Ollama); yük altında 85 gerçek çağrı | Doğrudan LLM | — | 0,765 | `docs/testing/h9-02/README.md §8, docs/testing/h9-03/README.md §4.5/§7.6` |
| Hafta 9 (H9-02, H9-03) | destek_api 17 senaryo (arayüz, gerçek Ollama); yük altında 85 gerçek çağrı | Hibrit | — | 0,765 | `docs/testing/h9-02/README.md §8, docs/testing/h9-03/README.md §4.5/§7.6` |

## 5. Test sayıları (CI günlükleri; her test tek kategoride)

| Kategori | Kaynak | Toplanan | PASS | FAIL | ERROR | SKIPPED | Koşu |
|---|---|---:|---:|---:|---:|---:|---|
| Backend birim/entegrasyon (pytest) | Backend (check, migration, OpenAPI, testler, sır taraması) | 1626 | 1614 | 0 | 0 | 12 | 51411733378 |
| Uçtan uca adımlar: Docker Compose temiz kurulum işi | Docker Compose temiz kurulum + uçtan uca (H8-06) | 37 | 37 | 0 | 0 | 0 | 51411733378 |
| Gerçek Docker sandbox (pytest) | Gerçek Docker sandbox + E2E (H7-02, H7-01, H5-03) | 6 | 6 | 0 | 0 | 0 | 51411733378 |
| Uçtan uca adımlar: gerçek Docker + tarayıcı işi | Gerçek Docker sandbox + E2E (H7-02, H7-01, H5-03) | 78 | 78 | 0 | 0 | 0 | 51411733378 |
| Frontend birim/bileşen (Vitest) | Frontend (test, typecheck, build) | 430 | 430 | 0 | 0 | 0 | 51411733378 |

## 6. Hafta 9 boyunca test sayıları (PR başı koşuları; artış = önceki aşamaya göre fark)

| Aşama | Commit | Koşu | Uçtan uca adımlar: Docker Compose temiz kurulum işi | Backend birim/entegrasyon (pytest) | Frontend birim/bileşen (Vitest) | Gerçek Docker sandbox (pytest) | Uçtan uca adımlar: gerçek Docker + tarayıcı işi |
|---|---|---|---:|---:|---:|---:|---:|
| Hafta 8 sonu (taban) | `af2a337` | 51226737665 | 17 | 1444; 14 atlandı | 419 | 6 | 78 |
| H9-01 #64 (PR #131 başı) | `c967ee2` | 51311540459 | 17 | 1496 (+52); 12 atlandı | 419 | 6 | 78 |
| H9-02 #65 (PR #132 başı) | `b92b75a` | 51325707649 | 37 (+20) | 1523 (+27); 12 atlandı | 429 (+10) | 6 | 78 |
| H9-03 #66 (PR #133 başı) | `7520c09` | 51380291798 | 37 | 1532 (+9); 12 atlandı | 429 | 6 | 78 |
| H9-04 #67 (PR #134 başı) | `8d495be` | 51389317438 | 37 | 1600 (+68); 12 atlandı | 429 | 6 | 78 |
| H9-05 #68 (PR #135 başı) | `f3028b8` | 51395999000 | 37 | 1626 (+26); 12 atlandı | 429 | 6 | 78 |

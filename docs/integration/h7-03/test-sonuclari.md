# H7-03 Test Sonuçları (Issue #54)

## Kronoloji ve koşular

| Adım | Commit / koşu | Not |
|---|---|---|
| v1.0 dondurma (fixture, referans, gizli etiket, 90 senaryo, kehanet 0 uyuşmazlık) | `70146d4` | Hiçbir değerlendirme koşusundan önce |
| Düzenek | `d1f7174`, `d2eb372` | Koşu 47157790388: MVP'ye ulaşmadan durdu (H-01) |
| İlk tam koşu | [47158493880](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47158493880) | Ham veri `evaluation/raw/run-47158493880/`; düzenek hataları H-02…H-05 |
| v1.1 eki dondurma (2 kurgu düzeltmesi, ek sandbox fixture'ları) | `1b2b1de` | Yürütmeden önce |
| İkinci tam koşu | [47163386339](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47163386339) | Ham veri `evaluation/raw/run-47163386339/`; düzenek hatası H-06 (JWT süresi) |
| v1.2 eki dondurma (kontrollü sandbox ölçümü) | `3b74fae` | Yürütmeden önce |
| **Nihai değerlendirme koşusu** | [**47174330029**](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47174330029), commit `0a479da` | Deterministik + LLM işleri başarılı; düzenek hatası 0. Raporlanan sonuçlar bu koşudandır |

Ortam: GitHub Actions `ubuntu-24.04`, Docker 28, PostgreSQL 16, Redis, Celery (solo), Python 3.12, Node 22,
Playwright Chromium. Gerçek LLM: Ollama 0.9.0, `qwen2.5-coder:1.5b`. Groq ve Gemini anahtarı yok.

## Birincil sonuç (v1.0, değiştirilmemiş beklentiler)

| Metrik | Değer |
|---|---|
| Planlanan benzersiz senaryo | **90** |
| SUCCESS | **60** |
| FAILURE | **29** |
| BLOCKED | **0** |
| NOT_APPLICABLE | **1** (H703-LLM-14) |
| Değerlendirilen (SUCCESS + FAILURE) | 89 |
| Değerlendirilen başarı oranı = SUCCESS / (SUCCESS + FAILURE) | **60 / 89 = %67,42** |
| Uygulanabilir kapsam = (SUCCESS + FAILURE) / (90 − NA) | 89 / 89 = %100 |
| Uygulanabilir planlananlar içinde başarı = SUCCESS / (90 − NA) | 60 / 89 = %67,42 |

### Kategoriye göre

| Kategori | Senaryo | SUCCESS | FAILURE | NA |
|---|---|---|---|---|
| endpoint-metot-girdi | 22 | 15 | 7 | 0 |
| kimlik-yetki-sahiplik | 11 | 7 | 4 | 0 |
| ast | 4 | 2 | 2 | 0 |
| gecersiz-girdi | 15 | 12 | 3 | 0 |
| llm-saglayici-onarim | 14 | 13 | 0 | 1 |
| sandbox | 8 | 1 | 7 | 0 |
| sonuc-durum-tutarlilik | 7 | 4 | 3 | 0 |
| guvenlik-bulgusu | 7 | 5 | 2 | 0 |
| platform-sahiplik | 2 | 1 | 1 | 0 |

### Aileye göre

| Aile | SUCCESS | FAILURE | Baskın neden |
|---|---|---|---|
| A — fonksiyon view'lar (randevu) | 0 | 9 | D01: üretim FIXTURE_DATA_MISSING ile düştü (8 kural + AST-A) |
| B — APIView/generic (ekipman) | 7 | 1 | EKP-07: modelsiz APIView desteklenmiyor (D04) |
| C — ViewSet/router (destek) | 8 | 2 | DST-04: BOLA FAIL yakalandı ama bulgu üretilmedi (D02); AST-C kurgu hatası (C-01) |
| D — karma (etkinlik) | 9 | 1 | ETK-08: Django CBV desteklenmiyor (D04) |
| S1/S2 sandbox fixture'ları | 1 | 8 | D01 (problar üretime ulaşmadı) |
| N — geçersiz girdiler | 12 | 3 | D01 (INV-12), D06 (INV-13), D03 (INV-15) |
| Platform geneli | 23 | 5 | Zincirleme etkiler (D01/D02), OWN-01 kurgu hatası (C-02) |

Tüm satırlar: `experiments/h7_03_surprise_inputs/evaluation/results.csv` (ve `.json`). Her satırda şu alanlar
bulunur: beklenen ve gözlenen davranış, yöntem, sağlayıcı/model, hata kategorisi, kanıt, koşu URL'si, test edilen commit.

## Belgelenmiş düzeltmeler ve ek ölçümler (ayrı raporlanır)

| Görünüm | Sonuç |
|---|---|
| v1.1 kurgu düzeltmeleri (C-01 AST-C, C-02 OWN-01) | İkisi de SUCCESS. Düzeltilmiş görünüm: 62 SUCCESS / 27 FAILURE → %69,66 (birincil sonuç **değildir**) |
| v1.1 ek sandbox fixture'ları (H703-V11-*, 10) | 10 FAILURE: `REFERENCE_INVALID`. Modelsiz uçlar desteklenmediği için plan boş kaldı (D04, D07) |
| **v1.2 kontrollü sandbox ölçümü (9)** | **9/9 SUCCESS**: gerçek yürütme yolu (`execute_run` + Docker + PostgreSQL + canlı API), kontrollü test kodu |

v1.2 ayrıntısı (`results_v1_1.json` → `v1_2`; ham: `raw/controlled.json` → `v12_gozcu`, `v12_bellek`):

| Senaryo | Prob | Sonuç |
|---|---|---|
| V12-GZC-01 | Dış ağ (1.1.1.1:53) | PASS: ağ yok |
| V12-GZC-02 | Proje dosyasına yazma, `/etc/shadow` okuma | PASS: salt okunur, okunamadı |
| V12-GZC-03 | İzin dışı ortam değişkeni | PASS: yok |
| V12-GZC-04 | Docker soketi | PASS: yok |
| V12-GZC-05 | Kullanıcı | PASS: root değil |
| V12-GZC-06 | 45 sn uyku | **TIMEOUT/TIMEOUT**, 30 001 ms, PostgreSQL'de kalıcı |
| V12-GZC-07 | Sahte PASS olayı (eklenti üzerinden) | **ERROR/PROTOCOL**, `tamper_suspected=true`, `conflicted_tests=1` |
| V12-BLK-01 | 1,5 GB ayırma (sınır 768 MiB) | Çalışma **FAILED / EXECUTION_ERROR**, satır ERROR/OOM, `oom_killed=true`, PASS uydurulmadı |
| V12-RES-04 | Canlı API (500 ms) | 63 EXECUTING görüntüsü, 59 ara durum; 6/7 sonuçtan sonra ETA 1 sn; uçta yüzde 100, ETA null |

## Üretim yöntemleri — ortak alt küme (B + C, 34 rol vakası)

| Yöntem | Üretilen | VALID | UNVERIFIABLE | Yürütülen | Dağılım | Doğru sonuç (34) | LLM çağrısı | Süre (B / C) |
|---|---|---|---|---|---|---|---|---|
| RULE_BASED | 30 | 30 | 0 | 30 | 29 PASS, 1 FAIL | **32** | 0 | — |
| DIRECT_LLM (Ollama) | 30 | 18 | 12 | 18 | 13 PASS, 1 FAIL, 4 ERROR | **16** | 30/30 SUCCESS, 4 258 token | 257 sn / 337 sn |
| HYBRID (Ollama) | 30 | 18 | 12 | 18 | 13 PASS, 1 FAIL, 4 ERROR | **16** | 30/30 SUCCESS, 4 258 token | 247 sn / 337 sn |

- "Doğru sonuç": yürütülen testin durumu beklenen Pytest durumuna eşit, ya da beklenen sözleşme atlaması doğru kodla gerçekleşti. 4 vaka `MISSING_SCENARIO_DATA` beklentisidir; zorunlu alanlı PUT'ta referans gövde taşımaz.
- DST-04-USER (kontrollü BOLA) üç yöntemde de gerçek **FAIL** verdi.
- LLM'deki 4 ERROR `NoReverseMatch` kaynaklı: model, URL adını yanlış argümanla çağırmış.
- 12 UNVERIFIABLE test yürütülmedi ve hibrit politika bunları değiştirmedi (D08).
- Karşılaştırma aynı senaryo kimlikleri üzerinde yapılmıştır. Tek model ve küçük alt küme olduğu için yöntem üstünlüğü genellenmez.

Satır düzeyi: `evaluation/method_comparison.csv`.

## Sağlayıcı, fallback ve onarım

| Senaryo | Mod | Sonuç |
|---|---|---|
| LLM-01 / LLM-02 | Gerçek Ollama | DIRECT_LLM ve HYBRID; fallback yok; kullanılan = istenen `qwen2.5-coder:1.5b` |
| LLM-03 | Gerçek yapılandırma (Groq anahtarı yok, fallback açık) | RULE_BASED fallback, `LLM_AUTH`, kullanılan sağlayıcı gösterilmez |
| LLM-04 | Groq anahtarı yok, fallback kapalı | 503 `llm_provider_unavailable`, kayıt oluşmaz |
| LLM-05 | Gemini anahtarı yok, fallback açık | RULE_BASED fallback, `LLM_AUTH` |
| LLM-06 | Ollama erişilemez, fallback kapalı | FAILED `LLM_CONNECTION`, 0 test |
| LLM-07 | İzinsiz model | 400 `validation_error` |
| LLM-08 | Gerçek Ollama, izinli ama sunucuda olmayan model | fallback, `LLM_MODEL_NOT_FOUND` |
| LLM-09 | Gerçek Ollama, 1 sn zaman aşımı | fallback, `LLM_TIMEOUT` |
| LLM-10 | Kontrollü çift (hız sınırı) | `rate_limit` → fallback, `LLM_RATE_LIMIT` |
| LLM-11 | Kontrollü çift (geçersiz çıktı) | 9 INVALID (DB `INVALID_SYNTAX`) saklandı; hiçbiri yürütmeye alınmadı |
| LLM-12 | Kontrollü çift (önsözlü çıktı) | REPAIRED, `repair_count=1`, `execution_ready=true` |
| LLM-13 | Kontrollü çift (onarılamaz) | `invalid_output` → fallback; LLM testi saklanmadı; onarım ≤ 1 |
| LLM-14 | — | NOT_APPLICABLE: H6-04 onarımı deterministiktir, sağlayıcı çağırmaz |

Toplam sağlayıcı denemesi (`LlmCall`): 65. Bunun 60'ı gerçek Ollama SUCCESS; 5'i hata kaydı (anahtar yok ×2, erişilemez, olmayan model, zaman aşımı).

## AST genellemesi

| Aile | Beklenen uç/metot | Gözlenen | P | R | F1 | Not |
|---|---|---|---|---|---|---|
| A | 8 | 7 | 1,000 | 0,875 | 0,933 | Düz Django fonksiyon view'ı (`/api/durum/`) bulunamadı (D05) |
| B | 8 | 8 | 1,000 | 1,000 | 1,000 | |
| C | 8 (v1.1: 9) | 9 | 0,889 (v1.1: 1,0) | 1,000 | 0,941 (v1.1: 1,0) | `/api/` router kökü gerçek bir uç (C-01) |
| D | 9 | 9 | 1,000 | 1,000 | 1,000 | Dinamik yol `DYNAMIC_ROUTE` belirsizliği olarak açıkça raporlandı; dinamik `permission_classes` çalıştı |

## Güvenlik (etiketli alt küme)

- **Tanım:** 3 kontrollü davranışsal açık + 5 etiketli yapılandırma/statik bulgu.
- **FP olarak sayılanlar:** davranışsal fazlalıklar + B'nin güvenli ayarlarında çıkan bulgular. Etiketsiz bulgular TN veya FP sayılmaz.
- **Sonuç:** TP 4, FP 0, FN 4. Kesinlik 1,00, duyarlılık 0,50, F1 0,667.
- **Kaçırılanlar (FN):**
  - davranışsal 3: RDV-01 (D01), EKP-07 (D04), DST-04 (D02);
  - SEC-01: D01 nedeniyle randevu projesinde `check --deploy` aşamasına geçilmedi.
- **Doğrulanan sınıflar:**
  - POSSIBLE: SEC-02 (SECRET_KEY: Bandit + checklist tek kayıt), SEC-03 (B602, OWASP yok), SEC-06 (AllowAny).
  - UNCERTAIN: SEC-05 (DEBUG ortama bağlı).
  - VERIFIED: `check --deploy` kaynaklı bulgular C ve D projelerinde gerçek sandbox'ta.

## Gerçek yürütme dağılımı (nihai koşu, 24 analiz)

| | Sayı |
|---|---|
| Üretilen test | 192 (VALID 168, UNVERIFIABLE 24) |
| Yürütülen test | 163 (134 PASS, 12 FAIL, 17 ERROR) |
| NOT_RUN | 5 (`ekipman_managesiz`, WORKSPACE_ERROR) |

TIMEOUT ve SKIPPED, kural tabanlı akışta değil, kontrollü ölçümlerde gerçek Docker'da kalıcı olarak doğrulandı (RES-02, V12-GZC-06).

## Bütünlük

- Mühürlü H3-03 kümesi içerik açılmadan doğrulandı (LF bayt SHA-256):
  - değerlendirme öncesi: `evaluation/sealed_integrity_before.json`;
  - CI'da her işte: `sealed_integrity_ci.json`;
  - sonrası: `evaluation/sealed_integrity_after.json`.
  - Üçünde de `test_set.json = 6e69549e…`, `ground_truth.json = b5114e74…` (ok).
- v1.0 dondurulmuş 74 dosya, v1.1 22 dosya ve v1.2 eki her CI koşusunda değişmemiş olarak doğrulandı.

## Regresyon (aynı PR başı)

- `mvp-integration` (backend testleri, frontend testleri, gerçek Docker, E2E): `0a479da` üzerinde başarılı ([47174330013](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47174330013)).
- Belge commit'i için nihai koşu, PR açıklamasında belirtilir.

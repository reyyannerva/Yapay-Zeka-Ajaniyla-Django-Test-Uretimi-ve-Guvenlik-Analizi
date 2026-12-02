# Hafta 6 — Yedi issue'nun madde madde doğrulama matrisi

Kaynak: GitHub'daki **özgün** issue metinleri (#45, #46, #47, #48, #49, #50, #76; 2026-12-02'de REST ile okundu).
Toplam **136 görev + 90 kabul kriteri = 226 madde**. Önceki "Tamamlandı" işaretleri kopyalanmadı; her madde
güncel `main` + bu denetimin kodu, testleri ve gerçek provalarıyla yeniden eşlendi. Madde metinleri kısaltılmış
başlıklardır; tam metin GitHub'dadır.

**Durum etiketleri:** **D** = Tamamlandı ve doğrulandı (gerçek koşu/gerçek bileşen kanıtı) · **K** = Tamamlandı
ancak kontrollü testle doğrulandı (test double / kontrollü fixture) · **P** = Kısmi · **E** = Eksik ·
**B** = Engelli · **S** = Sonraki hafta kapsamı.

**Kanıt kısaltmaları:** `R02` H6-02 provası (gerçek Redis+Celery+PostgreSQL+Groq, 14/14) · `R06` H6-06 provası
(16/16) · `R07` H6-07 provası (13/13) · `E2E` Playwright 30/30 · `C` Katman C deneyi
(`experiments/h6_final_scenario_expansion`) · `t:<dosya>` `backend/core/tests/<dosya>` · `V` paket
`agent/test_generation/validation` testleri · `D:<yol>` belge.

| Issue | Görev D/K/P/E/B/S | AC D/K/P/E/B/S |
|---|---|---|
| #45 H6-01 | 22: 18/4/0/0/0/0 | 15: 12/3/0/0/0/0 |
| #46 H6-02 | 17: 17/0/0/0/0/0 | 11: 11/0/0/0/0/0 |
| #47 H6-03 | 25: 21/3/0/0/0/1 | 17: 15/2/0/0/0/0 |
| #48 H6-04 | 15: 12/3/0/0/0/0 | 11: 10/1/0/0/0/0 |
| #49 H6-05 | 17: 15/0/2/0/0/0 | 10: 9/0/1/0/0/0 |
| #50 H6-06 | 22: 19/2/1/0/0/0 | 15: 13/1/1/0/0/0 |
| #76 H6-07 | 18: 18/0/0/0/0/0 | 11: 11/0/0/0/0/0 |
| **Toplam** | **136: 120/12/3/0/0/1** | **90: 81/7/2/0/0/0** |

Kısmi maddelerin tamamı **gerçek Gemini/Ollama başarılı çağrısı** (erişim yok) ve **gerçek TIMEOUT/kota
örneği** (kota bilerek tüketilmedi) ile ilgilidir; ürün davranışı kontrollü testlerle doğrulanmıştır.

## #45 — H6-01 AI test üretimi servis entegrasyonu

| # | Madde | Durum | Kanıt |
|---|---|---|---|
| T1 | H3/H5 bileşenlerini incele | D | D:`docs/integration/h6-02/devir-notlari.md`; bu denetim §5 |
| T2 | Kural/LLM/hibrit backend'den çağrılır | D | `core/generation/service.py`; R02 R-06/R-09, R06 E-08 |
| T3 | Girdi: AST özeti + referans + proje + yöntem | D | `ast_input.prepare_ast_input`; R06 |
| T4 | AST'de 5 metot + URL/view/auth/yetki | D | R07 A-05 (5 metot, 12 işlem) |
| T5 | Ortak servis arayüzü | D | `generate_tests(...)`; t:test_generation_service.py |
| T6 | LiteLLM Groq/Gemini/Ollama | D | `core/generation/providers.py`; R06 E-08 (Groq), E-09 (Gemini auth→fallback), E-10 (Ollama bağlantı) |
| T7 | Model seçimi ortam değişkeni + allowlist; anahtar repoda yok | D | `policy.model_problem`; R02 R-08 (model bulunamadı); gizli tarama |
| T8 | Erişim/kota/timeout/geçersiz çıktıda kontrollü fallback | K | bağlantı/auth gerçek (E-09); kota/timeout t:test_h6_06_end_to_end.py, t:test_h6_02_llm_errors.py (TD) |
| T9 | Sözdizimi + toplama uygunluğu | D | H6-04 `validate_generated_test`; C: 64/64 VALID ve gerçek toplama |
| T10 | En fazla bir düzeltme; ilk/düzeltilmiş ayrı | K | t:test_h6_06_end_to_end.py (onarım TD); gerçek koşularda onarım 0 |
| T11 | DRF endpoint + Project/AnalysisRun | D | `POST /api/analysis-runs/`; E2E, R02 |
| T12 | Celery + Redis arka plan | D | R02 R-05/R-06, R06 E-01 |
| T13 | Durum geçişleri QUEUED→…→GENERATED/FAILED | D | t:test_h6_06_end_to_end.py durum testi; R06 |
| T14 | Testler + doğrulama kalıcı | D | R07 A-06 (38 test, 36 Endpoint bağı) |
| T15 | Tekrar eden görev / worker kesintisi | K | kilit + `TASK_LOST`/`TASK_TIMEOUT` t:test_h6_02_celery_state.py; yeniden teslim R06 E-11 (gerçek) |
| T16 | API: görev kimliği, durum, testler, fallback | D | `/api/analysis-runs/{id}/`, `/api/generated-tests/`; R06 |
| T17 | Kural/Groq/hibrit/Gemini/Ollama/model hatası/fallback/geçersiz çıktı/Celery testleri | K | Gemini/Ollama yalnız hata yolu gerçek; diğerleri TD |
| T18 | Kod, testler, örnek API, yapılandırma belgesi | D | D:`docs/integration/h6-06/`, `docs/api/` |
| T19 | H6-07 AST servisi ortak servise | D | R07 A-03, R06 |
| T20 | H6-04 doğrulama akışta | D | `service._validate` |
| T21 | H6-04 tek düzeltme akışta | D | `_map_validation` (`repair_count`, `original_source_code`) |
| T22 | Üretim sonucu ≠ AnalysisRun sonucu | D | `GENERATED` ≠ `COMPLETED`; R07 A-07 |
| A1 | Üç yöntem ortak arayüzden | D | R06 E-07/E-08 |
| A2 | AST + referans doğrulanmış girdi | D | erken `reference_missing` (bu denetim) + `REFERENCE_INVALID`; R06 E-12 |
| A3 | 5 metot ortak yapıda | D | R07 A-05; C (5 metot) |
| A4 | Groq/Gemini/Ollama yapılandırılabilir, seçilebilir | K | seçim/yapılandırma gerçek; Gemini/Ollama başarılı çağrı yok |
| A5 | API + Celery + Redis | D | R02, R06 |
| A6 | Geçerli Pytest üretilir; geçersiz yürütülmez | D | C: 48/48 gerçek yürütme; geçersiz çıktı `execution_ready=False` |
| A7 | Model hatası/kotada fallback izlenebilir | K | gerçek: Gemini auth→kural tabanlı (E-09); kota TD |
| A8 | ≤1 düzeltme; ilk/düzeltilmiş ayrı | K | TD (gerçek koşuda düzeltme gerekmedi) |
| A9 | Durum, görev kimliği, hata tutarlı | D | R06 E-02..E-05 |
| A10 | Sahiplik + doğrulama + tekrar kontrolü | D | t:test_h6_02_ownership.py; 409 tek aktif analiz |
| A11 | Üretim/model/fallback/görev hatası testli | D | 889 backend testi |
| A12 | Anahtar repoda yok; kanıt GitHub'da | D | gizli tarama; PR |
| A13 | Gerçek AST entegrasyonu | D | R07, R06 (iki gerçek proje) |
| A14 | Doğrulama H6-04 modülünden | D | `agent.test_generation.validation` |
| A15 | Üretim ≠ analiz tamamlanması | D | R07 A-07 |

## #46 — H6-02 API doğrulama ve hata yönetimi

| # | Madde | Durum | Kanıt |
|---|---|---|---|
| T1 | Serializer doğrulamaları | D | `AnalysisRunCreateSerializer`; t:test_h6_02_request_validation.py |
| T2 | Varlık/ilişki/sahiplik | D | t:test_h6_02_ownership.py; R02 |
| T3 | Desteklenmeyen yöntem reddi | D | t:test_openapi.py "Bilinmeyen yöntem" |
| T4 | Sağlayıcı/model doğrulama | D | t:test_h6_02_provider_model.py; R02 R-08 |
| T5 | AST özeti zorunlu alanlar | D | `validate_endpoint_summary`; t:test_h6_02_ast_reference.py |
| T6 | Referans JSON doğrulama (5 metot) | D | `ReferenceRequirementSerializer`; t:test_requirement_api.py; t:test_h6_06 (TRACE reddi) |
| T7 | Bozuk JSON/boş gövde/geçersiz kimlik/metot/ilişki | D | t:test_openapi.py (32 örnek gerçek yanıtla eşit) |
| T8 | LLM hata sınıfları | D | `providers.LLMProviderError.kind`; t:test_h6_02_llm_errors.py; gerçek R-08, E-09, E-10 |
| T9 | Kuyruk hatası | D | 503 `queue_unavailable` → `QUEUE_ERROR`; t:test_h6_02_celery_state.py |
| T10 | Standart hata biçimi | D | `core/api/errors.py` |
| T11 | 400/401/403/404/409/429/500/503 | D | t:test_openapi.py, t:test_h6_02_error_format_leakage.py |
| T12 | Yanıtta sır yok | D | sentetik kanaryalar t:test_h6_06 ve t:test_h6_02_error_format_leakage.py; R06 kanarya |
| T13 | Sunucu logu güvenli | D | `redaction`; R07 A-12 |
| T14 | Hatalı/tekrar istekte tutarlılık | D | erken `reference_missing`: kayıt/görev yok (bu denetim, R06 E-12) |
| T15 | Otomatik testler | D | t:test_h6_02_*.py (231) + bu denetim 9 |
| T16 | Örnekler + OpenAPI | D | `docs/api/openapi.{yaml,json}` ("Referans gereksinimi yok" örneği eklendi) |
| T17 | GitHub'da kod/test/örnek | D | PR |
| A1–A11 | (zorunlu alan; sahiplik; yöntem/model reddi; AST+referans 5 metot; bozuk JSON/yetkisiz; LLM hata sınıfı + fallback uyumu; kuyruk/tekrar; standart + sızıntısız; geçersiz istek görev üretmez; testli; belgeli) | D ×11 | yukarıdaki kanıtlar; A9 bu denetimde güçlendirildi (referanssız istek artık `AnalysisRun` de oluşturmaz) |

## #47 — H6-03 veritabanı / kayıt yapısı

| # | Madde | Durum | Kanıt |
|---|---|---|---|
| T1, T20 | H4 modelleri, migration, veri sözlüğü incelendi | D | `docs/database/`; `makemigrations --check` temiz |
| T2, T25 | Şema korunarak eksik alanlar; migration zinciri | D | migration testleri; bu denetimde **yeni migration yok** |
| T3 | Testler Project/AnalysisRun ile ilişkili | D | R07 A-04/A-06 |
| T4 | Kimlik, ad, endpoint, metot, senaryo/referans | D | `GeneratedTest` alanları; R07 A-06 (Endpoint bağı) |
| T5 | Yöntem, model, sağlayıcı | D | R06 E-08 (gerçek Groq metadata) |
| T6 | Groq/Gemini/Ollama metadata | K | Gemini/Ollama yalnız hata kaydı gerçek |
| T7 | Fallback nedeni + son yöntem | D | R06 E-09 (gerçek) |
| T8 | Sözdizimi durumu + onarım bilgisi | K | gerçek koşuda onarım 0; TD ile `repair_count=1` |
| T9 | PENDING/RUNNING/PASS/FAIL/ERROR/TIMEOUT | K | `TestExecution` modeli + t:test_test_execution.py; gerçek yürütme motoru yok |
| T10 | Yürütme zamanı/süre/hata özeti | S | alanlar var; dolduran yürütme motoru Hafta 7 |
| T11 | İlerleme sayıları | D | `core/progress.py`; t:test_progress.py |
| T12 | Yürütme yoksa alanlar boş | D | R07 A-07 (`TestExecution` 0) |
| T13, T21, T22 | Durum tutarlılığı; üretim ≠ analiz; durum kümesi | D | `GENERATED` ayrı; R06 |
| T14, T24 | Tekrar görevde çoğaltma yok | D | R06 E-11 (gerçek yeniden teslim) |
| T15 | Sorgulama API'leri | D | `/api/generated-tests/` |
| T16 | Sahiplik | D | t:test_generated_test_api.py; t:test_h6_06 (iki kullanıcı 404/400) |
| T17 | DB'de sır yok | D | t:test_h6_06 kanarya testi; R06 kanarya |
| T18 | Model/migration/kayıt/sahiplik testleri | D | t:test_generated_test*.py, t:test_generation_persistence.py |
| T19 | Örnek kayıtlar/yanıtlar | D | D:`docs/integration/h6-06/evidence/api_examples.json` |
| T23 | Doğrulama ve yürütme ayrı | D | `validation_status` ↔ `TestExecution` |
| A1–A5, A8–A17 | (uyum; ilişki; çoklu test; yöntem/model; fallback/onarım izi; ilerleme; yürütülmemiş başarılı gösterilmez; tekrar bütünlüğü; sahiplik; testli; GitHub; gerekçe; GENERATED ≠ COMPLETED; ayrım; migration) | D ×15 | yukarıdaki kanıtlar (A5'teki onarım izi alanları gerçek; onarım olayı TD — bkz. T8) |
| A6 | Üretim/doğrulama ↔ yürütme durumları ayrı | K | model düzeyinde; gerçek yürütme verisi yok |
| A7 | Yürütme sonucu varsa kalıcı | K | kontrollü kayıtla test edildi |

## #48 — H6-04 Pytest doğrulama ve sınırlı düzeltme

| # | Madde | Durum | Kanıt |
|---|---|---|---|
| T1, T2, T6 | `ast.parse`, yapı, hata sınıfları | D | V (35 test); C: 64 artefakt |
| T3, T4, T5 | Referans uyumu, 5 metot, kesin/kısmi/doğrulanamaz | D | C: 64/64 `certain`; `UNVERIFIABLE` ayrı (t:test_generated_test.py) |
| T7, T9, T10 | Tek düzeltme; önce/sonra ayrı; yeniden kontrol | K | V + t:test_h6_06 (TD); gerçek çıktıda onarım gerekmedi |
| T8 | Yalnız test kodu değişir | D | t:test_h6_06 kaynak/referans hash testi |
| T11 | Geçerli/geçersiz/düzeltildi/doğrulanamadı | D | `ValidationOutcome` |
| T12 | Statik geçerlilik ≠ çalışır/güvenli | D | **C kanıtı:** LLM SC-CFG-003 statik `VALID`, yürütmede `NoReverseMatch` |
| T13 | H6-01 servisinden çağrılır | D | `service._validate` |
| T14, T15 | Testler, örnekler, GitHub | D | V; PR |
| A1–A6, A8–A11 | | D ×10 | yukarıdaki kanıtlar (A5: sınır kodda ve V'de); A8 C ile gerçek örnekle desteklendi |
| A7 | Önce/sonra kod ve düzeltme sayısı kayıtlı | K | alanlar gerçek; düzeltme olayı yalnız TD |

## #49 — H6-05 hata analizi ve değerlendirme

| # | Madde | Durum | Kanıt |
|---|---|---|---|
| T1, T2, T3, T5, T6, T10, T11, T12, T13, T14, T15, T16, T17 | Kaynaklar; ortak kategori; teknik hatalar; 5 metot; geçerlilik/uyum; örnek tablosu; ilk geçiş; %70; P/R/F1; dağılım; öneriler; öncelik; GitHub | D | `experiments/h6_05_error_analysis/` + §8 düzeltme notu + §9 Katman C (gerçek yürütme, 103 senaryo) |
| T4 | Groq/Gemini/Ollama kota/bağlantı/timeout | P | bağlantı/auth/model-bulunamadı gerçek; kota/timeout gerçek örnek yok |
| T7 | PASS/FAIL/ERROR/TIMEOUT ayrı | P | PASS/FAIL/ERROR gerçek (C'de 1 ERROR); TIMEOUT gözlenmedi |
| T8, T9 | Düzeltme ve fallback analizi | D | düzeltme 0 (gerçek), fallback E-09 |
| A1–A5, A7–A10 | | D ×9 | rapor §1–§9; A8: C kural tabanlı 48/48, LLM 7/8 gerçek yürütme |
| A6 | Fallback ve düzeltme örnekleri incelendi | P | fallback gerçek (E-09); gerçek düzeltme örneği yok |

## #50 — H6-06 uçtan uca entegrasyon

| # | Madde | Durum | Kanıt |
|---|---|---|---|
| T1, T2, T3, T4, T5, T7, T9, T10, T11, T12, T14, T15, T16, T17, T18, T19, T20, T21, T22 | | D | R06 16/16, R02 14/14, R07 13/13, E2E 30/30; D:`docs/integration/h6-06/` + bu klasör |
| T6 | Groq/Gemini/Ollama davranışı | P | Gemini/Ollama başarılı yanıt doğrulanamadı (erişim yok) |
| T8 | Tek düzeltme | K | TD |
| T13 | Kota/bağlantı/timeout fallback | K | bağlantı/auth gerçek; kota/timeout TD |
| A1–A3, A5–A7, A9–A15 | | D ×13 | yukarıdaki kanıtlar |
| A4 | Sağlayıcı erişilebilirliği | P | Gemini/Ollama yalnız hata yolu |
| A8 | Model hatası + fallback testli | K | gerçek E-09 + TD |

## #76 — H6-07 Django/DRF AST analiz motoru

| # | Madde | Durum | Kanıt |
|---|---|---|---|
| T1–T18 | İnceleme; gerçek analiz; URL/include; FBV/CBV/APIView/generic/ViewSet; 5 metot + router; auth/permission; settings; sözleşme; H6-01/H6-02 uyumu; hata/dinamik yapılar; import/çalıştırma yok; kayıt ilişkisi; fixture testleri; sınırlılıklar | D ×18 | `backend/core/ast_analysis/`; t:test_h6_07_*.py (108) + R07; iki gerçek proje (sample_app, kutuphane_api) + demo |
| A1–A11 | | D ×11 | aynı; A9 t:test_h6_06 hash testi + R07 A-11 |

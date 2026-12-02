# H6-06 — İzlenebilirlik (Issue #50)

Kısaltmalar. **T** = `backend/core/tests/test_h6_06_end_to_end.py` (33 test). **E-xx** = `evidence/real_integration_results.json`
(H6-06 gerçek prova, 16/16). **R-xx** = `docs/integration/h6-02/evidence/real_integration_results.json`
(güncellenmiş H6-02 provası, 14/14). **E2E** = `e2e/h5-03` (30 senaryo). Gerçek = mock/eager yok; **TD** = test double
(sahte LLM istemcisi; gerçek çağrı olarak raporlanmaz).

Durum: **Tamamlandı** / **Kısmi** / **Engelli**.

## Yapılacaklar (T01–T22)

| # | Gereksinim | Servis | Test senaryosu | Gerçek kanıt | Durum |
|---|---|---|---|---|---|
| T01 | H6-01/02/03/04 entegrasyona hazır | tüm backend | tam backend + paket regresyonu | `test-sonuclari.md` §1 | Tamamlandı |
| T02 | Kontrollü fixture + bağımsız referans JSON'u ile üretim isteği | API, `project_reference.py` | T `test_second_project_generates…`, `test_sample_app_with_project_reference…` | E-02, E-03, E-05; R-01c, R-06 | Tamamlandı |
| T03 | DRF → AnalysisRun → Celery/Redis → AI → doğrulama → PostgreSQL | `tasks.run_test_generation` | T `test_uploaded_second_project_zip_through_api_with_eager_celery` | E-04, E-05 (gerçek worker) | Tamamlandı |
| T04 | Görev kimliği; QUEUED/ANALYZING/GENERATING/FAILED geçişleri | `AnalysisRun`, `mark_run_failed` | T `test_state_transitions_are_observed_in_order` (post_save) | E-04 (API = DB `celery_task_id`), E-05 zaman damgaları, E-10/E-12 FAILED | Tamamlandı (ara durumlar enstrümantasyonla; yoklamada yalnız son durum görülür) |
| T05 | Kural/LLM/hibrit seçimi ve kayda yansıması | `generation.service` | T `test_direct_llm…` (TD), `test_hybrid…` (TD) | E-05 RULE_BASED, E-08 HYBRID (Groq), R-09 DIRECT_LLM (Groq) | Tamamlandı |
| T06 | Groq/Gemini/Ollama seçimi ve yapılandırması | `providers.py`, izin listesi | H6-02 `test_h6_02_provider_model.py`; T `test_unconfigured_gemini…` | Groq gerçek (E-08, R-08, R-09); Gemini anahtarsız fallback (E-09) + canary (R-12); Ollama erişilemez (E-10) | Tamamlandı (Gemini/Ollama başarılı çağrı yok: erişim yok, kontrollü hata) |
| T07 | H6-04 sözdizimi/yapı/referans uyumu sonuçları kaydı | `validation.service`, `_map_validation` | T `test_direct_llm…`, `test_hybrid…`, `test_unrepairable…` | E-08 (3 LLM testi VALID) | Tamamlandı |
| T08 | ≤1 onarım; önce/sonra izlenebilir; kaynak/referans değişmez | `validation.repair`, `original_source_code` | T `test_repaired_llm_output_keeps_original_separately` (TD), `test_source_and_reference_files_are_not_modified` | E-15 (SHA-256); gerçek koşularda onarım tetiklenmedi | Tamamlandı (onarım yolu TD ile; gerçek çıktı biçim hatası üretmedi) |
| T09 | Geçersiz üretim yürütmeye aktarılmaz; statik ≠ yürütme | H6-04 + H6-03 | T `test_unrepairable…`, `test_generated_is_not_executed_or_completed` | E-05/E-07 `TestExecution`=0 | Tamamlandı |
| T10 | Kod, yöntem, sağlayıcı/model, doğrulama, fallback metadata PostgreSQL'de | `_persist_artifacts`, `LlmCall` | T `test_connection_error_falls_back_with_full_metadata` | E-08 (`LlmCall` GROQ + token), E-09 (fallback izi) | Tamamlandı |
| T11 | Beş metotta uç ve referans bilgisi korunur | `project_reference.py`, `Endpoint` bağı | T `test_expected_status_comes_only_from_reference…`, `test_generated_tests_link…` | E-05 (5 metot, 12/12 bağlı, beklenen = referans) | Tamamlandı |
| T12 | H6-02 standart hata yanıtları (geçersiz JSON, eksik referans, desteklenmeyen yöntem, yetkisiz erişim, model hatası, kuyruk hatası) | `core.api.errors`, `failures.py` | T `test_case2_invalid_reference_json…`, `test_case1…`; H6-02 231 test | R-03 (parse_error, method), E-03, E-06, E-10, E-12, R-08, R-10 (503 QUEUE_ERROR) | Tamamlandı (eksik referans istek anında değil ANALYZING'de `REFERENCE_MISSING`) |
| T13 | Kota/bağlantı/timeout → kontrollü fallback; istenen/neden/son yöntem | `_fallback_or_fail` | T `test_connection_error…`, `test_timeout_without_fallback…` (TD) | E-09 (gerçek yapılandırma hatası → fallback), E-10 (gerçek bağlantı hatası, fallback kapalı) | Tamamlandı (kota/timeout TD ile; gerçek kota tüketilmedi) |
| T14 | API ↔ DB tutarlılığı; tekrarlanan/başarısız istekte mükerrer kayıt yok | görev kilidi, `update_or_create` | T `test_redelivery…`, `test_persistence_failure_rolls_back_tests` | E-04, E-11, R-05 (409), R-07 (eş zamanlı tek kayıt) | Tamamlandı |
| T15 | Sahiplik | `core/auth/permissions.py` | T `test_second_user_cannot_reach…` | E-06 (404×4, 400), R-02 | Tamamlandı |
| T16 | H6-05 raporuyla karşılaştırma | — | — | `test-sonuclari.md` §4 | Tamamlandı |
| T17 | Sorunları ilgili issue'ya bağlama; yeni servis yerine küçük düzeltme | — | — | README §2 (#45/#76 bağlamı), `test-sonuclari.md` §5 | Tamamlandı |
| T18 | Tekrarlanabilir Hafta 6 senaryosu ve yönerge | — | — | README §4, `scripts/real_integration.py` | Tamamlandı |
| T19 | Kanıtlar repoda; gizli değer yok | — | gizli değer taraması | `evidence/` (token/parola/anahtar yok) | Tamamlandı |
| T20 | H6-07 AST çıktısı entegrasyonda kullanıldı | `core/ast_analysis`, `ast_input.py` | T (tümü gerçek AST yolundan) | E-05, `evidence/kutuphane_ast_report.json` | Tamamlandı |
| T21 | H6-03 durum geçişleri ve üretim/yürütme ayrımı | H6-03 | T `test_state_transitions…`, `test_generated_is_not_executed…` | E-05, E-07 | Tamamlandı |
| T22 | H6-01/03/04/07 sözleşme uyumu; eksikler raporda | — | H6-07 108 + H6-06 33 test | README §8, `test-sonuclari.md` §5 | Tamamlandı |

## Kabul kriterleri (AC01–AC15)

| AC | Kriter | Servis | Test | Gerçek kanıt | Durum |
|---|---|---|---|---|---|
| AC01 | Kontrollü fixture üzerinden API ile uçtan uca üretim | API + worker | T `test_uploaded_second_project_zip…` | E-02…E-05, R-06, E2E-23-25 | Tamamlandı |
| AC02 | Celery + Redis asenkron; AnalysisRun ve görev kimliği tutarlı | Celery | T `test_state_transitions…` | E-04, E-11, R-04/R-05/R-07/R-10 | Tamamlandı |
| AC03 | Kural/LLM/hibrit entegrasyonu | service | T (TD) | E-05, E-08, R-09 | Tamamlandı |
| AC04 | Groq/Gemini/Ollama davranışları belgelendi | providers | H6-02 testleri | E-08, E-09, E-10, R-08, R-12 | Tamamlandı |
| AC05 | Doğrulama modülü; geçersiz üretim ve onarım doğru yönetiliyor | H6-04 | T `test_repaired…`, `test_unrepairable…` (TD) | E-08 | Tamamlandı |
| AC06 | Kod ve metadata Project/AnalysisRun ile PostgreSQL'de | H6-03 | T | E-05, E-08 | Tamamlandı |
| AC07 | 5 metot veri akışı | H6-07 + H6-01 | T `test_second_project…`, `test_h5_06_demo…` | E-05 | Tamamlandı |
| AC08 | Geçersiz girdi, yetkisiz erişim, model hatası, fallback test edildi | H6-02 | T | E-03, E-06, E-09, E-10, E-12 | Tamamlandı |
| AC09 | API, Celery, DB tutarlılığı | — | T `test_redelivery…` | E-04, E-11 | Tamamlandı |
| AC10 | Yürütme yoksa başarılı Pytest yürütmesi gösterilmez | H6-03, frontend | T `test_generated_is_not_executed…` | E-05 (`TestExecution`=0), E2E-23-25 ("Testler üretildi (çalıştırılmadı)") | Tamamlandı |
| AC11 | H6-05 raporuyla karşılaştırma | — | — | `test-sonuclari.md` §4 | Tamamlandı |
| AC12 | Kurulum, örnek istek-yanıt, test çıktıları, commit/PR bağlantıları repoda | — | — | README §4–§5, `evidence/`, `test-sonuclari.md` §6 | Tamamlandı (PR bağlantısı GitHub PR'ında ve issue #50'de) |
| AC13 | Gerçek fixture kaynak kodundan AST çıkarılıp üretimde kullanıldı | H6-07 | T | E-05, `kutuphane_ast_report.json` | Tamamlandı |
| AC14 | Üretim tamamlanması ≠ yürütme tamamlanması | H6-03 | T | E-05/E-07 (`GENERATED`, `COMPLETED` değil) | Tamamlandı |
| AC15 | Eksik bileşenler başarılı gösterilmedi; sınırlılıklar belgelendi | — | — | README §8; Gemini/Ollama başarılı çağrı yok; yürütme motoru yok | Tamamlandı |

## İlgili isterler (H6-06 kapsamındaki durum)

| İster | H6-06 kapsamı | Kanıt | Durum |
|---|---|---|---|
| İST-03 | Kimlik doğrulama/yetkilendirme ve sahiplik (iki kullanıcı, 404/400) | E-06, R-02, T | Tamamlandı |
| İST-04 | AST ile çıkarılan kimlik/izin bilgisinin akışta korunması; belirsizliğin `null`/`unknown` kalması | `kutuphane_ast_report.json`, E-05 | Tamamlandı |
| İST-05 | Groq/Gemini/Ollama seçimi ve model doğrulaması | E-08…E-10, R-08 | Tamamlandı (Gemini/Ollama yalnız hata yolu) |
| İST-06 | AST → üretim; geçersiz model çıktısının yürütmeye aktarılmaması | E-05, E-08, T `test_unrepairable…` | Tamamlandı |
| İST-09 | Test üretim yöntemleri (kural/LLM/hibrit) ve proje referansına dayalı beklenen sonuç | E-05, E-08, README §2 | Tamamlandı |
| İST-10 | Gizli değer sızıntısı yok (API, DB, log, kanıt) | E-13, E-14, R-11, R-12 | Tamamlandı |
| İST-11 | Sağlayıcı yapılandırması yalnız sunucuda; izin listesi | E-09, R-08 | Tamamlandı |
| İST-12 | Celery/Redis kuyruk hataları, eş zamanlılık, yeniden teslim | R-07, R-10, E-11 | Tamamlandı |
| İST-13 | Üretilen testlerin doğrulama/onarım sonuçlarıyla kaydı | E-08, T `test_repaired…` | Tamamlandı |
| İST-14 | Yanıltıcı başarı yok (`GENERATED` ≠ yürütüldü; `REFERENCE_MISSING`/`FIXTURE_DATA_MISSING` dürüst hata) | E-05, E-12 | Tamamlandı |
| İST-15 | Sonuçların PostgreSQL'de Project/AnalysisRun ile kalıcılığı | E-05, E-08 | Tamamlandı |
| İST-16 | Beş HTTP metodu; hedef kod import/çalıştırma yok; kaynak/referans değişmez | E-05, E-15, H6-07 güvenlik testleri | Tamamlandı |

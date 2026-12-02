# H6-02 / #46 — İzlenebilirlik matrisi (17 yapılacak · 11 kabul kriteri · 8 ister)

Durum: **Tamam** / **Kısmi** / **Engelli**. Dosya yolları `backend/` köküne göredir; testler `core/tests/` altındadır.

## Yapılacaklar (T01–T17)

| # | Gereksinim (özet) | Çözüm | Kaynak | Test | Durum |
|---|---|---|---|---|---|
| T01 | Test üretimi API'si için DRF serializer doğrulamaları: zorunlu alan, tür, izinli değer, alanlar arası tutarlılık | Katı `AnalysisRunCreateSerializer` (bilinmeyen alan reddi, tür/null/boş, yöntem↔sağlayıcı↔model) | `core/api/serializers.py`, `core/generation/policy.py` | `test_h6_02_request_validation.py` (35), `test_h6_02_provider_model.py` | Tamam |
| T02 | Project/AnalysisRun/referans kayıt varlığı, ilişkisi, sahipliği | Sahip-süzgeçli proje alanı, 404 politikası, referans proje alanı, arşiv durumu ve çelişki kontrolü | `core/api/serializers.py`, `core/auth/permissions.py` (mevcut) | `test_h6_02_ownership.py` (16, iki kullanıcı); gerçek entegrasyon R-02 | Tamam |
| T03 | Yalnızca kural/LLM/hibrit yöntemleri | `RULE_BASED`/`DIRECT_LLM`/`HYBRID` dışı değer reddedilir, dönüştürülmez; kural tabanlıda LLM istemcisi kurulmaz | `core/api/serializers.py`, model choices | `test_invalid_field_values_are_rejected`, `test_rule_based_generation_never_builds_an_llm_client` | Tamam |
| T04 | Groq/Gemini/Ollama sağlayıcı/model doğrulaması, açık hata mesajı | Sunucu tarafı izin listesi, önek/uyumsuzluk/biçim kontrolü, yapılandırılmamış sağlayıcıda 503 | `core/generation/policy.py`, `config/settings.py` (`LLM_ALLOWED_MODELS`) | `test_h6_02_provider_model.py` (21); gerçek Groq R-08/R-09 | Tamam |
| T05 | AST/endpoint özeti zorunlu alan/yapı; eksik, bozuk veya proje uyumsuz veri | `validate_endpoint_summary` + görevde `AST_*` hata kodları | `core/generation/inputs.py`, `service.py`, `tasks.py` | `test_h6_02_ast_reference.py` (AST bölümü) | Tamam (gerçek AST #76 açık; doğrulayıcı sözleşme düzeyinde hazır) |
| T06 | Bağımsız referans JSON: zorunlu alan, tür, durum kodları, 5 metot | Uç nokta/rol/durum doğrulaması, tanımsız alan reddi, çelişki/tekrar tespiti; H3 ground truth şeması üretimde | `core/serializers.py`, `core/api/serializers.py`, `inputs.py` | 5 metot pozitif, 5 negatif ve 9 şartname vakası | Tamam |
| T07 | Bozuk JSON, boş gövde, geçersiz kimlik, desteklenmeyen HTTP metodu, hatalı referans ilişkisi, eksik analiz girdisi | `parse_error`, boş gövdede alan listesi, 405/415/413, `does_not_exist`, `reference_conflict`, `AST_NOT_AVAILABLE`/`REFERENCE_INVALID` | `core/api/errors.py`, serializer'lar | `test_malformed_json…`, `test_empty_body…`, `test_analysis_runs_cannot_be_modified…`, AST testleri | Tamam |
| T08 | LLM kota, bağlantı, zaman aşımı, erişim ve geçersiz çıktı sınıflandırması; H6-01 fallback uyumu | `classify_exception` genişletildi; `invalid_output`; fallback kapalıyken `FAILED`; metadata izi | `core/generation/providers.py`, `service.py`, `failures.py`, `tasks.py` | `test_h6_02_llm_errors.py` (35, mock); gerçek Groq R-08 | Tamam |
| T09 | Celery kuyruk/başlatma/servis hatalarında kontrollü yanıt; yanıltıcı başarı yok | 503 `queue_unavailable` + `FAILED`/`QUEUE_ERROR`; commit sonrası yayın; `ignore_result`; `celery[redis]` | `core/api/views.py`, `tasks.py`, `requirements.txt`, `settings.py` | `test_h6_02_celery_state.py` (23); gerçek Redis R-04, R-10 | Tamam |
| T10 | Standart hata formatı: kod, güvenli mesaj, alan ayrıntısı | `code`/`detail`/`errors`/`request_id`; handler + middleware + JSON 404/500 | `core/api/errors.py`, `config/settings.py`, `config/urls.py` | `test_h6_02_error_format_leakage.py` | Tamam |
| T11 | 400/401/403/404/409/429/500/503 doğru kullanımı; istek hatası ile görev hatası ayrımı | Durum matrisi (`api-sozlesmesi.md` §2); görev hataları `error_code` ile | `errors.py`, `views.py`, `failures.py` | Her kod için ayrı test (403 için mevcut H4-02 sahiplik testleri) | Tamam |
| T12 | Yanıtlarda API anahtarı, JWT, parola, SMTP, yol, yığın izi, ortam değişkeni yok | İki katmanlı maskeleme; katalog mesajları; 500'de genel mesaj | `core/security/redaction.py`, `errors.py`, `tasks.py` | Canary testleri (yanıt, `AnalysisRun`, log) | Tamam |
| T13 | Sunucu loglarında güvenli teknik ayrıntı; kullanıcı mesajından ayrı | `RedactingFilter` (mesaj, argüman, yığın izi) + `request_id`; teknik ayrıntı `processing_metadata.failure` | `core/security/logging.py`, `settings.LOGGING`, `tasks.py` | `test_logging_filter…`, `test_celery_worker_does_not_drop_redacting_log_filter`, `test_unexpected_task_error…`; gerçek log taraması R-11/R-12 | Tamam |
| T14 | Hatalı/tekrar eden isteklerde AnalysisRun ve Celery tutarlılığı; gereksiz görev yok | Kilit + 409, geçersizde kayıt/görev yok, terminal kayıt atlama, yeniden teslimde çoğaltma yok, bayat aktif kaydın `TASK_LOST` ile sonlandırılması | `views.py`, `tasks.py` | Eş zamanlılık (iki PostgreSQL bağlantısı), tekrar teslim ve terminal testleri; R-05, R-07 | Tamam |
| T15 | Serializer, permission ve hata yönetimi için otomatik testler | 231 backend + 6 frontend yeni vaka (nihai denetimde +6 backend, +1 frontend; 6 mevcut test güçlendirildi) | `core/tests/test_h6_02_*.py`, `errors.test.ts`, `StageStrip.test.tsx` | `test-sonuclari.md`, `nihai-denetim.md` | Tamam |
| T16 | Başarılı/başarısız istek-yanıt örnekleri; OpenAPI güncellemesi | `api-ornekleri.md`; `schema.py` (201/400/401/409/415/429/503, açıklama, örnekler); dışa aktarılmış şema | `core/api/schema.py`, `docs/api/openapi.*` | `test_openapi.py`, `test_h6_02_success_openapi.py` (örnek = gerçek yanıt) | Tamam |
| T17 | Doğrulama kodları, hata modülleri, testler ve örnek yanıtlar GitHub'da | Bu PR | — | — | Tamam (merge ile) |

## Kabul kriterleri (AC01–AC11)

| # | Kriter | Kanıt | Durum |
|---|---|---|---|
| AC01 | Zorunlu alanlar, tipler ve alanlar arası ilişkiler DRF serializer üzerinden doğrulanıyor | T01 testleri, `AnalysisRunCreateSerializer` | Karşılandı |
| AC02 | Project/AnalysisRun/referans için sahiplik ve erişim kontrolü | `test_h6_02_ownership.py`, R-02 | Karşılandı |
| AC03 | Desteklenmeyen yöntem ve geçersiz sağlayıcı/model uygun hatayla reddediliyor | `test_h6_02_provider_model.py`, request validation | Karşılandı |
| AC04 | AST/endpoint özeti ve referans JSON doğrulanıyor; 5 metot destekleniyor | `test_h6_02_ast_reference.py` (gerçek fixture özeti 5 metodu kapsıyor; referans 5 metot pozitif ve negatif) | Karşılandı, sınırlılıkla. Üretimde doğrulanan özet ve referans girdisi, H6-01'in kullandığı kontrollü fixture'dır; projeye özgü AST (#76) olmadığı için `AST_PROJECT_MISMATCH` üretimde tetiklenemez (birim testle sınandı). Kullanıcının referans JSON'u API düzeyinde doğrulanır, ancak H6-01 üretimi henüz `requirements_snapshot`'ı kullanmıyor |
| AC05 | Bozuk JSON, eksik alan, geçersiz ilişki, yetkisiz erişim uygun kodlarla | 400/401/404/405/413/415 testleri | Karşılandı |
| AC06 | LLM kota/bağlantı/timeout/geçersiz çıktı sınıflandırılıyor; H6-01 fallback uyumlu | `test_h6_02_llm_errors.py` (mock), R-08 (gerçek Groq) | Karşılandı |
| AC07 | Celery kuyruğa alma hataları ve tekrar eden istekler kontrollü | `test_h6_02_celery_state.py`, `test_h6_02_final_audit.py` (eş zamanlı yeniden teslim), R-04/R-05/R-07/R-10 (gerçek Redis + worker), E2E-11-13/23-25 | Karşılandı |
| AC08 | Hata yanıtları standart formatta, hassas bilgi içermiyor | Format ve canary testleri, R-11 | Karşılandı |
| AC09 | Geçersiz istekler gereksiz görev oluşturmuyor; AnalysisRun tutarlı | Her geçersiz vakada `run_count()` ve `delay_spy.calls == []` doğrulaması | Karşılandı |
| AC10 | Doğrulama, yetkilendirme, hata yönetimi ve sızıntı senaryoları otomatik testlerle | 237 yeni vaka; H5-03 E2E 30/30 (gerçek Redis + worker); gerçek entegrasyon 13/13 | Karşılandı |
| AC11 | Hata örnekleri ve Swagger/OpenAPI belgelenmiş; kod ve kanıt GitHub'da | `api-ornekleri.md`, `docs/api/openapi.*`, bu klasör | Karşılandı (merge ile) |

## İlgili isterler (bu issue'nun payı)

| İster | Bu issue'daki katkı |
|---|---|
| İST-03 | Kimlik doğrulama/yetkilendirme hatalarının standart ve sızıntısız yanıtlanması; sahiplik kontrolleri |
| İST-05 | Groq/Gemini/Ollama seçimi ve model doğrulaması; LLM hata sınıfları |
| İST-06 | Geçersiz model çıktısının (`LLM_INVALID_OUTPUT`) yürütmeye aktarılmaması; fallback izi |
| İST-10 | API anahtarı/JWT/parola/yol/yığın izi sızıntısının önlenmesi; güvenli loglar; istek sınırı (429) |
| İST-11 | Sağlayıcı yapılandırmasının yalnızca sunucuda tutulması; izin listesi |
| İST-12 | Celery/Redis kuyruk hataları, eş zamanlılık ve durum tutarlılığı |
| İST-14 | Yanıltıcı başarı yok (`GENERATED` ≠ yürütüldü; fallback kapalıyken `FAILED`; kuyruk hatasında 503) |
| İST-16 | Referans JSON ve API girdilerinde 5 HTTP metodunun doğrulanması |

Not: Bu tablo yalnızca H6-02'nin katkısını gösterir; isterlerin bütün proje düzeyinde tamamlandığı anlamına gelmez.

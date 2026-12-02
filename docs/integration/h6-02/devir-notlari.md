# H6-02 / #46 — H6-03, H6-05 ve H6-07 için teknik devir notları

## H6-03 (#47) — üretilen testlerin ve çalışma sonuçlarının kaydı

H6-02 yeni model veya migration **oluşturmadı**. Kullanılabilecek arayüzler ve sözleşmeler:

| Konu | Mevcut durum (H6-02 sonrası) | H6-03 için öneri |
|---|---|---|
| Görev sonucu | `core.tasks.run_test_generation` → `GENERATED` veya sınıflandırılmış `FAILED` (`error_code`) | Yürütme (`EXECUTING`/`COMPLETED`) yalnızca gerçek Pytest koşusunda yazılmalı; `GENERATED` ≠ yürütüldü |
| Hata kodu kataloğu | `core.generation.failures.FAILURE_MESSAGES` / `LLM_KIND_CODES` | `TestExecution` hataları için aynı ilke: kullanıcıya katalog mesajı, teknik ayrıntı maskeli ve API dışında |
| Teknik hata ayrıntısı | `AnalysisRun.processing_metadata["failure"]` = `{error_code, technical (maskeli, ≤1000), request_id}` | API'de gösterilmeyen ayrı bir log/olay tablosu düşünülebilir; `request_id` ile sunucu logu eşleşir |
| Üretim özeti | `processing_metadata["generation"]` = yöntem (istenen/kullanılan), sağlayıcı, model, `fallback_applied`, `error_kind`, `inputs` (özet kaynağı, metot sayıları), `llm_calls` (token/gecikme, sır yok) | Kalıcı `LlmCall` satırlarına eşlenebilir (model H4'te var) |
| Maskeleme | `core.security.redaction.redact` / `redact_data` | Kaydedilen her serbest metin (stdout/stderr, sağlayıcı mesajı) önce bundan geçmeli |
| Tekrar teslim | Terminal kayıt atlanır; `GeneratedTest` doğal anahtarla (run, modül, ad) güncellenir | `TestExecution` için `attempt_number` ile aynı idempotentlik |
| Durum tutarlılığı | Proje satırı kilidi + tek-aktif-analiz kısıtı; geçersiz istek kayıt oluşturmaz | Yürütme tetikleme API'si de aynı kalıpla (kilit → kayıt → commit sonrası yayın → 503) yazılmalı |

## H6-05 — bilimsel hata analizi ve senaryo genişletme

- Benzersiz üretim senaryosu **55**, hedef ≈ 100. Eksikler ve öneriler `test-kapsami-ve-senaryo-sayilari.md` dosyasında.
- LLM hata türleri artık ayrıştırılıyor: `quota`, `rate_limit`, `timeout`, `connection`, `service_unavailable`, `model_not_found`, `bad_request`, `invalid_output`, `auth`. Hata analizi bu sınıflar üzerinden raporlanabilir. Veri kaynağı: `processing_metadata.generation.error_kind`, `AnalysisRun.error_code`.
- Model notu: `llama-3.3-70b-versatile` Groq'ta artık yok (gerçek çağrı ile doğrulandı: `LLM_MODEL_NOT_FOUND`). Deneylerde `openai/gpt-oss-120b` kullanılmaya devam edilmeli; model değişikliği açıkça raporlanmalı.

## H6-07 (#76) — gerçek AST analizi

- Çıktı sözleşmesi: H3-04 `endpoint_summary.schema.json` (`source.kind = "ast_analysis"`, `ast_integration = true`).
- Doğrulayıcı hazır: `core.generation.inputs.validate_endpoint_summary(data, expected_project_id=…, summary_project_id=…)`.
  - Sınıfları: `AST_NOT_AVAILABLE`, `AST_NO_ENDPOINTS`, `AST_INVALID`, `AST_PROJECT_MISMATCH`.
  - Kimlik doğrulama/izin bilgisi eksik bırakılmamalı; varsayılan atanmaz.
- Bağlantı noktası: `core.generation.service._load_validated_bundle` (şu an kontrollü fixture'ı okur). AST çıktısı `AnalysisRun.ast_results` alanında, `project_id` ile birlikte saklanırsa proje uyumsuzluğu kontrolü etkinleşir.

## Dağıtım notları

- `python manage.py migrate` zorunludur. H6-01'in `0003` migration'ı uygulanmamış bir veritabanında görev `GENERATED` yazamaz.
- Bağımlılıklar `pip install -r backend/requirements.txt` ile yeniden kurulmalıdır (`celery[redis]`; eski `redis<6` sınırı gerçek broker'ı kullanılamaz yapıyordu).
- `ATOMIC_REQUESTS` kapalı kalmalıdır (görev commit sonrasında yayınlanır; testle korunur).
- LiteLLM, ilk çağrıda tiktoken kodlamasını `openaipublic.blob.core.windows.net` adresinden indirir. Kısıtlı ağlarda bu host'a izin verilmeli ya da `CUSTOM_TIKTOKEN_CACHE_DIR` önceden doldurulmalıdır. Aksi hâlde LLM çağrıları `LLM_CONNECTION` olarak sınıflanır (bu ortamda gözlendi).

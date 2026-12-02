# H6-02 / #46 — H6-03, H6-05 ve H6-07 için teknik devir notları

## H6-03 (#47) — üretilen testlerin ve çalışma sonuçlarının kaydı

Aşağıdakiler `main` @ `e2cd058` + bu düzeltme branch'i üzerinde kod okunarak ve ORM iç gözlemiyle (`apps.get_models()`) doğrulandı. H6-02 yeni model veya migration **oluşturmadı**. Son migration `core/0003_analysisrun_generated_status`.

### Mevcut ORM modelleri (`backend/core/models/`)

| Model (tablo) | İlişki | H6-03 için önemli alanlar ve kısıtlar | Bugün kim yazıyor |
|---|---|---|---|
| `Project` (`projects`) | `owner → User` | `validation_status`; sahiplik `core/auth/permissions.py` | API |
| `AnalysisRun` (`analysis_runs`) | `project → Project` (CASCADE) | `status`, `method`, `llm_provider`, `llm_model`, `fallback_enabled`, `celery_task_id` (tekil), `requirements_snapshot`, `ast_results` (boş), `processing_metadata`, `coverage_percent` (boş), `error_code`, `error_message`, `started_at`/`finished_at`. Kısıtlar: proje başına tek aktif analiz, `finished_iff_terminal`, `failure_has_error_code`, `queued_not_started` | API + `core.tasks.run_test_generation` |
| `GeneratedTest` (`generated_tests`) | `analysis_run` (CASCADE), `endpoint` (SET_NULL, boş) | Doğal anahtar `(analysis_run, test_module, test_name)` tekil; `generation_method`, `requirement_code`, `role`, `expected_status`, `source_code`, `code_sha256`, `validation_status`, `validation_errors`, `repair_count` (0–1), `generation_metadata` | `core.tasks._persist_artifacts` |
| `TestExecution` (`test_executions`) | `generated_test` (CASCADE) | `(generated_test, attempt_number)` tekil; `status`, `observed_status`, `error_type`/`error_origin`, `duration_ms`, `output_excerpt`, `error_summary`, `result_details`; 16 tutarlılık kısıtı | **Kimse** (yürütme yok) |
| `LlmCall` (`llm_calls`) | `analysis_run`, `generated_test` | `provider`, `model`, `purpose` (`GENERATE`/`REPAIR`), token, gecikme, `status` (`SUCCESS`/`ERROR`/`QUOTA_EXCEEDED`/`TIMEOUT`) | **Kimse**; çağrılar yalnızca `processing_metadata.generation.llm_calls` listesinde |
| `Endpoint` (`endpoints`) | `analysis_run` | `(run, path, http_method)` tekil | **Kimse** (gerçek AST #76 açık) |
| `Report`, `SecurityFinding`, `ReferenceRequirement` | `analysis_run` / `project` | — | Rapor/bulgu üretimi yok; referanslar API'den |

### Üretim metadata'sı (bugün yazılan)

- `AnalysisRun.processing_metadata["generation"]` (`GenerationResult.summary_metadata()`, `core/generation/contracts.py`). İçerik: `method_requested`, `method_used`, `provider_used`, `model_used`, `fallback_applied`, `fallback_reason` (maskeli), `error_kind`, `inputs` (özet kaynağı, metot sayıları, referans kaynağı), `generated_count`, `diagnostics`, `llm_calls` (token/gecikme; sır yok).
- `AnalysisRun.processing_metadata["failure"]` = `{error_code, technical (maskeli, ≤1000), request_id}`. API'ye çıkmaz.
- `GeneratedTest.generation_metadata` = `{http_method, engine, endpoint_id, validation}`. Buradaki `validation`, H6-04 `ValidationResult.to_metadata()` çıktısıdır: `outcome`, `first_pass_outcome`, `repair_applied`, `repair_count`, `repair_reason`, `issues`, `reference_alignment`, `unverifiable_conditions`, `structure_info`.
- `GeneratedTest.validation_status` eşlemesi (`core/tasks.py::_map_validation`): `VALID`/`REPAIRED`/`UNVERIFIABLE` → `VALID`; referans uyumsuzluğu → `REJECTED_POLICY`; diğerleri → `INVALID_SYNTAX`; doğrulama yoksa `PENDING`.

### H6-03'ün kapatması gereken gerçek boşluklar

1. **İlk üretim kodu kayboluyor.** Düzeltme uygulandığında `source_code` alanına yalnızca düzeltilmiş kod yazılıyor (`repaired or a.source_code`). `first_pass_outcome` ve `repair_reason` var, ancak ilk ham kod ve hash'i saklanmıyor. "İlk üretim + teknik düzeltme" ayrımı için ayrı bir alan veya kayıt gerekir.
2. **`UNVERIFIABLE` → `VALID` eşlemesi** bilgi kaybettiriyor. Ayrıntı yalnızca `generation_metadata.validation.outcome` içinde duruyor; sorgulanabilir alan gerekebilir.
3. **`LlmCall` satırları yazılmıyor.** Model hazır, veri `processing_metadata` listesinde. `purpose=REPAIR` ayrımı ve `generated_test` bağlantısı kurulmalı.
4. **`TestExecution`, `coverage_percent`, `Endpoint` ve `ast_results` boş.** Yürütme ve AST henüz yok. `GENERATED` ≠ `COMPLETED`; `EXECUTING`/`COMPLETED` yalnızca gerçek Pytest koşusundan sonra yazılmalı.
5. **Tekrar teslim.** `GeneratedTest` güncellemesi `update_or_create` ile idempotent (eş zamanlı teslim dahil testli). `TestExecution` için `attempt_number` aynı ilkeyle kullanılmalı (yeniden teslimde yeni deneme mi, aynı deneme mi açıkça tanımlanmalı).

### Kullanılacak arayüzler ve entegrasyon noktaları

| Amaç | Dosya / arayüz |
|---|---|
| Üretim girişi | `core.generation.service.generate_tests(method, provider, model, fallback_enabled, limit)` → `GenerationResult` |
| Kalıcılaştırma noktası | `core/tasks.py::run_test_generation` adım 3 (tek `transaction.atomic` + `select_for_update`); `_persist_artifacts(run, result)` |
| Hata kaydı | `core.tasks.mark_run_failed(run_id, error_code, message=None, *, technical=None, metadata=None)` (terminal kayda dokunmaz) |
| Hata kodları | `core/generation/failures.py` (`FAILURE_MESSAGES`, `LLM_KIND_CODES`, `llm_error_code`, `failure_message`); API kodları `core/api/errors.py::ERROR_CATALOG` |
| Sağlayıcı/model | `AnalysisRun.llm_provider/llm_model` (istenen); `processing_metadata.generation.provider_used/model_used` (kullanılan) |
| İlerleme | `core/progress.py::execution_progress` / `latest_executions` (`TestExecution`'dan türetilir; yoksa `percent=None`) |
| Maskeleme | `core.security.redaction.redact` / `redact_data`; log filtresi `core.security.logging.RedactingFilter`. Kaydedilen her serbest metin (stdout/stderr, sağlayıcı mesajı) önce bundan geçmeli |
| Sahiplik | `core/auth/permissions.py` (model → sahip yolu eşlemesi; `LlmCall` zaten tanımlı) |

| Konu | Mevcut durum | H6-03 için öneri |
|---|---|---|
| Durum tutarlılığı | Proje satırı kilidi + tek-aktif-analiz kısıtı; geçersiz istek kayıt oluşturmaz | Yürütme tetikleme API'si aynı kalıpla yazılmalı: kilit → kayıt → commit sonrası yayın → 503 |
| Teknik hata ayrıntısı | `processing_metadata["failure"]` | API dışı ayrı bir olay/log tablosu düşünülebilir; `request_id` sunucu logu ile eşleşir |

## H6-05 — bilimsel hata analizi ve senaryo genişletme

- Benzersiz üretim senaryosu **55**, hedef ≥ 100. Doğrulanmış envanter ve **en az 45 yeni senaryo için uygulanabilir plan**: `test-kapsami-ve-senaryo-sayilari.md` §5.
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

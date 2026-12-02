# H6-03 / #47 — Üretilen testlerin ve çalışma sonuçlarının kaydı

AI tarafından üretilen Pytest testleri, üretim/doğrulama metadata'sı ve LLM çağrı kayıtları PostgreSQL'de
izlenebilir biçimde saklanır; salt-okunur sorgulama API'leri ile sahiplik korunarak sorgulanır.

## Ne eklendi / değişti

- **Şema:** `generated_tests.original_source_code` (migration `0004`) — düzeltme uygulandığında ilk üretim
  kodu ayrı saklanır (`source_code` düzeltilmiş koddur). Ayrıntı: `docs/database/schema_changes_h6_03.md`.
- **Kalıcılık (`core/tasks.py`):** `_persist_artifacts` ilk üretim kodunu saklar ve **`LlmCall`** satırlarını
  yazar (purpose=GENERATE, sağlayıcı/model/token/gecikme, `generated_test` bağlantısı; idempotent). İstem/
  anahtar saklanmaz; serbest metinler maskelenir.
- **Sorgulama API'leri:** `GET /api/generated-tests/` (liste, metadata — ağır `source_code` hariç) ve
  `GET /api/generated-tests/{id}/` (detay: kaynak kod, `original_source_code`, doğrulama ayrıntısı, yürütme
  denemeleri). Sahiplik `OwnedQuerysetMixin` ile; `?analysis_run=` ve `?validation_status=` filtreleri.
  OpenAPI'de `Analiz İşlemleri` etiketiyle belgelenir.

## Ayrımlar (akademik dürüstlük)

- **Üretim/doğrulama durumu** (`GeneratedTest.validation_status`, `repair_count`, `generation_metadata`) ile
  **yürütme durumu** (`TestExecution`: PENDING/RUNNING/PASS/FAIL/ERROR/TIMEOUT) **ayrıdır**.
- Gerçek test **yürütmesi** entegre olmadığından `TestExecution` boştur; `latest_execution_status` boş döner.
  Yürütülmemiş test PASS/COMPLETED gösterilmez; `AnalysisRun` `GENERATED` olur, `COMPLETED` değil.
- İlerleme (`core/progress.py`) `TestExecution`'dan türetilir; kayıt yoksa `percent=None` (yanıltıcı 0 yok).

## Kanıt

- Örnek sorgu yanıtları (gerçek koşudan, rollback ile): [`ornek-sorgu-yanitlari.json`](ornek-sorgu-yanitlari.json)
  (üretici: `backend/core/generation/examples/generate_query_samples.py`).
- Testler: `backend/core/tests/test_generation_persistence.py` (ilk üretim/düzeltme ayrımı, LlmCall,
  idempotentlik), `test_generated_test_api.py` (sahiplik, filtreler, alanlar, sır yok), `test_openapi.py`.

## Sınırlılıklar / sonraki

Gerçek test yürütmesi, `Endpoint`/`ast_results` doldurma ve `coverage_percent` bu kapsamda yoktur (gerçek AST
#76, uçtan uca #50). `LlmCall.purpose=REPAIR` bu kapsamda üretilmez (düzeltme deterministiktir, LLM çağırmaz).

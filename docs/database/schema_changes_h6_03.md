# Şema değişiklikleri — H6-03 / Issue #47

AI üretilen testlerin ve çalışma sonuçlarının kalıcılaştırılması kapsamında kanonik veri modeline yapılan
değişiklikler. Mevcut şema (H4-01) saklama alanlarını büyük ölçüde karşıladığından değişiklik **minimaldir**.

## `generated_tests.original_source_code` — yeni alan

**Migration:** `backend/core/migrations/0004_generatedtest_original_source_code.py`

`GeneratedTest`'e `original_source_code` (`text`, `NOT NULL DEFAULT ''`) eklendi. Sınırlı otomatik düzeltme
(H6-04) uygulandığında **ilk üretim kodu** bu alanda saklanır; `source_code` düzeltilmiş kodu tutar. Düzeltme
olmadıysa alan boştur (o durumda `source_code` zaten ilk üretimdir). Böylece issue'nun istediği "ilk üretim
çıktısı ile düzeltilmiş çıktının ayırt edilebilmesi" sağlanır. Mevcut satırlar için varsayılan `''`; migration
boş/dolu veritabanında güvenle uygulanır (yalnızca alan ekler).

## `generated_tests.validation_status` — yeni değer: `UNVERIFIABLE`

**Migration:** `backend/core/migrations/0005_generatedtest_validation_status_unverifiable.py`

`TestValidationStatus`'a `UNVERIFIABLE` ("Doğrulanamadı (statik kesinleşmedi)") eklendi ve
`ck_generated_tests_validation_status_valid` kısıtı güncellendi. Önceden #48 `UNVERIFIABLE` sonucu
`VALID`'e eşleniyordu; bu, statik olarak **kesinleştirilemeyen** testi "başarılı doğrulandı" gibi
gösteriyordu (H6-02 denetim bulgusu). Artık dört durum ayrıdır: `PENDING` (doğrulama yapılmadı),
`VALID` (başarılı), `INVALID_SYNTAX`/`REJECTED_POLICY` (başarısız), `UNVERIFIABLE` (kesinleşmedi).
`REPAIRED` → `VALID` (düzeltme sonrası geçerli) korunur. Yalnızca `VALID` testler yürütmeye kesin
uygundur; `UNVERIFIABLE` geçerli sayılmaz (yürütme kesinleştirir).

## Davranış değişiklikleri (şema değişmeden)

- **`llm_calls` artık doldurulur.** Model H4-01'de vardı ama yazılmıyordu; H6-03'te üretim sırasındaki her
  LLM çağrısı `LlmCall` satırına yazılır (`purpose=GENERATE`, sağlayıcı/model/token/gecikme, `status=SUCCESS`,
  ilgili `generated_test` bağlantısı). İstem/anahtar saklanmaz; serbest metinler maskeleme (`core.security.
  redaction`) üzerinden geçer. Tekrar kalıcılaştırmada çalıştırmanın çağrıları temizlenip yeniden yazılır
  (çoğaltma yok). **LLM yolu hata verdiğinde** (fallback uygulansın ya da uygulanmasın) ayrıca bir HATA
  `LlmCall`'ı yazılır: durum `ERROR`/`QUOTA_EXCEEDED`/`TIMEOUT` (hata sınıfından), maskeli `error_message`;
  sağlayıcının dönmediği token/süre **boş** bırakılır (uydurulmaz).
- **Sorgulama API'si eklendi:** salt-okunur `GET /api/generated-tests/` ve `/{id}/` (sahiplik filtreli;
  `?analysis_run=`, `?validation_status=`). Şema (OpenAPI) `Analiz İşlemleri` etiketiyle belgelendi.

## Değişmeyenler (yürütme henüz yok)

`TestExecution`, `Endpoint`, `coverage_percent` ve `ast_results` bu kapsamda **boş** kalır (gerçek test
yürütmesi ve gerçek AST #76/#50 kapsamındadır). `GENERATED ≠ COMPLETED`; gerçekte yürütülmemiş testler için
PASS/FAIL/ERROR/TIMEOUT veya COMPLETED üretilmez. `TestExecution` durumları (PENDING/RUNNING/PASS/FAIL/ERROR/
TIMEOUT) ve ilerleme altyapısı (`core/progress.py`) yürütme entegre edildiğinde kullanılmak üzere hazırdır.

## Kanonik dosyalarda güncellenen yerler

- `database_schema.sql`: `generated_tests.original_source_code` sütunu.
- `data_dictionary.md`: `generated_tests` alan listesi (`original_source_code`).

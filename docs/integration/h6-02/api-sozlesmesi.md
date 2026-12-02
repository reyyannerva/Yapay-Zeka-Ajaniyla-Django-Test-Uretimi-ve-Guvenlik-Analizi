# H6-02 / #46 — API doğrulama ve hata yönetimi sözleşmesi

Kapsam: test üretimi API'si (`POST /api/analysis-runs/`), referans gereksinim API'si
(`/api/reference-requirements/`) ve bütün `/api/` hata yanıtları.

## 1. Standart hata gövdesi

Her `/api/` hata yanıtı (HTTP ≥ 400) aynı yapıyı taşır:

| Alan | Ne zaman | Açıklama |
|---|---|---|
| `code` | her zaman | Makine tarafından okunabilir kod (bkz. §3) |
| `detail` | her zaman | Kullanıcıya gösterilebilir güvenli mesaj; ham istisna metni, yığın izi veya sunucu yolu içermez |
| `errors` | alan doğrulama hatalarında | Alan adı → hata iletileri. İç içe alanlar korunur (ör. `specification.method`) |
| `request_id` | 5xx yanıtlarında | Sunucu logundaki kayıtla eşleştirme için. Her `/api/` yanıtı ayrıca `X-Request-ID` başlığını taşır |
| ek alanlar | duruma göre | `retry_after_seconds` (429), `error_code` + `analysis_run` (503 kuyruk hatası, H6-01 sözleşmesi), `locked_until` (hesap kilidi) |

**Geriye dönük uyumluluk (H5-03 frontend):**
- Eski alanların hiçbiri kaldırılmadı. Alan hataları gövdenin üst düzeyinde de kalır; `errors` aynı bilgiyi ayrı bir anahtarda taşır.
- Mevcut `code` değerleri değiştirilmez: SimpleJWT `token_not_valid` (frontend token yenileme mantığı buna bağlı) ve hesap kilidinin `account_locked` kodu korunur.
- Frontend `flattenFieldErrors` fonksiyonu yalnızca ayrılmış üst düzey anahtarları (`code`, `errors`, `request_id`, `retry_after_seconds`) atlayacak şekilde güncellendi.

**Uygulama:**
- `core.api.errors.standardize_error_body` tek kaynaktır. Bunu DRF `EXCEPTION_HANDLER`, view'ların doğrudan döndürdüğü hata yanıtları için `StandardErrorMiddleware`, `/api/` için JSON 404/500 işleyicileri ve OpenAPI örnekleri kullanır.
- OpenAPI örnekleri aynı fonksiyondan geçtiği için belge ile gerçek yanıt birebir aynıdır; `test_openapi.py` ve `test_h6_02_success_openapi.py` bunu gerçek isteklerle doğrular.

## 2. HTTP durum kodları

| Durum | `code` | Senaryo |
|---|---|---|
| 400 | `validation_error` | Eksik/null/boş alan, yanlış tür, bilinmeyen yöntem/sağlayıcı/model, kabul edilmeyen alan, başkasının ya da var olmayan proje kimliği, çelişkili referans, reddedilmiş arşiv |
| 400 | `parse_error` | Bozuk JSON (ayrıştırıcı satır/sütun ayrıntısı dönmez) |
| 400 | `bad_request` | Gövdesinde yalnızca `detail` olan diğer 400'ler (ör. çıkışta eksik `refresh`) |
| 401 | `not_authenticated` / `authentication_failed` / `token_not_valid` | Token yok / hatalı giriş / geçersiz-süresi dolmuş token |
| 403 | `permission_denied` | Yetki yetersiz (nesne bulunup sahiplik başarısızsa; mevcut politika) |
| 404 | `not_found` | Kayıt yok **veya başkasına ait** (varlık ifşa edilmez); `/api/` altında eşleşmeyen yol |
| 405 | `method_not_allowed` | Ör. `PUT/PATCH/DELETE /api/analysis-runs/{id}/` |
| 409 | `active_run_exists` | Projede aktif analiz var; eş zamanlı isteklerde de yalnızca bir kayıt oluşur |
| 409 | `conflict` | Projede aktif analiz varken projeyi silme (H4-03) |
| 413 | `payload_too_large` | `DATA_UPLOAD_MAX_MEMORY_SIZE` aşıldı / arşiv boyut sınırı |
| 415 | `unsupported_media_type` | Ör. `text/plain` gövde |
| 429 | `throttled` / `account_locked` | Analiz başlatma sınırı (`ANALYSIS_CREATE_THROTTLE_RATE`, varsayılan 60/saat), giriş sınırı, hesap kilidi |
| 500 | `internal_error` | Beklenmeyen hata. Ayrıntı yalnızca maskelenmiş sunucu logunda; yanıtta `request_id` |
| 503 | `queue_unavailable` | Görev kuyruğa alınamadı. Kayıt `FAILED`/`QUEUE_ERROR` olur ve `analysis_run` alanında döner |
| 503 | `llm_provider_unavailable` | LLM sağlayıcısı sunucuda yapılandırılmamış ve fallback kapalı (kayıt/görev oluşmaz) |

**İstek hatası ile arka plan görev hatası ayrımı:**
- 201 yanıtı görevin kabul edildiğini gösterir.
- Görev çalışırken oluşan hata (kota, zaman aşımı, geçersiz çıktı vb.) daha önce dönülmüş HTTP yanıtını değiştirmez; `AnalysisRun.error_code` / `error_message` alanlarından izlenir (§4).

## 3. Test üretimi isteği doğrulaması (`AnalysisRunCreateSerializer` + `core.generation.policy`)

| Kural | Hata alanı / kodu |
|---|---|
| Yalnızca `project`, `method`, `llm_provider`, `llm_model`, `fallback_enabled` kabul edilir. `owner`, `user`, `status`, `api_key`, `base_url`, `celery_task_id`… sessizce yok sayılmaz, reddedilir | `<alan>`: "Bu alan kabul edilmez." |
| `project`: zorunlu, tam sayı, **kullanıcının** projesi | Başkasınınki ve var olmayan proje aynı mesajı alır |
| Proje arşivi `INVALID` ise üretim başlatılamaz | `project` (`project_not_ready`) |
| Projenin aktif ACCESS_RULE kuralları çelişkisiz olmalı | `project` (`reference_conflict`) |
| `method`: `RULE_BASED` \| `DIRECT_LLM` \| `HYBRID` (büyük/küçük harf dönüştürülmez) | `method` |
| `RULE_BASED`'de `llm_provider`/`llm_model` verilmez | `llm_provider` |
| LLM yöntemlerinde ikisi de zorunlu | `llm_model` |
| `llm_provider`: `GROQ` \| `GEMINI` \| `OLLAMA` | `llm_provider` |
| `llm_model` en fazla 100 karakter, yalnızca `[A-Za-z0-9._:/-]`; URL (`://`), yol (`..`, `\`) veya boşluk içeremez | `llm_model` (`invalid_model_format`) |
| `llm_model` başka sağlayıcının önekini taşıyamaz (ör. `GROQ` + `gemini/…`) | `llm_model` (`provider_model_mismatch`) |
| `llm_model` sunucu tarafı izin listesinde olmalı (öneksiz karşılaştırılır; `groq/` öneki normalize edilir) | `llm_model` (`model_not_allowed`; mesaj izinli modelleri listeler) |
| `fallback_enabled`: boolean (null değil) | `fallback_enabled` |
| Sağlayıcı yapılandırılmamış ve `fallback_enabled=false` | 503 `llm_provider_unavailable` |

İstemci API anahtarı, servis adresi veya dosya yolu gönderemez. Sağlayıcı yapılandırması yalnızca sunucudaki `settings.LLM_PROVIDERS` (H6-01) üzerinden okunur.

### Sağlayıcı/model izin listesi

Varsayılanlar `backend/config/settings.py` dosyasındadır ve ortam değişkenleriyle değiştirilebilir:

| Sağlayıcı | Ortam değişkeni | Varsayılan izinli modeller |
|---|---|---|
| Groq | `GROQ_ALLOWED_MODELS` | `GROQ_MODEL` (varsayılan `openai/gpt-oss-120b`) |
| Gemini | `GEMINI_ALLOWED_MODELS` | `GEMINI_MODEL` (varsayılan `gemini-1.5-flash`) |
| Ollama | `OLLAMA_ALLOWED_MODELS` | `OLLAMA_MODEL` (varsayılan `llama3`) |

**Model notu:**
- Proje isterleri Groq **Llama 3.3 70B** modelini varsayılan olarak tanımlar. H6-01'in gerçek varsayılanı `openai/gpt-oss-120b`'dir; H5-04/H5-05 deneylerinin modeli de budur.
- 2026-12-02 tarihli Groq `/models` listesinde `llama-3.3-70b-versatile` yoktur. Bu yüzden varsayılan izin listesine **alınmadı**: seçilseydi, fallback açıkken (frontend varsayılanı) istek sessizce kural tabanlı üretime düşerdi ve kullanıcı bunu API'den göremezdi.
- Yönetici `GROQ_ALLOWED_MODELS` ile ekleyebilir. Eklenir ve sağlayıcıda yoksa görev `LLM_MODEL_NOT_FOUND` olarak sınıflandırılır; bu, gerçek Groq ile doğrulandı (R-08).
- Sessiz model değişimi yapılmaz. Frontend örnek metni `ör. openai/gpt-oss-120b` olarak güncellendi.

## 4. Arka plan görev hataları (`AnalysisRun.error_code`)

`error_message` API'de görünür ve **her zaman** `core.generation.failures` kataloğundaki güvenli mesajdır. Teknik ayrıntı maskelenip kısaltılarak API'de gösterilmeyen `processing_metadata["failure"]` alanına ve sunucu loguna yazılır.

| `error_code` | Kaynak | Fallback açıkken |
|---|---|---|
| `QUEUE_ERROR` | Görev kuyruğa alınamadı (API 503) | — |
| `LLM_AUTH` | 401/403, yapılandırılmamış sağlayıcı | Kural tabanlıya düşülür (`GENERATED`, `fallback_applied`) |
| `LLM_QUOTA` / `LLM_RATE_LIMIT` | 429 / kota (mesajdaki işaretlere göre ayrılır) | 〃 |
| `LLM_TIMEOUT` / `LLM_CONNECTION` / `LLM_UNAVAILABLE` | Zaman aşımı / bağlantı / 5xx | 〃 |
| `LLM_MODEL_NOT_FOUND` | 404 / model yok | 〃 |
| `LLM_BAD_REQUEST` | 400/422, bağlam penceresi, içerik politikası | 〃 |
| `LLM_INVALID_OUTPUT` | `DIRECT_LLM`'de hiçbir çıktı geçerli Pytest değil | 〃 (`HYBRID`'de H6-01 senaryo bazlı ikame politikası geçerli) |
| `LLM_ERROR` | Sınıflandırılamayan sağlayıcı hatası | 〃 |
| `AST_NOT_AVAILABLE` / `AST_NO_ENDPOINTS` / `AST_INVALID` / `AST_PROJECT_MISMATCH` | Endpoint özeti doğrulaması (§5) | — (girdi hatası) |
| `REFERENCE_INVALID` | Bağımsız referans/senaryo verisi geçersiz veya boş | — |
| `GENERATION_EMPTY` | Hiç test üretilmedi | — |
| `TASK_TIMEOUT` | Celery soft time limit | — |
| `TASK_ERROR` | Beklenmeyen görev/kalıcılık hatası (Celery'ye de yükseltilir) | — |

**Fallback (H6-01) uyumu:**
- Fallback mekanizması yeniden yazılmadı.
- Başlangıçta istenen yöntem (`method_requested`), kullanılan yöntem (`method_used`), sağlayıcı/model, `fallback_applied` ve sınıflandırılmış `error_kind`, `processing_metadata["generation"]` alanında izlenir.
- Fallback kapalıyken başarısız LLM yolu artık **0 testle `GENERATED` olmaz**, ilgili `LLM_*` koduyla `FAILED` olur. H6-01'deki yanıltıcı başarı giderildi.
- Geçersiz kullanıcı girdisi fallback ile gizlenmez; istek düzeyinde reddedilir.
- H6-04'ün en fazla bir düzeltme sınırına dokunulmadı.

## 5. AST/endpoint özeti ve referans JSON

**Endpoint özeti** (`core.generation.inputs.validate_endpoint_summary`):
- Sözleşme H3-04'ün `endpoint_summary.schema.json` dosyasıdır; şema ve yapı kontrolleri H3-04 yükleyicisiyle yeniden kullanılır.
- Sınıflar:
  - `AST_NOT_AVAILABLE`: özet yok.
  - `AST_NO_ENDPOINTS`: endpoint yok ya da 5 metottan hiçbiri yok. HEAD/OPTIONS/TRACE uyarı olarak raporlanır, üretime alınmaz.
  - `AST_INVALID`: şema ihlali, yinelenen `endpoint_id`, aynı yol+metodun iki endpoint'te tanımlı olması, yol parametresi uyuşmazlığı.
  - `AST_PROJECT_MISMATCH`: özet başka bir projeye ait.
- Kimlik doğrulama/izin bilgisi eksikse varsayılan değer **atanmaz**; özet reddedilir.
- Özetin kaynağı (`manual_fixture_metadata` / `ast_analysis`) üretim metadata'sına yazılır. Gerçek AST (#76) tamamlanana kadar kaynak `manual_fixture_metadata`'dır ve gerçek kaynak kod analizi olarak sunulmaz.

**Referans gereksinimleri** (`ReferenceRequirementAPISerializer`, `AccessRuleSpecificationSerializer`):
- `method` yalnızca GET/POST/PUT/PATCH/DELETE (H4 kısıtı korunur).
- `endpoint` `/` ile başlar; boşluk veya URL şeması içeremez.
- Rol adları 1-50 karakter `[\w-]`; durum kodları 100-599.
- Tanımsız `specification` anahtarı reddedilir.
- Aynı projede aktif ACCESS_RULE'lar arasında aynı uç nokta + metot + rol için **farklı beklenen durum** (çelişki) veya birebir **tekrarlanan kural** reddedilir.
- Tamamlayıcı roller ve pasif kurallar serbesttir.
- Ground truth modelin çıktısına göre değiştirilmez. Mühürlü H3-03 test kümesi açılmadı.

## 6. Hassas bilgi maskeleme (`core.security`)

- `redact()` iki katmanlı çalışır:
  - Çalışan yapılandırmadaki gerçek gizli değerler: `SECRET_KEY`, Groq/Gemini anahtarları, DB/SMTP parolası, broker URL parolası.
  - Desenler: `gsk_`, `AIza`, `sk-`, JWT, `Authorization`/`Bearer`, `password=…`/`api_key=…`, URL içindeki `kullanıcı:parola@`.
- Hata gövdesindeki bütün metinler (kullanıcının gönderdiği değerin yankılandığı doğrulama mesajları dahil) maskelenir.
- `RedactingFilter` logları maskeler (mesaj, argümanlar ve yığın izi); teşhis bilgisi (istisna türü, izleme) korunur. Her log satırında `request_id` bulunur.
- Testler gerçek gizli değer kullanmaz; sentetik canary değerlerin yanıt, `AnalysisRun` kaydı ve loglarda bulunmadığını doğrular.

## 7. Celery / Redis

- **Yarış koşulu:** kayıt, proje satırı `SELECT … FOR UPDATE` ile kilitlenerek oluşturulur. Eş zamanlı ikinci istek 409 alır; veritabanının "proje başına tek aktif analiz" kısıtı son güvencedir. Önceden bu durumda 500 riski vardı ve DRF'nin otomatik doğrulayıcısı anlamsız bir 400 mesajı veriyordu.
- **Yayın sırası:** görev, kayıt **commit edildikten sonra** yayınlanır; işçi commit edilmemiş veriyi okumaz (test ile doğrulandı). `ATOMIC_REQUESTS` kapalı olmalıdır (testle korunur).
- **Kuyruk hatası:**
  - Yanıltıcı başarı dönülmez: 503 + `FAILED`/`QUEUE_ERROR`.
  - Yayın sonucu belirsiz kalırsa (mesaj gitmiş ama istisna dönmüş olabilir) kayıt `FAILED` olur. İşçi terminal kaydı atlar, böylece çift işlem oluşmaz.
- Görev `ignore_result=True` ile çalışır; sonuç PostgreSQL'de tutulur. Redis kapalıyken API yanıtı ~19 sn yerine ~0,6 sn'de döner (gerçek Redis ile ölçüldü).
- Yayınlama yeniden denemesi sınırlıdır: `CELERY_PUBLISH_MAX_RETRIES` (varsayılan 2) ve `CELERY_BROKER_CONNECTION_TIMEOUT` (varsayılan 3 sn).
- **Tekrar teslim:** `acks_late` nedeniyle görev yeniden teslim edilirse terminal kayıt atlanır; aktif kayıtta üretilen testler doğal anahtarla güncellenir ve çoğaltılmaz.

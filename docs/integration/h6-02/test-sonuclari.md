# H6-02 / #46 — Test sonuçları (2026-12-02)

> **Güncelleme (nihai denetim):** Backend 725 geçti/3 atlandı (H6-02: 231), frontend 261, H5-03 E2E **30/30**, gerçek entegrasyon 13/13 (yeniden koşuldu). Ayrıntı: [nihai-denetim.md](nihai-denetim.md). Aşağıdaki tablo PR #102 anındaki sonuçlardır.

Ortam: Linux · Python 3.13 · Django 5.2 · DRF · PostgreSQL 16 · Redis 7 · Celery 5.7 / kombu 5.7 ·
redis-py 8.2 · Node 22 / Vitest. Bütün sonuçlar bu ortamda gerçekten çalıştırılmış komutların çıktısıdır.

## 1. Özet

| Paket | Başlangıç (değişiklik öncesi) | Son |
|---|---|---|
| Backend (`backend/`, PostgreSQL) | 494 geçti, 3 atlandı | **719 geçti, 3 atlandı**, 0 başarısız |
| └ H6-02 yeni testleri | — | **225 geçti** |
| Frontend (Vitest) | 255 | **260 geçti** (+5); `tsc --noEmit` temiz; `npm run build` başarılı |
| H6-04 doğrulama (`agent/test_generation/validation`) | 34 | 34 |
| H3-04 kural tabanlı · H3-05 LLM · H3-06 değerlendirme | 132 · 26 · 86 | 132 · 26 · 86 |
| H3-02 EDA · H5-04 · H5-05 | 67 · 17 · 44 | 67 · 17 · 44 (+ bağımsız metrik çapraz kontrolü: uyuşuyor) |
| `manage.py check` / `makemigrations --check` | temiz / değişiklik yok | temiz / değişiklik yok (**yeni migration yok**) |
| Gerçek entegrasyon (`real_integration.py --groq`) | — | **13/13** |
| H5-03 tarayıcı E2E (`e2e/h5-03/run.sh`) | **27/30** (değişiklik öncesi `main`) | **27/30** — aynı 3 adım, aynı neden (§4) |

Atlanan 3 test H6-01'in canlı Groq testleridir. Test ortamında `GROQ_API_KEY` tanımlı olmadığı için atlanırlar. Gerçek Groq ayrıca §3'te sınandı.

## 2. H6-02 test grupları

| Grup | Dosya | Vaka | Ne doğrulanır |
|---|---|---|---|
| Girdi doğrulama | `test_h6_02_request_validation.py` | 35 | Eksik/null/boş/yanlış tür/bilinmeyen değer, korumalı ve bilinmeyen alanlar, boş gövde, liste gövde, bozuk JSON, 415, 413, güvensiz model dizeleri, reddedilmiş arşiv; her vakada **kayıt yok + görev yok** |
| Sahiplik | `test_h6_02_ownership.py` | 16 | İki kullanıcı: başkasının projesi/analizi/referansı (400/404, aynı gövde, içerik sızmaz), 405, anonim 401, `token_not_valid` korunur, referans başka projeye taşınamaz |
| Sağlayıcı/model | `test_h6_02_provider_model.py` | 20 | Groq/Gemini/Ollama geçerli kombinasyonlar, önek normalizasyonu, izinsiz/uyumsuz model, yöntem↔sağlayıcı tutarlılığı, yapılandırılmamış sağlayıcı 503 / fallback ile 201, izin listesinin yapılandırılabilirliği, kural tabanlıda LLM istemcisi kurulmaması |
| AST ve referans | `test_h6_02_ast_reference.py` | 39 | Gerçek fixture özeti (5 metot, `manual_fixture_metadata`), yok/boş/bozuk/yinelenen/uyumsuz özet, görevde `AST_INVALID`; referansta 5 metot pozitif, 5 negatif, 9 şartname kuralı, çelişki/tekrar, güncellemede çelişki, eski çelişkili kayıtların üretimi durdurması |
| LLM hataları (mock) | `test_h6_02_llm_errors.py` | 35 | 16 istisna türünün sınıflandırılması, maskeleme, 7 hata türünde fallback izi, fallback kapalıyken başarısızlık, geçersiz çıktı, hibrit ikame, görev düzeyinde `LLM_*` kodları ve güvenli mesajlar |
| Celery ve durum | `test_h6_02_celery_state.py` | 23 | 3 broker hatası türü → 503 + `FAILED`, sonradan yeni istek, eager görev hatası ≠ kuyruk hatası, 409 + tek görev, terminal sonrası yeni istek, **iki PostgreSQL bağlantısıyla eş zamanlı istek**, **commit sonrası yayın**, terminal/eksik kayıt atlama, `TASK_TIMEOUT`, `TASK_ERROR`, `GENERATION_EMPTY`, yeniden teslimde çoğaltma yok, `ignore_result`, sınırlı yayın yeniden denemesi, redis-py/kombu uyumu |
| Hata formatı ve sızıntı | `test_h6_02_error_format_leakage.py` | 27 | Desen ve değer tabanlı maskeleme, log filtresi (mesaj + yığın izi), standart gövde, kodların korunması, yankılanan gizli değer, `X-Request-ID`, güvenli 500, JSON 404, 429 + `retry_after_seconds`, 403, H5-03 sözleşmesi, `FAILED` kayıtta ham istisna yok |
| Başarılı akış ve OpenAPI | `test_h6_02_success_openapi.py` | 7 | Durum kodlarının belgelenmesi, **belgelenen örnek = gerçek yanıt**, eager uçtan uca üretim (5 metot, ≤1 düzeltme), 201 gövdesinin değişmemesi |
| İnceleme düzeltmeleri | `test_h6_02_review_fixes.py` | 23 | Bağımsız incelemede bulunan hataların regresyonları (§5) |
| Frontend | `frontend/src/lib/api/errors.test.ts` | 5 | Yeni gövde anahtarlarının alan hatası sayılmaması, eski biçim, 409 mesajı |

**Mock ve gerçek ayrımı:**
- `test_h6_02_llm_errors.py` sahte sağlayıcı istemcisi kullanır.
- Celery testleri `.delay` casusu veya `.apply()` (eager) kullanır.
- Eş zamanlılık ve commit-sonrası-yayın testleri gerçek PostgreSQL bağlantılarıyla (`transaction=True`, iki thread) çalışır.
- Gerçek broker, worker ve sağlayıcı yalnızca §3'tedir.

## 3. Gerçek bileşenlerle entegrasyon (`scripts/real_integration.py --groq`)

Bileşenler: Django `runserver`, PostgreSQL, **gerçek Redis**, **gerçek Celery worker** (ayrı süreç), H6-01 servisi, H6-04 doğrulama, **gerçek Groq** (`openai/gpt-oss-120b`).
- Mock veya eager kullanılmadı.
- Kayıt: [`evidence/real_integration_results.json`](evidence/real_integration_results.json).

| # | Senaryo | Sonuç |
|---|---|---|
| R-00 | Backend PostgreSQL'e, broker gerçek Redis'e bağlı | PASS |
| R-01 | İki kullanıcı JWT ile giriş | PASS |
| R-02 | B, A'nın projesinde üretim başlatamaz; kayıt oluşmaz | PASS (400) |
| R-03 | 4 geçersiz istek (yöntem, model, `api_key`, bozuk JSON) → 400; kayıt yok | PASS |
| R-04 | Geçerli istek → 201 `QUEUED` + `celery_task_id` + `X-Request-ID` | PASS (0,17 sn) |
| R-05 | Aktif analiz varken ikinci istek → 409 | PASS |
| R-06 | Gerçek worker görevi işledi → `GENERATED`, 38 test | PASS |
| R-07 | Eş zamanlı iki istek → 201 + 409, tek kayıt | PASS |
| R-08 | Gerçek Groq: izin listesine eklenmiş ama sağlayıcıda olmayan model (`llama-3.3-70b-versatile`) → `LLM_MODEL_NOT_FOUND` | PASS |
| R-09 | Gerçek Groq: 3 senaryo LLM üretimi (gerçek broker + worker). Kota için kayıt ORM ile oluşturulup görev `limit=3` ile yayınlandı; API doğrulaması R-02..R-08'de sınandı | PASS |
| R-10 | Redis durduruldu → 503 `queue_unavailable`, kayıt `FAILED`/`QUEUE_ERROR` | PASS (**0,58 sn**; düzeltmeden önce 19 sn) |
| R-11 | API/worker loglarında parola, JWT veya canary anahtar yok | PASS |
| R-12 | Sahte Gemini anahtarıyla gerçek çağrı → `LLM_AUTH`; anahtar worker logunda ve hata kaydında yok | PASS. Not: ham hata metni anahtarı içermedi, yani maskeleme bu koşuda fiilen tetiklenmedi; maskeleme birim testleriyle doğrulanır |

**Bu prova sırasında bulunan gerçek sorunlar:**
1. H6-01'in `redis>=5,<6` sınırı nedeniyle temiz kurulumda Celery gerçek Redis'e görev yayınlayamıyordu (`kombu VersionMismatch`). Bu durumda bile yanıt yanıltıcı başarı değil 503 oldu; H6-02 hata yönetimi çalıştı. Bağımlılık `celery[redis]` olarak düzeltildi.
2. Geliştirme veritabanında H6-01 migration'ı (`0003`) uygulanmamıştı; `migrate` çalıştırıldı.
3. Broker kapalıyken 19 sn bekleme → `ignore_result=True`.
4. LiteLLM'in tiktoken indirmesi ağ politikasınca engellendiğinden LLM çağrıları `LLM_CONNECTION` olarak sınıflandı (doğru sınıf). `openaipublic.blob.core.windows.net` ortam ayarına eklendikten sonra gerçek çağrılar başarılı oldu.

## 4. H5-03 tarayıcı E2E: önceden var olan 3 başarısızlık

`bash e2e/h5-03/run.sh` hem değişiklik öncesi `main`'de (`46e37b4`, ayrı worktree) hem bu branch'te **27/30** sonuç verdi. Başarısız adımlar aynı:

| Adım | Neden |
|---|---|
| E2E-11-13 (analiz kaydı) | H6-01'den beri analiz oluşturma görevi Celery'ye yayınlıyor. E2E betiği Redis başlatmıyor → kuyruk hatası; kayıt `QUEUE_ERROR` olur ve sayfa analiz detayına geçmez |
| E2E-19-22, E2E-23-25 | Analiz kaydı oluşmadığı için zincirleme |

**Tek fark:** bu branch'te tarayıcı konsolunda bir "503" kaynak hatası görünüyor. `main`'de aynı istek ~19 sn bekleyip frontend zaman aşımına düşüyordu; artık 0,6 sn'de 503 dönüyor. Kök neden aynıdır ve H6-02 kaynaklı değildir.

Önerilen takip (H5-03 E2E betiği, ayrı iş):
- Betiğe Redis + Celery worker eklenmeli.
- "Kuyrukta kalır" ve "aktif analizli silme 409" beklentileri H6-01 akışına (`GENERATED`) uyarlanmalı.

## 5. Bağımsız kod incelemesi ve düzeltmeler

Ayrı bir inceleme ajanı, orijinal issue ve bütün diff üzerinden inceleme yaptı. Bulguların hepsi ele alındı:

| Bulgu | Önem | Durum |
|---|---|---|
| RULE_BASED + boş `""` model/sağlayıcı → DB kısıtı → yanlışlıkla 409 | Önemli | Düzeltildi: boş değer `None`'a normalize ediliyor; yalnızca tek-aktif kısıtı 409'a çevriliyor |
| Referans çelişki filtresinde alt dize eşleşmesi (AR-1 ↔ AR-10) | Önemli | Düzeltildi: yapısal kod kümesi |
| H6-02 öncesi kaydedilmiş referanslar `is_active` ile bile güncellenemiyordu | Önemli | Düzeltildi: yeni katı kurallar yalnızca `specification` gönderildiğinde |
| Celery worker kök logger'ı devralıp maskeleme filtresini düşürüyordu | Önemli | Düzeltildi: `CELERY_WORKER_HIJACK_ROOT_LOGGER=False` + test |
| LLM çağrısı sırasında soft time limit `other` olarak sınıflanıyor, görev devam ediyordu | Önemli | Düzeltildi: `SoftTimeLimitExceeded` yeniden yükseltiliyor → `TASK_TIMEOUT` |
| Takılı aktif kayıt projeyi kalıcı 409'a kilitleyebiliyordu | Önemli | Düzeltildi: bayat kayıt `TASK_LOST` ile sonlandırılıyor |
| Ortam değişkeni biçimli gizli değerler, boşluklu parola, `@` içeren URL parolası maskelenmiyordu | Önemli | Düzeltildi |
| AST proje uyumu ve kullanıcı referansının üretimde kullanılmaması | Sınırlılık | Belgelendi (README "Sınırlılıklar", izlenebilirlik AC04) |
| OpenAPI dışa aktarımı eski, throttle önbelleği testler arası taşınıyordu | Önemli | Düzeltildi |
| Groq'ta artık olmayan Llama varsayılan izin listesindeydi | Küçük | Düzeltildi (frontend örnek metni dahil) |
| Günlük kota mesajının `rate_limit` sayılması | Küçük | Düzeltildi |
| 8 karakterden kısa yapılandırılmış değerlerin olağan metni maskelemesi | Küçük | Düzeltildi (alt sınır 8) |
| Zayıf düzeltme-sınırı testi; R-09 ve R-11 kanıtlarının kapsamı | Küçük | Test güçlendirildi; R-09 açıklaması dürüstleştirildi; R-11 canary ile genişletildi, R-12 eklendi |
| Eager modda görev hatası sezgisi; frontend'in 5xx ayrıntısını göstermemesi | Küçük | Belgelendi (geliştirme modu ve H5-03 istemci tasarımı) |

# H8-04 — Uygulama Loglama ve Hata İzleme Altyapısı (Issue #61)

Bu belge, Docker dağıtımında kullanıcı işlemlerinin, kaynak kod analizlerinin, AI test üretiminin, Celery
görevlerinin, sandbox yürütmesinin ve güvenlik analizinin nasıl izlendiğini açıklar. Belge şu konuları kapsar:

- log biçimi ve yapılandırma;
- olay kataloğu ve kayıtların ilişkilendirilmesi;
- hassas veri koruması;
- doğrulama sonuçları;
- hata izleme yönergeleri.

- Kod:
  - [`backend/core/observability.py`](../../../backend/core/observability.py): ortak biçim, bağlam kimlikleri, `log_event`.
  - [`backend/core/log_signals.py`](../../../backend/core/log_signals.py): Celery görevleri, AnalysisRun durum
    geçişleri ve kimlik doğrulama olayları.
  - [`backend/core/security/logging.py`](../../../backend/core/security/logging.py) ve
    [`redaction.py`](../../../backend/core/security/redaction.py): maskeleme.
  - [`backend/config/settings.py`](../../../backend/config/settings.py) (`LOGGING`),
    [`backend/docker/gunicorn.conf.py`](../../../backend/docker/gunicorn.conf.py),
    [`docker-compose.yml`](../../../docker-compose.yml).
- Otomatik testler: [`test_h8_04_logging.py`](../../../backend/core/tests/test_h8_04_logging.py).
- Dağıtım doğrulaması: [`e2e/h8-04/run.py`](../../../e2e/h8-04/run.py); kanıtlar [`evidence/`](evidence/) dizininde.
- Örnek loglar: [`evidence/ornek-loglar/`](evidence/ornek-loglar/). Gerçek dağıtımdan alındı; hesap kimlikleri
  maskelendi.

## 1. Mevcut altyapı ve tamamlanan eksikler

H6-02 (#46) ile şunlar zaten vardı ve korundu:

- gizli değer maskeleme filtresi (`RedactingFilter`);
- API isteği kimliği (`X-Request-ID`);
- Celery'nin kök logger'ı devralmaması;
- H8-01'de Compose servislerinde `json-file` log rotasyonu.

Eksikler ve yapılanlar:

| Eksik | Yapılan |
|---|---|
| Düz metin, servis adı yok, analiz/görev kimliği yok | Satır başına bir JSON kaydı. `service`, `event`, `request_id`, `analysis_run_id`, `task_id` ve `fields` alanları eklendi (§2). |
| Celery görevinin içindeki kayıtlar görevle ilişkilendirilemiyordu | Görev sinyalleri `task_id` ve `analysis_run_id` değerlerini görev süresince log bağlamına bağlar. Üretim, sandbox ve güvenlik kayıtları bu kimlikleri otomatik taşır. |
| AnalysisRun durum geçişleri loglanmıyordu | Model sinyali her geçişi `from_status → to_status` olarak yazar. FAILED geçişi `error_code` ile WARNING seviyesindedir. |
| Giriş, kilit ve şifre sıfırlama olayları yoktu; SMTP hatası sessizce yutuluyordu | Olaylar eklendi. Kullanıcı adı ve e-posta yerine HMAC özeti yazılır. SMTP hatası artık hata türüyle loglanır; kullanıcıya dönen yanıt yine geneldir. |
| Üretimde yöntem, sağlayıcı, süre, fallback nedeni ve düzeltme sonuçları yoktu | `generation.*` ve `llm.*` olayları eklendi (§3). |
| Sandbox başlatma, zaman aşımı, kaynak sınırı ve temizlik loglanmıyordu | `sandbox.*` ve `execution.*` olayları eklendi. Container kaldırılamazsa artık `container_removed=false` kaydedilir ve ERROR loglanır; önceden kanıtta koşulsuz `true` yazılıyordu. |
| Güvenlik aracı hatası ile bulgu aynı akışta değildi | `security.tool.failed`, `security.tool.skipped` ve `security.tool.completed` olayları `security.findings.recorded` olayından ayrıdır. |
| ETA hesabındaki hata analiz detayını 500'e düşürürdü | ETA hatası `progress.eta_failed` olarak loglanır ve ETA "belirsiz" (`null`) gösterilir. İlerleme altyapısı değiştirilmedi. |
| Gunicorn ayrı biçimde ve istek kimliği olmadan erişim logu yazıyordu | Erişim kaydını Django `http.request` olayı istek kimliğiyle yazar. Gunicorn'un kendi kayıtları aynı JSON biçimindedir. |
| Sağlayıcı hata metinlerinde hesap kimlikleri vardı | Groq `org_…` kuruluş kimliği ve Google `projects/<numara>` maskelenir. Bu, H8-03'te kanıt dosyalarında elle maskelenen bilgidir. |

## 2. Ortak log biçimi ve yapılandırma

Örnek: gerçek dağıtımdan bir kayıt ([`02-basarili-analiz.jsonl`](evidence/ornek-loglar/02-basarili-analiz.jsonl);
okunabilirlik için satırlara bölündü).

```json
{"ts": "2026-12-22T21:57:48.623Z", "level": "INFO", "service": "worker", "logger": "core.tasks",
 "event": "generation.completed", "message": "Test üretimi tamamlandı.", "request_id": null,
 "analysis_run_id": 109, "task_id": "afd3ee5d-3091-489a-b9c8-d6c1b38814b1",
 "fields": {"method_requested": "RULE_BASED", "method_used": "RULE_BASED", "provider": null, "model": null,
            "duration_ms": 59, "generated_count": 17, "validation": {"VALID": 17}, "repaired_count": 0,
            "llm_calls": 0, "llm_retries": 0, "fallback_applied": false, "error_kind": "",
            "llm_error_attempts": null, "hybrid_replaced": 0}}
```

| Alan | Açıklama |
|---|---|
| `ts` | UTC zaman damgası (ISO-8601, milisaniye) |
| `level` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `service` | `backend` (gunicorn/Django), `worker` (Celery), `migrate`; `SERVICE_NAME` ortam değişkeninden gelir |
| `logger` | Python logger adı (ör. `core.tasks`, `core.sandbox.runner`, `celery.app.trace`) |
| `event` | Olay türü (§3). Olay adı verilmeyen kayıtlarda `log` yazar. |
| `request_id` | API isteği kimliği. Yanıtta `X-Request-ID` başlığı olarak döner. |
| `analysis_run_id` | İlgili AnalysisRun |
| `task_id` | Celery görev kimliği |
| `fields` | Olaya özgü güvenli alanlar: kimlik, sayaç, kod, süre. İstem, kaynak kod ve ham sağlayıcı mesajı içermez. |
| `exc` | Varsa maskelenmiş yığın izi |

Ortam değişkenleri:

- Compose varsayılanları [`docker-compose.yml`](../../../docker-compose.yml) içindedir.
- Örnekler [`.env.docker.example`](../../../.env.docker.example) ve
  [`backend/.env.example`](../../../backend/.env.example) içindedir.
- Geçersiz seviye veya biçim değeri başlangıçta değişken adıyla reddedilir.

| Değişken | Varsayılan (Compose) | Etki |
|---|---|---|
| `LOG_FORMAT` | `json` | `json`: satır başına JSON. `text`: okunur tek satır. Varsayılan `DJANGO_DEBUG=true` iken `text`, değilse `json`. |
| `LOG_LEVEL` | `WARNING` | Kök logger (üçüncü taraf kütüphaneler) |
| `CORE_LOG_LEVEL` | `INFO` | Uygulama olayları (`core.*`). `DEBUG` test bazında sonuçları ve çalışma alanı temizliğini de yazar. |
| `DJANGO_LOG_LEVEL` | `WARNING` | `django.*` logger'ları (ör. `django.request` 4xx/5xx) |
| `CELERY_LOG_LEVEL` | `INFO` | `celery.*` logger'ları ve worker `--loglevel` |
| `GUNICORN_LOG_LEVEL` | `info` | Gunicorn süreç kayıtları |
| `GUNICORN_ACCESS_LOG` | `false` | `true` yapılırsa gunicorn erişim logu da yazılır (`http.request` ile aynı bilgiyi içerir) |

## 3. Olay kataloğu

| Alan | Olaylar | Servis | Seviye | Başlıca alanlar |
|---|---|---|---|---|
| API | `http.request` | backend | Sağlık denetimi DEBUG; 2xx/3xx INFO; 4xx WARNING; 5xx ERROR | method, path (sorgu dizesi yok), status, duration_ms, user_id |
| Kimlik doğrulama | `auth.login.succeeded`, `auth.login.failed`, `auth.account.locked` | backend | INFO / WARNING / WARNING | user_id; `username_hash`; client_ip; failure_limit |
| Şifre sıfırlama | `auth.password_reset.requested`, `.mail_failed`, `.rejected`, `.completed` | backend | INFO (gönderim hatasında WARNING) / ERROR / WARNING / INFO | email_hash, emails_sent, emails_failed, exception_type, reason, user_id |
| Proje | `project.uploaded`, `project.upload_rejected` | backend | INFO / WARNING | project_id, owner_id, size_bytes, file_count, archive_sha256; reason_code, entry_count |
| Analiz | `analysis.created`, `analysis.started`, `analysis.status_changed`, `analysis.enqueue_failed`, `analysis.stale_expired` | backend, worker | INFO; FAILED geçişi WARNING; kuyruk hatası ERROR | method, llm_provider/model, fallback_enabled, celery_task_id, from_status, to_status, error_code |
| Celery | `celery.task.started`, `.completed`, `.failed`, `.retry` | worker | INFO / INFO / ERROR / WARNING | task, attempt, duration_ms, result_status, error_code, exception_type |
| AST / girdi | `ast.analysis.completed`, `generation.input_invalid` | worker | INFO / WARNING | endpoint_count, scenario_count, duration_ms; error_code, stage (`ast_analysis`, `reference_validation`, `endpoint_extraction`) |
| Üretim | `generation.started`, `.completed`, `.empty`, `.failed`, `.fallback_applied`, `.timeout`, `.error` | worker | INFO; boş üretim WARNING; fallback WARNING; başarısızlık ERROR | method_requested/used, provider, model, duration_ms, generated_count, validation (sonuç dağılımı), repaired_count, hybrid_replaced, llm_calls, llm_retries, error_kind |
| LLM | `llm.retry`, `llm.error` | worker | WARNING | provider, model, error_kind, `category`, attempts, `decision` (`fallback_rule_based` veya `fail`), wait_s |
| Yürütme | `execution.started`, `.completed`, `.failed`, `.redelivered`, `.test_result` (DEBUG), `.enqueue_failed`, `.error` | worker | INFO; altyapı hatası olan özet WARNING; zaman aşımı ve toplama hatası WARNING; diğer hatalar ERROR | attempt, tests, by_status, `test_failures`, `test_errors`, `system_errors`, category, exit_code, wall_ms |
| Sandbox | `sandbox.container.started`, `.finished`, `.removed`, `sandbox.collection`, `sandbox.timeout`, `sandbox.resource_limit`, `sandbox.cleanup_failed`, `sandbox.workspace_failed`, `sandbox.workspace.cleaned` (DEBUG) | worker | INFO; sınır WARNING; temizlik hatası ERROR | container, image, limits, expected_tests, exit_code, wall_ms, timed_out, oom_killed, output_truncated |
| Güvenlik | `security.scan.started`, `security.tool.completed`, `.skipped`, `.failed`, `security.findings.recorded` | worker | INFO / WARNING / ERROR / INFO | phase (`static`, `dynamic`), tool, status, findings, by_severity, created, merged |
| İlerleme | `progress.eta_failed` | backend | ERROR | exception_type |

**Hata sınıflandırması:**

- **LLM:** `category` şu değerlerden biridir: `quota`, `rate_limit`, `timeout`, `connection`,
  `provider_unavailable`, `invalid_output`, `auth`, `model_not_found`, `bad_request`, `other`.
  - Groq, Gemini ve Ollama hataları `provider` alanıyla birlikte bu kategorilere ayrılır.
  - Fallback olayı ayrıdır (`generation.fallback_applied`, `reason_category`).
  - Teknik düzeltme sonuçları üretim özetinde yer alır (`validation`, `repaired_count`).
- **Test yürütme:**
  - PASS, FAIL, SKIPPED ve TIMEOUT test sonucudur.
  - ERROR iki gruba ayrılır: kaynağı test kodu veya hedef uygulama ise `test_errors`, altyapı ise `system_errors`.
  - Geçerli test başarısızlığı (FAIL) sistem hatası sayılmaz. Özet yalnızca altyapı hatası varsa WARNING olur.
  - Yürütmenin kendisi başarısız olursa `execution.failed.category` şu değerleri alır: `sandbox_timeout`,
    `resource_limit`, `test_collection`, `system`.
- **Güvenlik:**
  - Bulgu tespiti `security.findings.recorded` olayıdır.
  - Aracın çalışamaması `security.tool.failed` (TOOL_ERROR, TIMEOUT) ya da `security.tool.skipped`
    (NOT_AVAILABLE, NOT_INSTALLED, SKIPPED_LIMIT) olayıdır.
  - "Bulgu yok" ile "araç çalışmadı" karıştırılmaz.

## 4. Kayıtları ilişkilendirme

```
istemci ──(X-Request-ID)──► backend: http.request, analysis.created, analysis.started{celery_task_id}
                                      │ request_id = R, analysis_run_id = A
                                      ▼
                      worker: celery.task.started … celery.task.completed
                              task_id = T1, analysis_run_id = A
                              (analysis.status_changed, ast.*, generation.*, llm.*, security.scan(static))
                                      │ run_test_execution
                                      ▼
                      worker: task_id = T2, analysis_run_id = A
                              (execution.*, sandbox.*, security.scan(dynamic), SCANNING→COMPLETED)
```

Bir analizin tüm kayıtları (Compose dizininde):

```bash
docker compose logs --no-color --no-log-prefix backend worker \
  | jq -cR 'fromjson? | select(.analysis_run_id == 109)'
```

Bir isteği veya görevi izlemek için: `select(.request_id == "…")`, `select(.task_id == "…")`.
Yalnızca hatalar: `select(.level == "ERROR")`. Bir olay türü: `select(.event | startswith("llm."))`.
`fromjson?` JSON olmayan satırları (ör. Celery'nin başlangıç bandı) atlar.

## 5. Hassas veri koruması

Maskeleme her kayıtta biçimlendirmeden **önce** çalışır. Sıra: `redact` → `context` filtresi → biçimlendirici.

1. **Değer tabanlı:** Çalışan yapılandırmadaki gerçek gizli değerler maskelenir: `SECRET_KEY`, Groq/Gemini anahtarı,
   veritabanı ve SMTP parolası, broker URL'sindeki parola.
2. **Desen tabanlı:** `gsk_…`, `AIza…`, `sk-…`, JWT, `Authorization`/`Bearer`, `password=…`/`token=…` atamaları,
   URL'deki kullanıcı:parola, Groq `org_…`, `projects/<numara>`.
3. **Alan adı tabanlı:** Olay alanının adı `password`, `secret`, `token`, `api_key`, `authorization`, `cookie`,
   `credentials`, `prompt` veya `source_code` ile bitiyorsa değer biçimine bakılmadan `***` yazılır.
4. **Hiç yazılmayanlar:**
   - LLM istemi ve model çıktısı;
   - ham sağlayıcı hata mesajı (yalnızca kategori loglanır);
   - kaynak kod ve arşiv içeriği;
   - sandbox çıktı satırları;
   - kullanıcı adı ve e-posta (HMAC özeti yazılır);
   - şifre sıfırlama bağlantısı, uid ve token;
   - sorgu dizesi, istek gövdesi ve başlıklar.

**Kullanıcıya gösterilen loglar ile teknik loglar ayrıdır:**

- Test yürütme çıktısı ve hata özetleri kullanıcıya gösterilir. Bunlar veritabanında (`TestExecution`) tutulur ve
  yalnızca kaydın sahibine API'den sunulur. Başka bir kullanıcı 404 alır.
- Teknik uygulama logları yalnızca container log akışına (stderr) gider ve Docker'a erişimi olan yöneticiye açıktır.
- Beklenmeyen hatanın ayrıntısı API'de görünmez. Kullanıcı yalnızca güvenli katalog mesajını görür.

## 6. Docker: log akışı, rotasyon ve boyut

- Bütün uygulama logları stderr'e yazılır (Docker stdout ve stderr'i birlikte toplar): `docker compose logs <servis>`.
- Compose'daki 12 servisin hepsi `json-file` sürücüsünü `max-size: 10m` ve `max-file: 3` ile kullanır. Bu, servis
  başına en fazla yaklaşık 30 MB eder.
- Sandbox container'ları da `--log-driver json-file --log-opt max-size=<sınır>m --log-opt max-file=1` ile başlatılır
  ve her yürütmeden sonra kaldırılır.

## 7. Doğrulama

### 7.1 Otomatik testler

[`test_h8_04_logging.py`](../../../backend/core/tests/test_h8_04_logging.py) ile 34 test fonksiyonu eklendi (parametrelerle 38 test). Loglar dağıtımdaki
zincirle (maskeleme → bağlam → JSON) yakalanır ve stdout'a gerçekten yazılacak metin denetlenir. LLM sağlayıcısı ve
sandbox bu testlerde sahtedir (mock); gerçek dağıtım senaryoları §7.2'dedir.

| Konu | Doğrulanan |
|---|---|
| Biçim ve seviye | JSON şeması ve servis adı; text biçimi; seviye ve biçim doğrulaması (sayısal seviyeler dahil); etkin `LOGGING` zinciri |
| Maskeleme | Mesajda, alanlarda (iç içe dahil), yığın izinde ve hassas adlı alanlarda kanarya anahtar/JWT/parola/istem yok; teşhis alanları korunur; `org_…` ve `projects/…` maskelenir |
| İlişkilendirme | `X-Request-ID` → `http.request`, `analysis.created`, `analysis.started`; Celery görevindeki her olay aynı `task_id` ve `analysis_run_id`; sorgu dizesi ve başlık yazılmaz |
| Kimlik doğrulama | Başarılı ve başarısız giriş, kilit, şifre sıfırlama isteği, reddi ve SMTP hatası; kullanıcı adı, parola, e-posta ve token loglarda yok |
| Durum geçişleri | QUEUED→ANALYZING→GENERATING→GENERATED; FAILED geçişi WARNING ve `error_code` |
| Hata sınıflandırma | 7 sağlayıcı hata türünün kategorisi; geçersiz model çıktısı; fallback kararı; fallback kapalıyken `generation.failed`; yeniden deneme olayı (ham mesaj yazılmaz); girdi aşaması eşlemesi; başarısız Celery görevi |
| Yürütme | FAIL `test_failures`, test kaynaklı ERROR `test_errors`, altyapı hatası `system_errors` sayılır; FAIL olan özet INFO; sandbox zaman aşımı ve kaldırılamayan container (`container_removed=false`); sandbox erişilemezliği sistem hatası |
| Güvenlik | Araç hatası tek `security.tool.failed` kaydıdır; bulgu kaydından ayrıdır |
| ETA | Hata loglanır, ETA `null` olur, detay bozulmaz |
| Erişim | Teknik ayrıntı logda var ama API yanıtında yok; başka kullanıcı analizi ve yürütmeleri 404 alır |
| Docker | Her Compose servisinde rotasyon; uygulama servislerinde `SERVICE_NAME` ve JSON varsayılanı; gunicorn biçimi ve kapalı erişim logu |

Tam backend takımı (CI ile aynı Linux/PostgreSQL ortamı, son kodla): **1290 geçti, 15 atlandı, 0 başarısız**. `manage.py check` temiz; migration değişikliği yok.

### 7.2 Dağıtım ortamında gerçek senaryolar

[`e2e/h8-04/run.py`](../../../e2e/h8-04/run.py), H8-03 ile aynı Compose yığınında (`tkfe`, Windows 11 + Docker
Desktop) frontend nginx vekili üzerinden çalıştırıldı. Koşu zamanı: 2026-12-22 21:57:39–21:59:56 UTC.
Sonuç: **12/12 PASS** ([`h8-04-dogrulama.json`](evidence/h8-04-dogrulama.json)). Toplanan tüm backend ve worker
logları [`tum-loglar.jsonl`](evidence/tum-loglar.jsonl) dosyasındadır.

| Adım | Senaryo | Gözlenen |
|---|---|---|
| AUTH-01 | Giriş, 3 hatalı deneme, kilit, şifre sıfırlama | 1 başarılı giriş (istek kimliğiyle); 3 başarısız denemenin hepsi aynı `username_hash`; 1 kilit olayı; sıfırlama isteği `emails_sent=1` (Mailpit) |
| SCN-01 | Başarılı analiz (kural tabanlı, sandbox, güvenlik) | Analiz 109 COMPLETED. Gönderilen `X-Request-ID` `analysis.started` kaydında. 6 durum geçişi QUEUED→…→COMPLETED. 2 görev kimliği (üretim, yürütme). Yürütme özeti `PASS 16, FAIL 1`, `test_failures=1`, `system_errors=0`, seviye INFO. Varsayılan seviyede DEBUG kaydı yok. |
| SCN-02 | Geçersiz girdi | Bozuk arşiv 400 ve `project.upload_rejected` (`CORRUPT_ARCHIVE`); izinli olmayan model 400; referanssız proje 400 (üçü de WARNING `http.request`); uç noktası olmayan proje worker'da `AST_NO_ENDPOINTS` ve `generation.input_invalid` (`stage=endpoint_extraction`) |
| SCN-03 | Model hatası: Ollama durduruldu, fallback kapalı | `LLM_CONNECTION`; 2 `llm.retry`, ardından `llm.error` (`category=connection`, `attempts=3`, `decision=fail`); `generation.failed` ERROR; ANALYZING→FAILED |
| SCN-04 | Aynı hata, fallback açık | `generation.fallback_applied` (`reason_category=connection`, DIRECT_LLM→RULE_BASED, 17 test); analiz COMPLETED |
| SCN-05 | Sandbox zaman aşımı (`SANDBOX_TOTAL_TIMEOUT_S=10`, ayar modülü içe aktarılırken 25 sn bekleyen proje) | `sandbox.timeout` (wall 10.1 sn), container kaldırıldı, `execution.failed` (`category=sandbox_timeout`, çıkış 137) WARNING; EXECUTING→FAILED |
| LOG-02 | `CORE_LOG_LEVEL=DEBUG` ile worker | DEBUG olay (`sandbox.workspace.cleaned`) yalnızca bu ayarla göründü; varsayılan INFO koşusunda DEBUG kaydı 0 |
| SCN-06 | Başarısız Celery görevi (geçersiz argüman) | `celery.task.failed` ERROR, `exception_type=ValueError`, görev kimliğiyle |
| LOG-01 | Ortak biçim | 326 JSON kaydı, eksik alanı olan kayıt 0, servisler `backend` ve `worker`, 34 olay türü. JSON olmayan 18 satır Celery başlangıç bandıdır. |
| LOG-04 | Sahte ERROR yok | ERROR kayıtları yalnızca SCN-03 ve SCN-06'nın kasıtlı hatalarından geldi (3 kayıt) |
| LOG-03 | Docker rotasyonu | 8 çalışan servis container'ında `json-file`, `max-size=10m`, `max-file=3` |
| SEC-01 | Sır taraması | `.env`'deki 6 gizli değer, 2 kullanıcının adı ve parolası, hatalı parola, JWT access/refresh ve sıfırlama token'ı (8 oturum değeri) loglarda 0 kez geçti; hesap kimliği deseni 0 |

**Doğrulama sırasında bulunup düzeltilen sorunlar** (koşu 12/12 son kodla tekrarlandı):

- Gunicorn, `logconfig_dict` tanımlıyken `accesslog=None` ayarına rağmen erişim kaydı yazıyordu; sağlık denetimi her
  10 saniyede bir satır üretiyordu. Erişim logu kapalıyken logger susturuldu.
- Bandit'in eklenti yükleyicisi (stevedore), kullanılmayan `sarif` biçimlendiricisinin bağımlılığı olmadığı için her
  yeni worker sürecinde ERROR yazıyordu. Bu sahte hata kaydı hata izlemeyi yanıltır; logger CRITICAL seviyesine alındı.
- Django'nun `django.request` 4xx/5xx kaydı ara katman bağlamı kapandıktan sonra yazıldığı için istek kimliğini
  kaybediyordu. Kimlik artık kaydın taşıdığı istek nesnesinden alınır.
- Gunicorn başlangıcındaki `check` çıktısı düz metindi; ortak biçimde loglanır.
- Celery worker başlarken `CELERY_LOG_LEVEL` değişkenini sayısal değerle ("20") yeniden yazar. Bu yüzden seviye
  doğrulaması sayısal standart seviyeleri de kabul eder; tam takımda 3 test bunu ortaya çıkardı.

### 7.3 Örnek loglar

[`evidence/ornek-loglar/`](evidence/ornek-loglar/) dizininde senaryo başına JSON satırları bulunur:

- [`01-kimlik-dogrulama`](evidence/ornek-loglar/01-kimlik-dogrulama.jsonl)
- [`02-basarili-analiz`](evidence/ornek-loglar/02-basarili-analiz.jsonl)
- [`03-gecersiz-girdi`](evidence/ornek-loglar/03-gecersiz-girdi.jsonl)
- [`04-model-hatasi`](evidence/ornek-loglar/04-model-hatasi.jsonl)
- [`05-fallback`](evidence/ornek-loglar/05-fallback.jsonl)
- [`06-sandbox-zaman-asimi`](evidence/ornek-loglar/06-sandbox-zaman-asimi.jsonl)
- [`07-basarisiz-celery-gorevi`](evidence/ornek-loglar/07-basarisiz-celery-gorevi.jsonl)

Dosyalar gerçek koşudan süzülmüştür. Hesap kimliği deseni maskelenir; bu koşuda eşleşme yoktu.
`tum-loglar.jsonl` dosyasında yalnızca satır sonu boşlukları kırpıldı (Celery başlangıç bandı); kayıtlar değişmedi.

### 7.4 Kabul kriterleri → kanıt

| Kabul kriteri | Kanıt |
|---|---|
| Backend, worker, AI servisleri ve sandbox ortak yapılandırılmış biçimde | §2; LOG-01; `test_json_record_has_common_schema…` |
| Log seviyeleri dağıtıma uygun yönetilir | §2 tablo; LOG-02; `test_log_levels_and_format_are_validated…` |
| İstek, AnalysisRun ve görev kimlikleriyle ilişkilendirme | §4; SCN-01, SCN-06; `test_task_events_and_status_transitions_share…`, `test_analysis_start_is_logged…` |
| Groq/Gemini/Ollama hataları, fallback ve teknik düzeltme ayırt edilir | §3; SCN-03, SCN-04; `test_provider_errors_are_logged_in_separate_categories…`, `test_repair_results…` |
| Test sonuçları, sistem hataları ve güvenlik bulguları doğru kategoride | §3; SCN-01, SCN-05; `test_execution_events_separate…`, `test_security_tool_errors_are_separate…` |
| Durum geçişleri ve asenkron görev hataları izlenebilir | SCN-01…06; `test_failed_celery_task_is_logged…` |
| Gizli bilgiler loglarda yok, otomatik testle doğrulandı | §5; SEC-01; `test_secrets_are_masked…`, auth ve LLM testleri |
| Kullanıcı yürütme logu ile teknik log ayrı, erişim korunur | §5; `test_technical_details_stay_out_of_api…` |
| Docker'dan incelenebilir; boyut ve rotasyon kontrollü | §6; LOG-03; `test_every_compose_service_has_bounded_log_rotation` |
| Başarılı ve başarısız senaryo örnek logları belgelendi | §7.3 |
| Yapılandırma, testler, yönergeler ve commit/PR bağlantıları repoda | Bu belge, §8 ve PR açıklaması |

## 8. Hata izleme yönergeleri

| Belirti | Bakılacak olay | Olası neden ve eylem |
|---|---|---|
| Analiz FAILED, `LLM_*` hata kodu | `llm.error` (`category`, `attempts`), `llm.retry` | `quota`: günlük kota dolu, ertesi gün veya ücretli katman. `rate_limit`: yeniden denemeler tükendi, eşzamanlılığı azaltın. `auth`: anahtarı kontrol edin. `model_not_found`: `*_MODEL` ve izin listesini kontrol edin. `connection`: servis erişimini kontrol edin (Ollama: `docker compose ps ollama`). |
| Üretim kural tabanlıya döndü | `generation.fallback_applied` (`reason_category`) | Fallback açık ve LLM yolu kullanılamadı; neden kategoride yazar. |
| Analiz AST/REFERENCE hata koduyla düştü | `generation.input_invalid` (`stage`) | `endpoint_extraction`: projede URL'ye bağlı görünüm yok. `reference_validation`: referans JSON eksik veya geçersiz. `ast_analysis`: kaynak okunamadı. |
| Analiz `TASK_TIMEOUT` | `generation.timeout` | Celery görev süresi aşıldı. LLM yeniden deneme beklemeleri de bu süreye dahildir. |
| Yürütme `EXECUTION_TIMEOUT` | `sandbox.timeout`, `execution.failed` (`sandbox_timeout`) | `SANDBOX_TOTAL_TIMEOUT_S` aşıldı; projede yavaş içe aktarma veya test olabilir. |
| `sandbox.cleanup_failed` | ilgili `container` adı | `docker compose exec worker python manage.py sandbox_cleanup` ile yetim container'ları temizleyin. |
| Görev hiç çalışmadı veya kayıt QUEUED kaldı | `analysis.enqueue_failed`, `celery.task.started` yok | Redis ve worker sağlığını kontrol edin. Bayat kayıt sonraki istekte `analysis.stale_expired` ile TASK_LOST olur. |
| Beklenmeyen görev hatası | `celery.task.failed` (`exception_type`), aynı `task_id` ile `generation.error` veya `execution.error` (`exc`) | Yığın izi maskelenmiş olarak `exc` alanındadır. |
| Güvenlik raporunda araç sonucu eksik | `security.tool.failed` veya `security.tool.skipped` | Araç çalışmadı. Bu bir bulgu yokluğu değildir. |
| 5xx yanıtı | aynı `request_id` ile `http.request` (ERROR) ve `exc` alanlı kayıt | Kullanıcıdan yanıttaki `request_id` istenir ve loglarda aranır. |

## 9. Sınırlılıklar

- **Kapsam:** Loglar container stdout'unda ve Docker'ın yerel `json-file` deposunda tutulur. Merkezi toplama (ELK,
  Loki vb.), uyarı veya kalıcı arşiv bu issue'nun kapsamında değildir. Rotasyon nedeniyle eski kayıtlar silinir.
- **JSON dışı satırlar:**
  - Celery worker'ın başlangıç bandı, logging üzerinden yazılmadığı için düz metindir.
  - Frontend (nginx) erişim logu nginx'in kendi biçimindedir. Bu servis H8-02 kapsamındadır ve uygulama kaydı
    üretmez.
- **Kişisel veri:**
  - Kimlik doğrulama olaylarında istemci IP'si ve kullanıcı kimliği (sayısal `user_id`) bulunur. Bunlar güvenlik
    izlemesi için gereklidir.
  - Kullanıcı adı ve e-posta yazılmaz; yerine `SECRET_KEY` ile anahtarlanmış kısa HMAC özeti yazılır.
  - Saklama süresi rotasyonla sınırlıdır.
- **Veritabanındaki teknik ayrıntı:** API'de gösterilmeyen `processing_metadata.failure.technical` alanı
  maskelenmiş sağlayıcı mesajı içerebilir. Hesap kimliği maskeleme bu alana da uygulanır.

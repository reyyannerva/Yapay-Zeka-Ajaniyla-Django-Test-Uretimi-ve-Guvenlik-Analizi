# H8-03 — Dağıtım Ortamında AI Test Üretimi Servisinin Doğrulanması (Issue #60)

Bu belge, kural tabanlı, LLM tabanlı ve hibrit Pytest üretiminin H8-01/H8-02 Docker Compose yığınında gerçekten
çalıştığını gösterir. Groq, Gemini (LiteLLM üzerinden) ve Ollama gerçek model çağrılarıyla denendi. Model kaynaklı
hatalar dağıtımda gerçekten tetiklendi ve kontrollü fallback izlendi. Doğrulama sırasında bulunan dağıtım hataları
düzeltildi.

- Doğrulama betikleri: [`e2e/h8-03/run.py`](../../../e2e/h8-03/run.py) (akış),
  [`e2e/h8-03/probe.py`](../../../e2e/h8-03/probe.py) (container içi, salt okunur yoklama)
- Kanıtlar: [`evidence/`](evidence/)
- Kod değişiklikleri: [`backend/core/generation/providers.py`](../../../backend/core/generation/providers.py),
  [`backend/core/generation/engines.py`](../../../backend/core/generation/engines.py),
  [`backend/config/settings.py`](../../../backend/config/settings.py),
  [`docker-compose.yml`](../../../docker-compose.yml), [`.env.docker.example`](../../../.env.docker.example),
  [`backend/.env.example`](../../../backend/.env.example)
- Yeni testler: [`test_h8_03_llm_retry.py`](../../../backend/core/tests/test_h8_03_llm_retry.py),
  [`test_h8_03_model_defaults.py`](../../../backend/core/tests/test_h8_03_model_defaults.py)

## 1. Ortam

| Bileşen | Değer |
|---|---|
| Python / Django / LiteLLM (worker) | 3.12.16 / 5.2.20 / 1.112.1 |
| Celery | işçi `worker@5a1cbc273f7a`, broker `redis` |
| Sandbox | açık (izole Docker runner, socket proxy üzerinden) |
| LLM istek zaman aşımı | 120 sn |
| Groq | `openai/gpt-oss-120b`, yapılandırılmış: evet; sağlayıcı model listesi HTTP 200, yapılandırılmış model listede: evet |
| Gemini | `gemini-3.1-flash-lite`, yapılandırılmış: evet; sağlayıcı model listesi HTTP 200, yapılandırılmış model listede: evet |
| Ollama | `qwen2.5-coder:1.5b`, yapılandırılmış: evet; servis `http://ollama:11434`, model volume `tkfe_ollama_models` → `/root/.ollama` |

Ana makine: Windows 11 + Docker Desktop; ayrı Compose projesi `tkfe` (frontend `:18080`). Tüm API çağrıları
arayüzün kullandığı yoldan, yani frontend nginx vekili (`/api/`) üzerinden yapıldı. Ollama CPU'da çalışır (GPU yok).

## 2. Yöntem

**Kanıt türleri ayrı tutulur:**

- **gerçek:** Dağıtımdaki container'larda, gerçek sağlayıcıya yapılan çağrı veya gerçekten tetiklenen hata.
- **simüle:** Birim testi. Sağlayıcı istisnası taklit edilir. Gerçek çağrı sayılmaz ve öyle raporlanmaz.
- **doğrulanamadı:** Erişim yoksa adım `NOT_VERIFIED` olarak kaydedilir ve başarılı sayılmaz. İki koşuda da
  böyle adım kalmadı.

**Ana üretim matrisinde (GEN) fallback kapalıdır.** Model başarısız olursa sonuç kural tabanlı üretimle
maskelenmez; LLM yolunun kendi başarısı ölçülür. Fallback davranışı ayrıca hata senaryolarında (FLT) açık ve kapalı
olarak denenir.

**Girdi:**
- Kontrollü Django/DRF projesi `destek_api` (`experiments/h7_03_surprise_inputs/fixtures/destek_api`, salt okunur
  kullanıldı), ZIP olarak API'den yüklendi.
- Projeden bağımsız referans JSON (`…/references/destek_api.json`), API'den yüklendi.
- Üretim girdisi her kayıtta gerçek AST analizinden gelir (`input_source = ast_analysis`).

**Hata senaryoları nasıl tetiklendi (FLT):** Yalnızca bu Compose projesinin worker/backend container'ları kabuk
ortamı geçersiz kılmasıyla geçici olarak yeniden oluşturuldu. Senaryo bitince `.env` yapılandırmasına dönüldü ve bu
yoklamayla doğrulandı (FLT-09).

| Senaryo | Nasıl |
|---|---|
| Geçersiz anahtar | Worker'a sahte (kanarya) Groq anahtarı verildi. Backend gerçek anahtarla isteği kabul etti; çağrı Groq'tan gerçek 401 aldı. |
| Olmayan model | `OLLAMA_ALLOWED_MODELS` listesine var olmayan bir model eklendi; Ollama gerçek 404 döndü. |
| Bağlantı kesintisi | `docker compose stop ollama` |
| Zaman aşımı | Worker'da `LLM_REQUEST_TIMEOUT=1` |

**Yeniden üretmek için:**

```bash
# Yığın ayaktayken, depo kökünden (Python 3.11+, yalnızca standart kütüphane):
python e2e/h8-03/run.py --base http://127.0.0.1:8080 --out /tmp/h8-03
```

Groq/Gemini anahtarı yoksa ilgili adımlar `NOT_VERIFIED` olur.

## 3. Doğrulamada bulunan ve giderilen dağıtım hataları

| # | Bulgu (gerçek dağıtım koşusu) | Etki | Düzeltme ve test |
|---|---|---|---|
| 1 | Varsayılan Gemini modeli `gemini-1.5-flash` sağlayıcının model listesinde yok. `gemini-2.5-flash` ve `-lite` "yeni kullanıcılara artık sunulmuyor" (404) döndü. | Gemini seçilen her analiz `LLM_MODEL_NOT_FOUND` ile düşerdi. | Varsayılan `gemini-3.1-flash-lite` yapıldı. Bu model gerçek çağrıyla doğrulandı ve tekrarlanabilirlik protokolünün sabitlediği `temperature=0`'ı kabul ediyor. Daha yeni 3.5+ modeller bu LiteLLM sürümünde `temperature` parametresini reddediyor. settings, Compose ve iki örnek env dosyası tutarlı (`test_h8_03_model_defaults.py`). |
| 2 | Geçici sağlayıcı hatalarında yeniden deneme yoktu. Groq ücretsiz katmanı 17 çağrılık analizde dakikalık token sınırına (TPM 8000) takıldı ve "0,3 sn sonra tekrar deneyin" dedi. | Tek bir 429 analizin bütün LLM üretimini kaybettiriyordu. İlk koşuda Groq ile DIRECT_LLM ve HYBRID başarısız oldu. | `LLMClient`'a sınırlı yeniden deneme eklendi. Bkz. tablonun altındaki açıklama. |
| 3 | Groq'un dakikalık sınır mesajı "quota" (kullanım hakkı bitti) olarak sınıflanıyordu. | Kayıtta ve arayüzde yanlış neden (`LLM_QUOTA`) gösteriliyordu. | Neden: mesajın sonundaki "…/settings/billing" yükseltme bağlantısı. Sınıflandırma sırası değişti: önce günlük pencere işareti (kota), sonra dakikalık işaret (hız sınırı), en son genel kota/fatura kelimeleri. Gemini'nin "quota" kelimesi içeren dakikalık sınır mesajı da artık hız sınırı sayılıyor (`test_rate_limit_and_quota_are_distinguished`, `test_gemini_per_minute_limit_is_rate_limit_not_quota`). |
| 4 | Düzeltme 2'nin ilk sürümünde en uzun bekleme 20 sn idi. Gemini ücretsiz katmanı (15 istek/dk) ardışık ikinci analizde "59 sn sonra" dedi. | Ardışık ikinci Gemini analizi `LLM_RATE_LIMIT` ile düştü (ikinci koşu, GEN-07). | Varsayılan üst sınır 60 sn yapıldı; bu, bir dakikalık pencereyi kapsar (`test_default_wait_covers_a_full_per_minute_window`). |

**Yeniden deneme kuralları (düzeltme 2):**
- Yalnızca dakikalık hız sınırı, sağlayıcı 5xx ve bağlantı hataları en fazla `LLM_TRANSIENT_RETRIES` (varsayılan 2)
  kez yeniden denenir. Zaman aşımı en fazla 1 kez denenir.
- Bekleme süresi, sağlayıcının önerdiği süreye (`try again in 292.5ms`, `retry in 59.2s`) küçük bir güvenlik payı
  eklenerek belirlenir. Öneri `LLM_RETRY_MAX_WAIT_S`'yi aşarsa beklenmez; hata hemen döner ve fallback politikası
  uygulanır.
- Günlük kota, kimlik doğrulama, model bulunamadı ve istek hataları hiç denenmez.
- Başarılı çağrılarda yeniden deneme sayısı çağrı özetine (`processing_metadata.generation.llm_calls[].retries`),
  başarısız çağrılarda toplam deneme `llm_error_attempts` alanına ve tanı listesine yazılır.
- Testler: `test_h8_03_llm_retry.py`, 28 test.

Ayrıca: [`docs/deployment/h8-02/README.md`](../h8-02/README.md) §2'de, H8-02 denetiminde CORS kapatıldıktan sonra
geçersiz kalan "port değişince CORS/CSRF listesini güncelleyin" cümlesi düzeltildi.

## 4. Sonuçlar

Kanıtlar aynı yığında, aynı kodla art arda yapılan **iki tam koşudan** gelir. İki koşunun ham çıktıları ayrı
klasörlerdedir:

| Koşu | Zaman (UTC) | Sonuç | Not |
|---|---|---|---|
| [Koşu 1](evidence/kosu-1/) | 2026-12-22 20:41:44–20:57:02 | **25/25** | Tam matris; §3'teki düzeltmelerin tamamı. |
| [Koşu 2](evidence/kosu-2/) | 2026-12-22 21:01:01–21:14:53 | **24/25** | Koşu 1 + başarısız çağrıda deneme sayısının kaydı (`llm_error_attempts`). GEN-05'te Groq'un **günlük istek kotası gerçekten doldu** (§4.3); kayıt doğru biçimde `LLM_QUOTA` ile durdu. |

Groq ücretsiz katmanının günlük hakkı (100 istek, yaklaşık 14,4 dakikada bir istek yenilenir) bu doğrulama
koşularıyla tükendi. Bu yüzden üçüncü bir tam koşu aynı gün yapılamazdı. Koşu 2'deki diğer bütün adımlar geçti ve
oranlar Koşu 1 ile aynı çıktı (§4.1). Doğrulanamayan (`NOT_VERIFIED`) adım iki koşuda da yoktur.

### 4.1 Model bazlı üretim (gerçek çağrılar, fallback kapalı)

Koşu 1:

| Adım | Yöntem | Sağlayıcı / model | Sonuç | Süre (sn) | Başarılı çağrı | Yeniden deneme | İlk geçiş geçerli | Düzeltme sonrası | Hibritte değiştirilen | Çalıştırılabilir | PASS |
|---|---|---|---|---|---|---|---|---|---|---|---|
| GEN-01 | RULE_BASED | — (kural tabanlı) | COMPLETED (PASS) | 5,4 | 0 | 0 | 17/17 (%100,0) | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |
| GEN-02 | DIRECT_LLM | OLLAMA / `qwen2.5-coder:1.5b` | COMPLETED (PASS) | 180,0 | 17 (ort. 9949 ms) | 0 | 13/17 (%76,5) | 13/17 (%76,5) | 0 | 13/13 (%100,0) | 12/13 (%92,3) |
| GEN-03 | HYBRID | OLLAMA / `qwen2.5-coder:1.5b` | COMPLETED (PASS) | 150,2 | 17 (ort. 8561 ms) | 0 | 13/17 (%76,5) | 13/17 (%76,5) | 4 | 13/13 (%100,0) | 12/13 (%92,3) |
| GEN-04 | DIRECT_LLM | GROQ / `openai/gpt-oss-120b` | COMPLETED (PASS) | 60,2 | 17 (ort. 546 ms) | 7 | 17/17 (%100,0) | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |
| GEN-05 | HYBRID | GROQ / `openai/gpt-oss-120b` | COMPLETED (PASS) | 120,0 | 17 (ort. 606 ms) | 16 | 17/17 (%100,0) | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |
| GEN-06 | DIRECT_LLM | GEMINI / `gemini-3.1-flash-lite` | COMPLETED (PASS) | 19,0 | 17 (ort. 895 ms) | 0 | 17/17 (%100,0) | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |
| GEN-07 | HYBRID | GEMINI / `gemini-3.1-flash-lite` | COMPLETED (PASS) | 108,0 | 17 (ort. 749 ms) | 2 | 17/17 (%100,0) | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |

Koşu 2'de aynı adımlar (tekrarlanabilirlik):

| Adım | Yöntem / sağlayıcı | Sonuç | Yeniden deneme | İlk geçiş geçerli | Hibritte değiştirilen | Çalıştırılabilir | PASS |
|---|---|---|---|---|---|---|---|
| GEN-01 | RULE_BASED / — | COMPLETED (PASS) | 0 | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |
| GEN-02 | DIRECT_LLM / OLLAMA | COMPLETED (PASS) | 0 | 13/17 (%76,5) | 0 | 13/13 (%100,0) | 12/13 (%92,3) |
| GEN-03 | HYBRID / OLLAMA | COMPLETED (PASS) | 0 | 13/17 (%76,5) | 4 | 13/13 (%100,0) | 12/13 (%92,3) |
| GEN-04 | DIRECT_LLM / GROQ | COMPLETED (PASS) | 7 | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |
| GEN-05 | HYBRID / GROQ | FAILED `LLM_QUOTA` (FAIL) | 0 | — | — | — | — |
| GEN-06 | DIRECT_LLM / GEMINI | COMPLETED (PASS) | 1 | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |
| GEN-07 | HYBRID / GEMINI | COMPLETED (PASS) | 1 | 17/17 (%100,0) | 0 | 17/17 (%100,0) | 16/17 (%94,1) |

Sütunlar:
- **İlk geçiş geçerli:** Düzeltme uygulanmadan önce doğrulamadan (sözdizimi, yapı, güvenlik politikası, bağımsız
  referans uyumu) geçen aday oranı.
- **Düzeltme sonrası:** En fazla bir teknik düzeltmeden sonra geçerli olanlar.
- **Çalıştırılabilir:** Yürütmeye alınan geçerli testlerden bir sonuca (PASS/FAIL) ulaşanlar. ERROR/TIMEOUT
  çalıştırılamaz sayılır.
- **PASS:** Geçen testler. 1 FAIL, `destek_api`'deki kasıtlı BOLA açığını yakalayan güvenlik testidir; yani geçerli
  bir testin bulduğu açıktır, üretim hatası değildir.
- **Hibritte değiştirilen:** Geçersiz LLM adayının yerine aynı senaryonun kural tabanlı testi konan durumlar. Bu
  adaylar yürütülmez ve ilk geçiş oranında geçersiz sayılır.

Örnek Pytest çıktıları (gerçek kayıtlardan): [`evidence/kosu-1/ornek-pytest/`](evidence/kosu-1/ornek-pytest/).

### 4.2 Model hataları ve fallback (gerçek tetiklenen)

Koşu 2 (deneme sayısı kaydıyla). Koşu 1'de aynı sekiz senaryo aynı sonuçlarla geçti.

| Adım | Senaryo | Fallback | Kayıt | Hata kodu (API) | Kullanılan yöntem | Hata çağrı satırı | Deneme | Test | Sonuç |
|---|---|---|---|---|---|---|---|---|---|
| FLT-01 | Geçersiz GROQ anahtarı (gerçek 401) | açık | COMPLETED | `LLM_AUTH` | RULE_BASED | ERROR | 1 | 17 | PASS |
| FLT-02 | Geçersiz GROQ anahtarı (gerçek 401) | kapalı | FAILED | `LLM_AUTH` | DIRECT_LLM | ERROR | 1 | 0 | PASS |
| FLT-03 | Sağlayıcıda olmayan model (gerçek 404) | açık | COMPLETED | `LLM_MODEL_NOT_FOUND` | RULE_BASED | ERROR | 1 | 17 | PASS |
| FLT-04 | Sağlayıcıda olmayan model (gerçek 404) | kapalı | FAILED | `LLM_MODEL_NOT_FOUND` | HYBRID | ERROR | 1 | 0 | PASS |
| FLT-05 | Ollama servisi durdu (gerçek bağlantı hatası) | açık | COMPLETED | `LLM_CONNECTION` | RULE_BASED | ERROR | 3 | 17 | PASS |
| FLT-06 | Ollama servisi durdu (gerçek bağlantı hatası) | kapalı | FAILED | `LLM_CONNECTION` | DIRECT_LLM | ERROR | 3 | 0 | PASS |
| FLT-07 | LLM isteği 1 sn sınırını aştı (gerçek zaman aşımı) | açık | COMPLETED | `LLM_TIMEOUT` | RULE_BASED | TIMEOUT | 2 | 17 | PASS |
| FLT-08 | LLM isteği 1 sn sınırını aştı (gerçek zaman aşımı) | kapalı | FAILED | `LLM_TIMEOUT` | DIRECT_LLM | TIMEOUT | 2 | 0 | PASS |
| FLT-09 | Senaryolardan sonra yapılandırma özgün hâline döndü | — | — | — | — | — | — | — | PASS |

"Deneme" sütunu: bağlantı hatasında 3 deneme yapıldı (1 + 2 yeniden deneme), zaman aşımında 2, yeniden denenmeyen
hatalarda 1. Bilgi tanı listesine de yazılır ("LLM çağrısı 3 denemeden sonra başarısız oldu (connection)").

Her senaryoda:
- Fallback açıkken kayıt `COMPLETED` olur. Kullanılan yöntem `RULE_BASED`, `fallback_applied=true`; hata kodu ve
  nedeni API'de (`generation.llm_error_code`) ve veritabanında (`processing_metadata.generation.fallback_reason`,
  `error_kind`) izlenir. `LlmCall` tablosuna hata durumlu bir çağrı satırı yazılır. "Kullanılan sağlayıcı/model"
  gösterilmez, çünkü LLM üretimi gerçekleşmedi.
- Fallback kapalıyken kayıt `FAILED` olur; aynı hata kodu yazılır ve hiç test oluşmaz (yanıltıcı başarı yok).

### 4.3 Gerçek kota aşımı (Koşu 2, GEN-05)

- Kayıt #90: HYBRID + GROQ (`openai/gpt-oss-120b`), fallback kapalı.
- Sağlayıcı yanıtı (maskelenmiş, kanıt JSON'unda): Groq 429, `requests per day (RPD): Limit 100, Used 100`, "try again in 14m24s".
- Sınıflandırma: `quota` → API `LLM_QUOTA`; `LlmCall` durumu `QUOTA_EXCEEDED`.
- Deneme sayısı: 1. Günlük kota yeniden denenmez; önerilen bekleme (14 dk) üst sınırı da aşar.
- Sonuç: kayıt `FAILED`, üretilen test 0. Kural tabanlı üretimle maskelenmedi, yanıltıcı başarı yok.
- Fallback açık olsaydı aynı hata, FLT-01/03/05/07'deki gibi kural tabanlı üretime geçişle sonuçlanırdı. Hata kodu ve nedeni yine kayıtta izlenirdi.

### 4.4 Issue maddeleri → kanıt

| Issue maddesi / kabul kriteri | Sonuç | Kanıt |
|---|---|---|
| AI servisi Docker ortamında gerekli bağımlılık ve ortam değişkenleriyle çağrılabiliyor | Worker'da LiteLLM ve Celery hazır. Tüm üretimler API → Celery → worker yoluyla dağıtımda çalıştı. | ENV-01/02, GEN-01…07 |
| Groq ana model bağlantısı ve yapılandırması | Model listesi HTTP 200, `openai/gpt-oss-120b` mevcut. Gerçek üretim: GEN-04/05. | ENV-03 |
| LiteLLM üzerinden Gemini ve yerel Ollama | Gemini model listesi HTTP 200, `gemini-3.1-flash-lite` mevcut. Gerçek üretim: GEN-06/07. Ollama: GEN-02/03. | ENV-04/05 |
| Ollama hazırlığı, servis erişimi, kalıcı model depolama | Worker'dan erişim var. Model adlandırılmış volume'da; yeniden başlatmadan sonra indirme yapılmadan yüklü. Kurulum adımı `ollama-init` (H8-01). | ENV-05/06 |
| Kontrollü fixture + bağımsız referans; üç yöntem ayrı ayrı | `destek_api` + bağımsız referans JSON. Kural tabanlı, LLM tabanlı ve hibrit her sağlayıcıda ayrı kayıt olarak çalıştı. | ENV-07, GEN-01…07 |
| Gerçek AST çıktısı aktarılıyor; GET/POST/PUT/PATCH/DELETE | Her kayıtta `input_source = ast_analysis`. AST API'sinde (`/api/analysis-runs/{id}/ast/`) beş metodun hepsi görüldü (değişmez `ast_five_methods`). | GEN-* değişmezleri |
| Groq, Gemini, Ollama gerçek çağrıları ve Pytest çıktıları | Koşu 1'de her biri iki yöntemde gerçek çağrı yaptı (kayıt başına 17 başarılı `LlmCall`, token sayılarıyla). Örnek çıktılar her koşunun `ornek-pytest/` klasöründe. | §4.1 |
| Seçim, sağlayıcı, model, istenen ve kullanılan yöntem kaydı | API `generation` alanı ve DB `processing_metadata.generation` + `LlmCall` satırları istenenle birebir (değişmezler `provider_used_recorded`, `model_used_recorded`, `llm_call_provider_model`). | GEN-02…07 |
| Celery + Redis, görev kimliği, AnalysisRun durum geçişleri | 15 görevin hepsi worker logunda alındı (15) ve tamamlandı (15); görev kimliği kayıttakiyle aynı. Durum geçişleri her kayıtta zaman damgasıyla izlendi. | CEL-01, `celery-gorev-kayitlari.txt` |
| Kota, timeout, bağlantı, geçersiz çıktı, erişim sorunlarında kontrollü fallback | Gerçek: geçersiz anahtar, olmayan model, bağlantı kesintisi, zaman aşımı (fallback açık/kapalı). Groq'un dakikalık ve Gemini'nin dakikalık hız sınırı gerçek olarak gözlendi ve düzeltildi (§3). Groq günlük kotası gerçek olarak aşıldı: `LLM_QUOTA`, yeniden denenmedi (§4.3). Geçersiz çıktı simüle (§4.5). | §4.2, §4.3, §4.5 |
| Fallback nedeni, son yöntem ve hata bilgisi API ve DB'de izlenebilir | API: `llm_error_code`, `llm_error_message`, `fallback_applied`, `method_used`. DB: `fallback_reason`, `error_kind`, `llm_error_attempts`, hata durumlu `LlmCall`. | §4.2 |
| Sözdizimi, yapı ve bağımsız referans doğrulama sonuçları | Her test için ilk geçiş ve son doğrulama sonucu, hata türleri. Ollama'da 3 `UNDEFINED_NAME` (sözdizimi/yapı) ve 1 `UNVERIFIABLE` aday geçerli sayılmadı. | §4.1, `metrikler.json` |
| En fazla bir düzeltme; geçersiz kod yürütülmez | Tüm kayıtlarda `repair_at_most_once` ve `invalid_not_executed` doğru. Gerçek koşuda düzeltme gerektiren çıktı oluşmadı; düzeltme yolu simüle. | GEN-* değişmezleri, §4.5 |
| Geçerli testler izole runner'a aktarılıyor, sonuçlar kayda bağlı | Geçerli testlerin hepsi yürütüldü (`valid_tests_executed`). API'deki yürütme sayısı DB'deki test yürütmeleriyle aynı (`executions_linked_to_run`). | GEN-* |
| İlk geçiş geçerlilik ve çalıştırılabilirlik oranları; fallback/düzeltme ayrı | §4.1 tablosu (yalnızca fallback kapalı gerçek kayıtlar). Fallback kayıtları §4.2'de ayrı. Düzeltme sayısı ayrı sütunda. | `metrikler.json` |
| Model servis hatası / teknik üretim hatası / geçerli test başarısızlığı ayrımı | Her kayıtta `errors` alanı: sağlayıcı hata çağrıları, geçersiz aday sayısı, geçerli testin FAIL'i (kasıtlı BOLA), yürütme hatası (ERROR/TIMEOUT). | `metrikler.json` |
| Gerçek ve simüle sonuçlar ayrı; doğrulanamayan başarılı sayılmaz | Her adımda `evidence` alanı (gerçek/simüle). `NOT_VERIFIED` mekanizması var; iki koşuda da doğrulanamayan adım yok. | §2, §4.5 |
| API anahtarları ve hassas bilgiler yanıtlarda, loglarda, repoda yok | Denetlenen gizli değerler: `DJANGO_SECRET_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `H803_CANARY`, `H803_USER_PASSWORD`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`. API/rapor, container logları, veritabanı ve depodaki izlenen dosyalarda bulgu yok. Kanarya anahtar gerçek 401 hatasına rağmen hiçbir yere yazılmadı. | SEC-01 |
| Tespit edilen AI/model bağlantı hatalarını gidermek | §3'teki dört hata giderildi ve testle doğrulandı. | §3 |
| Kanıtlar ve commit/PR GitHub'da | Bu belge, [`evidence/`](evidence/), PR. | — |

### 4.5 Simüle edilen hatalar

Geçersiz model çıktısı ve teknik düzeltme yolu gerçek sağlayıcıda istenerek ve tekrarlanabilir biçimde
tetiklenemez. Kota ve hız sınırı bu doğrulamada gerçek olarak da gözlendi (§3, §4.3), ama sınırların tüm
biçimleri ancak birim testleriyle kapsanır. Bu testler **gerçek çağrı sayılmaz**. Çıktı:
[`evidence/simule-hata-testleri.txt`](evidence/simule-hata-testleri.txt).

| Durum | Test |
|---|---|
| Kota / hız sınırı ayrımı, yeniden deneme sınırları | `test_h8_03_llm_retry.py` (28) |
| Tüm LLM çıktısı geçersiz → `invalid_output`, fallback açık/kapalı | `test_h6_02_llm_errors.py::test_all_invalid_llm_output_is_invalid_output_and_falls_back`, `::test_task_invalid_output_without_fallback_fails_with_invalid_output` |
| Hibritte kısmen geçersiz çıktı senaryo bazında değiştirilir | `test_h6_02_llm_errors.py::test_partially_valid_hybrid_output_is_kept_and_substituted_per_scenario` |
| En fazla bir düzeltme; ilk kod ayrı saklanır | `test_h6_02_llm_errors.py::test_validation_repair_limit_is_at_most_one`, `test_generation_persistence.py::test_repair_preserves_first_pass_code`, `agent/…/test_service.py::test_service_blocks_second_repair_attempt` |
| Hata sınıfı kayıt ve LlmCall durumu | `test_generation_persistence.py::test_failed_llm_call_is_recorded_with_error_class`, `test_h6_02_llm_errors.py::test_task_records_classified_failure_without_fallback` |

Sonuç: backend **91 geçti, 3 atlandı**, doğrulama modülü **18/18**. Atlanan 3 test anahtar isteyen canlı testlerdir;
Linux çalıştırıcısında anahtarlar bilerek boş bırakılır. Bu çağrıların gerçek karşılığı §4.1'dedir.

### 4.6 Otomatik testler

- **Backend tam takım** (CI eşdeğeri Linux, Python 3.12 + PostgreSQL 16): **1252 geçti, 15 atlandı, 0 başarısız** (atlananlar: Groq anahtarı gerektiren canlı testler, isteğe bağlı gerçek Docker/Redis testleri ve root olmayan kullanıcı gerektiren testler). `manage.py check` temiz, `makemigrations --check` değişiklik yok.
- **Yeni testler:** `test_h8_03_llm_retry.py` (yeniden deneme, sınıflandırma, deneme sayısı izlenebilirliği) ve `test_h8_03_model_defaults.py` (varsayılan model tutarlılığı). Düzeltmelerden önce kırmızıydı.
- **Dağıtım doğrulaması:** [`e2e/h8-03/run.py`](../../../e2e/h8-03/run.py), §4.

## 5. Sınırlılıklar

| Konu | Durum |
|---|---|
| Ücretsiz katman sınırları | Gemini 15 istek/dk; bir analiz 17 senaryo = 17 çağrı. Ardışık analizlerde bekleme olur (en fazla 60 sn/deneme). Groq `openai/gpt-oss-120b` dakikada 8.000 token sınırlıdır; bir analiz yeniden denemelerle ~1–2 dk sürer. Bekleme dahil tüm üretim Celery görev süre sınırına (`CELERY_TASK_SOFT_TIME_LIMIT`, 540 sn) tabidir; aşılırsa kayıt `TASK_TIMEOUT` olur. Yoğun kullanım ücretli katman gerektirir. |
| Gerçek tetiklenmeyen hatalar | Geçersiz model çıktısı (tüm adayların geçersiz olması) gerçek koşuda oluşmadı (§4.5, simüle). Gerçek koşularda teknik düzeltme gerektiren çıktı da oluşmadı (düzeltme sayısı 0); düzeltme yolu simüle testlerle doğrulanır. |
| Groq günlük kotası | Ücretsiz katmanda `openai/gpt-oss-120b` için günde 100 istek. Bir analiz 17 istek yapar; yani günde en fazla ~5 Groq analizi yapılabilir. Kota dolunca kayıt `LLM_QUOTA` ile durur ya da fallback açıksa kural tabanlıya geçer (§4.3). |
| Ollama modeli | `qwen2.5-coder:1.5b` CPU'da çalışan küçük bir modeldir. İlk geçiş geçerlilik oranı bulut modellerinden düşüktür; bu modelin bir özelliğidir, dağıtım hatası değildir. Daha büyük model `OLLAMA_MODEL` ile seçilebilir. |
| Sağlayıcı hata metni | API ham sağlayıcı mesajını döndürmez, yalnızca sınıflandırılmış kodu ve katalogdaki mesajı döndürür. Maskelenmiş ham metin veritabanında (`processing_metadata`, `LlmCall.error_message`) tutulur ve Groq kuruluş kimliği gibi hesap tanımlayıcılarını içerebilir. Kanıt dosyalarında bunlar maskelendi. Uygulama logları ve saklama politikası #61 (H8-04) kapsamındadır. |
| Kodun üçüncü tarafa gitmesi | Groq ve Gemini seçildiğinde analiz edilen projeden türetilen istem sağlayıcıya gider. Yerel çalışma için Ollama kullanılır (bkz. `docs/audit/week-01-07/MODEL_SELECTION_DECISION.md`). |
| Tarihsel belgeler | `docs/integration/h6-02/api-sozlesmesi.md` ve eski kanıtlar `gemini-1.5-flash` adını tarihsel kayıt olarak içerir. Bunlar değiştirilmedi. Geçerli varsayılan bu belgede ve `.env.docker.example`'dadır. |

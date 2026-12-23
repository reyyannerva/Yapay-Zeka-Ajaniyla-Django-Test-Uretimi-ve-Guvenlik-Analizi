# H8-01 — Backend ve Veritabanı Docker Dağıtımı (Issue #58)

Bu belge, Django/DRF backend'in PostgreSQL, Redis, Celery worker, Ollama ve Docker sandbox ile birlikte
**tek bir Docker Compose yığını** olarak nasıl çalıştırıldığını, tasarım kararlarını ve gerçek ortamda alınan
doğrulama kanıtlarını anlatır.

- Compose dosyası: [`docker-compose.yml`](../../../docker-compose.yml)
- Ortam örneği: [`.env.docker.example`](../../../.env.docker.example)
- Backend imajı: [`backend/Dockerfile`](../../../backend/Dockerfile) (+ [`Dockerfile.dockerignore`](../../../backend/Dockerfile.dockerignore))
- Doğrulama betikleri: [`e2e/h8-01/`](../../../e2e/h8-01/) · Kanıtlar: [`evidence/`](evidence/)

> **H8-05 (#62) sonrası güncel topoloji:** worker Docker API'sine artık doğrudan socket proxy'ye değil,
> istek gövdesini denetleyen **`sandbox-gate`** servisine (`tcp://sandbox-gate:2375`) bağlanır; proxy yalnızca
> kapıdan bağlantı kabul eder ve ayrı, iç (`internal`) `docker-api` ağındadır. Ollama ayrı `llm` ağındadır;
> bütün servislerde bellek/PID sınırları vardır. Bu belgedeki mimari ve kanıtlar H8-01 anındaki durumu anlatır;
> güncel ayrıntı için bkz. [`docs/deployment/h8-05/README.md`](../h8-05/README.md). `e2e/h8-01` betikleri yeni
> topolojiye uyarlanmıştır.

## 1. Mimari

```
                    host (yalnızca 127.0.0.1:8000)
                               │
 ┌──────────── edge ağı ───────┼──────────────────────────────────────────────┐
 │  ollama ◄── ollama-init     │                                               │
 │     ▲                       ▼                                               │
 │     └───────────────── backend (gunicorn)         worker (Celery) ──────────┼──► Groq / Gemini / SMTP
 └───────────────────────────────┼───────────────────────┼─────────┼───────────┘
 ┌──────── data ağı (internal) ──┼───────────────────────┼──┐      │
 │  postgres ◄── migrate (tek seferlik, advisory lock)   │  │      │
 │  redis (parolalı, AOF) ◄──────┴───────────────────────┘  │      │
 └──────────────────────────────────────────────────────────┘      │
 ┌──────── sandbox-control ağı (internal) ───────────────────────────┤
 │  socket-proxy ◄────────────────────────────────────────────────────┘
 │     │ /var/run/docker.sock (ro; yalnızca bu container)
 └─────┼─────────────────────────────────────────────────────────────
       ▼
   Docker daemon ──► testkalkan-run-<id>-<token>  (sandbox: ağ yok, uid 10001, salt okunur, cap-drop ALL)
```

| Servis | İmaj | Görev | Ağlar | Kalıcı veri |
|---|---|---|---|---|
| `postgres` | `postgres:16.16-bookworm` | Veritabanı | data | `pgdata` |
| `redis` | `redis:7.4.12-alpine` | Celery broker (db 0) ve sonuç deposu (db 1); parola zorunlu | data | `redisdata` (AOF) |
| `migrate` | `testkalkan-backend` | Tek seferlik migration (`migrate_locked`) | data | `appcache` (ilk bağlama; H8-06) |
| `backend` | `testkalkan-backend` (hedef `web`) | gunicorn + Django/DRF; Docker CLI **yok** | edge, data | `archives`, `appcache` |
| `worker` | `testkalkan-worker` (hedef `worker`) | Celery: üretim, sandbox yürütmesi, güvenlik analizi | edge, data, sandbox-control | `archives`, `appcache`, çalışma alanı kökü |
| `socket-proxy` | `wollomatic/socket-proxy:1` (digest sabit) | Docker API'sine izin listeli erişim | sandbox-control | — |
| `sandbox-image` | `testkalkan-sandbox:h7-02` | Sandbox imajını oluşturur (tek seferlik) | yok | — |
| `sandbox-workdir` | `testkalkan-backend` | Çalışma alanı kökünü hazırlar ve Docker yeniden başlasa da hazır tutar (sağlık denetimli) | yok | çalışma alanı kökü |
| `ollama` | `ollama/ollama:0.9.0` | Yerel LLM (LiteLLM üzerinden) | edge | `ollama_models` |
| `ollama-init` | `ollama/ollama:0.9.0` | Profil `setup`: `OLLAMA_MODEL`'i bir kez indirir (`docker compose run --rm ollama-init`) | edge | — |
| `mailpit` | `axllent/mailpit:v1.34.1` (profil `mail`) | Yerel SMTP + arayüz | edge | — |

Başlatma sırası Compose bağımlılıklarıyla zorlanır: `postgres` sağlıklı → `migrate` başarıyla biter →
`backend`/`worker` başlar; `worker` ayrıca `redis` ve `socket-proxy` sağlıklı, `sandbox-image` ve
`sandbox-image` başarıyla bitmiş ve `sandbox-workdir` sağlıklı olmadan başlamaz. Uzun süren servisler
`restart: unless-stopped`, tek seferlik servisler `restart: "no"` kullanır.

**H8-02 için:** frontend servisi `edge` ağına katılır ve API'ye `http://backend:8000` adresiyle ulaşır
(`backend` `DJANGO_ALLOWED_HOSTS` içindedir). Tarayıcı kökenleri `CORS_ALLOWED_ORIGINS`/`CSRF_TRUSTED_ORIGINS` ile
verilir (varsayılan `http://localhost:8080`). Ters vekil `X-Forwarded-*` başlıkları gönderecekse vekil adresi
`GUNICORN_FORWARDED_ALLOW_IPS` ile tanımlanmalıdır.

## 2. Kurulum ve çalıştırma

**Ön koşullar:** Docker Engine 24+ ve Docker Compose v2.20+ (BuildKit varsayılan). İlk kurulumda internet
gerekir (imajlar ve ~1 GB Ollama modeli). Linux'ta kullanıcı `docker` grubunda olmalıdır.

```bash
# 1) Ortam dosyası (depo kökünde). .env git tarafından yok sayılır.
cp .env.docker.example .env
python -c "import secrets; print(secrets.token_urlsafe(50))"   # → DJANGO_SECRET_KEY
python -c "import secrets; print(secrets.token_hex(24))"       # → POSTGRES_PASSWORD
python -c "import secrets; print(secrets.token_hex(24))"       # → REDIS_PASSWORD
# Linux'ta: DOCKER_SOCKET_GID=$(stat -c %g /var/run/docker.sock)

# 2) Oluştur ve başlat (sağlık kontrolleri geçene kadar bekler)
docker compose up -d --build --wait
#    Yerel LLM modelini bir kez indirin (~1 GB; volume'da kalıcı). Kural tabanlı üretim bunu beklemez.
docker compose run --rm ollama-init

# 3) Durum ve sağlık
docker compose ps
curl -s http://127.0.0.1:8000/api/health/ready/     # {"status":"ok","checks":{"database":"ok","broker":"ok"}}

# 4) Yönetici hesabı (etkileşimli)
docker compose exec backend python manage.py createsuperuser
```

| İşlem | Komut |
|---|---|
| Loglar | `docker compose logs -f backend worker` |
| Durdurma (veriler korunur) | `docker compose down` |
| Yeniden başlatma | `docker compose up -d --wait` |
| Migration'ı elle çalıştırma | `docker compose run --rm migrate` (eş zamanlı çalıştırmaya karşı kilitli) |
| Bakım komutu | `docker compose exec backend python manage.py <komut>` (ör. `check_database`) |
| Yetim sandbox temizliği | `docker compose exec worker python manage.py sandbox_cleanup` (`--delete` ile siler) |
| Yerel SMTP | `.env`'de `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, ardından `docker compose --profile mail up -d` (arayüz: http://127.0.0.1:8025) |
| **Tüm verileri silme** | `docker compose down -v` (veritabanı, arşivler ve indirilen model silinir; geri alınamaz) |

**Sorun giderme**

- `required variable DJANGO_SECRET_KEY is missing` → `.env` yok ya da zorunlu değer boş (bkz. adım 1).
- `worker` başlamıyor, `socket-proxy` sağlıksız → Linux'ta `DOCKER_SOCKET_GID` socket'in grubu olmalıdır.
- Analiz sonrası yürütme `SANDBOX_UNAVAILABLE` → `docker compose logs socket-proxy` (reddedilen istekler gerekçesiyle
  loglanır) ve `docker compose ps sandbox-image`.
- Windows'ta depo OneDrive gibi bulut eşitlemeli bir klasördeyse BuildKit "invalid file request" hatası verebilir
  (yer tutucu/reparse point dosyaları). Depoyu eşitlenmeyen bir klasöre klonlayın.
- LLM seçildiğinde model bulunamadı hatası → model indirilmemiş: `docker compose run --rm ollama-init`.

## 3. Tasarım kararları

### 3.1 Uygulama sunucusu ve imaj
- **gunicorn** (WSGI) kullanılır; Django geliştirme sunucusu imajda hiç çağrılmaz. Ayarlar
  [`backend/docker/gunicorn.conf.py`](../../../backend/docker/gunicorn.conf.py) içinde, ortamdan değiştirilebilir.
- **Çok aşamalı Dockerfile**, iki hedef: `web` (Docker CLI içermez) ve `worker` (yalnızca Docker CLI eklenir).
  Web süreci ele geçirilse bile Docker daemon'a erişemez.
- **Bağımlılıklar sabit ve doğrulanmış:** çalışma zamanı paketleri `requirements-runtime.txt`'de, imaj
  `requirements-runtime.lock.txt`'yi `pip --require-hashes --no-deps` ile kurar (tüm geçişli bağımlılıklar sürüm +
  SHA-256 ile sabit). Test araçları (`pytest`) imaja girmez; `requirements.txt` geliştirme/CI için ikisini birleştirir.
  Taban imajlar sürüm etiketiyle (socket proxy digest ile) sabitlenmiştir.
- **Derleme bağlamı izin listesiyle sınırlı** (`Dockerfile.dockerignore`): yalnızca `backend/`, `agent/` ve backend'in
  çalışma zamanında okuduğu kontrollü fixture'lar girer; `.env`, sanal ortamlar, yüklenen arşivler ve testler girmez.
- **Ayrıcalıksız ve salt okunur:** süreçler uid/gid 10002 ile çalışır; kod root'a ait ve yazılamaz; container kök
  dosya sistemi `read_only`, yazma yalnızca boyutu sınırlı tmpfs'lerde (`/tmp`, `$HOME`) ve volume'larda;
  `cap_drop: ALL`, `no-new-privileges`. setuid/setgid bitleri imajda kaldırılır ve kalmadığı doğrulanır.
- **Statik dosyalar** (admin, Swagger UI/ReDoc) imaj oluşturulurken `collectstatic` ile toplanır ve WhiteNoise ile
  sunulur (`DJANGO_SERVE_STATIC=true`; geliştirmede kapalı).

### 3.2 Migration
Migration, `backend`/`worker`'dan önce biten **tek seferlik `migrate` servisidir**. Servis tekrar başlatılırsa, elle
`docker compose run` yapılırsa veya iki kurulum aynı veritabanını kullanırsa yarış olabileceği için
[`migrate_locked`](../../../backend/core/management/commands/migrate_locked.py) komutu PostgreSQL **oturum düzeyinde
advisory lock** alır: ikinci süreç kilidi bekler (üst süre `MIGRATE_LOCK_TIMEOUT`, varsayılan 300 sn), ardından
`migrate` zaten uygulanmış adımları atlar. Kilit sahibinin bağlantısı koparsa PostgreSQL kilidi kendiliğinden bırakır.
Şema, migration geçmişi ve `AnalysisRun` durum yönetimi **değiştirilmedi** (bu issue'da yeni migration yok).

### 3.3 Sandbox'ın dağıtımda güvenli kullanımı
Güvenilmeyen hedef proje ve üretilen testler, H7-02'deki gibi her yürütmede ayrı bir **sandbox container'ında**
çalışır (ağ yok, uid 10001, salt okunur kök, `cap-drop ALL`, CPU/RAM/PID/süre sınırı). Backend ve worker süreçleri
hedef kodu import etmez veya çalıştırmaz.

Worker artık kendisi bir container olduğu için sandbox'ları başlatmak üzere daemon'a ulaşması gerekir. Seçenekler:

| Seçenek | Değerlendirme |
|---|---|
| Docker socket'ini worker'a bağlamak | Reddedildi: socket erişimi host'ta root eşdeğeridir (issue: "kontrolsüz socket erişimi verilmez"). |
| Docker-in-Docker | Reddedildi: ayrıcalıklı (`privileged`) container gerektirir. |
| **Erişimi kısıtlı socket proxy** | **Seçildi.** Socket'i yalnızca proxy (salt okunur bağlama, nobody kullanıcısı) görür. |

Proxy ([wollomatic/socket-proxy](https://github.com/wollomatic/socket-proxy)) yalnızca sandbox yaşam döngüsünün
gerektirdiği Docker API uçlarına izin verir: `_ping`, `version`, container `create/start/attach/wait/kill/resize`,
container `json` (inspect), container listesi ve container silme. Container kimliği 64 haneli kimlik ya da
`testkalkan-run-<id>-<token>` adı olmalıdır. Image, volume, network, exec, build, system ve swarm uçları 403 döner.
Bind mount yalnızca sandbox çalışma alanı kökünden yapılabilir (`/`, `docker.sock` vb. reddedilir). Proxy'ye
yalnızca `worker` adından gelen bağlantı kabul edilir; proxy, yalnızca worker ile paylaştığı internal ağdadır.
Sandbox container'ları `--network none` ile çalıştığından proxy'ye ulaşamaz.

Kod tarafında `SANDBOX_DOCKER_HOST` (`tcp://socket-proxy:2375`) ayarı eklendi. Docker CLI'ya backend ortamından
**yalnızca** bu doğrulanmış değer aktarılır (şema/biçim allowlist'i; kimlik bilgisi, `ssh://`, sorgu dizesi
reddedilir).

Sandbox bind mount'unun kaynağı daemon tarafındaki bir yoldur. Bu yüzden çalışma alanı kökü (`SANDBOX_WORK_ROOT`,
varsayılan `/srv/testkalkan/work`) worker'a **aynı mutlak yolla** bağlanır. Böylece worker'ın yazdığı yol, daemon için
de geçerlidir. `sandbox-workdir` servisi bu kökü worker kullanıcısına (0700) hazırlar.

**Docker yeniden başlatıldığında:** Docker Desktop'ta bu yol VM'in geçici kök dosya sistemindedir ve daemon yeniden
başlayınca silinir. Daemon `restart: unless-stopped` servislerini Compose bağımlılıklarına bakmadan başlatır ve eksik
bind kaynağını `root:root 0755` olarak yeniden oluşturur; tek seferlik bir hazırlık servisi bu durumda yeniden
çalışmaz ve analiz `WORKSPACE_ERROR` ile düşer. Bu yüzden `sandbox-workdir` uzun süreli bir servistir: her başlatmada
(daemon başlangıcı dahil) ve 30 saniyede bir yalnızca kök dizinin sahipliğini/iznini yeniden uygular, sağlık denetimi
`10002:10002:700` durumunu doğrular. Worker giriş noktası, sandbox etkinse kök yazılabilir olana kadar Celery'yi
başlatmaz (`SANDBOX_WORK_ROOT_WAIT_SECONDS`, varsayılan 60 sn; süre dolarsa 75 ile çıkar ve restart politikası yeniden
dener). Kalıcı `/srv` kullanan Linux sunucularda da davranış aynıdır.

### 3.4 Sağlık kontrolleri
- `GET /api/health/live/`: süreç ayakta mı. `GET /api/health/ready/`: PostgreSQL (`SELECT 1`) ve Redis broker
  erişimi (≤ 2 sn). Kimlik doğrulama istemez. Yanıt yalnızca `ok`/`unavailable` içerir (hata metni, adres, sürüm
  yok); 503 gövdesi H6-02 standart hata biçimindedir. HTTPS yönlendirmesinden muaftır (container içi düz HTTP
  denetimi).
- Compose healthcheck'leri: `pg_isready`, `redis-cli ping` (parolalı), backend `ready` ucu, worker için
  `celery inspect ping`, socket proxy'nin kendi denetimi, `ollama list`.

### 3.5 Ortam ve gizli değerler
Zorunlu gizli değerler (`DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`) Compose'ta `${VAR:?}` ile
zorunludur: boşsa yığın başlamaz. Her servis yalnızca ihtiyaç duyduğu değişkenleri alır (ör. `ollama` hiçbir gizli
değer almaz). Groq/Gemini anahtarları opsiyoneldir; boşsa sistem başlar, ilgili sağlayıcı seçildiğinde anlaşılır
hata ve (açıksa) kontrollü fallback olur. Yerel HTTP kurulumu için güvenli çerez/HSTS/HTTPS yönlendirmesi kapalı
gelir; HTTPS sonlandıran bir ters vekil arkasında bunlar açılmalıdır (`.env.docker.example`).

## 4. Doğrulama sonuçları

Tüm sonuçlar 2026-12-04'te Windows 11 + Docker Desktop (Engine 29.1.3) üzerinde, `bash e2e/h8-01/run.sh --fresh`
ile **temiz kurulumdan** (veri volume'ları silinerek) alınmıştır. Ham çıktılar [`evidence/`](evidence/) altındadır.
Kanıt dosyalarına yazılmadan önce `.env`'deki gizli değerler maskelendi. Son adımda kanıtlarda gizli değer taraması
yapıldı ve sonuç "YOK" oldu. `services.txt` aynı yığından 18:33 UTC'de yeniden üretildi (yerel `:dev` imajlarını
listeden çıkarmak için). Diğer kanıtlar 18:18–18:22 UTC arasındadır.

### 4.1 Kabul kriterleri → kanıt

| Kabul kriteri | Sonuç | Kanıt |
|---|---|---|
| Backend, PostgreSQL, Redis ve Celery worker Compose ile başlıyor | `up --wait` temiz kurulumda **22 sn**. 6 uzun süreli servis `healthy`, 3 tek seferlik servis `Exited (0)`. | [`services.txt`](evidence/services.txt) |
| Backend uygulama sunucusunda, servislere bağlı | gunicorn (WSGI). `ready` → `{"database":"ok","broker":"ok"}` | `e2e-analyze.json` H8-E2E-01 |
| Migration temiz kurulumda ve mevcut DB'de çalışıyor | Temiz kurulum: 47 `Applying` satırı. Mevcut DB: `No migrations to apply`. Eş zamanlı 2 süreç: ikincisi kilidi bekledi, ardından `No migrations to apply`. Her ikisi `exit=0`, uygulanmamış migration **0**. | `migrate-clean-install.log`, `migrate-existing-db.log`, `migrate-concurrent.log` |
| Kayıtlar ve dosyalar yeniden başlatmada korunuyor | `down` + `up` sonrası **5/5**. Kullanıcı yeniden giriş yaptı, run `COMPLETED`. Sayılar aynı (17 test, 17 yürütme, 7 bulgu, 13 referans). Arşiv SHA-256 aynı. | [`e2e-persist.json`](evidence/e2e-persist.json) |
| Celery görevleri Redis üzerinden alınıyor | API → `QUEUED` → `ANALYZING` → `EXECUTING` → `SCANNING` → `COMPLETED`. Kayıtlı görevler: `run_test_generation`, `run_test_execution`. | H8-E2E-05/06, `services.txt` |
| Ollama Compose'ta ve backend'den erişilebilir | Hem `backend` hem `worker` `/api/tags` → `qwen2.5-coder:1.5b` | H8-E2E-10 |
| Groq, Gemini, Ollama, SMTP ortam yapılandırması | Tüm değişkenler `.env.docker.example`'da, değerler boş. SMTP: Mailpit'e şifre sıfırlama e-postası ulaştı (bağlantı var; uid/token kanıta yazılmadı). | [`smtp-password-reset.json`](evidence/smtp-password-reset.json) 3/3 |
| Sandbox dağıtımla uyumlu, izolasyon korunuyor | 17 test gerçek sandbox'ta koştu: 16 PASS, 1 FAIL. FAIL kasıtlı BOLA açığından geliyor. Sandbox ayarları: `network_mode none`, uid 10001, salt okunur kök, `cap_drop ALL`, PID 256, RAM 768 MiB, socket bağlı değil, container silindi. Proxy dışı işlemler (image/network/volume/exec/system, `/` ve `docker.sock` bağlama) **403**. Yürütme sonrası artık container veya çalışma alanı kalmadı. | H8-E2E-07, [`security-probes.json`](evidence/security-probes.json) 9/9 |
| Bağımlılıklar, healthcheck'ler, başlatma sırası | Redis durdurulunca `ready` 503 (`broker: unavailable`) döndü, `live` 200 kaldı. Docker backend'i `unhealthy` işaretledi. Redis gelince backend yeniden başlatılmadan `healthy` oldu. | [`health-outage.json`](evidence/health-outage.json) 3/3 |
| Şema, sahiplik, AnalysisRun durum yönetimi korundu | Yeni migration yok (`makemigrations --check`: değişiklik yok). B kullanıcısı A'nın kaynaklarında **404**, anonim istek **401**. | H8-E2E-09 |
| H8-02 frontend için ağ/API yapılandırması | `edge` ağı, `http://backend:8000`, CORS/CSRF değişkenleri (bkz. §1) | `docker-compose.yml` |
| Gerçek gizli değer repoda yok | `.env` git-ignore'da. Zorunlu sır boşsa `docker compose config` hata veriyor. İzlenen dosyalarda CI sır taraması uygulandı. | [`missing-secret.txt`](evidence/missing-secret.txt) |
| Yapılandırma, örnek env, kanıtlar ve PR repoda | Bu belge, [`evidence/`](evidence/) ve PR | — |

Uçtan uca akış (`e2e-analyze.json`) temiz kurulumda **11/11** geçti. Yeniden başlatmadan sonra yeni kullanıcılar ve
yeni bir run ile tekrar çalıştırıldı ve yine **11/11** geçti (`e2e-analyze-after-restart.json`). Bu ikinci koşu, yeniden
oluşan container IP'leriyle proxy erişim listesinin de çalıştığını gösterir.

### 4.2 Otomatik testler

- Yeni birim/entegrasyon testleri: [`backend/core/tests/test_h8_01_deploy.py`](../../../backend/core/tests/test_h8_01_deploy.py)
  (**28 test**). Kapsamı:
  - sağlık uçları (yöntem kısıtı, önbellek başlıkları, 503'te iç hata metninin sızmaması, erişilemeyen broker'da hızlı yanıt, HTTPS muafiyeti);
  - `migrate_locked` (kilit alma/bırakma, zaman aşımı, bekleyip devam etme);
  - `SANDBOX_DOCKER_HOST` doğrulaması ve Docker CLI ortamına yalnızca izinli değişkenlerin geçmesi;
  - WhiteNoise'ın isteğe bağlı olması.
- Tam backend regresyonu, CI ile eşdeğer Linux ortamında (`python:3.12.16-slim` + `postgres:16.16`) çalıştırıldı:
  - `manage.py check`, `makemigrations --check`, `migrate --check` ve OpenAPI `--validate --fail-on-warn` başarılı;
  - pytest: **1111 passed, 12 skipped**. Atlananlar isteğe bağlı gerçek Docker/LLM testleridir.

## 5. Bilinen sınırlılıklar ve devredilenler

| Konu | Durum / devredilen |
|---|---|
| Socket proxy kapsamı | Proxy uç ve yöntem, bind-mount kaynağı ve istemci düzeyinde filtreler. `create` gövdesindeki `Privileged`, adlandırılmış volume ve container adı alanlarını **filtrelemez**. Bu risk, proxy'ye yalnızca worker'ın erişebilmesiyle sınırlanmıştır. Gövde denetimi (ör. kendi küçük doğrulayıcı vekilimiz) **#62 (H8-05)** güvenlik sertleştirmesinde değerlendirilecek. |
| Docker daemon root eşdeğeri | Sandbox izolasyonu container sınırına dayanır. Daha güçlü izolasyon (gVisor `runsc`, rootless Docker) bu MVP'nin kapsamı dışındadır ve #62'de not edilecek. |
| Uygulama container'larında bellek/CPU sınırı yok | Sandbox container'ları sınırlıdır. `backend`/`worker`/`ollama` için `mem_limit`/`cpus` henüz yok → **#62**. |
| `check --deploy`, imaj zafiyet taraması | Yerel HTTP varsayılanları nedeniyle deploy uyarıları beklenir. HTTPS sonlandırma ve imaj taraması (Trivy vb.) → **#62**. |
| İmaj boyutu | `backend` 758 MB, `worker` 820 MB. Büyük kısım LiteLLM bağımlılık ağacından geliyor. Küçültme için bağımlılık incelemesi ileride yapılabilir. |
| Log yönetimi | Docker `json-file` (10 MB × 3) döndürmesi var. Merkezi log toplama ve izleme → **#61 (H8-04)**. |
| LLM sağlayıcıları | #58'de uçtan uca yalnızca `RULE_BASED` koşuldu. Ollama erişimi doğrulandı. Groq/Gemini ile canlı üretim → **#60 (H8-03)**. |
| Frontend | Bu issue yalnızca ağ ve API yapılandırmasını hazırlar. Frontend servisi **#59 (H8-02)** ile eklendi: [`docs/deployment/h8-02/README.md`](../h8-02/README.md). |
| Linux socket grubu | Linux'ta `DOCKER_SOCKET_GID` ayarlanmalıdır (Docker Desktop'ta `0`). Kanıtlar yalnızca Docker Desktop'ta alındı. |
| `--fresh` ve model volume'u | `run.sh --fresh` `ollama_models` volume'unu bilerek korur (~1 GB'lık model yeniden indirilmez). Model indirme `ollama-init` ile ayrıca doğrulandı. |
| Windows'ta yerel testler | Windows'ta, Python 3.12 ile 29 test başarısız. Bunlar platforma özgü: SIGALRM ve sembolik bağ ayrıcalığı. Aynı 29 hata değişiklik öncesi `main` (a948b72) üzerinde de görülüyor. Linux/CI ortamında hepsi geçiyor (§4.2). |
| OneDrive | Depo OneDrive klasöründeyken BuildKit derleyemedi. Kanıtlar, deponun OneDrive dışındaki bir kopyasından alındı (§2 Sorun giderme). |

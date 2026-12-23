# H8-05 — Docker Dağıtım Güvenliği ve Ortam Yapılandırmasının Kontrolü (Issue #62)

Bu belge H8-01 (#58), H8-02 (#59), H8-03 (#60) ve H8-04 (#61) ile kurulan Docker Compose dağıtımının güvenlik
denetimini anlatır. İçerik:

- denetimde bulunan sorunlar ve önem seviyeleri;
- yapılan yapılandırma ve kod değişiklikleri;
- canlı yığında ve otomatik testlerle alınan doğrulama kanıtları;
- kabul edilen artık riskler ve dağıtım kontrol listesi.

Kanıtların tamamı gerçek koşulardan alınmıştır. Hiçbir sonuç elle yazılmamıştır.

- Kod:
  - [`backend/core/sandbox/gate.py`](../../../backend/core/sandbox/gate.py): Docker API politika kapısı (yeni servis
    `sandbox-gate`).
  - [`docker-compose.yml`](../../../docker-compose.yml): ağ ayrımı, yetki ve kaynak sınırları.
  - [`frontend/nginx/testkalkan.conf`](../../../frontend/nginx/testkalkan.conf): HTTPS vekil başlıkları.
  - [`frontend/src/features/auth/returnPath.ts`](../../../frontend/src/features/auth/returnPath.ts): girişten sonra
    güvenli dönüş yolu.
- Otomatik testler:
  - [`test_h8_05_sandbox_gate.py`](../../../backend/core/tests/test_h8_05_sandbox_gate.py): 114 test.
  - [`test_h8_05_deploy_hygiene.py`](../../../backend/core/tests/test_h8_05_deploy_hygiene.py): 10 test (gizli değer hijyeni ve nginx).
  - [`returnPath.test.ts`](../../../frontend/src/features/auth/returnPath.test.ts) ve
    [`Login.test.tsx`](../../../frontend/src/features/auth/Login.test.tsx).
- Dağıtım doğrulaması:
  - [`e2e/h8-05/run.py`](../../../e2e/h8-05/run.py): 26 adım.
  - [`scan.sh`](../../../e2e/h8-05/scan.sh): imaj, bağımlılık ve Git geçmişi taraması.
  - Kanıtlar [`evidence/`](evidence/) dizinindedir.

## 1. Kapsam ve yöntem

1. **Statik inceleme:** Dockerfile'lar, `docker-compose.yml`, `.env*.example`, `.gitignore`, `.dockerignore`,
   nginx yapılandırması ve Django ayarları satır satır incelendi.
2. **Tehdit modeli:** Hedef Django/DRF projeleri ve AI'ın ürettiği pytest kodu **güvenilmeyen koddur**.
   - Bu kod yalnızca sandbox container'ında çalışır; sandbox'ta kod yürütmek saldırgan için verilmiş kabul edilir.
   - Ek olarak worker sürecinin ele geçirildiği senaryo (ör. bir bağımlılık açığı) da incelendi. Bu durumda Docker
     API'si üzerinden host'a çıkılamamalıdır.
3. **Canlı doğrulama:** Tam yığın (`docker compose --profile mail up`) üzerinde kontrollü fixture'lar ve saldırı
   denemeleriyle `e2e/h8-05/run.py` çalıştırıldı.
   - Sandbox içinden gözlem için `sandbox_probe.py` kullanıldı.
   - Ele geçirilmiş worker senaryosu `worker_driver.py` ile canlandırıldı.
4. **Tarama:**
   - Trivy 0.67.2 ile HIGH/CRITICAL zafiyet ve gizli değer taraması (bütün imajlar).
   - `npm audit --omit=dev`.
   - gitleaks 8.28.0 ile bütün Git geçmişi.
5. **Düzeltme ve yeniden test:** Bulunan her sorun düzeltildi, sonra aynı betiklerle yeniden doğrulandı.

## 2. Bulunan sorunlar ve önem seviyeleri

Önem seviyesi: **Kritik** = host veya bütün veriler ele geçirilebilir; **Yüksek** = gizli bilgi veya servis
ayrımı aşılabilir; **Orta** = savunma katmanı eksik veya kötüye kullanım ya da hizmet dışı bırakma mümkün;
**Düşük** = sertleştirme eksiği.

| # | Önem | Bulgu (H8-01/H8-02 sonrası durum) | Durum |
|---|---|---|---|
| B1 | **Kritik** | Socket proxy yalnızca HTTP yöntemi ve yolunu süzüyordu. `POST /containers/create` **gövdesi** denetlenmiyordu. Ele geçirilmiş bir worker `Privileged`, host kök dizini bağlama, `/var/run/docker.sock` bağlama, `--network host`, `--pid host`, `SYS_ADMIN` gibi seçeneklerle container açıp host'ta root olabilirdi. Ayrıca adı bilinen başka container'ları (ör. postgres) inceleyebilir ya da durdurabilirdi. | **Giderildi** (§3.1): `sandbox-gate` |
| B2 | Yüksek | Redis `command: sh -c "redis-server …"` ile başlatıldığı için imajın yetki düşüren giriş betiği atlanıyordu: **redis-server uid 0 (root) olarak çalışıyordu**. | **Giderildi**: `docker-entrypoint.sh` üzerinden başlatılıyor, uid 999 |
| B3 | Orta | Ollama `edge` ağındaydı: kimlik doğrulaması olmayan Ollama API'sine frontend ve backend container'larından erişilebiliyordu (model indirme/silme, kaynak tüketimi). | **Giderildi**: ayrı `llm` ağı, yalnızca worker ve ollama-init |
| B4 | Orta | Servislerin hiçbirinde bellek ve PID sınırı yoktu: tek bir servisteki kaçak süreç veya fork bombası host'u kilitleyebilirdi. | **Giderildi**: bütün servislerde `mem_limit` ve `pids_limit` |
| B5 | Orta | Üçüncü taraf servisler (postgres, redis, ollama, mailpit) varsayılan Linux capability'leriyle ve yazılabilir kök dosya sistemiyle çalışıyordu. `no-new-privileges` yoktu. | **Giderildi**: `cap_drop: ALL` (+ yalnızca gerekenler), `read_only`, `no-new-privileges` |
| B6 | Orta | Frontend imajında 39 HIGH/CRITICAL düzeltilebilir Alpine paket zafiyeti vardı (taban imaj paketleri güncel değildi). | **Giderildi**: `apk upgrade`; kalan 4 nginx bulgusu bu yapılandırmada geçerli değil (§6.1) |
| B7 | Orta | Worker imajındaki Docker CLI 28.5.2'nin Go standart kütüphanesinde 30 bulgu vardı (1 CRITICAL `crypto/tls`). TLS kullanılmadığı için sömürülemezdi. | **Giderildi**: Docker CLI 29.10.2 (digest sabit); worker'da düzeltilebilir bulgu kalmadı |
| B8 | Orta | nginx dış vekilin `X-Forwarded-Proto: https` başlığını `$scheme` (`http`) ile eziyordu. Üretim HTTPS ayarlarıyla (`SECURE_SSL_REDIRECT` + `SECURE_PROXY_SSL_HEADER`) **sonsuz yönlendirme** oluşurdu. Dış vekilin adresi güvenilir kabul edilemediği için istek sınırı ve loglar tek bir vekil IP'sine çökerdi. | **Giderildi** (§3.3) |
| B9 | Orta | `react-router-dom` 6.30.6 açık yönlendirme bulgusu (npm audit HIGH). Bilinmeyen yolları yakalayan korunan `*` rotası saldırganın bağlantısındaki yolu (ör. `//evil.example`) giriş sonrası dönüş hedefi olarak saklıyordu. | **Giderildi** (uygulama düzeyinde, §3.4); kütüphane yükseltmesi büyük sürüm (§7) |
| B10 | Düşük | Mailpit v1.34.1'de 19 HIGH bulgu vardı; container root olarak çalışıyordu. | **Giderildi**: v1.35.1 (3 HIGH), uid 1000, salt okunur |
| B11 | Düşük | Socket proxy imajı `:1` kayan etiketiyle yazılmıştı. Digest sabitti ama okunan sürüm belirsizdi. | **Giderildi**: `1.14.0@sha256:…` (aynı digest) |

**Sorun bulunmayan denetim alanları:**
- Kaynak kodda, Git geçmişinde, imajlarda, frontend derleme çıktısında ve loglarda gizli değer yok.
- `.env` dosyası hiçbir commit'te yok.
- `DEBUG=False`, `ALLOWED_HOSTS`, CORS ve CSRF ayarları doğru.
- JWT, hesap kilitleme, şifre sıfırlama ve arşiv yükleme kontrolleri dağıtımda korunuyor.
- Sandbox ağ, dosya sistemi, yetki ve kaynak sınırları uygulanıyor.

Ayrıntılar §5'tedir. H8-01'deki sandbox sertleştirmesi zaten doğruydu. B1 o sertleştirmenin **atlatılabildiğini**
gösteriyordu; şimdi kapıda zorunlu tutuluyor.

## 3. Yapılan değişiklikler

### 3.1 `sandbox-gate`: Docker API politika kapısı (B1)

```
worker ──tcp://sandbox-gate:2375──► sandbox-gate ──► socket-proxy ──► /var/run/docker.sock
        (sandbox-control, iç ağ)     (docker-api, iç ağ)   (salt okunur bağlama)
```

- Kapı yalnızca standart kütüphaneyle yazılmış küçük bir HTTP vekilidir (`python -m core.sandbox.gate`).
  - Django yüklemez ve backend imajını kullanır.
  - Uid 10002 ile çalışır; capability yok, kök dosya sistemi salt okunur; 128 MiB bellek, 32 PID.
- Worker'ın Docker API'sine tek yolu kapıdır.
  - Socket proxy yalnızca kapıdan bağlantı kabul eder (`-allowfrom=sandbox-gate`).
  - Proxy ayrı, iç (`internal`) `docker-api` ağındadır; worker'ın o ağda bacağı yoktur.
- **Uç noktalar:**
  - Yalnızca sandbox yaşam döngüsünün kullandıkları açıktır: ping, version, filtreli liste, create, start, attach,
    wait, kill, resize, inspect ve remove.
  - Image, volume, network, exec, info, events, build ve pull kapalıdır.
- **Container erişimi:**
  - Yalnızca kapıdan oluşturulmuş container'lar kullanılabilir. Kapı oluşturma yanıtlarından ID'leri öğrenir; adlar
    `testkalkan-run-<id>-<hex>` biçimindedir.
  - Başka bir container'ın ID'si bilinse bile reddedilir (`unknown_container`).
- **`POST /containers/create` gövdesi** H7-02 sandbox profiline birebir uymak zorundadır:
  - imaj `SANDBOX_IMAGE`, kullanıcı `10001:10001`, entrypoint `python`, çalışma dizini `/sandbox/work`, etiket
    `testkalkan.role=sandbox`;
  - ağ `none`; `cap_drop ALL`; `cap_add` yok; `security_opt` yalnızca `no-new-privileges`; salt okunur kök;
    `privileged` yok;
  - IPC/PID/UTS/cgroup ad alanları host'la paylaşılmaz; `MaskedPaths`/`ReadonlyPaths` varsayılan kalır;
  - bellek en fazla 2048 MB ve takas belleğe eşit, CPU en fazla 2, PID en fazla 512;
  - ulimit core 0, nofile en fazla 4096; restart yok; log sürücüsü json-file;
  - tmpfs yalnızca `/tmp` ve `/sandbox/home` (`noexec`, `nosuid`, `nodev`);
  - **tek bir bağlama:** `SANDBOX_WORK_ROOT` altındaki çalışma alanı, salt okunur;
  - bilinmeyen ya da boş olmayan host anahtarları (`Binds`, `Devices`, `PidMode`, `Runtime`, …) reddedilir.
- **Protokol güvenliği:**
  - `start` gövdesi boş olmalıdır.
  - `Upgrade` başlığı yalnızca attach'ta kabul edilir. Yukarı akış 101 dönmeden bağlantı çift yönlü borulanmaz; bu,
    istek kaçakçılığını önler.
  - Chunked gövdeler çözülür; baş kısım en fazla 16 KiB, gövde en fazla 256 KiB.
  - Ret kodları: politika ihlalinde 403 `sandbox-gate: politika ihlali (<kodlar>)`; bozuk istekte 400; yukarı akışa
    ulaşılamazsa 502.
- **Kayıtlar:** Her ret `sandbox.gate.denied` olarak WARNING seviyesinde gerekçe kodlarıyla H8-04 JSON biçiminde
  yazılır. Oluşturma ve başlatma olayları da kaydedilir.
- **Sabitleme:** Politika, Docker CLI'nın gerçekte gönderdiği istek gövdelerine göre yazıldı. CLI 29.10.2 ve 28.5.2
  gövdeleri sahte bir daemon'la yakalandı: [`fixtures/h8_05/docker_create_body.json`](../../../backend/core/tests/fixtures/h8_05/docker_create_body.json).
  Dockerfile'daki CLI sürümü değişirse bu fixture'ı karşılaştıran test başarısız olur ve gövde yeniden yakalanır.

### 3.2 Compose: ağ ayrımı, yetki ve kaynak sınırları (B2–B5, B10, B11)

| Ağ | `internal` | Üyeler | Amaç |
|---|---|---|---|
| `edge` | hayır | frontend, backend, worker, mailpit | Host portları; Groq/Gemini ve SMTP çıkışı |
| `data` | **evet** | postgres, redis, migrate, backend, worker | Veritabanı ve kuyruk; dış ağ yok |
| `llm` | hayır¹ | ollama, ollama-init, worker | Yerel model; frontend ve backend erişemez |
| `sandbox-control` | **evet** | worker, sandbox-gate | Worker → kapı |
| `docker-api` | **evet** | sandbox-gate, socket-proxy | Kapı → proxy |
| (yok) | — | sandbox container'ları | `--network none` |

¹ `llm` ağı, model ilk açılışta indirilebilsin diye dış ağa açıktır. Ollama'nın host'a portu yoktur.

| Servis | Kullanıcı | Capability | Kök FS | Bellek / PID |
|---|---|---|---|---|
| backend, worker | 10002 | yok | salt okunur | 1 GiB / 256; 2 GiB / 512 |
| frontend | 101 | yok | salt okunur | 256 MiB / 128 |
| sandbox-gate | 10002 | yok | salt okunur | 128 MiB / 32 |
| socket-proxy | 65534 | yok | salt okunur | 64 MiB / 64 |
| postgres, redis | 999 (giriş betiği düşürür) | CHOWN, DAC_OVERRIDE, FOWNER, SETGID, SETUID | salt okunur | 1 GiB / 256; 512 MiB / 64 |
| mailpit | 1000 | yok | salt okunur | 256 MiB / 64 |
| ollama | root² | yok | salt okunur | 4 GiB / 256 |

² Resmî Ollama imajı root kullanıcıyla gelir; model deposu root'a ait volume'dadır. Capability olmadığı, kök dosya
sistemi salt okunur olduğu ve `no-new-privileges` açık olduğu için root yetkisi container dışına taşınamaz
(artık risk R6).

- Bellek sınırları `.env` ile ayarlanabilir: `BACKEND_MEM_LIMIT`, `WORKER_MEM_LIMIT`, `FRONTEND_MEM_LIMIT`,
  `POSTGRES_MEM_LIMIT`, `REDIS_MEM_LIMIT`, `OLLAMA_MEM_LIMIT`.
- postgres ve redis yalnızca giriş betiğinin `chown` ve kullanıcı değiştirme adımı için gereken capability'leri
  alır. Bu capability'ler süreç kullanıcı değiştirdikten sonra etkisizdir (CapEff 0).

### 3.3 HTTPS dış vekil desteği (B8)

- nginx, dış vekilin gönderdiği `X-Forwarded-Proto: https` değerini korur. Başka her değer `$scheme`'e düşer.
- Django bu başlığa yalnızca üretim ayarı `SECURE_PROXY_SSL_HEADER=true` iken güvenir. Frontend portu yalnızca
  127.0.0.1'e yayınlandığı için başlığı yalnızca host'taki vekil gönderebilir.
- Gerçek istemci IP'si için isteğe bağlı realip dosyası:
  - Örnek: [`frontend/nginx/examples/trusted-proxy.conf`](../../../frontend/nginx/examples/trusted-proxy.conf).
  - Varsayılan imajda **hiçbir vekile güvenilmez**, böylece H8-02'nin IP sahteciliği düzeltmesi korunur.
  - Dosya `/etc/nginx/testkalkan.d/` altına bağlanınca yalnızca belirtilen vekil adresinden gelen
    `X-Forwarded-For` kabul edilir.

### 3.4 Girişten sonra güvenli dönüş yolu (B9)

`safeReturnPath` yalnızca kökten başlayan, tek eğik çizgili ve yüzde-kodlaması çözüldüğünde de güvenli kalan yolları
kabul eder. Şunlar reddedilip panoya dönülür:
- `//host`, `/\host`, `\\host` gibi protokole göreli yollar;
- `%5C` ve `%2F%2F` kodlamaları, kontrol karakterleri;
- `https:` ve `javascript:` gibi şemalar.

Bu koruma kütüphane sürümünden bağımsızdır (11 birim testi ve 2 Login entegrasyon testi).

### 3.5 Diğer değişiklikler

- **Ortam örneği:** [`.env.docker.example`](../../../.env.docker.example) bellek sınırlarını, HTTPS/vekil notlarını ve
  sandbox-gate üst sınırlarını içerir.
- **Hijyen testleri:** `test_h8_05_deploy_hygiene.py` her CI koşusunda şunları denetler:
  - `.gitignore` bütün gerçek `.env` dosyalarını dışlar;
  - backend derleme bağlamı izin listesidir ve `.env`'i dışlar;
  - frontend bağlamı `.env`'i dışlar;
  - örnek ortam dosyalarında yalnızca boş ya da yer tutucu değer vardır;
  - depoda izlenen tek `.env*` dosyaları örneklerdir.
- **H8-01 doğrulama betikleri yeni topolojiye uyarlandı** ([`e2e/h8-01/`](../../../e2e/h8-01/)):
  - proxy adresi yerine kapı adresi kullanılıyor;
  - ret işareti olarak kapı mesajı da kabul ediliyor;
  - Ollama erişim beklentisi worker'a göre güncellendi.

  H8-01'in tarihsel kanıt dosyalarına dokunulmadı.

## 4. Doğrulama sonuçları

### 4.1 Canlı dağıtım (`e2e/h8-05/run.py`): 26/26 PASS

Kanıt: [`evidence/h8-05-dogrulama.json`](evidence/h8-05-dogrulama.json). Koşu bilgisi:
- Docker Desktop (Windows 11, WSL2), tam yığın ve `--profile mail`;
- frontend 18080, backend 18000, mailpit 18025;
- koşu zamanı 2026-12-22 23:43:00–23:50:22 UTC; son imajlarla.

| Adım | Doğrulanan | Gözlenen |
|---|---|---|
| NET-01 | Host'a açık portlar | Yalnızca backend, frontend ve mailpit; üçü de `127.0.0.1` |
| NET-02 | Servisler arası erişim matrisi (26 yol) | Frontend yalnızca backend'e erişir. Backend ollama, kapı ve proxy'ye erişemez (DNS yok). Worker proxy'ye erişemez. postgres ve redis internete erişemez. Sapma 0 |
| CNT-01 | Container yetkileri | Hepsinde `privileged=false`, `cap_drop ALL`, `no-new-privileges`, salt okunur kök, bellek/PID sınırı, host bind yok. Root süreç yalnızca ollama'da (CapEff 0) |
| GATE-01 | Ele geçirilmiş worker: 15 politika dışı `docker run` | Hepsi reddedildi: privileged, host/uygulama ağı, `SYS_ADMIN`, host kökü ve docker.sock bind, pgdata volume, seccomp kapatma, maskesiz /proc, root kullanıcı, host PID, cihaz, sınırsız bellek, başka imaj, yabancı ad |
| GATE-02 | Diğer container'lar ve Docker nesneleri | Filtresiz `ps`, postgres'i inceleme/durdurma/silme/exec, images/pull/network/volume/info/events reddedildi; postgres çalışmaya devam etti |
| GATE-03 | Kapının atlanması | Worker proxy'ye (DNS yok) ve socket'e (dosya yok) ulaşamaz; kapı üzerinden izinli çağrı çalışır |
| SBX-01 | Sandbox ağı | Yalnızca `lo` arayüzü var. 14 hedefin (postgres, redis, backend, frontend, ollama, kapı, proxy, host ağ geçidi, 169.254.169.254, internet) hepsi `NO_DNS`/`ENETUNREACH` |
| SBX-02 | Sandbox'ta gizli değer ve veri | Ortamda yalnızca imajın Python değişkenleri ve sandbox'ın izinli değişkenleri var (15 anahtar), sır yok. Docker socket, arşiv/rapor volume'ları ve diğer çalışma alanları görünmüyor; tek bağlama kendi çalışma alanı (salt okunur) |
| SBX-03 | Sandbox yetkisi | uid 10001; CapEff 0; NoNewPrivs 1; seccomp 2; `setuid(0)` EPERM; `/tmp` üzerinde yürütme EACCES |
| SBX-04 | Kaynak sınırları | `memory.max` 768 MiB, takas 0, `pids.max` 256, `cpu.max` 1 CPU. Fork bombası 255 süreçte EAGAIN ile durdu |
| SBX-05 | Bellek aşımı | Çıkış 137, Docker OOM bildirdi; container ve çalışma alanı silindi |
| SBX-06 | Süre aşımı | 10 sn sınırında host tarafından öldürüldü (10,3 sn); kaynaklar temizlendi |
| HOST-01 | Kötü niyetli hedef proje (`settings.py` içe aktarılınca iz dosyası yazar ve bağlantı dener) | Analiz tamamlandı (16 PASS / 1 FAIL). İz dosyası backend'de ve worker'da **yok**: kod yalnızca sandbox'ta çalıştı; artık container 0 |
| SBX-07 | Başarısız sandbox işlemi | `EXECUTION_COLLECTION_FAILED` ile FAILED; artık container ve çalışma alanı 0 |
| AUTH-01 | JWT | Kimliksiz, `alg=none` ve imzası bozuk token → 401 |
| AUTH-02 | Kullanıcı sahipliği | B, A'nın projesini, analizini ve testlerini göremez, projesini silemez (404); A'nın projesinde analiz başlatamaz (400) |
| AUTH-03 | Hesap kilitleme | 3 başarısız deneme `[401, 401, 429]`; ardından doğru parola da 429 `account_locked` alır. Kilit 15 dk; access 15 dk, refresh 7 gün, rotasyon ve kara liste açık |
| AUTH-04 | SMTP şifre sıfırlama (Mailpit) | Kayıtlı ve kayıtsız adres aynı 200 gövdesini alır. Bağlantı tek kullanımlık (ikinci deneme 400); eski parola 401, yeni parola 200. Bağlantı frontend adresine gider |
| AUTH-05 | Kimlik uçlarında istek sınırı | 10 istek/dk/IP; 11. istek 429 |
| UPL-01 | Arşiv güvenliği | Yol geçişi, mutlak yol, sembolik bağ, sıkıştırma bombası, desteklenmeyen tür ve ZIP olmayan içerik 400 `validation_error` alır; boyut aşımı 413. Depo dosya sayısı değişmedi, dizin dışına yazma yok |
| DEP-01 | Django ayarları | DEBUG kapalı (404'te hata ayıklama sayfası yok); yabancı Host 400; yabancı kökene CORS izni yok; API şeması ve Swagger UI anonim kullanıcıya 401; frontend güvenlik başlıkları (CSP, `X-Frame-Options: DENY`, `nosniff`) var; frontend `/admin/`'i backend'e iletmez (SPA döner), admin yalnızca backend'in loopback portunda |
| DEP-02 | `check --deploy` | §4.3 |
| DEP-03 | HTTPS dış vekil benzetimi | Üretim ayarlarıyla düz HTTP 301 → `https://`. `X-Forwarded-Proto: https` ile 401 (döngü yok) ve HSTS `max-age=31536000; includeSubDomains; preload`. Çerezler `Secure`. Güvenilen vekil dosyasıyla gerçek istemci IP'si (`203.0.113.77`) loglanır. Yığın sonra özgün ayarlara döner |
| SEC-01 | Gizli değerlerin dağılımı | backend ve worker: Django anahtarı, LLM anahtarları, DB parolası. postgres: DB parolası. redis: Redis parolası. frontend, kapı, proxy, ollama ve mailpit: **hiçbiri** |
| SEC-02 | İmajlarda ve frontend çıktısında sır | İmaj ortamı ve katman geçmişinde `.env` değeri yok; `.env` veya anahtar dosyası yok. Frontend derleme çıktısında anahtar kalıbı ve `.env` değeri yok |
| SEC-03 | Loglarda sır | Bütün servis loglarında gizli değer, parola, JWT ve sıfırlama token'ı 0. Kapı her reddi WARNING olarak kaydetti |

Ek kanıtlar:
- [`evidence/sandbox-sonda.json`](evidence/sandbox-sonda.json): sandbox içinden ham gözlemler.
- [`evidence/kapi-ret-ornekleri.jsonl`](evidence/kapi-ret-ornekleri.jsonl): kapının gerçek ret kayıtları.

### 4.2 H8-01 doğrulamalarının yeni topolojide tekrarı

[`evidence/h8-01-probes.json`](evidence/h8-01-probes.json): uyarlanan H8-01 güvenlik yoklamaları **8/9 PASS**.

- SEC-01…07 ve SEC-09 geçti. SEC-09'da kapı 62 reddi gerekçesiyle kaydetti, proxy hiçbir isteği engellemek zorunda
  kalmadı; bütün yasak istekler kapıda durdu.
- SEC-08 bu yığınla ilgisi olmayan **bir** container yüzünden başarısız: `testkalkan-run-950021-c460566a6a36`.
  - Bu container 2026-12-06'da yerel bir PDQ deneyinin bıraktığı, durmuş bir container'dır (`pdq-cov` imajı).
  - Bu yığının oluşturduğu sandbox container'ı ve çalışma alanı kalıntısı 0'dır (aynı sonuç: run5 SBX-05/06/07 ve
    HOST-01).
  - Deney verisi olduğu için silinmedi.

### 4.3 `manage.py check --deploy` değerlendirmesi

| Ortam | Sonuç | Değerlendirme |
|---|---|---|
| Yerel HTTP (`.env.docker.example` varsayılanları) | W004 (HSTS), W008 (SSL yönlendirme), W012 (`SESSION_COOKIE_SECURE`), W016 (`CSRF_COOKIE_SECURE`) | **Beklenen**: yerel demo HTTPS olmadan çalışır; bu ayarlar HTTP'de girişi bozar. Üretimde `.env` ile açılır |
| Üretim HTTPS (`SECURE_*=true`, HSTS 1 yıl) | **Sorun yok** (1 susturulmuş) | Susturulan `axes.W006` bilinçli bir karardır: kilitleme kullanıcı adı bazındadır (H4-02), IP bazlı sınırlama DRF throttle ile yapılır |

Yerel HTTP ile üretim HTTPS ayrımı yalnızca `.env` ile yapılır; kod veya imaj değişmez. Üretim için gerekenler §8'de.

### 4.4 Otomatik testler

| Takım | Sonuç |
|---|---|
| Backend (Linux, PostgreSQL 16, gerçek Docker) | **1413 passed, 16 skipped**; `check` sorunsuz; `makemigrations --check` değişiklik yok ([`evidence/backend-test-ozeti.txt`](evidence/backend-test-ozeti.txt)) |
| Frontend (vitest) | **419 passed**; `tsc --noEmit` temiz |
| GitHub Actions | PR CI'sı (backend, frontend, entegrasyon) |

## 5. Gizli bilgi yönetimi

- **Kaynak:** Gizli değerler yalnızca kök `.env` dosyasındadır; dosya git tarafından yok sayılır.
  - Zorunlu olanlar boşsa Compose başlamaz: `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`.
  - JWT imzası `DJANGO_SECRET_KEY` ile yapılır. SMTP kimlik bilgileri `EMAIL_HOST_USER`/`EMAIL_HOST_PASSWORD`;
    Groq ve Gemini anahtarları `GROQ_API_KEY`/`GEMINI_API_KEY` ile gelir.
- **Dağıtım:** Her servis yalnızca gerektiği değeri alır (SEC-01). Sandbox hiçbirini almaz; ortamı izin listesiyle
  kurulur (SBX-02).
- **Git geçmişi:** gitleaks bütün dalları taradı: 342 commit, 143 eşleşme. Hepsi sınıflandırıldı:
  - 132 eşleşme: H5-05 deney çıktısındaki `key_sha256` özet alanları. Bunlar anahtar değil, önbellek anahtarı
    özetidir.
  - 11 eşleşme: testlerdeki sahte veya kanarya değerler.
  - **İncelenmesi gereken eşleşme: 0.**

  Hiçbir commit'te `.env` dosyası yok. Bu yüzden anahtar yenilemeye gerek görülmedi. Ham rapor değerleri maskeli
  üretildi ve kanıta yalnızca özet konuldu.
- **İmajlar:** Trivy gizli değer taraması imajlarımızda 0 buldu. postgres imajındaki tek eşleşme imajın kendi
  `ssl-cert-snakeoil.key` dosyasıdır; kullanılmaz (TLS kapalı, ağ iç).
- **Loglar:** H8-04 maskeleme filtresi ve SEC-03 bu koşuda 0 sızıntı gösterdi.
  - Loglar yalnızca Docker log sürücüsünde tutulur: json-file, 10 MiB × 3, host'ta root erişimli.
  - Uygulamada log okuyan bir HTTP ucu yoktur; kapı da Django ve ortam değerleri loglamaz.

## 6. İmaj ve bağımlılık taraması

Kanıt: [`evidence/tarama-ozeti.json`](evidence/tarama-ozeti.json) (Trivy 0.67.2, HIGH/CRITICAL; son imajlar) ve
[`evidence/npm-audit.json`](evidence/npm-audit.json).

### 6.1 TestKalkan imajları

| İmaj | HIGH | CRITICAL | Düzeltilebilir | Değerlendirme |
|---|---|---|---|---|
| backend | 83 | 2 | 0 | Hepsi Debian 12 paketleri ve upstream düzeltmesi yok. CRITICAL: zlib `CVE-2023-45853` (yalnızca minizip; kullanılmıyor), sqlite `CVE-2025-7458` (uygulama SQLite kullanmıyor). Python paketlerinde 0 |
| worker | 83 | 2 | 0 | Backend ile aynı taban. Docker CLI yükseltmesiyle (B7) Go bulguları kalktı |
| frontend | 2 | 4 | 6 | Hepsi nginx 1.30.6; düzeltme 1.30.7'de. `nginxinc/nginx-unprivileged:1.30.7-alpine` henüz yayımlanmadı. Bulgular mail proxy, HTTP/2, HTTP/3/QUIC, TLS, SSI ve mirror özelliklerindedir; **bu yapılandırmada hiçbiri açık değildir**. `test_frontend_nginx_does_not_enable_features_with_open_cves` bu özelliklerden biri açılırsa başarısız olur. 1.30.7 yayımlanınca yükseltilmelidir |
| sandbox (`h7-02`) | 71 | 10 | 60 | Artık risk R2 |

### 6.2 Üçüncü taraf imajlar

| İmaj | HIGH | CRITICAL | Değerlendirme |
|---|---|---|---|
| `ollama/ollama:0.9.0` | 51 | 1 | Ubuntu 20.04 destek dışı; bulgular Go ikili dosyasında. Artık risk R1 |
| `postgres:16.16-bookworm` | 149 | 4 | Go ikilisi (gosu) ve Debian paketleri; yalnızca `data` iç ağında |
| `redis:7.4.12-alpine` | 13 | 0 | Alpine paketleri; yalnızca `data` iç ağında |
| `axllent/mailpit:v1.35.1` | 3 | 0 | Yalnızca yerel `mail` profili; üretimde gerçek SMTP kullanılır |
| `wollomatic/socket-proxy:1.14.0` | 10 | 0 | Go stdlib; yalnızca `docker-api` iç ağında ve yalnızca kapıdan erişilir. Yayımlanan en güncel sürüm |

### 6.3 npm (yalnızca üretim bağımlılıkları)

| Paket | Önem | Değerlendirme |
|---|---|---|
| `react-router` / `react-router-dom` 6.30.6 | HIGH / orta | Açık yönlendirme ve SSR hidrasyonu bulguları. SSR kullanılmıyor. Açık yönlendirme yolu uygulama düzeyinde kapatıldı (B9). Düzeltme v7'ye büyük sürüm geçişi gerektirir (§7) |
| `zod` 3.25.76 | HIGH | Çok büyük koleksiyon doğrulamasında bellek tüketimi. Zod yalnızca tarayıcıdaki form doğrulamasında kullanılır ve girdiyi kullanıcının kendisi verir; sunucu tarafı etkisi yoktur. Düzeltme v4'e büyük sürüm geçişidir |

Python bağımlılıkları (backend ve worker imajlarındaki `python-pkg` sonuçları) temiz: 0 HIGH/CRITICAL.

## 7. Artık riskler, dağıtım engelleri ve takip

**Dağıtım engeli: yok.** Çözülemeyen kritik bir sorun kalmadı. B1 kritikti ve giderildi. Kalan riskler aşağıda
gerekçeleriyle kabul edildi:

| # | Risk | Gerekçe ve önlem | Takip |
|---|---|---|---|
| R1 | Ollama 0.9.0 eski (Go bulguları, destek dışı taban). Container root olarak çalışır | Sürüm değiştirmek H7 deneylerinin ve CI'daki model çıktısının tekrarlanabilirliğini bozar. Önlemler: ayrı `llm` ağı, host portu yok, capability yok, salt okunur kök, 4 GiB bellek | #68 (H9-05): sürüm yükseltmesi ve deneylerin yeniden doğrulanması |
| R2 | Sandbox imajı `h7-02`: 10 CRITICAL (openssl, gnutls, perl, Django 5.2.19 …) | Tehdit modelinde sandbox'ta kod yürütmek saldırgana zaten verilmiştir. Bu kütüphaneler yeni bir yetki vermez: ağ yok, uid 10001, capability yok, seccomp açık. Asıl sınır çekirdek ve container yalıtımıdır. İmajı yeniden derlemek H7 deney tekrarlanabilirliğini değiştirir | #68 (H9-05): imaj yeniden derlemesi ve sürüm etiketi; #114 (süreç dışı gözlemci) |
| R3 | Debian 12 paketlerinde upstream düzeltmesi olmayan bulgular | Etkilenen bileşenler (minizip, sqlite) kullanılmıyor; düzeltme yayımlanınca taban imaj yenilenir | H10-05 (#74) sürüm öncesi kontrol |
| R4 | nginx 1.30.6 bulguları (§6.1) | İlgili özellikler kapalı; testle korunuyor | 1.30.7-alpine yayımlanınca etiket güncellenir |
| R5 | `react-router` v6 ve `zod` v3 | Etki yolu kapatıldı veya yalnızca istemci tarafında; büyük sürüm geçişi bu issue'nun kapsamı dışında | #68 (H9-05) |
| R6 | Backend LLM anahtarlarını taşır | Backend sağlayıcı ve model doğrulaması için anahtarlara ihtiyaç duyar; worker ile aynı güven bölgesindedir. Anahtarlar frontend'e, sandbox'a ve loglara ulaşmaz | — |
| R7 | Mailpit arayüzü sıfırlama e-postalarını gösterir | Yalnızca yerel `mail` profilinde ve `127.0.0.1` portunda çalışır; üretimde gerçek SMTP kullanılır | — |
| R8 | Docker Desktop'ta socket'in grubu 0 | Socket'i yalnızca proxy görür (salt okunur, uid 65534). Linux'ta `DOCKER_SOCKET_GID` gerçek grupla verilir | — |

## 8. Dağıtım güvenlik kontrol listesi

Kurulumdan önce ve sonra:

- [ ] `.env`, `.env.docker.example`'dan kopyalandı.
  - `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` ve `REDIS_PASSWORD` rastgele üretildi (`secrets.token_urlsafe` /
    `token_hex`).
  - `.env` sürüm kontrolüne eklenmedi (`git status` temiz).
- [ ] `DJANGO_ALLOWED_HOSTS` yalnızca gerçek alan adlarını içeriyor. `CORS_ALLOWED_ORIGINS` boş (aynı köken).
  `API_DOCS_PUBLIC=false`.
- [ ] Linux'ta `DOCKER_SOCKET_GID` = `stat -c %g /var/run/docker.sock`.
- [ ] `docker compose ps`: bütün servisler `healthy`; host portları yalnızca `127.0.0.1`.
- [ ] `docker compose logs sandbox-gate`: `sandbox.gate.started` satırında imaj ve yukarı akış doğru; beklenmeyen
  `sandbox.gate.denied` yok.
- [ ] Bir analiz uçtan uca çalışıyor ve testler sandbox'ta yürütülüyor; `docker ps -a --filter
  label=testkalkan.role=sandbox` boş (artık container yok).
- [ ] Yönetici hesabı güçlü parolalı. Admin paneline yalnızca backend'in loopback portundan erişiliyor.

**HTTPS ile yayın (üretim):**

- [ ] HTTPS'i host'taki bir ters vekil (Caddy, Traefik, nginx, yük dengeleyici) sonlandırıyor ve
  `127.0.0.1:FRONTEND_PORT`'a `X-Forwarded-Proto: https` ve `X-Forwarded-For` ile iletiyor.
- [ ] `.env` değerleri:
  - `SECURE_SSL_REDIRECT=true`, `SESSION_COOKIE_SECURE=true`, `CSRF_COOKIE_SECURE=true`,
    `SECURE_PROXY_SSL_HEADER=true`;
  - `SECURE_HSTS_SECONDS=31536000` (önce kısa bir süreyle deneyin);
  - `CSRF_TRUSTED_ORIGINS=https://<alan-adı>`;
  - `FRONTEND_PASSWORD_RESET_URL=https://<alan-adı>/reset-password`.
- [ ] Gerçek istemci IP'si için vekilin adresi `frontend/nginx/examples/trusted-proxy.conf` örneğiyle
  `/etc/nginx/testkalkan.d/` altına bağlandı. Yalnızca vekilin adresi yazıldı.
- [ ] `docker compose exec backend python manage.py check --deploy` → "no issues (1 silenced)".
- [ ] Gerçek SMTP sağlayıcısı (TLS) yapılandırıldı; Mailpit profili kullanılmıyor.
- [ ] `e2e/h8-05/scan.sh` ile imajlar tarandı; yeni CRITICAL bulgu değerlendirildi.

## 9. Doğrulamayı yeniden çalıştırma

```bash
docker compose build backend && docker compose build worker && docker compose build frontend
docker compose --profile mail up -d --no-build --wait
python e2e/h8-05/run.py --base http://127.0.0.1:8080 --backend http://127.0.0.1:8000 \
  --mailpit http://127.0.0.1:8025 --out /tmp/h8-05          # ~8 dk (giriş sınırı için 61 sn beklemeler içerir)
bash e2e/h8-05/scan.sh /tmp/h8-05-scan <TK_IMAGE_TAG>        # Trivy, npm audit, gitleaks (Docker gerekir)
```

- Backend ve worker aynı Dockerfile'ın farklı hedefleridir; ikisi sırayla derlenir. sandbox-gate backend imajını
  kullanır.
- `run.py`, `.env`'deki `EMAIL_BACKEND` SMTP iken şifre sıfırlamayı Mailpit üzerinden doğrular.
- DEP-03 backend ve frontend'i geçici olarak üretim ayarlarıyla yeniden oluşturur ve adım sonunda özgün ayarlara
  döndürür.

## 10. Sınırlılıklar

- Doğrulama Docker Desktop (WSL2) üzerinde yapıldı. Kapının politika testleri ve backend takımı Linux'ta da
  çalışır. Linux'ta canlı yığın, CI'daki `predeploy` iş akışıyla (elle tetiklenir) doğrulanabilir.
- Sandbox kaçışı çekirdek açığına dayanıyorsa container yalıtımı tek başına yetmez. gVisor gibi ek bir çalışma
  zamanı bu prototipin kapsamı dışındadır.
- Tarama sonuçları tarama gününün veritabanına göredir (2026-12-22 UTC); yeni CVE'ler için tarama tekrarlanmalıdır.

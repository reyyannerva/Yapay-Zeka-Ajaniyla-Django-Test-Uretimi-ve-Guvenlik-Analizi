# H8-06 — Docker Uçtan Uca Doğrulama, Kurulum Dokümantasyonu ve Hafta 8 Teslimi (Issue #63)

Bu belge Hafta 8'in kapanış doğrulamasını anlatır. H8-01…H8-05 ile kurulan Docker Compose dağıtımı, README'deki
kurulum adımlarıyla **temiz bir klonda** kuruldu ve bütün Hafta 8 doğrulama paketleri bu kuruluma karşı yeniden
çalıştırıldı. Aynı kurulum her PR'da GitHub Actions'ta da tekrarlanır. Bulunan entegrasyon sorunları yeniden üretme
adımlarıyla belgelendi, giderildi ve yeniden test edildi. H7-04 ister gerçekleşme tablosu Hafta 8 kanıtlarıyla
güncellendi.

Kanıtların tamamı gerçek koşulardan alınmıştır; hiçbir sonuç elle yazılmamıştır. Çalıştırılamayan veya
doğrulanamayan adımlar başarılı gösterilmemiştir (§7).

- Kurulum belgesi: [`README.md` → Kurulum ve Çalıştırma (Docker)](../../../README.md#kurulum-ve-çalıştırma-docker)
- Doğrulama betikleri:
  - [`e2e/h8-06/clean_install.sh`](../../../e2e/h8-06/clean_install.sh): README kurulum adımlarının temiz klonda
    birebir uygulanması, süre ve sonuç kaydı.
  - [`e2e/h8-06/run.py`](../../../e2e/h8-06/run.py) + [`ui.cjs`](../../../e2e/h8-06/ui.cjs): H8-01…H8-05
    paketlerinin kapsamadığı uçtan uca kontroller (§3.2).
  - CI: [`mvp-integration.yml`](../../../.github/workflows/mvp-integration.yml) → `compose` işi.
- Kanıtlar: [`evidence/`](evidence/) (§9).

## 1. Ortam ve yöntem

| | |
|---|---|
| Test edilen kod | `feat/h8-06-e2e-docs` @ `fe87d74` (taban `main` @ `150a7f5`, H8-05 birleştirmesi). İlk tam koşu `cf4b97c`'da yapıldı. Orada bulunan E4 ve T1–T3 düzeltildikten sonra kurulum ve bütün paketler `29bc2c9`'da sıfırdan tekrarlandı. CI'da bulunan K6 düzeltildikten sonra kurulum, H8-06 ve H8-01 son commit'te bir kez daha çalıştırıldı (§3.1). |
| Yerel ortam | Windows 11 + Docker Desktop 29.1.3 (Compose v5.0.1), Docker VM: 20 CPU, 8 GB RAM; Git Bash |
| CI ortamı | GitHub Actions `ubuntu-24.04` (temiz Linux runner, gerçek Docker daemon) |
| Klon | GitHub'daki depodan `git clone --depth 1` (yerel); test edilen commit'in `file://` klonu (CI) |
| Yapılandırma | Yalnızca `.env.docker.example` → `.env` ve üç gizli değerin `openssl rand -hex 32` ile üretimi. Groq/Gemini anahtarı **verilmedi** (README'de isteğe bağlı); LLM doğrulamaları H8-03'ün kanıtlarına dayanır (§4.3). |
| Yan yana kurulum | Makinede başka TestKalkan yığınları çalıştığı için README'deki "Aynı makinede ikinci kurulum" ayarları kullanıldı: `COMPOSE_PROJECT_NAME=tkclean`, `TK_IMAGE_TAG=h806-clean`, portlar 28000/28080/28025, ayrı `SANDBOX_WORK_ROOT`. Tek kurulumda bu ayarlar gerekmez. |

Yöntem: (1) README'yi bilmeyen bir ekip üyesinin izleyeceği adımlar `clean_install.sh` ile birebir uygulanır;
imajlar önbelleksiz derlenir ve taban imajlar yeniden çekilir. (2) H8-06 uçtan uca betiği ile H8-02, H8-04,
H8-05 ve H8-01 paketleri sırayla bu yığına karşı çalıştırılır. Servisleri yeniden başlattıkları için H8-05 ve
H8-01 en sondadır. (3) Aynı kurulum ve H8-01/H8-06 akışları CI'da her PR'da tekrarlanır.

## 2. Temiz kurulum

### 2.1 Sonuç

| Koşu | Commit | Klon | Derleme (önbelleksiz) | `up` | Ollama modeli | Süper kullanıcı | Toplam | Sonuç |
|---|---|---|---|---|---|---|---|---|
| Yerel, son | `fe87d74` | 16 sn | 84 sn | 24 sn | 31 sn | 3 sn | **158 sn** | başarılı |
| Yerel | `29bc2c9` | 21 sn | 85 sn | 24 sn | 30 sn | 3 sn | 163 sn | başarılı |
| Yerel | `cf4b97c` | — | — | — | — | — | 168 sn | başarılı |
| CI (temiz Linux runner) | `fe87d74` | — | — | — | — | — | 145 sn | başarılı |

Kurulumdan sonra betik şu kontrolleri yapar; son koşuda hepsi 200 döndü:
- backend `/api/health/ready/`: veritabanı, broker ve önbellek `ok`;
- frontend ana sayfası ve `/api/` vekili;
- Mailpit;
- süper kullanıcının frontend vekili üzerinden JWT ile girişi.

Servis durumları kanıtta: 10 uzun ömürlü servis `healthy`; tek seferlik `migrate` ve `sandbox-image` 0 ile çıktı. Model, README'deki adımla (`docker compose run --rm ollama-init`) indirildi.
İlk denemelerde bulunan sorunlar §2.2'dedir. Model indirme süresi ağ hızına bağlıdır (`qwen2.5-coder:1.5b`, yaklaşık 1 GB).
Kanıt: [`evidence/clean-install/`](evidence/clean-install/).

### 2.2 Temiz kurulumda bulunan sorunlar

| # | Sorun | Yeniden üretme | Etki | Düzeltme ve yeniden test |
|---|---|---|---|---|
| K1 | **Kurulum derleme adımında duruyordu.** Dört servis (`backend`, `migrate`, `sandbox-gate`, `sandbox-workdir`) aynı `testkalkan-backend` etiketini `build:` ile tanımlıyordu; Compose v5 paralel derlemede aynı etiketi iki kez dışa aktarmaya çalıştı. | Boş bir klonda `docker compose build --no-cache` → `image "docker.io/library/testkalkan-backend:<etiket>": already exists` | README'deki ilk kurulum adımı başarısız (geliştirici makinelerinde imajlar önceden var olduğu için görülmemişti) | `69d3aea`: imaj yalnızca `backend` serviste derlenir; diğerleri aynı imajı `pull_policy: never` ile kullanır. Regresyon testi [`test_h8_06_compose_build.py`](../../../backend/core/tests/test_h8_06_compose_build.py) (eski dosyada 2 test başarısız, yenide geçer). Önbelleksiz derleme yeniden denendi: başarılı. |
| K2 | README Windows'ta gizli değer üretimi için `python3` diyordu; Windows'ta bu komut Microsoft Store yönlendiricisidir. | Windows'ta `python3 -c ...` → Store açılır veya boş çıktı | Kullanıcı boş gizli değerle devam edebilir | `f46653f`: `openssl rand -hex 32` (Git Bash/Linux/macOS), alternatif olarak `python` |
| K3 | H8-01 `run.sh --fresh` volume adlarında sabit `testkalkan_` önekini kullanıyordu; `reports` volume'u listede yoktu. | `COMPOSE_PROJECT_NAME` farklıyken `--fresh` → eski veri kalır | Farklı proje adında "temiz" koşu temiz olmaz | `0030335`: proje adı `docker compose config` çıktısından okunur; `reports` eklendi |
| K4 | H8-01 yoklamaları (`probes.py`) her zaman 8000/8025 portlarına bağlanıyordu (`run.sh` port geçirmez). | İkinci kurulumda `TK_BASE_URL=... bash e2e/h8-01/run.sh` → yoklamalar varsayılan portlardaki **başka yığına** gider | Yanlış yığında kullanıcı/kilitleme denemeleri | `cf4b97c`: adresler `TK_BASE_URL`/`TK_MAILPIT_URL`'den okunur (son koşu bu düzeltmeyle yapıldı) |
| K5 | `clean_install.sh` Git Bash'te `/srv/...` değerini `C:/Program Files/Git/srv/...` olarak `.env`'e yazdı (MSYS yol dönüşümü). | Git Bash'te betiği çalıştır → `docker compose up`: `mount denied ... too many colons` | Yalnızca doğrulama betiği (README adımları etkilenmez) | `c1180a8`: Python çağrısında yol dönüşümü kapatıldı |
| K6 | **İlk `docker compose up` rastgele düşebiliyordu.** Docker, imajdaki `cache/tiktoken` dizinini ve kök sahipliğini boş `appcache` volume'una ilk bağlamada kopyalar. `backend` ve `worker`, `migrate` bitince aynı anda oluşturulur ve ikisi de volume'u ilk kez bağlarken kopyalama yarışır. | CI temiz kurulumu (`29bc2c9`, aynı kod önceki iki koşuda geçmişti): `failed to mkdir .../tkclean_appcache/_data/tiktoken: file exists` | Yeni kullanıcının ilk kurulumu ara sıra başarısız | `fe87d74`: `appcache`'i önce tek başına çalışan `migrate` bağlar. Kopyalama bir kez yapılır; sonraki bağlamalar dolu volume görür. `nocopy` uygun değildir, çünkü volume kökünün `app` kullanıcısına ait olması bu kopyalamaya dayanır. Regresyon testi `test_h8_06_compose_build.py` eski compose'da kalır; yerel temiz kurulum ve CI yeniden çalıştırıldı (§2.1, §2.3). |

### 2.3 CI'da temiz kurulum

`mvp-integration` iş akışının `compose` işi aynı betikle test edilen commit'in temiz klonunu kurar
(önbelleksiz derleme, Ollama modeli, süper kullanıcı, sağlık ve giriş kontrolleri). Ardından H8-01 uçtan uca
analizini (11 adım) ve H8-06 akışını arayüzsüz çalıştırır (`--skip-ui`; tarayıcı adımı yerelde koşar ve CI'da
başarılı sayılmaz). İş akışı düzeyindeki test değişkenleri (`DJANGO_DEBUG`, `POSTGRES_*`, `SANDBOX_IMAGE`) Compose'un
`.env` değerlerini ezmesin diye bu adımlarda kaldırılır. Linux runner'da `DOCKER_SOCKET_GID` gerçek socket grubundan
alınır; README'nin Linux yolu da böylece sınanır.

Son commit `fe87d74` için [CI koşusu 51219924134](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51219924134):

| İş | Sonuç |
|---|---|
| Docker Compose temiz kurulum + uçtan uca | başarılı: kurulum 145 sn, H8-01 uçtan uca 11/11, H8-06 6/6 (arayüz adımı CI'da yok) |
| Backend (check, migration, OpenAPI, testler, sır taraması) | başarılı |
| Gerçek Docker sandbox + E2E (H7-02, H7-01, H5-03) | başarılı |
| Frontend (test, typecheck, build) | başarılı |

Compose işi daha önceki koşularda iki sorun yakaladı: E3'teki kararsız SCANNING kontrolü ve K6'daki volume kopyalama
yarışı. İkisi de giderildi. İş, kanıtları `compose-evidence` artefaktı olarak saklar.

## 3. Uçtan uca doğrulama

### 3.1 Paketler (temiz kurulumlar, art arda)

Tüm paketler anahtarsız temiz kurulumda çalıştırıldı. Uygulama kodu `29bc2c9` ile `fe87d74` arasında aynıdır; son
commit yalnızca compose'daki volume bağlamasını (K6) değiştirir. Bu nedenle kurulum, H8-06 ve H8-01 son commit'te
yeniden çalıştırıldı.

| Paket | Commit | Sonuç | Not |
|---|---|---|---|
| H8-06 uçtan uca (§3.2) | `fe87d74` | **7/7 PASS** | `29bc2c9` ve `cf4b97c`'da da 7/7 |
| Çıkış/yenileme eşzamanlılık ölçümü (E4) | `29bc2c9` | 10/10 çıkış 205; çıkıştan sonra geçerli token **0/10** | Düzeltmeden önce (`cf4b97c`) **2/8** turda çıkıştan sonra token geçerli kaldı |
| H8-02 frontend dağıtımı (`--ollama`) | `29bc2c9` | **HTTP 8/8, tarayıcı 23/23, yeniden başlatma 2/2**; derleme sır taraması ve hız sınırı geçti | `cf4b97c`'da tarayıcı 22/23 (FE-15 → E4, T1) |
| H8-04 loglama | `29bc2c9` | **12/12 PASS** | H8-02'nin doldurduğu giriş sınırı için bir kez beklendi (T2); `cf4b97c`'da hazırlıkta çöktü |
| H8-05 dağıtım güvenliği | `29bc2c9` | **26/26 PASS** | `cf4b97c`'da 25/26 (SEC-01 yanlış FAIL → T3) |
| H8-01 uçtan uca analiz | `fe87d74` | **11/11** | — |
| H8-01 kalıcılık (yeniden başlatma) | `fe87d74` | **5/5**; yeniden başlatma sonrası analiz **11/11** | — |
| H8-01 güvenlik yoklamaları | `fe87d74` | **8/9** | SEC-08 aşağıda |

**SEC-08 (ortam kaynaklı):** Yoklama, makinedeki sandbox etiketli bütün container'ları listeler. Tek kayıt
`testkalkan-run-950021-…`'dir: imajı `testkalkan-sandbox:pdq-cov`, Compose projesi `testkalkan`, oluşturulma
2026-12-06. Bu container bu kurulumdan değil, iki hafta önceki başka bir yerel çalışmadan kalmıştır. Silinmedi,
çünkü bu doğrulamada oluşturulmamıştır. Aynı yoklamanın çalışma alanı kısmı temizdir (0 kayıt). CI'daki temiz
runner'da bu yoklama çalışmaz; H8-01 E2E akışı orada 11/11'dir. Çoklu kurulumdaki etiket sınırlılığı için §7'ye bakın.

### 3.2 H8-06 uçtan uca betiği

Önceki paketlerin kapsamadığı issue maddeleri için yazıldı. Kontrollü `destek_api` fixture'ı arşivle yüklenir,
bağımsız referans JSON'u kaydedilir ve analiz arayüzün kullandığı yoldan (frontend nginx vekili) başlatılır.

Değerler son koşudan (`fe87d74`) alınmıştır.

| Adım | Doğrulanan | Gözlenen |
|---|---|---|
| FLOW-01 | Güvenli arşiv yükleme ve bağımsız referans JSON (arayüzün kullandığı vekil yolundan) | Proje 201; 13 referans kuralı, beş metot |
| FLOW-02 | AnalysisRun durum geçişleri; Celery görev kimliğinin kayıtta ve JSON loglarda eşleşmesi | QUEUED → ANALYZING → EXECUTING → SCANNING → COMPLETED; görev kimliği kayıtta ve 16 log olayı türünde (Celery, durum, üretim, yürütme, sandbox, güvenlik) aynı |
| FLOW-03 | Gerçek AST ve beş metotlu test üretimi; pytest doğrulaması | AST `complete`, 9 işlem (GET/POST/PUT/PATCH/DELETE); 17 test beş metodu kapsıyor; doğrulama `VALID` |
| FLOW-04 | Sandbox yürütmesi, sonuç aktarımı, izolasyon | 17 yürütme (16 PASS, 1 FAIL: fixture'daki gerçek yetkilendirme açığı, davranışsal bulgu `AUTH_TEST` olarak kaydedildi); ağ `none`, uid 10001, salt okunur kök, socket yok |
| SECF-01 | Bandit, Django denetimleri ve davranışsal testler; sınıflar; OWASP; bulguya özel öneri | destek_api 7 bulgu (6 VERIFIED, 1 UNCERTAIN; API1, API8); randevu_api 12 bulgu (7 VERIFIED, 5 POSSIBLE; Bandit B602/B404, AST AllowAny, kaynak koddaki SECRET_KEY maskeli; API2, API5, API8); 19/19 bulguda öneri |
| OUT-01 | PASS/FAIL/ERROR/TIMEOUT/SKIPPED kategorileri ve canlı ilerleme | 1 PASS, 1 FAIL, 2 ERROR (çağrı ve kurulum), 1 TIMEOUT (30 sn), 1 SKIPPED; 31,7 sn. Canlı örnekler: 0/6 → 5/6 (ETA 1 sn) → zaman aşımı testi gözlenen süreyi aşınca ETA belirsiz → 6/6 |
| UI-01 | Arayüzde gerçek verilerle sonuç kategorileri, canlı sayaç ve ETA, akış ekranları, bulgular | Sayaç "0 / 6" → "4 / 6"; ETA "Hesaplanamıyor" ve "~1 sn"; beş kategori etiketi; beş metotlu endpoint listesi; 17 test; iki projede bulgu sınıfı, OWASP ve öneri (7/7, 12/12); konsol hatası yok |

**OUT-01 hakkında:** Kural tabanlı ve LLM üretimi doğru testler ürettiği için ERROR, TIMEOUT ve SKIPPED sonuçları
kendiliğinden oluşmaz. Bu kategorilerin uçtan uca aktarımını göstermek için **elle yazılmış kontrollü bir test
modülü** (6 test; H7-02 gerçek Docker testlerindeki kategori modülünden uyarlandı) aynı projenin AST/referans
verisiyle yeni bir analiz kaydına eklendi. Modül, üretim sonrasında kullanılan `maybe_start_execution` ile normal
yürütme yolundan geçirildi: Celery → sandbox-gate → socket-proxy → ağsız Docker sandbox. Bu modül AI üretimi
değildir ve hiçbir yöntem başarı ölçümüne katılmaz. Yürütme, sonuç aktarımı, canlı ilerleme ve arayüz gösterimi
gerçektir.

Ekran görüntüleri: [`evidence/h8-06/ekran-goruntuleri/`](evidence/h8-06/ekran-goruntuleri/).

## 4. Diğer Hafta 8 doğrulamalarının incelenmesi

### 4.1 H8-04 loglama (#61)

H8-04 paketi temiz kurulumda yeniden çalıştırıldı (§3.1). Paket şunları doğrular:
- başarılı analizde istek → Celery görevi → analiz kimliklerinin JSON loglarda eşleşmesi;
- geçersiz girdi, servis kesintisi (PostgreSQL/Redis/Ollama) ve fallback senaryolarında beklenen ERROR/WARNING
  kayıtları;
- sahte ERROR olmaması ve gizli değerlerin (gerçek ve kanarya anahtarlar) loglara yazılmaması.

H8-06 FLOW-02, aynı JSON loglarda analiz kaydındaki Celery görev kimliğini de doğrular. Ayrıntılı belge:
[`docs/deployment/h8-04/README.md`](../h8-04/README.md).

### 4.2 H8-05 dağıtım güvenliği (#62)

H8-05 paketi temiz kurulumda yeniden çalıştırıldı (§3.1).
- H8-05'te bulunan B1–B11 sorunları giderilmiştir. Bunların arasında kritik olan B1 de vardı: Docker API
  vekilinin container oluşturma gövdesini denetlememesi.
- Açık **kritik** güvenlik sorunu yoktur; **dağıtım teslim engeli bulunmamaktadır**.
- Kabul edilen artık riskler R1–R8 gerekçe ve takip issue'larıyla H8-05 belgesinde listelenmiştir: Ollama 0.9.0,
  sandbox imajındaki CVE'ler, düzeltmesi yayımlanmamış Debian paketleri, nginx 1.30.6, react-router v6 / zod v3,
  backend'in LLM anahtarlarını taşıması, Mailpit, Docker Desktop socket grubu. Takip issue'ları: #68, #74, #114.

Ayrıntılı belge: [`docs/deployment/h8-05/README.md`](../h8-05/README.md).

### 4.3 H8-03 model doğrulamaları (#60) — inceleme

H8-03, bu dağıtımın kodu üzerinde iki tam koşuda (25/25 ve 24/25) aşağıdakileri gerçek çağrılarla doğruladı:
- Groq (`openai/gpt-oss-120b`), Gemini (`gemini-3.1-flash-lite`) ve Ollama (`qwen2.5-coder:1.5b`) ile DIRECT_LLM ve
  HYBRID üretim (fallback kapalı);
- gerçek sağlayıcı hataları: geçersiz anahtar, olmayan model, bağlantı kesintisi, gerçek günlük kota.

Bu hatalarda fallback açıkken kural tabanlı üretime geçildi, kapalıyken kayıt kontrollü biçimde durdu. Koşu 2'deki
tek başarısızlık (GEN-05), Groq ücretsiz katmanının günlük kotasının gerçekten dolmasıdır; kayıt `LLM_QUOTA` ile
doğru durdu.

H8-06'da gerçek sağlayıcı koşusu **tekrarlanmadı**, çünkü Groq'un günlük hakkı H8-03 koşularıyla tükendi.
Anahtarsız temiz kurulumda kullanıcı akışı H8-02 paketiyle doğrulandı:
- model seçenekleri sunucudan gelir; anahtarsız Groq/Gemini "yapılandırılmamış" gösterilir (FE-06);
- Compose'daki Ollama ile HYBRID (FE-09) ve DIRECT_LLM (FE-19) gerçek üretim yapılır; istenen ve kullanılan
  model gerçek kayıttan gösterilir;
- fallback açıkken yapılandırılmamış sağlayıcıda kural tabanlı üretime geçilir ve neden gösterilir (FE-20);
  kapalıyken anlaşılır 503 hatası döner ve kayıt oluşmaz (FE-21).

Ayrıntılı belge: [`docs/deployment/h8-03/README.md`](../h8-03/README.md).

## 5. Entegrasyon sorunları: yeniden üretme, düzeltme, yeniden test

§2.2'deki kurulum sorunlarına ek olarak uçtan uca doğrulamada şunlar bulundu:

| # | Sorun | Yeniden üretme | Düzeltme | Yeniden test |
|---|---|---|---|---|
| E1 | **Kalan süre tahmini, uzun süren testte sabit "~1 sn" gösteriyordu.** Çalışan test gözlenen test süresini aştığında tahmin alt sınıra (1 sn) yapışıyordu. | OUT-01: 30 sn'lik zaman aşımı testi yürürken arayüz ve API 30 sn boyunca `eta_seconds=1` (H8-06 3. deneme kanıtı) | `bbd3b83` + `de3cc3f`: çalışan test gözlenen süreyi 5 sn'den fazla aşarsa tahmin belirsiz (`null`, arayüzde "Hesaplanamıyor"). Milisaniyelik testlerdeki yoklama gecikmesi kısa aşım sayılır ve tahmini bozmaz. İlk düzeltme (`bbd3b83`) bu payı içermiyordu ve CI'da ETA'yı tamamen gizledi (FLOW-04); `de3cc3f` bunu giderdi. | Birim testleri (`test_h7_02_execution.py`, 3 yeni test); son koşuda (`fe87d74`) zaman aşımı testi yürürken ETA 1 sn (01:59:52) → belirsiz (01:59:56); hızlı testlerde sayısal ETA korunur (`29bc2c9` FLOW-04: 9/17 tamamlanmışken 1 sn; arayüzde "~1 sn"). |
| E2 | **İstem sürümü ve çağrı ayarları API'de görünmüyordu** (H7-04 G-05). Değerler `processing_metadata`'da saklanıyordu, ancak tekrar deney için erişilebilir değildi. | `GET /api/analysis-runs/{id}/` → `generation` içinde `prompt_version`/`temperature`/`max_tokens` yok | `20e7cbd`: `generation.protocol` ve `generation.llm_settings`; OpenAPI şeması ve `docs/api` anlık görüntüsü | `test_h7_01_mvp_api.py` (2 yeni test: DIRECT_LLM ve RULE_BASED) |
| E3 | **H8-01 doğrulayıcısında kararsız geçiş kontrolü.** Güvenlik taraması CI'da bir saniyeden kısa sürüyor ve 1,5 sn'lik yoklama SCANNING'i kaçırabiliyordu. | CI compose işi: aynı kodla bir koşuda 11/11, sonrakinde E2E-06 başarısız | `4e3d800`: yoklama 0,5 sn. SCANNING görülmezse taramanın gerçekleştiği kayıttaki güvenlik araç durumlarından doğrulanır; görülürse EXECUTING'den sonra gelmesi şartı korunur. | CI compose işi (§2.3) |
| E4 | **Çıkış, yanıtı kaybolmuş bir rotasyondan sonra oturumu kapatmıyordu** (güvenlik). Grace önbelleği (H7-05) istemcide eski refresh token (R1) kalabilmesi için var; çıkış ise yalnızca sunulan token'ı kara listeye alıyordu. R1 rotasyonla zaten kara listedeyse çıkış 400 dönüyor, rotasyonun ürettiği R2 7 gün geçerli kalıyor ve R1 grace süresi (10 sn) içinde R2'yi döndürmeye devam ediyordu. Çıkış, aynı token'ın eşzamanlı rotasyonuyla da sıralanmıyordu. | İlk temiz kurulum koşusunda H8-02 FE-15 bir kez "çıkıştan sonra refresh 200" ile kaldı. Ölçüm: çıkış ile aynı token'la yenileme eşzamanlı gönderildi (yenileme 5 ms sonra); `cf4b97c`'da 8 denemenin 2'sinde çıkıştan sonra da token ile yenileme 200 döndü ve bunlardan birinde çıkış 400 aldı | `3677279`: `revoke_session_chain`, imzası ve süresi doğrulanmış token'ı ve grace içindeki bütün ardıllarını kara listeye alır; rotasyonla aynı `jti` kilidini kullanır. Bozuk veya eksik token yine 400. | [`test_h8_06_logout_rotation.py`](../../../backend/core/tests/test_h8_06_logout_rotation.py) (öncül token ile çıkış, R1→R2→R3 zinciri, rotasyonla yarışan çıkış, bozuk token; eski kodda 3 test kalıyordu); ilgili 151 kimlik doğrulama/API testi; dağıtımda ölçüm §3.1 |

### 5.1 Doğrulama betiklerinde bulunan hatalar

Paketler aynı temiz yığında art arda çalıştırıldığında ürünle ilgisi olmayan üç test hatası görüldü. Bunlar da
düzeltildi (`29bc2c9`), çünkü README'yi izleyen biri aynı sonuçlarla karşılaşırdı:

| # | Paket | Sorun | Düzeltme |
|---|---|---|---|
| T1 | H8-02 FE-15 | Arayüz yerel oturumu hemen kapatır, sunucudaki çıkış isteği arkadan gider. Test eski token'ı çıkış işlenmeden deneyebiliyordu (E4'ü görünür kılan da bu yarıştı). | Test, sunucu çıkış yanıtını (205) bekler ve doğrular, ardından eski token'ı dener |
| T2 | H8-04 | H8-02 RATE-01, IP başına giriş sınırını (dakikada 10) bilerek doldurur. Hemen ardından başlayan H8-04'ün hazırlık girişi 429 aldı ve paket çöktü. | Hazırlık girişi 429 alırsa sınır penceresi boşalana kadar (61 sn) bir kez beklenir; kilitleme adımı 401 yerine 429 almaz |
| T3 | H8-05 SEC-01 | "Compose dosyasında sır yok" denetimi `.env`'deki bütün değerleri arıyordu. `.env.docker.example`'dan kopyalanan bir `.env`'de model adları ve izinli hostlar compose varsayılanlarıyla aynıdır, bu da yanlış FAIL'e yol açıyordu. Servislere sır dağılımı doğruydu. | Yalnızca sır değerleri aranır |

Bu sorunların tamamı bu PR'da giderildi. Başka bir ekip üyesinin sorumluluğuna yönlendirilmesi gereken açık
entegrasyon sorunu kalmadı. Hafta 9–10'a kalan işler §7'dedir.

## 6. Issue maddeleri ve kabul kriterleri → kanıt

### 6.1 Yapılacaklar

| Madde | Sonuç | Kanıt |
|---|---|---|
| Temiz ortamda GitHub'dan klonlayıp README ve `.env.example` ile kurulum | Yapıldı | §2.1, `evidence/clean-install/`; CI §2.3 |
| Compose ile frontend, backend, PostgreSQL, Redis, Celery worker, Ollama | 10 uzun ömürlü servis `healthy`; `migrate` 0 ile çıktı | `evidence/clean-install/services.txt` |
| Healthcheck, migration, ağ bağlantıları, servisler arası iletişim | ready (veritabanı/broker/önbellek), migration günlüğü, vekil üzerinden API, worker→Ollama erişimi ve backend→Ollama erişimsizliği | `clean-install.json`, `migrate.log`; H8-01 E2E-01/10 |
| Giriş, JWT, 3 hatalı girişte 15 dk kilit, SMTP şifre sıfırlama | Geçti | H8-02 FE-02/03/14/15/16/17; H8-01 yoklamaları |
| Proje CRUD, güvenli arşiv yükleme, bağımsız referans JSON (arayüzden) | Geçti | H8-02 FE-04/05/18; H8-06 FLOW-01 |
| Gerçek AST ve beş metotlu test üretimi | 9 işlem, beş metot; 17 test beş metodu kapsıyor | H8-06 FLOW-03; H8-02 FE-07 |
| Kural tabanlı, LLM ve hibrit yöntemlerin dağıtımda çalışması | RULE_BASED (H8-06, H8-01); Ollama ile DIRECT_LLM ve HYBRID (H8-02 FE-19/09); Groq/Gemini H8-03 | §3.1, §4.3 |
| H8-03 model doğrulamalarının incelenmesi; model seçimi ve fallback kullanıcı akışında | İncelendi; akış H8-02 ile yeniden doğrulandı | §4.3 |
| Pytest doğrulama ve sınırlı düzeltme | Üretilen testler VALID; doğrulama ve teknik düzeltme oranları H8-03'te | H8-06 FLOW-03; H8-03 §4.1 |
| Celery + Redis, AnalysisRun geçişleri, görev kimliği eşleşmesi | Geçişler ve görev kimliğinin JSON loglarda eşleşmesi | H8-06 FLOW-02; H8-01 E2E-05/06 |
| Geçerli testlerin izole sandbox'ta yürütülmesi ve sonuç aktarımı | Ağ yok, uid 10001, salt okunur kök, socket yok | H8-06 FLOW-04 / OUT-01 |
| PASS/FAIL/ERROR/TIMEOUT/SKIPPED, test bazında canlı ilerleme ve ETA arayüzde | Beşi de API'de ve arayüzde; canlı sayaç ve ETA | H8-06 OUT-01, UI-01 |
| Bandit, Django denetimleri, OWASP, VERIFIED/POSSIBLE/UNCERTAIN, bulguya özel öneri | Hepsi; arayüzde sınıf, OWASP ve öneri | H8-06 SECF-01, UI-01 |
| Sonuçların veritabanına kaydı ve sahiplik | 17 test / 17 yürütme / bulgular; B kullanıcısına 404, anonime 401 | H8-01 E2E-08/09; H8-02 FE-11 |
| Yeniden başlatmada kayıtların ve proje dosyalarının korunması | Geçti | H8-01 kalıcılık adımları (§3.1) |
| H8-04 loglarının incelenmesi | Paket yeniden çalıştırıldı; FLOW-02 görev kimliği eşleşmesi | §4.1 |
| H8-05 güvenlik sonuçlarının incelenmesi; kritik sorun teslim engeli | Açık kritik sorun yok | §4.2 |
| Entegrasyon sorunlarının belgelenmesi, giderilmesi, yeniden test | K1–K6, E1–E4, T1–T3 | §2.2, §5 |
| README: gereksinimler, ortam değişkenleri, kurulum, migration, Ollama, SMTP, servis adresleri, sorun giderme | Eklendi | [README](../../../README.md#kurulum-ve-çalıştırma-docker) |
| Başlatma, durdurma, yeniden başlatma, log inceleme, kalıcı veri koruma | "Günlük işletim" ve "Kalıcı veriler ve yedekleme" bölümleri | README |
| Dokümantasyonun diğer ekip üyesi için temiz ortamda doğrulanması | Temiz klon (yerel) ve temiz Linux runner (CI) | §2 |
| H7-04 ister tablosunun güncellenmesi | Güncellendi (§8) | [`docs/integration/h7-04/`](../../integration/h7-04/README.md#9-hafta-8-güncellemesi-h8-06--63) |
| Tamamlanmayan özellikler ve sınırlılıklar → Hafta 9–10 | §7 | — |
| Teslim dosyaları, test sonuçları, ekran görüntüleri, arındırılmış kanıtlar | `evidence/` | §9 |

### 6.2 Kabul kriterleri

| Kabul kriteri | Sonuç |
|---|---|
| Belgelenen Compose adımlarıyla temiz ortamda başlatılabilir | Karşılandı (§2) |
| Servisler arası gerekli bağlantılar doğrulandı | Karşılandı (§2.1, §3.1) |
| Kimlik doğrulama, kilitleme, SMTP sıfırlama, proje yönetimi çalışıyor | Karşılandı (H8-02) |
| Gerçek AST, bağımsız referans JSON, beş metotlu üretim | Karşılandı (H8-06 FLOW-01/03) |
| Üç yöntem, model entegrasyonları ve fallback gerçek kanıtla belgelendi | Karşılandı (H8-03 + H8-02; §4.3) |
| Pytest doğrulaması, sınırlı düzeltme ve güvenli sandbox yürütmesi | Karşılandı (H8-06, H8-03) |
| Test sonuçları, canlı ilerleme, ETA ve bulgular gerçek veriyle gösteriliyor | Karşılandı (H8-06 UI-01) |
| AnalysisRun durumları ve kayıtlar tutarlı; yeniden başlatmada veri korunuyor | Karşılandı (H8-06, H8-01) |
| Loglama ve dağıtım güvenliği sonuçları teslim kapsamında | Karşılandı (§4.1, §4.2) |
| README ile kurulum, çalıştırma, durdurma, sorun giderme tekrarlanabilir | Karşılandı (§2) |
| Doğrulanamayan özellikler tamamlanmış gösterilmedi; kritik engeller belirtildi | Karşılandı (§7; kritik engel yok) |
| İster tablosu güncellendi; teslim dosyaları repoda | Karşılandı (§8, §9) |
| Belgelerde, örnek çıktılarda ve repoda gerçek gizli bilgi yok | Karşılandı (§9) |

## 7. Bilinen sınırlılıklar ve Hafta 9–10 ilişkisi

| Konu | Durum | Takip |
|---|---|---|
| Nihai bağımsız değerlendirme (F1 ≥ 0,80; ilk geçiş ≥ %70) | Yapılmadı; ölçümler geliştirme/kontrollü kümelerden | #69, #71 (G-09) |
| Gövdeli başarılı POST/PUT senaryoları (girdi doğrulama) | Desteklenmiyor | #67 (G-14, G-19) |
| Katalog dışı Bandit/`check --deploy` kurallarına özel öneri; BOLA/BFLA ayrımı | Genel öneri metni | #68 (G-17, G-11) |
| Bellek/CPU tüketimi ölçümü | Yapılmadı | #66 (G-06) |
| Sandbox sonuç protokolü güven sınırı (süreç dışı gözlemci) | Kısmi | #114, #68 (G-08) |
| Uygulama sürümünün (commit) analiz kaydına yazılması | Yok | #74 (G-18) |
| H8-03 gerçek sağlayıcı koşusu H8-06'da tekrarlanmadı | Groq günlük kotası; kanıt H8-03'te | §4.3 |
| H8-01 SEC-08 yoklaması makinedeki tüm sandbox etiketli container'ları sayar | Başka bir projeden kalmış eski bir container nedeniyle yerelde başarısız olabilir (§3.1) | — |
| Aynı Docker sunucusunda birden çok TestKalkan yığını | Sandbox container etiketi yığına özgü değil; yetim temizliği diğer yığının sandbox container'ını görebilir. Tek kurulumda geçerli değil. | #74 (sürüm öncesi kontrol) |
| Kabul edilen güvenlik riskleri R1–R8 | H8-05 §7 | #68, #74, #114 |

## 8. H7-04 ister gerçekleşme tablosunun güncellenmesi

Ayrıntı: [`docs/integration/h7-04/README.md` §9](../../integration/h7-04/README.md#9-hafta-8-güncellemesi-h8-06--63).

| | H7-04 tabanı (`04b235f`) | Hafta 8 sonrası |
|---|---|---|
| Ana isterler (payda 16) | 7 tamamlandı · 9 kısmen | **11 tamamlandı (%68,75) · 5 kısmen (%31,25)** |
| Ek özellik grupları (payda 10) | 5 · 3 kısmen · 2 başlanmadı | **8 tamamlandı · 2 kısmen · 0 başlanmadı** |
| Eksiklikler | 17 açık | 13 açık · 6 kapanan (G-01…G-05, G-16) · 2 yeni (G-18, G-19) |
| Kanıt kaydı | K-01…K-47 | + K-48…K-55 |

Bu güncellemede tamamlanan isterler İST-05, İST-09, İST-13 ve İST-14'tür. Kapanan eksiklikler silinmez; kapanış
kanıtıyla tarihçede kalır. Doğrulama betiği iki durumu reddeder: kapanmış bir eksikliğin kalan eksiklik olarak
listelenmesi ve kanıtsız kapanış.

## 9. Kanıtlar ve gizli bilgi kontrolü

[`evidence/`](evidence/) içeriği:

| Yol | İçerik | Commit |
|---|---|---|
| `clean-install/` | `clean-install.json` (adımlar, süreler, kontroller), `steps.tsv`, servis/imaj/volume listeleri, clone/build/up/migrate günlükleri | `fe87d74` |
| `h8-06/` | `h8-06-dogrulama.json`, `ui.json`, 8 ekran görüntüsü | `fe87d74` |
| `h8-01/` | H8-01 uçtan uca, kalıcılık, yeniden başlatma sonrası analiz ve güvenlik yoklaması JSON'ları | `fe87d74` |
| `h8-02/`, `h8-04/`, `h8-05/` | Paket JSON çıktıları (H8-02 ekran görüntüleri kendi kanıt dizinindedir) | `29bc2c9` |
| `paketler/` | Paket konsol çıktıları, `suites.tsv` (çıkış kodu, süre, commit), eşzamanlılık ölçümü ve betiği (`race.py`) | — |
| `onceki-kosu-cf4b97c/` | Düzeltme öncesi koşunun başarısız sonuçları (FE-15, H8-04, SEC-01, eşzamanlılık ölçümü) | `cf4b97c` |

**Gizli bilgi kontrolü:** Bütün metin kanıtları iki kaynaktan gelen sır değerleriyle tarandı:
- temiz kurulumların `.env` dosyaları (Django anahtarı, PostgreSQL/Redis/süper kullanıcı parolaları);
- geliştirme `.env`'indeki gerçek Groq/Gemini anahtarları; toplam 11 değer.

Ayrıca Groq, Gemini ve OpenAI anahtar kalıpları, özel anahtar blokları ve JWT kalıbı arandı; eşleşme yok. Paketler
kullanıcı parolalarını ve token'ları kayda yazmaz. H8-04 ve H8-05 ayrıca logları ve imajları sır sızıntısına karşı
denetler (H8-04 SEC-01; H8-05 SEC-02/03). Ekran görüntüleri gözle incelendi: kaynak koddaki SECRET_KEY `***` olarak
maskelidir. Metin dosyaları LF satır sonludur.

## 10. Hafta 8 teslim özeti

| Issue | PR | İçerik |
|---|---|---|
| #58 H8-01 | #119 | Backend, veritabanı, Celery ve Ollama Docker Compose dağıtımı |
| #59 H8-02 | #126 | Frontend Docker dağıtımı (nginx, production build) ve tarayıcı doğrulaması |
| #60 H8-03 | #127 | Dağıtım ortamında AI servis doğrulaması (Groq, Gemini, Ollama; fallback) |
| #61 H8-04 | #128 | Yapılandırılmış loglama ve hata izleme |
| #62 H8-05 | #129 | Docker dağıtım güvenliği (sandbox-gate, ağ ayrımı, tarama) |
| #63 H8-06 | bu PR | Temiz kurulum, uçtan uca doğrulama, kurulum belgesi, CI compose işi, ister tablosu güncellemesi |

Hafta 8'e hazırlık kalite çalışmasında birleştirilen PR #121 (seçilebilir bölümlü PDF/JSON analiz raporu, İST-09 / EK-09) da bu
teslimin parçasıdır; H8-02 FE-10 onu dağıtımda doğrular.

## 11. Yeniden üretim

```bash
# 1) README kurulumu temiz bir klonda (çıktı: <çıktı>/clean-install.json)
bash e2e/h8-06/clean_install.sh <boş_dizin> <git_ref> <çıktı>
# 2) Klonun kökünde, yığın ayaktayken (Playwright NODE_PATH'te)
python e2e/h8-06/run.py --base http://127.0.0.1:8080 --out <dizin>
python e2e/h8-02/run.py --front http://127.0.0.1:8080 --backend http://127.0.0.1:8000 --mailpit http://127.0.0.1:8025 --out <dizin> --ollama
python e2e/h8-04/run.py --base http://127.0.0.1:8080 --mailpit http://127.0.0.1:8025 --out <dizin>
python e2e/h8-05/run.py --base http://127.0.0.1:8080 --backend http://127.0.0.1:8000 --mailpit http://127.0.0.1:8025 --out <dizin>
bash e2e/h8-01/run.sh          # farklı portlarda: TK_BASE_URL=... TK_MAILPIT_URL=... bash e2e/h8-01/run.sh
# 3) İster tablosu
python docs/integration/h7-04/scripts/h7_04_matrix.py check
```

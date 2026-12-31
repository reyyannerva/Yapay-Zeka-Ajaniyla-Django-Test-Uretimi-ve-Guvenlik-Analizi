# Django AI Test Agent

**Yapay Zekâ Destekli Otomatik Yazılım Testi Üretimi ve Güvenlik Analizi**

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-Framework-092E20?logo=django&logoColor=white)
![Pytest](https://img.shields.io/badge/Testing-Pytest-0A9EDC?logo=pytest&logoColor=white)
![Docker](https://img.shields.io/badge/Execution-Docker-2496ED?logo=docker&logoColor=white)
![Status](https://img.shields.io/badge/Status-Hafta%209%20%E2%80%94%20Test%20ve%20De%C4%9Ferlendirme-blue)

---

## Proje Hakkında

**Django AI Test Agent**, Django tabanlı yazılım projelerinde otomatik test üretimi ve güvenlik analizini bir araya getirmeyi amaçlayan yapay zekâ destekli bir yazılım mühendisliği projesidir.

Yazılım geliştirme süreçlerinde test senaryolarının manuel olarak hazırlanması zaman almakta; özellikle kimlik doğrulama, yetkilendirme, hatalı girdiler ve beklenmeyen HTTP davranışları gibi durumlarda test kapsamı yetersiz kalabilmektedir. Mevcut test araçları, yazılmış testlerin çalıştırılmasını kolaylaştırsa da test senaryolarının ve beklenen sonuçların belirlenmesi çoğunlukla geliştiricinin sorumluluğundadır.

Bu proje kapsamında geliştirilecek sistem, Django uygulamalarının kaynak kodlarını inceleyerek test edilebilir bileşenleri belirleyecek, büyük dil modellerinden (LLM) yararlanarak Pytest testleri oluşturacak, üretilen testleri doğrulayıp kontrollü bir ortamda çalıştıracak ve elde edilen güvenlik bulgularını raporlayacaktır.

Sistem, kaynak koddan gözlemlenen davranış ile güvenlik açısından beklenen davranışı birbirinden ayıracak şekilde tasarlanacaktır. Böylece uygulamadaki mevcut bir güvenlik hatasının test üretim sürecinde doğru davranış olarak kabul edilmesi riski azaltılacaktır.

## Projenin Amaçları

Projenin temel amacı, Django projeleri için kaynak kod analizine dayalı, ölçülebilir ve geliştirilebilir bir otomatik test üretim altyapısı oluşturmaktır.

Bu doğrultuda aşağıdaki işlevlerin gerçekleştirilmesi hedeflenmektedir:

- Django ve desteklenen Django REST Framework bileşenlerinin kaynak kodlarını analiz etmek.
- URL yönlendirmelerini, view yapılarını, HTTP metotlarını ve erişim kurallarını belirlemek.
- Bağımsız referans gereksinimlerini kullanarak beklenen güvenli davranışları tanımlamak.
- LLM aracılığıyla otomatik Pytest testleri üretmek.
- Üretilen testlerin sözdizimini, yapısını ve referans gereksinimleriyle tutarlılığını kontrol etmek.
- Testleri kaynak kullanımının sınırlandırıldığı Docker ortamında çalıştırmak.
- Bandit ve Django güvenlik kontrolleriyle statik ve yapılandırma analizleri gerçekleştirmek.
- Test sonuçlarını, güvenlik bulgularını ve performans ölçümlerini raporlamak.
- Kural tabanlı, doğrudan LLM tabanlı ve hibrit test üretim yaklaşımlarını karşılaştırmak.

## Sistem Mimarisi

Sistem, birbirini tamamlayan modüllerden oluşacak şekilde tasarlanmaktadır.

### 1. Kaynak Kod Analizi

Hedef Django projesinin Python dosyaları, URL tanımları, view yapıları ve güvenlikle ilişkili yapılandırmaları incelenecektir.

Python AST kullanılarak desteklenen kod yapılarından test üretimine uygun bilgiler çıkarılacaktır. Django REST Framework kullanılan projelerde APIView, serializer ve izin sınıfları da desteklenen kapsam dâhilinde değerlendirilecektir.

### 2. Referans Gereksinimleri

Testlerin beklenen sonuçları yalnızca mevcut kaynak koddan çıkarılmayacaktır.

Kullanıcı rolleri, erişim izinleri, beklenen HTTP yanıt kodları ve temel güvenlik kuralları bağımsız referans gereksinimleri olarak tanımlanacaktır.

Bu yaklaşım, uygulamanın hatalı davranışını tekrar eden testler yerine beklenen güvenlik davranışını doğrulayan testler üretmeyi amaçlamaktadır.

### 3. Yapay Zekâ ile Test Üretimi

Kaynak kod analizinden elde edilen bilgiler ve referans gereksinimleri yapılandırılmış bir test bağlamına dönüştürülecektir.

LLM tabanlı test üretim modülü, bu bağlamı kullanarak Pytest ile uyumlu test senaryoları ve test kodları oluşturacaktır.

Model sağlayıcısından bağımsız bir arayüz tasarlanarak farklı LLM servislerinin değerlendirilmesi hedeflenmektedir.

### 4. Test Doğrulama ve Yürütme

Üretilen testler çalıştırılmadan önce sözdizimi ve yapısal uygunluk açısından kontrol edilecektir.

Geçerli testler, hedef uygulamayla birlikte sınırlandırılmış Docker ortamında Pytest aracılığıyla yürütülecektir.

Teknik nedenlerle çalıştırılamayan testlerde, yalnızca üretilen test koduna yönelik en fazla bir otomatik düzeltme denemesi uygulanması planlanmaktadır.

Hedef uygulamanın kaynak kodu ve bağımsız güvenlik beklentileri otomatik olarak değiştirilmeyecektir.

### 5. Güvenlik Analizi

Test üretiminden bağımsız olarak tamamlayıcı güvenlik kontrolleri gerçekleştirilecektir.

- **Bandit:** Python kaynak kodundaki belirli güvenlik risklerinin statik analizi.
- **Django Deployment Checks:** Dağıtım ortamıyla ilişkili güvenlik yapılandırmalarının kontrolü.
- **Davranışsal Testler:** Kimlik doğrulama, yetkilendirme ve beklenen HTTP davranışlarının test edilmesi.

Statik analiz uyarıları ile çalıştırılan testlerle doğrulanan güvenlik ihlalleri raporda ayrı değerlendirilecektir.

### 6. Sonuçların Raporlanması

Sistem, analiz ve test süreçlerinden elde edilen sonuçları web arayüzü üzerinden sunacak şekilde geliştirilecektir.

Raporlarda testlerin yürütülme durumları, güvenlik bulguları, ilgili kanıtlar, hata nedenleri ve deneysel değerlendirme metrikleri yer alacaktır.

---

## PyGoat ile Değerlendirme

Projenin güvenlik analizi ve test üretimi yeteneklerinin değerlendirilmesinde **OWASP PyGoat** temel hedef uygulama olarak kullanılacaktır.

PyGoat, Django ile geliştirilmiş ve güvenlik çalışmalarına yönelik kasıtlı zafiyetler içeren açık kaynaklı bir uygulamadır.

PyGoat bu projede hazır bir makine öğrenmesi eğitim veri kümesi olarak değil, kaynak kodu ve uygulama davranışları incelenebilecek bir değerlendirme ortamı olarak kullanılacaktır.

Deneysel değerlendirme için:

1. PyGoat'ın proje kapsamına uygun bölümleri belirlenecek.
2. Seçilen güvenlik senaryoları incelenecek.
3. Beklenen güvenli davranışlar ve referans etiketler hazırlanacak.
4. Üretilen testler bu senaryolar üzerinde çalıştırılacak.
5. Güvenlik bulguları referans verilerle karşılaştırılacak.

PyGoat'ta bulunmayan belirli Django REST Framework senaryoları için küçük ve kontrollü örnek uygulamalar hazırlanabilecektir.

**PyGoat kaynak kodu:** https://github.com/adeyosemanputra/pygoat

## Deneysel Değerlendirme

Sistemin başarımı üç temel ölçüt üzerinden değerlendirilecektir.

| Metrik | Hedef | Açıklama |
|---|---|---|
| İlk denemede çalışabilir test oranı | ≥ %70 | Otomatik düzeltme yapılmadan anlamlı bir test sonucu üretebilen testlerin oranı |
| Güvenlik tespiti F1-skoru | ≥ 0,80 | Etiketli güvenlik senaryolarında precision ve recall arasındaki denge |
| Mutasyon skoru | ≥ %50 | Geçerli, eşdeğer olmayan kod mutasyonlarından testlerle tespit edilenlerin oranı |

Bu değerler **proje hedefleridir; elde edilmiş deney sonuçları değildir.**

**Güncel ölçüm durumu (Hafta 9):** Üç yöntemin geliştirme verisi üzerindeki ölçümleri
[`docs/testing/h9-06/`](docs/testing/h9-06/README.md) §7'de, ham veri ve yeniden hesaplama araçlarıyla birlikte yer alır.
Bu sonuçlar **geliştirme verisinde** elde edilmiştir ve bağımsız nihai değerlendirme yerine geçmez: H3-03 kümesinin
bağımsızlığı korunamadığından (§6) bağımsız nihai değerlendirme H10-02'ye (#71) devredilmiştir.

Kural tabanlı test üretimi, doğrudan LLM tabanlı test üretimi ve önerilen hibrit yaklaşım aynı değerlendirme koşullarında karşılaştırılacaktır.

Ek olarak kod kapsamı, yanıt süresi ve token tüketimi gibi ölçütler uygun olduğu ölçüde incelenecektir.

## Teknolojiler

| Katman | Teknoloji | Kullanım amacı |
|---|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework, SimpleJWT, django-axes | REST API, JWT oturumları, hesap kilitleme |
| Veritabanı | PostgreSQL 16 | Projeler, analizler, üretilen testler, yürütme ve güvenlik sonuçları |
| Görev kuyruğu | Celery 5 + Redis 7 | Test üretimi, sandbox yürütmesi ve güvenlik analizi görevleri |
| Kaynak kod analizi | Python AST | URL, view, HTTP metodu ve izin yapılarının hedef kod çalıştırılmadan çıkarılması |
| Model erişimi | LiteLLM; Groq, Google Gemini, Ollama (yerel) | LLM tabanlı ve hibrit test üretimi, kontrollü fallback |
| Test yürütme | Pytest, Docker sandbox (ağsız, ayrıcalıksız, kaynak sınırlı) | Üretilen testlerin izole yürütülmesi |
| Güvenlik analizi | Bandit, Django `check --deploy`, davranışsal testler | Statik, yapılandırma ve davranışsal bulgular |
| Arayüz | React 18, TypeScript, Vite, TanStack Query, Tailwind CSS; nginx | Web arayüzü ve API ters vekili |
| Dağıtım | Docker Compose, gunicorn | Bütünleşik, tekrarlanabilir kurulum |

## Proje Yapısı

```text
├── agent/              test üretimi (kural tabanlı, LLM, hibrit) ve değerlendirme kütüphaneleri
├── backend/            Django/DRF API, Celery görevleri, AST analizi, sandbox yürütmesi, güvenlik analizi
├── frontend/           React/Vite arayüzü ve nginx yapılandırması
├── sandbox/            güvenilmeyen testlerin çalıştığı sandbox imajı
├── benchmarks/         kontrollü Django/DRF fixture'ları, PyGoat notları, bağımsız referans durumları
├── experiments/        deney betikleri ve çıktıları
├── e2e/                gerçek bileşenlerle uçtan uca doğrulama betikleri (haftalık issue'lara göre)
├── docs/               mimari, veritabanı, entegrasyon, değerlendirme ve dağıtım belgeleri
├── docker-compose.yml  bütünleşik dağıtım
└── .env.docker.example ortam değişkenleri örneği
```

## Geliştirme Takvimi

Proje, 10 haftalık geliştirme takvimi doğrultusunda yürütülecektir.

| Aşama | Hafta | Planlanan çalışmalar |
|---|---|---|
| Araştırma ve tasarım | 1–3 | Gereksinimler, mimari, Figma, PyGoat incelemesi, değerlendirme senaryoları ve ilk prototip |
| Yerel geliştirme | 4–7 | Backend, veritabanı, arayüz, kaynak analiz modülleri, LLM entegrasyonu ve uçtan uca MVP |
| Canlıya alma | 8 | Docker tabanlı dağıtım, yapılandırma ve kayıt mekanizmaları |
| Test ve teslim | 9–10 | Birim ve entegrasyon testleri, güvenlik değerlendirmesi, deneysel sonuçlar, dokümantasyon ve sunum |

Haftalık görevler GitHub Issues üzerinden takip edilecektir.

## Kurulum ve Çalıştırma (Docker)

Sistemin bütün bileşenleri tek bir Docker Compose yığınıyla çalışır: arayüz (nginx), Django/DRF backend,
PostgreSQL, Redis, Celery worker, Ollama, sandbox politika kapısı ve socket proxy. Tasarım kararları ve doğrulama
kanıtları [`docs/deployment/`](docs/deployment/) altındadır (H8-01…H8-06).

### Sistem gereksinimleri

| | Gereksinim |
|---|---|
| Yazılım | Docker Engine 24+ ve Docker Compose v2.20+ (Docker Desktop veya Linux). Git |
| Bellek | En az 8 GB RAM; önerilen 16 GB (Ollama yerel modeli en fazla 4 GB kullanır) |
| Disk | ~15 GB boş alan (imajlar ~8 GB, Ollama modeli ~1 GB, derleme önbelleği) |
| Ağ | İlk kurulumda internet (imajlar, paketler, Ollama modeli). Groq/Gemini kullanılacaksa sürekli |
| İşletim sistemi | Linux, macOS veya Windows 10/11 (WSL2 tabanlı Docker Desktop) |

Windows'ta depoyu OneDrive gibi eşitlenen bir klasöre değil, örneğin `C:\projeler\` altına klonlayın: eşitleme yer
tutucuları Docker derlemesini bozar. Komutlar Linux/macOS kabuğu, Git Bash veya WSL için yazılmıştır.

### Kurulum

```bash
# 1) Depoyu klonlayın
git clone https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi.git testkalkan
cd testkalkan

# 2) Ortam dosyası. .env git tarafından yok sayılır; depoya eklemeyin.
cp .env.docker.example .env
#    Zorunlu üç gizli değeri (DJANGO_SECRET_KEY, POSTGRES_PASSWORD, REDIS_PASSWORD) üretip .env'deki boş
#    alanlara yazın; boşsa Compose başlamaz. Her biri için ayrı bir değer üretin:
openssl rand -hex 32
#    (openssl yoksa: python -c "import secrets; print(secrets.token_hex(32))"; Windows'ta "python3" yerine "python")
#    Yalnızca Linux: Docker socket'inin grubu
#    sed -i "s/^DOCKER_SOCKET_GID=.*/DOCKER_SOCKET_GID=$(stat -c %g /var/run/docker.sock)/" .env

# 3) İmajları oluşturun ve yığını başlatın. "--wait" bütün servisler sağlıklı olana kadar bekler;
#    migration'lar backend'den önce "migrate" servisiyle otomatik uygulanır.
docker compose build
docker compose up -d --wait

# 4) Yerel LLM modelini bir kez indirin (~1 GB; volume'da kalıcıdır). Kural tabanlı üretim için gerekmez.
docker compose run --rm ollama-init

# 5) Kullanıcı hesabı (arayüzde kayıt ekranı yoktur; hesapları yönetici açar)
docker compose exec backend python manage.py createsuperuser
```

Arayüzü **http://localhost:8080** adresinde açın ve oluşturduğunuz hesapla giriş yapın.

### Ortam değişkenleri

Bütün değişkenler açıklamalarıyla [`.env.docker.example`](.env.docker.example) dosyasındadır. Önemli olanlar:

| Değişken | Açıklama |
|---|---|
| `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD` | **Zorunlu** gizli değerler; JWT imzası da `DJANGO_SECRET_KEY` ile yapılır |
| `FRONTEND_PORT`, `BACKEND_PORT`, `MAILPIT_UI_PORT` | Host portları (yalnızca `127.0.0.1`); varsayılan 8080, 8000, 8025 |
| `FRONTEND_PASSWORD_RESET_URL` | Şifre sıfırlama e-postasındaki bağlantı; `FRONTEND_PORT` değişirse güncelleyin |
| `GROQ_API_KEY`, `GEMINI_API_KEY` | İsteğe bağlı. Boşsa sağlayıcı arayüzde "yapılandırılmamış" görünür; kural tabanlı ve Ollama çalışır |
| `GROQ_MODEL`, `GEMINI_MODEL`, `OLLAMA_MODEL`, `OLLAMA_ALLOWED_MODELS` | Varsayılan ve izin verilen modeller ([H8-03](docs/deployment/h8-03/README.md)) |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | SMTP (şifre sıfırlama); aşağıya bakın |
| `SANDBOX_*` | Yürütme süre, bellek ve süreç sınırları; çalışma kökü |
| `*_MEM_LIMIT` | Servislerin bellek üst sınırları |
| `SECURE_*`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | HTTPS ile yayın; yerel HTTP kurulumda kapalı kalır ([H8-05 §8](docs/deployment/h8-05/README.md#8-dağıtım-güvenlik-kontrol-listesi)) |
| `LOG_FORMAT`, `*_LOG_LEVEL` | Log biçimi (`json`/`text`) ve seviyeleri ([H8-04](docs/deployment/h8-04/README.md)) |

Groq anahtarı https://console.groq.com/keys, Gemini anahtarı https://aistudio.google.com/apikey adresinden
alınır. Anahtarlar yalnızca `.env` dosyasına yazılır; değiştirdikten sonra `docker compose up -d --wait` yeterlidir.

### SMTP (şifre sıfırlama)

- **Yerel deneme (Mailpit):** `.env`'de `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` yapın
  (`EMAIL_HOST=mailpit`, `EMAIL_PORT=1025` hazırdır) ve yığını `docker compose --profile mail up -d --wait` ile
  başlatın. Gönderilen e-postalar http://127.0.0.1:8025 adresinde görünür.
- **Gerçek SMTP:** `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS=true`
  (587) veya `EMAIL_USE_SSL=true` (465) ve `DEFAULT_FROM_EMAIL` değerlerini sağlayıcınıza göre girin.
- Varsayılan (`console`) ayarda e-posta gönderilmez; içerik `docker compose logs backend` çıktısına yazılır.

### Servis adresleri

| Adres | İçerik |
|---|---|
| http://localhost:8080 | Web arayüzü (API istekleri aynı adresten `/api/` ile backend'e iletilir) |
| http://127.0.0.1:8000/api/health/ready/ | Sağlık kontrolü: `{"status": "ok", ...}` veritabanı ve kuyruk erişimini gösterir |
| http://127.0.0.1:8000/api/docs/ | OpenAPI (Swagger UI); `API_DOCS_PUBLIC=false` iken yalnızca personel hesapları |
| http://127.0.0.1:8000/admin/ | Django yönetim paneli (kullanıcı yönetimi) |
| http://127.0.0.1:8025 | Mailpit (yalnızca `--profile mail`) |

PostgreSQL, Redis, Ollama ve Docker API host'a açılmaz; yalnızca Compose iç ağlarından erişilir.

### Günlük işletim

| İşlem | Komut |
|---|---|
| Durum | `docker compose ps` |
| Başlatma | `docker compose up -d --wait` (Mailpit ile: `docker compose --profile mail up -d --wait`) |
| Durdurma (veriler korunur) | `docker compose down` (container'ları kaldırır) veya `docker compose stop` |
| Yeniden başlatma | `docker compose restart backend worker` veya tümü için `docker compose down && docker compose up -d --wait` |
| Kod güncellemesi | `git pull && docker compose build && docker compose up -d --wait` (yeni migration'lar otomatik uygulanır) |
| Loglar | `docker compose logs -f backend worker` (son satırlar: `--tail 200`) |
| JSON loglarını süzme | `docker compose logs --no-log-prefix worker \| jq -c 'select(.level=="ERROR")'` ([H8-04 §8](docs/deployment/h8-04/README.md)) |
| Migration'ı elle çalıştırma | `docker compose run --rm migrate` (eş zamanlı çalıştırmaya karşı kilitli) |
| Yetim sandbox temizliği | `docker compose exec worker python manage.py sandbox_cleanup` (`--delete` ile siler) |
| **Bütün verileri silme** | `docker compose down -v` (veritabanı, arşivler, raporlar ve model silinir; geri alınamaz) |

### Kalıcı veriler ve yedekleme

Veriler Docker volume'larında tutulur ve `docker compose down`/`up` ile kaybolmaz:

| Volume | İçerik |
|---|---|
| `pgdata` | PostgreSQL veritabanı (kullanıcılar, projeler, analizler, testler, sonuçlar) |
| `archives` | Yüklenen proje arşivleri |
| `reports` | Oluşturulan JSON/PDF raporları |
| `redisdata` | Görev kuyruğu (AOF) |
| `ollama_models` | İndirilen yerel model |
| `appcache` | Uygulama önbelleği |

Volume adlarının başında Compose proje adı bulunur: varsayılan `testkalkan` (ör. `testkalkan_pgdata`);
`COMPOSE_PROJECT_NAME` ile değişir.

```bash
# Veritabanı yedeği ve geri yükleme
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > testkalkan.dump
docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < testkalkan.dump
# Proje arşivleri ve raporlar
docker run --rm -v testkalkan_archives:/v:ro -v "$PWD":/b alpine tar czf /b/archives.tgz -C /v .
docker run --rm -v testkalkan_reports:/v:ro -v "$PWD":/b alpine tar czf /b/reports.tgz -C /v .
```

### Sorun giderme

| Belirti | Neden ve çözüm |
|---|---|
| `required variable DJANGO_SECRET_KEY is missing` | `.env` yok ya da zorunlu değer boş (Kurulum adım 2) |
| `Bind for 127.0.0.1:8000 failed: port is already allocated` | Port kullanımda: `.env`'de `BACKEND_PORT`/`FRONTEND_PORT` değiştirin (`FRONTEND_PASSWORD_RESET_URL`'i de) |
| Windows'ta derlemede `invalid file request` | Depo OneDrive gibi eşitlenen bir klasörde; eşitlenmeyen bir klasöre klonlayın |
| Linux'ta `worker` veya `socket-proxy` sağlıksız | `DOCKER_SOCKET_GID` socket'in grubu olmalı (Kurulum adım 2) |
| Analizden sonra yürütme `SANDBOX_UNAVAILABLE` | `docker compose ps sandbox-image sandbox-gate socket-proxy`; `docker compose logs sandbox-gate` reddedilen istekleri gerekçesiyle yazar |
| LLM seçilince "model bulunamadı" | Ollama modeli indirilmemiş: `docker compose run --rm ollama-init` |
| Groq/Gemini "yapılandırılmamış" veya kota hatası | Anahtar boş ya da günlük kota dolu; fallback açıksa kural tabanlı üretime geçilir ([H8-03](docs/deployment/h8-03/README.md)) |
| Giriş "hesap kilitlendi" | Üç başarısız denemeden sonra 15 dk kilit (tasarım gereği); süre dolunca tekrar deneyin |
| Şifre sıfırlama e-postası gelmiyor | `EMAIL_BACKEND` hâlâ `console`; SMTP bölümüne bakın. Bağlantı yanlış adrese gidiyorsa `FRONTEND_PASSWORD_RESET_URL` |
| Aynı makinede ikinci kurulum | Ayrı klasörde `.env`'e farklı `COMPOSE_PROJECT_NAME`, `TK_IMAGE_TAG`, `SANDBOX_IMAGE`, portlar ve `SANDBOX_WORK_ROOT` yazın; aksi hâlde imaj etiketleri ve sandbox çalışma alanı paylaşılır |

Servis durumlarını ve son hataları görmek için önce `docker compose ps` ve `docker compose logs --tail 100 <servis>`
komutlarına bakın. Ayrıntılı tasarım ve güvenlik notları: [H8-01](docs/deployment/h8-01/README.md) (backend ve
servisler), [H8-02](docs/deployment/h8-02/README.md) (arayüz), [H8-05](docs/deployment/h8-05/README.md) (güvenlik).

## Proje Durumu

**Durum: Hafta 10 — nihai değerlendirme ve akademik makale.** Kullanıcı, kurulum ve deney tekrarlanabilirlik
kılavuzları ile bilinen sınırlılıklar: [`docs/kilavuz/`](docs/kilavuz/README.md). Ekip teslim biçimi olarak
akademik makaleyi seçti; bağımsız nihai değerlendirme (#71, #73) sürüyor ve sonuçları henüz yoktur.

Hafta 1–7'de veri kümeleri ve baseline'lar, backend, web arayüzü, AST
analiz motoru, üç test üretim yöntemi, Docker sandbox yürütmesi ve güvenlik analizi uçtan uca bir MVP olarak
tamamlandı. Hafta 8'de sistem Docker Compose ile dağıtıldı; AI servisi, loglama ve dağıtım güvenliği dağıtım
ortamında doğrulandı ([`docs/deployment/`](docs/deployment/)). İsterlerin güncel gerçekleşme durumu ve bilinen
sınırlılıklar: [`docs/integration/h7-04/`](docs/integration/h7-04/README.md) (kanonik ister matrisi). Hafta 9'da
birim, entegrasyon, stres/performans, AI uç durum ve güvenlik/sandbox izolasyon testleri yapıldı ve sonuçlar
bütünleşik olarak değerlendirildi ([`docs/testing/`](docs/testing/)). Bütünleşik ürün denetimi ve final teslim
hazırlığı: [`docs/quality/final-readiness-audit/`](docs/quality/final-readiness-audit/README.md). Bağımsız nihai
deneysel değerlendirme ve teslim dokümantasyonu Hafta 10'dadır. Bu README'deki deneysel hedefler, ilgili deney
belgelerinde ölçülmedikçe elde edilmiş sonuç değildir.

### Tamamlanan çıktılara hızlı erişim

| Hafta | Çıktı | Konum |
|---|---|---|
| 1 | Sistem mimarisi, akış, use-case ve AI pipeline diyagramları (#18–#22) | [`docs/diagrams/`](docs/diagrams/) |
| 2 | Figma prototipi ve 31 ekran (#23, #25, #26) | [`docs/mockup/README.md`](docs/mockup/README.md) |
| 2 | Kanonik veritabanı tasarımı — şema, modeller, veri sözlüğü (#24) | [`docs/database/`](docs/database/README.md) |
| 2 | ER diyagramları (#26) | [`docs/diagrams/er-diagrams/`](docs/diagrams/er-diagrams/) |
| 2 | Teknoloji yığını (#26) | [`docs/architecture/technology_stack.md`](docs/architecture/technology_stack.md) |
| 3 | H3-01 Kontrollü Django/DRF fixture ve 38 senaryoluk veri kümesi (#27) | [`benchmarks/drf_fixtures/`](benchmarks/drf_fixtures/README.md) |
| 3 | PyGoat ayrım ve inceleme notu (#27) | [`benchmarks/pygoat/`](benchmarks/pygoat/README.md) |
| 3 | H3-02 EDA notebook ve veri kalitesi raporları (#28) | [`experiments/h3_02_eda/`](experiments/h3_02_eda/README.md) |
| 3 | H3-03 Bağımsız test kümesi ve ground truth (#29) | [`benchmarks/reference_cases/`](benchmarks/reference_cases/README.md) |
| 3 | H3-04 Kural tabanlı Pytest üretim baseline'ı (#30) | [`agent/test_generation/rule_based/`](agent/test_generation/rule_based/README.md), [`experiments/h3_04_rule_based_baseline/`](experiments/h3_04_rule_based_baseline/README.md) |
| 3 | H3-05 LLM ile ilk Pytest üretimi (#31) | [`agent/test_generation/llm/`](agent/test_generation/llm/README.md), [`experiments/h3_05_llm_baseline/`](experiments/h3_05_llm_baseline/) |
| 3 | H3-06 Metrikler, baseline karşılaştırması ve demo (#32) | [`docs/evaluation/h3-06/`](docs/evaluation/h3-06/README.md), [`agent/evaluation/`](agent/evaluation/README.md), [`experiments/h3_06_baseline_evaluation/`](experiments/h3_06_baseline_evaluation/README.md) |
| 4 | H4-01 Django ORM modelleri, PostgreSQL bağlantısı ve migration'lar (#33) | [`backend/`](backend/README.md), [`docs/database/schema_changes_h4_01.md`](docs/database/schema_changes_h4_01.md) |
| 4 | H4-03 Proje yönetimi ve güvenli arşiv yükleme API'si (#35) | [`backend/docs/h4_03_project_api.md`](backend/docs/h4_03_project_api.md) |
| 5 | H5-03 Frontend–backend–veritabanı entegrasyonu (#41) | [`docs/integration/h5-03/`](docs/integration/h5-03/README.md) |
| 5 | H5-04/H5-05 Üretim yöntemleri deneyleri ve karşılaştırma (#42, #43) | [`experiments/h5_04_generation_experiment/`](experiments/h5_04_generation_experiment/README.md), [`experiments/h5_05_hybrid_experiment/`](experiments/h5_05_hybrid_experiment/README.md) |
| 6 | H6-02/H6-03/H6-06 AI servis entegrasyonu, hata yönetimi, kalıcılık (#46, #47, #50) | [`docs/integration/h6-02/`](docs/integration/h6-02/README.md), [`h6-03/`](docs/integration/h6-03/README.md), [`h6-06/`](docs/integration/h6-06/README.md) |
| 6 | H6-07 Django/DRF AST analiz motoru (#76) | [`docs/integration/h6-07/`](docs/integration/h6-07/README.md) |
| 7 | H7-01/H7-02 Uçtan uca MVP, test yürütme ve güvenlik analizi (#52, #53) | [`docs/integration/h7-01/`](docs/integration/h7-01/README.md), [`h7-02/`](docs/integration/h7-02/README.md) |
| 7 | H7-03 Sürpriz girdi testleri (#54) | [`docs/integration/h7-03/`](docs/integration/h7-03/README.md) |
| 7 | H7-04 İster gerçekleşme tablosu (#55) | [`docs/integration/h7-04/`](docs/integration/h7-04/README.md) |
| 7 | H7-05/H7-06 Entegrasyon düzeltmeleri, MVP doğrulama ve teslim (#56, #57) | [`docs/integration/h7-05/`](docs/integration/h7-05/README.md), [`h7-06/`](docs/integration/h7-06/README.md) |
| 8 | H8-01 Backend ve veritabanı Docker dağıtımı (#58) | [`docs/deployment/h8-01/`](docs/deployment/h8-01/README.md) |
| 8 | H8-02 Frontend Docker dağıtımı (#59) | [`docs/deployment/h8-02/`](docs/deployment/h8-02/README.md) |
| 8 | H8-03 Dağıtımda AI test üretimi servisi (#60) | [`docs/deployment/h8-03/`](docs/deployment/h8-03/README.md) |
| 8 | H8-04 Loglama ve hata izleme (#61) | [`docs/deployment/h8-04/`](docs/deployment/h8-04/README.md) |
| 8 | H8-05 Dağıtım güvenliği (#62) | [`docs/deployment/h8-05/`](docs/deployment/h8-05/README.md) |
| 8 | H8-06 Uçtan uca doğrulama, kurulum ve Hafta 8 teslimi (#63) | [`docs/deployment/h8-06/`](docs/deployment/h8-06/README.md) |
| 9 | H9-01 Backend ve veritabanı birim testleri (#64) | [`docs/testing/h9-01/`](docs/testing/h9-01/README.md) |
| 9 | H9-02 Frontend–backend–AI entegrasyon ve uçtan uca testleri (#65) | [`docs/testing/h9-02/`](docs/testing/h9-02/README.md) |
| 9 | H9-03 Kontrollü stres ve performans testi (#66) | [`docs/testing/h9-03/`](docs/testing/h9-03/README.md) |
| 9 | H9-04 AI test üretiminin uç durum dayanıklılığı (#67) | [`docs/testing/h9-04/`](docs/testing/h9-04/README.md) |
| 9 | H9-05 Güvenlik testleri ve sandbox izolasyon doğrulaması (#68) | [`docs/testing/h9-05/`](docs/testing/h9-05/README.md) |
| 9 | H9-06 Hafta 9 test sonuçlarının bütünleşik değerlendirmesi (#69) | [`docs/testing/h9-06/`](docs/testing/h9-06/README.md) |
| 1–9 | Bütünleşik ürün denetimi ve final teslim hazırlığı | [`docs/quality/final-readiness-audit/`](docs/quality/final-readiness-audit/README.md) |
| 1–3 | Bağımsız denetim ve düzeltme kaydı | [`docs/audit/hafta1-3_denetim_duzeltme.md`](docs/audit/hafta1-3_denetim_duzeltme.md) |
| 1–7 | Hafta 1–7 denetimi ve bulgu kaydı | [`docs/audit/week-01-07/`](docs/audit/week-01-07/README.md) |

### Doğrulama komutları (Hafta 3)

Tüm komutlar depo kökünden çalıştırılır:

```bash
# H3-01 kontrollü fixture ve senaryo eşleşmesi
(cd benchmarks/drf_fixtures && python scripts/validate_scenarios.py && cd sample_app && pytest -q)
# H3-03 ground truth, ayrım ve sabitleme
(cd benchmarks/reference_cases && python scripts/check_references.py && pytest -q)
# H3-02 EDA testleri
(cd experiments/h3_02_eda && pytest -q)
# H3-04 üretici testleri ve uçtan uca üretim/çalıştırma
(cd agent/test_generation/rule_based && pytest -q)
python -m agent.test_generation.rule_based all
# H3-05 LLM prototipi birim testleri (canlı model çağrısı yapmaz)
(cd agent/test_generation/llm && pytest -q)
# H3-06 dondurulmuş manifest doğrulaması, iki baseline'ın değerlendirilmesi ve değerlendirici testleri
python -m agent.evaluation verify
python -m agent.evaluation run
(cd agent/evaluation && pytest -q)
```

Hafta 4 backend testleri (yerel PostgreSQL gerektirir; kurulum `backend/README.md`; Docker kurulumu için
yukarıdaki bölüme bakın):

```bash
cd backend && python manage.py check_database && python manage.py makemigrations --check --dry-run && python manage.py migrate && python -m pytest -q
```

Bağımlılıklar: ilgili dizinlerdeki `requirements.txt` dosyaları.

## Ekip

**Fırat Üniversitesi — Yapay Zekâ ve Veri Mühendisliği**

- Reyyan Erva Gökkaya
- Merve Çaloğlu

Geliştirme süreci ortak GitHub deposu, branch tabanlı çalışma düzeni, Issues ve Pull Requests aracılığıyla yürütülecektir.

## Lisans ve Üçüncü Taraf Lisansları

TestKalkan'ın kendi geliştirdiğimiz kaynak kodu ve belgeleri [MIT lisansı](LICENSE) ile yayımlanır. MIT lisansı
yalnızca bu yazılımı kapsar. Üçüncü taraf bileşenler ve modeller kendi lisanslarına tabidir. Bu bileşenler depoya
kopyalanmaz; kurulumda paket yöneticisi, Docker imajı veya model indirmesiyle edinilir. **Model ağırlıkları bu
depoda dağıtılmaz.**

| Bileşen | Lisans | Resmî kaynak |
|---|---|---|
| Qwen2.5-Coder-1.5B-Instruct (`qwen2.5-coder:1.5b`) | Apache-2.0 | [model kartı](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct) |
| Qwen2.5-Coder-3B-Instruct (`qwen2.5-coder:3b`) | Qwen Research License | [model kartı](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct) |
| PyGoat (değerlendirme hedefi) | MIT | [LICENSE.md](https://github.com/adeyosemanputra/pygoat/blob/master/LICENSE.md) |
| Ollama | MIT | [depo](https://github.com/ollama/ollama) |
| PostgreSQL 16 | PostgreSQL License | [lisans](https://www.postgresql.org/about/licence/) |
| Redis 7.4 | RSALv2 veya SSPLv1 | [LICENSE.txt](https://github.com/redis/redis/blob/7.4/LICENSE.txt) |
| Mailpit | MIT | [depo](https://github.com/axllent/mailpit) |
| socket-proxy | MIT; belirtilen bazı dosyalar Apache-2.0 | [depo](https://github.com/wollomatic/socket-proxy) |
| DejaVu yazı tipleri (PDF raporları) | Bitstream Vera / DejaVu lisansı | [`LICENSE-DejaVu.txt`](backend/core/reporting/fonts/LICENSE-DejaVu.txt) |

Qwen Research License, 3B modelin kullanımına yalnızca ticari olmayan amaçlarla (araştırma veya değerlendirme)
izin verir. Ticari kullanım için Qwen'den ayrı lisans alınması gerekir. Model, dağıtılan bir yapay zekâ modelini
oluşturmak veya iyileştirmek için kullanılırsa "Built with Qwen" ya da "Improved using Qwen" ibaresi gösterilmelidir
([lisans metni](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct/blob/main/LICENSE)). Bu çalışmada 3B model
yalnızca ticari olmayan akademik araştırma ve değerlendirme için kullanıldı; türev model dağıtılmadı. Redis ve
diğer servisler değiştirilmeden, ayrı süreç olarak çalışır. Python ve npm bağımlılıkları (MIT, BSD, Apache-2.0,
ISC, MPL-2.0 ve LGPL-3.0 gibi) değiştirilmeden kullanılır. Ayrıntılı döküm:
[docs/kilavuz/ucuncu-taraf-lisanslari.md](docs/kilavuz/ucuncu-taraf-lisanslari.md). Groq ve Gemini gibi
barındırılan servisler, sağlayıcının kullanım koşullarıyla ve kullanıcının kendi API anahtarıyla kullanılır.

## Güvenlik ve Kullanım Notları

Bu proje eğitim ve araştırma amaçlı geliştirilmektedir.

PyGoat gibi kasıtlı güvenlik açıkları içeren uygulamalar yalnızca yetkilendirilmiş ve izole test ortamlarında çalıştırılmalıdır.

Gerçek sistemlere izinsiz güvenlik testi uygulanmamalıdır. API anahtarları, kimlik bilgileri ve diğer gizli yapılandırmalar GitHub deposuna eklenmemelidir.

Üretilen test kodları güvenilir kabul edilmeden önce doğrulanmalı ve uygun kaynak kısıtlamaları altında çalıştırılmalıdır.

---

**Django AI Test Agent** — Kaynak kod analizinden otomatik test üretimine ve güvenlik değerlendirmesine uzanan modüler bir yazılım mühendisliği çalışması.

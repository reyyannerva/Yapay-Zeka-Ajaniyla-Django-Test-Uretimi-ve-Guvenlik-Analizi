# H8-02 — Frontend Docker Dağıtımı ve Backend Servis Entegrasyonu (Issue #59)

Bu belge, React + Vite + TypeScript arayüzünün production build olarak **nginx** container'ında nasıl sunulduğunu,
H8-01 Compose yığınına nasıl bağlandığını, alınan güvenlik kararlarını ve gerçek yığında alınan doğrulama
kanıtlarını anlatır.

- İmaj: [`frontend/Dockerfile`](../../../frontend/Dockerfile) (+ [`.dockerignore`](../../../frontend/.dockerignore))
- nginx: [`frontend/nginx/testkalkan.conf`](../../../frontend/nginx/testkalkan.conf),
  [`frontend/nginx/security-headers.conf`](../../../frontend/nginx/security-headers.conf)
- Compose: [`docker-compose.yml`](../../../docker-compose.yml) (`frontend` servisi) · Ortam örneği:
  [`.env.docker.example`](../../../.env.docker.example)
- Doğrulama betikleri: [`e2e/h8-02/`](../../../e2e/h8-02/) · Kanıtlar: [`evidence/`](evidence/)

## 1. Mimari

```
tarayıcı ──► 127.0.0.1:${FRONTEND_PORT:-8080} ──► frontend (nginx, uid 101, salt okunur kök)
                                                   ├─ /            → dist/ (SPA; bilinmeyen yol → index.html)
                                                   ├─ /assets/     → karma adlı dosyalar (1 yıl, immutable)
                                                   ├─ /healthz     → 200 "ok" (yalnızca nginx)
                                                   └─ /api/        → http://backend:8000 (Compose "edge" ağı)
```

- **Aynı köken.** Paket `VITE_API_BASE_URL=/` ile derlenir. Tarayıcı yalnızca göreli `/api/...` yollarını çağırır.
  Konteyner içi servis adı (`backend:8000`) pakete girmez, tarayıcıya hiç gösterilmez. Değişken unutulsa bile
  production derlemesinin varsayılanı aynı kökendir (`frontend/src/lib/api/config.ts`). `http://localhost:8000`
  yalnızca Vite geliştirme sunucusunda varsayılandır, yani derleme sabit bir geliştirme adresine bağlanmaz.
- **CORS: izin verilmez.** Arayüz ve API aynı kökende olduğundan çapraz köken isteği hiç oluşmaz. Compose
  varsayılanı bu yüzden `CORS_ALLOWED_ORIGINS=` (boş) ve `CORS_ALLOW_CREDENTIALS=false`. Hiçbir köken (arayüzün
  kendisi dahil) backend'den CORS izin başlığı almaz (HTTP-08). Ayrı bir kökenden erişim gerekirse (ör. Vite
  geliştirme sunucusu) yalnızca o adres `.env`'de açıkça listelenir; `*` kullanılmaz.
- **CSRF.** API'nin tek kimlik doğrulama sınıfı JWT'dir (`Authorization: Bearer` başlığı; access token bellekte,
  refresh token sekmeye özel `sessionStorage`'da). Tarayıcının otomatik gönderdiği bir oturum çerezi olmadığından
  API'de CSRF saldırı yüzeyi oluşmaz. Ek güvenilen köken gerekmediğinden `CSRF_TRUSTED_ORIGINS` boştur. Vekil yalnızca
  `/api/` yolunu iletir; Django admin (`/admin/`) arayüz kökeninden erişilemez, yalnızca `127.0.0.1:${BACKEND_PORT}`
  üzerinden açılır.
- **Backend portu.** H8-01'deki gibi yalnızca `127.0.0.1:${BACKEND_PORT}` üzerinden açılır (yönetim ve tanılama
  için). Arayüz bu porta bağlı değildir.
- **Dinamik çözümleme.** `proxy_pass` bir değişkenle ve Docker DNS'i (`resolver 127.0.0.11 valid=10s`) ile
  kullanılır. Backend yeniden oluşturulup yeni IP aldığında nginx'in yeniden başlatılması gerekmez. Backend
  yokken de nginx açılır; SPA yüklenir ve API JSON 503 döner.

## 2. Kurulum ve çalıştırma

H8-01 kurulumu ([`docs/deployment/h8-01/README.md`](../h8-01/README.md) §2) aynen geçerlidir. Frontend servisi aynı
`docker compose up` ile derlenir ve başlar:

```bash
cp .env.docker.example .env          # gizli değerleri üretin (H8-01 §2)
docker compose build backend         # paylaşılan imaj etiketinde eşzamanlı derleme yarışını önler
docker compose up -d --build --wait  # frontend dahil tüm servisler healthy olana kadar bekler
# Arayüz: http://localhost:8080   (FRONTEND_PORT ile değiştirilebilir)
```

Port değiştirilirse `FRONTEND_PASSWORD_RESET_URL` aynı adrese güncellenmelidir (şifre sıfırlama e-postasındaki
bağlantı bu değerden üretilir). Arayüz aynı kökenden çalıştığı için CORS/CSRF listelerine adres eklenmez (§1).

Doğrulamayı yeniden üretmek için (çalışan yığına karşı; Playwright + Chromium ve Python 3.11+ gerekir; şifre
sıfırlama adımı için `--profile mail` ile Mailpit açık ve `EMAIL_BACKEND` SMTP olmalıdır):

```bash
python e2e/h8-02/run.py --front http://127.0.0.1:8080 --backend http://127.0.0.1:8000 \
    --mailpit http://127.0.0.1:8025 --out <çıktı-dizini> [--ollama]
# Yalnızca imaj (backend'siz) duman testi — CI'da da çalışır:
python e2e/h8-02/smoke_image.py http://127.0.0.1:8080
```

Betik geçici test kullanıcıları ve projeleri oluşturur; kimlik bilgileri yalnızca 0600 izinli geçici bir dosyada
tutulur ve koşu sonunda silinir. Adımlardan biri (FE-13) backend'i kısa süre durdurur, REST-02 ise backend'i yeniden
oluşturur: **paylaşılan bir yığında çalıştırmayın**.

## 3. Tasarım kararları

### 3.1 İmaj

- **İki aşama.** `node:22.24.0-alpine` içinde `npm ci` (lockfile) ve `npm run build` (`tsc --noEmit && vite
  build`). Çalışma zamanı imajına yalnızca `dist/` ve nginx yapılandırması girer; Node, kaynak kod ve
  `node_modules` girmez. Taban imaj sürümleri sabitlenmiştir.
- **Ayrıcalıksız nginx.** `nginxinc/nginx-unprivileged:1.30.6-alpine`, uid 101, port 8080. Yapılandırma ve statik
  dosyalar root'a aittir ve nginx kullanıcısı bunlara yazamaz. İmajın çalışma anında yapılandırmayı değiştiren
  giriş betikleri (`/docker-entrypoint.d/`) silinmiştir. Yapılandırma derleme sırasında `nginx -t` ile sınanır;
  hatalı yapılandırma imajı derletmez.
- **Compose sertleştirmesi.** H8-01'in ortak `hardening` bloğu (`cap_drop: ALL`, `no-new-privileges`), salt okunur
  kök dosya sistemi, yalnızca `/tmp` için tmpfs (192 MiB, uid 101, 0700), `init: true`, `restart: unless-stopped`,
  `json-file` log döndürmesi.

### 3.2 nginx yapılandırması

| Konu | Karar |
|---|---|
| SPA yönlendirmesi | `try_files $uri /index.html`: derin bağlantılar ve sayfa yenileme 200 döner. `/assets/` altında eksik dosya **404** döner; index.html'e düşmez, böylece bozuk bir dağıtım HTML'i JS gibi sunmaz. |
| Önbellek | `index.html`: `no-cache` (yeni dağıtım hemen görünür). `/assets/*`: `max-age=31536000, immutable` (dosya adları içerik karmalı). |
| Güvenlik başlıkları | `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`. nginx `add_header`'ı alt bloklara miras vermediği için ortak dosya her `location`'a ayrı ayrı eklenir. `server_tokens off`. |
| CSP | `script-src 'self'` (satır içi betik ve `eval` yok), `connect-src 'self'`, `frame-ancestors 'none'`, `object-src 'none'`. `style-src` için `'unsafe-inline'` gereklidir: React `style` öznitelikleri ve grafik kütüphanesi satır içi stil kullanır. |
| Tema betiği | `index.html`'deki satır içi tema betiği CSP ile engellendiği için [`public/theme-init.js`](../../../frontend/public/theme-init.js) dosyasına taşındı. Davranışı aynıdır (ilk boyamadan önce temayı uygular). |
| API vekili | `/api/` → `backend:8000`. `Host` korunur, `X-Forwarded-For` istemcinin gerçek adresiyle **üzerine yazılır** (istemcinin gönderdiği değer iletilmez), `X-Forwarded-Proto` eklenir. Bağlantı zaman aşımı 5 sn. Gönderme/okuma zaman aşımı 130 sn: arayüzün arşiv yükleme zaman aşımından (120 sn) uzundur, böylece yavaş yüklemeyi vekil erken kesmez. |
| Hata yanıtları | Backend'e ulaşılamazsa (502/503/504) nginx'in HTML hata sayfası yerine `{"code":"service_unavailable",...}` JSON 503 döner. Arayüz bunu "servis kullanılamıyor" olarak gösterir. Gövde 60 MiB'ı aşarsa JSON 413 döner. 50 MiB'a kadar arşivler backend'e ulaşır ve backend'in kendi 413 kuralı geçerli kalır. |
| Erişim günlüğü | Günlüğe **sorgu dizesi yazılmaz** (`$request_uri`'nin yalnızca yol kısmı). Şifre sıfırlama bağlantısındaki `uid`/`token` günlüğe girmez. |

### 3.3 İstemci IP'si ve giriş sınırı (güvenlik düzeltmesi)

Vekil eklenince bütün istekler backend'e frontend container'ının adresinden gelir. Giriş sınırı (10/dk, IP başına)
bu adresle uygulanırsa tüm kullanıcılar tek bir sayacı paylaşır. Ayrıca DRF'nin varsayılan davranışı
(`NUM_PROXIES` tanımsız) `X-Forwarded-For` başlığının tamamını kimlik olarak kullanıyordu. Bu, `main`'de de var olan
bir açıktı: her istekte farklı sahte bir başlık gönderen istemci sınıra hiç takılmıyordu. Düzeltmeden önce yazılan
test bu atlatmayı doğruladı ve **kırmızı** oldu.

Düzeltme:

- `REST_FRAMEWORK["NUM_PROXIES"] = 0`: DRF genelinde başlığa güvenilmez, `REMOTE_ADDR` kullanılır.
- [`backend/core/auth/client_ip.py`](../../../backend/core/auth/client_ip.py): başlık **yalnızca** isteği doğrudan
  ileten adres `TRUSTED_PROXY_HOSTS` listesindeyse kabul edilir. Bu durumda listenin son öğesi alınır; nginx bu
  öğeyi kendisi yazar. Ana makine adları (`frontend`) Docker DNS'iyle çözülür ve 30 sn önbelleğe alınır. Geçersiz
  değer gelirse `REMOTE_ADDR` kullanılır.
- Compose: `TRUSTED_PROXY_HOSTS=frontend`. Varsayılan boştur: vekilsiz kurulumda başlığa hiç güvenilmez.

Sonuç: giriş sınırı vekil arkasında istemci başına çalışır. Sahte başlıklar vekil üzerinden de, doğrudan backend
portu üzerinden de sınırı atlatamaz (RATE-01). Hesap kilitleme (django-axes) kullanıcı adına göre çalıştığından bu
değişiklikten etkilenmez.

### 3.4 Sağlık kontrolü ve yeniden başlatma

`/healthz` yalnızca nginx'in canlı olduğunu gösterir ve backend'e bağlı değildir. Backend kesintisinde frontend
`healthy` kalır; kullanıcı hata mesajını görür ve backend dönünce arayüz yeniden başlatılmadan toparlanır. Compose
`depends_on: backend: service_healthy` yalnızca ilk başlatma sırasını belirler.

### 3.5 Dağıtım denetiminde bulunan ve giderilen entegrasyon hataları

Issue'nun her maddesi gerçek yığına karşı tek tek denetlendi. Bulunan sorunlar bu PR'da giderildi; her biri önce
kırmızı olan bir testle doğrulandı.

| Sorun | Etki | Düzeltme |
|---|---|---|
| Sahte `X-Forwarded-For` ile giriş sınırı atlatılabiliyordu (`main`'de de var) | Kaba kuvvet sınırı işlemiyordu | §3.3 |
| `VITE_API_BASE_URL` verilmeyen production derlemesi sabit `http://localhost:8000`'e bağlanıyordu | Değişken unutulursa dağıtım sessizce yanlış adrese gider | Production varsayılanı aynı köken; `localhost:8000` yalnızca geliştirmede (`config.ts`) |
| Compose, aynı kökende gereksiz CORS izni ve `CORS_ALLOW_CREDENTIALS=true` veriyordu | Gereksiz erişim izni | Compose varsayılanı boş liste ve `false` (HTTP-08) |
| Backend'in anlamlı 503 hataları (`llm_provider_unavailable`, `sandbox_unavailable`, `queue_unavailable`, `service_unavailable`) arayüzde "Sunucuda beklenmeyen bir hata oluştu" olarak görünüyordu | Kullanıcı nedeni ve çözümü öğrenemiyordu | İstemci yalnızca izin listesindeki **kodu** korur ve mesajı kendisi yazar. Sunucu metni yine iletilmez; bilinmeyen kodlar genel mesajda kalır (`client.ts`, `errors.ts`; FE-21) |
| Analiz başlatma kartı "gerçek sandbox yürütmesi bu sürümde yapılmaz" diyordu | Dağıtımda yürütme yapıldığı için yanıltıcı | Metin her iki kurulum için de doğru hâle getirildi (sandbox varsa çalıştırılır, yoksa bu sonuçta gösterilir) |
| Başarısız/iptal edilen analizde yürütme kartı "Henüz yok · Gerçek yürütme motoru (H7-02) bağlandığında sonuçlar burada görünür" diyordu | Motor dağıtımda bağlı; kullanıcı neden çalışmadığını öğrenemiyordu | Duruma göre metin: "yürütme aşamasına gelmeden sonlandı" (Atlandı), iptal, sandbox kapalı ya da bekliyor (`liveModel.ts`; FE-22) |

## 4. Doğrulama sonuçları

Kanıtlar 2026-12-22'de Windows 11 + Docker Desktop üzerinde, ayrı bir Compose projesinde alındı:
- proje `tkfe`; frontend `:18080`, backend `:18000`;
- Mailpit profili açık, Ollama `qwen2.5-coder:1.5b` yüklü, Groq/Gemini anahtarı yok.

Tüm kanıtlar **tek koşudan** gelir (19:10:31–19:21:31 UTC, `run.py --ollama`). Ham çıktılar [`evidence/`](evidence/)
altındadır. Kanıt dosyaları `.env`'deki gizli değerlere ve JWT/sıfırlama token'ı kalıplarına karşı tarandı:
**bulgu yok**.

Özet: HTTP **8/8**, tarayıcı **23/23**, derleme sır taraması temiz, sahte XFF sınır testi (RATE-01) geçti,
yeniden başlatma **2/2**.

### 4.1 Issue maddeleri → kanıt

| Issue maddesi / kabul kriteri | Sonuç | Kanıt |
|---|---|---|
| Production build Docker container'ında çalışıyor | nginx sunuyor. Sayfada yalnızca `/theme-init.js` ve karma adlı `/assets/index-*.js` var; Vite geliştirme istemcisi yok, `.map` yok. | FE-01, HTTP-01, `derleme-sir-taramasi.json` |
| Ortak Compose'a dahil, backend ile iletişim | Vekil üzerinden `ready` 200. Tarayıcının **380** API isteğinin tamamı aynı kökenden (`/api/`); başka kökene istek **0**. | HTTP-05, FE-23 |
| Tarayıcı / konteyner adresi ayrımı; sabit geliştirme adresi yok | Pakete yalnızca `/` girer, `backend:8000` paket taramasında yok. Değişkensiz production derlemesi de aynı kökene gider (birim testi). | §1, `derleme-sir-taramasi.json` |
| Doğrudan URL ve yenileme | 7 derin bağlantı 200 + `index.html`. Eksik asset 404. Yenilemede oturum refresh token ile vekil üzerinden yenilendi (4/4 istek 200). | HTTP-02/03, FE-03 |
| CORS, CSRF, ağ; gereksiz izin yok | Hiçbir köken CORS izin başlığı almadı (yabancı köken de, arayüzün kendisi de). CSP ihlali **0**. Güvenlik başlıkları HTML'de ve asset'lerde var. Sahte `X-Forwarded-For`: vekil üzerinden 10×401 → 429; doğrudan portta başlık yok sayıldı. | HTTP-04/08, FE-23, RATE-01 |
| Production build'de hassas bilgi yok | 54 dosya tarandı. `.env` sır değerleri, JWT/`gsk_`/`AIza`/`sk-`/özel anahtar kalıpları, `backend:8000`, `redis://`, `postgres://` bulunmadı. | `derleme-sir-taramasi.json` |
| JWT girişi, oturum, çıkış, token yenileme | Giriş ve yenileme çalıştı. Çıkıştan sonra eski refresh token **401**. Geçersiz refresh token ile açılış `/session-expired`'a düştü, veri gösterilmedi. | FE-02/03/14/15 |
| 3 hatalı giriş → 15 dk kilit; SMTP şifre sıfırlama | Arayüz "Hesap kilitlendi" (15 dk) gösterdi, doğru parola da reddedildi. Sıfırlama e-postası SMTP (Mailpit) ile geldi, bağlantı frontend'e açıldı, onay **200**, yeni parolayla giriş yapıldı. Token erişim günlüğüne yazılmadı. | FE-16/17, HTTP-07 |
| Dashboard, proje oluşturma, listeleme, güncelleme, silme, arşiv yükleme | Panel gerçek veriyle yüklendi. ZIP ile proje oluşturma, güncelleme ve silme yapıldı (silmeden sonra API **404**). 51 MiB arşiv backend'in 413'ünü, 61 MiB vekilin JSON 413'ünü aldı. Arşiv değiştirme tasarım gereği yok (yeni proje). | FE-02/04/05/18, HTTP-06 |
| Referans JSON, AST sonuçları, 5 HTTP metodu ekranları | Arayüzden JSON ile 5 referans eklendi. AST ekranında GET/POST/PUT/PATCH/DELETE (7 işlem) görüntülendi. | FE-04/07, `04-ast-bes-metot.png` |
| Kural / LLM / hibrit; Groq, Gemini, Ollama seçimi | Kural tabanlı: `COMPLETED`. **LLM tabanlı + Ollama**: kullanılan `DIRECT_LLM` / `OLLAMA` / `qwen2.5-coder:1.5b`, 17 test, `COMPLETED`. **Hibrit + Ollama**: `HYBRID` / `OLLAMA`, `COMPLETED`. Model listesi sunucudan geliyor; anahtarsız Groq/Gemini "sunucuda yapılandırılmamış" gösteriliyor. Seçilirlerse fallback ya da açık hata uygulanıyor (aşağıda). | FE-06/07/09/19 |
| AnalysisRun durumları, async takip, Pytest çıktıları, doğrulama, fallback | Arayüz koşu sürerken aşama etiketlerini gösterdi; API dizisi `ANALYZING → EXECUTING → SCANNING → COMPLETED`. Test ayrıntısında Pytest kodu var. **Fallback**: yapılandırılmamış Groq + fallback açık → kural tabanlı üretim; panel "Uygulandı" ve nedenini gösterdi ("…bu testler LLM çıktısı değildir"). | FE-08/20, `15-fallback-gosterimi.png` |
| Test bazında canlı ilerleme, ETA, yürütme sonuçları, güvenlik bulguları | Vekil üzerinden ~50 ms API yoklaması test bazında **`0/17 → 5/17 → 10/17 → 13/17 → 17/17`** ilerlemeyi ve ETA **`1 → 0`** sn değerlerini yakaladı. Arayüz canlıyken `Analiz ediliyor → Çalıştırılıyor → Taranıyor` aşamalarını ve `0 / 17 → 17 / 17` sayacını gösterdi. Gerçek sandbox: 17 test, 16 PASS + 1 FAIL (kasıtlı BOLA açığı). 7 güvenlik bulgusu (`VERIFIED`, `UNCERTAIN`) gösterildi; JSON ve PDF raporu indirildi. | FE-08/10, `05`, `06`, `08` |
| Doğrulanmış / olası / belirsiz bulgular ve bulguya özel öneri | 7 bulgunun **7'sinde** bulguya özel "Öneri:" metni görüntülendi. `POSSIBLE` (olası) sınıfı bu örnek projede oluşmadı (§5). | FE-08, `06b-bulgu-duzeltme-onerisi.png` |
| Bağlantı kesintisi, yetkisiz erişim, oturum sonu, API hatası, başarısız analiz | Backend durunca "Projeler alınamadı · Lütfen daha sonra tekrar deneyin" gösterildi, backend dönünce toparlandı. B kullanıcısı A'nın analizini göremedi (404), anonim 401. **API hatası**: sunucu 503 `llm_provider_unavailable` döndü; arayüz "Seçilen LLM sağlayıcısı sunucuda yapılandırılmamış. Fallback'i açın…" gösterdi ve run oluşmadı. **Başarısız analiz**: endpoint'siz proje → `FAILED` / `AST_NO_ENDPOINTS`; mesaj ve "ne yapabilirsiniz" önerisi gösterildi, yürütme "atlandı" görünüyor. Hiçbir ekranda ham HTML ya da iz yok. | FE-11/13/14/21/22, `10`, `16`, `17` |
| Mock veri gerçek sonuçların yerine kullanılmıyor | Gerçek analiz ekranlarında "Örnek veri" uyarısı yok, DEMO rotasında var. Tüm sonuç ekranları gerçek API'ye bağlı (`bySource`); tüm istekler `/api/`'ye gidiyor. | FE-12/23 |
| Healthcheck ve yeniden başlatma | `restart frontend` → `healthy`; sağlık ucu, derin bağlantı ve vekil çalışıyor. Backend eski IP'si dolu tutularak yeniden oluşturuldu (`172.24.0.6 → 172.24.0.7`); vekil yeni adrese 0,8 sn'de ulaştı, frontend yeniden başlatılmadı. | REST-01/02 |
| Tespit edilen hataları gidermek | §3.5'teki 6 sorun giderildi, her biri testle doğrulandı. | §3.5 |
| Yapılandırmalar, kanıtlar, commit/PR | Bu belge, [`evidence/`](evidence/), PR #126 | — |

### 4.2 Otomatik testler

Ayrıntılar: [`evidence/test-sonuclari.txt`](evidence/test-sonuclari.txt).

- **Frontend:** Vitest **406/406**. `tsc -b` ve production build temiz. Bu PR'daki yeni testlerin kapsamı:
  - aynı köken / production varsayılanı;
  - 5xx kodlarının güvenli eşlenmesi;
  - başlatma kartındaki açıklama ve 503 mesajı;
  - yürütme kartı metinleri.
- **İmaj duman testi:** [`e2e/h8-02/smoke_image.py`](../../../e2e/h8-02/smoke_image.py), backend olmadan ve
  Compose'daki sertleştirmeyle **18/18**. CI'da `mvp-integration` frontend işinde çalışır.
- **Backend:** yeni [`test_h8_02_client_ip.py`](../../../backend/core/tests/test_h8_02_client_ip.py). Düzeltmeden
  önce kırmızıydı. Tam takım CI eşdeğeri Linux ortamında **1215 passed, 15 skipped** sonuç verdi. Yerel
  çalıştırıcıda 5 test başarısız oldu: geçici dizin olarak verilen tmpfs `noexec` bağlıydı. Aynı dosya varsayılan
  geçici dizinde tamamen geçiyor; bu ürün hatası değildir.

## 5. Bilinen sınırlılıklar ve devredilenler

| Konu | Durum / devredilen |
|---|---|
| Groq / Gemini ile canlı üretim | Bu ortamda API anahtarı yok. Arayüz sözleşmesi doğrulandı: sağlayıcılar sunucudan geliyor, "yapılandırılmamış" gösteriliyor; fallback açıkken kural tabanlıya geçiliyor (FE-20), kapalıyken açık hata veriliyor (FE-21). Anahtarlı canlı çağrılar **#60 (H8-03)** kapsamındadır. |
| `POSSIBLE` (olası) bulgu sınıfı | Doğrulama projesinin (`destek_api`) bulguları `VERIFIED` ve `UNCERTAIN`. Üç sınıfın ayrı gösterimi bileşen testleriyle doğrulanır; gerçek bir `POSSIBLE` bulgusu üreten proje #63'teki uçtan uca doğrulamada eklenebilir. |
| Arayüzde test bazında ara sayaç | Testler ~0,4 sn'de bittiği için arayüzün 3 sn'lik yoklaması ara sayaçları her zaman yakalayamaz. Canlı veri API düzeyinde test bazında kanıtlandı (§4.1); test bazındaki gösterim bileşen testleriyle doğrulanır. |
| `GENERATED` geçiş penceresi | Backend `GENERATED`'i commit ettikten hemen sonra yürütme durumunu yazıyor (`core/tasks.py`, `maybe_start_execution`). Bir yoklama bu kısa pencereye denk gelirse arayüz bir an "Testler üretildi (çalıştırılmadı)" gösterebilir; sonraki yoklamada düzelir. Bu davranış yanıltıcı bir sonuç kaydı oluşturmaz. Backend'de tek işlemde yazmak #61/#62 sırasında değerlendirilecek. |
| HTTPS | Yığın yerelde HTTP ile ve yalnızca `127.0.0.1`'de yayınlanır. TLS sonlandırma, HSTS ve dışa açık yayın **#62 (H8-05)** kapsamındadır. Önüne bir TLS vekili konursa o vekil de `TRUSTED_PROXY_HOSTS` listesine eklenmelidir. |
| CSP `style-src 'unsafe-inline'` | React `style` öznitelikleri ve grafik kütüphanesi yüzünden gerekli. Betik tarafı (`script-src 'self'`) katıdır. Nonce/hash tabanlı stil politikası #62'de değerlendirilebilir. |
| Doğrudan backend portu | `127.0.0.1:${BACKEND_PORT}` yönetim ve tanılama için açık kalır. Bu portta `X-Forwarded-For` yok sayılır ve CORS izni yoktur. Arayüz bu porta bağlı değildir. |
| Derleme sır taraması | Tarama `.env`'deki dolu sır değerlerine ve bilinen anahtar kalıplarına bakar. Bu ortamda Groq/Gemini/SMTP anahtarları boş olduğundan yalnızca kalıp taramasıyla kapsanırlar. Pakete giren tek ortam değeri `VITE_API_BASE_URL=/`'dir. |

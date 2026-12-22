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
  Konteyner içi servis adı (`backend:8000`) pakete girmez, tarayıcıya hiç gösterilmez. Arayüz ve API aynı
  kökende olduğu için CORS isteği oluşmaz. Backend'in `CORS_ALLOWED_ORIGINS` listesi yalnızca arayüzün kendi
  adresini içerir; `*` yoktur.
- **CSRF.** API'nin tek kimlik doğrulama sınıfı JWT'dir (`Authorization: Bearer` başlığı; access token bellekte,
  refresh token sekmeye özel `sessionStorage`'da). Tarayıcının otomatik gönderdiği bir oturum çerezi olmadığından
  API'de CSRF saldırı yüzeyi oluşmaz. `CSRF_TRUSTED_ORIGINS` yine de yalnızca arayüz adresini içerir. Vekil yalnızca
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

Port değiştirilirse `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` ve `FRONTEND_PASSWORD_RESET_URL` aynı adrese
güncellenmelidir (şifre sıfırlama e-postasındaki bağlantı bu değerden üretilir).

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

## 4. Doğrulama sonuçları

Kanıtlar 2026-12-22'de Windows 11 + Docker Desktop üzerinde, ayrı bir Compose projesinde (`tkfe`; frontend
`:18080`, backend `:18000`, Mailpit profili açık, Ollama `qwen2.5-coder:1.5b` yüklü) **tek koşuda** alınmıştır
(17:15:43–17:21:16 UTC, `run.py --ollama`). Ham çıktılar [`evidence/`](evidence/) altındadır. Kanıt dosyaları
`.env`'deki gizli değerlere ve JWT/sıfırlama token'ı kalıplarına karşı tarandı: **bulgu yok**.

### 4.1 Kabul kriterleri → kanıt

| Kabul kriteri | Sonuç | Kanıt |
|---|---|---|
| Frontend production build üzerinden Docker container'ında çalışıyor | nginx sunuyor; sayfada yalnızca `/theme-init.js` ve karma adlı `/assets/index-*.js` var, Vite geliştirme istemcisi yok. Kaynak haritası (`.map`) yok. | FE-01, HTTP-01, [`derleme-sir-taramasi.json`](evidence/derleme-sir-taramasi.json) |
| Ortak Compose'a dahil, backend API'leriyle iletişim kuruyor | `/api/health/ready/` vekil üzerinden 200. Koşu boyunca tarayıcının **233** API isteğinin tamamı aynı kökenden (`/api/`); başka kökene istek **0**. | HTTP-05, FE-19 |
| API adresi dağıtıma uygun; doğrudan erişim ve yenileme çalışıyor | 7 derin bağlantı 200 + `index.html`. Eksik asset 404. Yenilemede oturum refresh token ile vekil üzerinden yenilendi (4/4 istek 200). | HTTP-02/03, FE-03 |
| CORS, CSRF, ağ erişimi güvenlik mimarisiyle uyumlu | Aynı köken, CORS gerekmez; JWT başlığı. CSP ihlali **0**. Güvenlik başlıkları hem HTML'de hem asset'lerde. Sahte `X-Forwarded-For` giriş sınırını atlatamadı: vekil üzerinden 10×401 → 429, doğrudan portta başlık yok sayıldı (aynı sayaç → 429). | HTTP-04, FE-19, RATE-01 |
| JWT oturumu, hesap kilitleme, şifre sıfırlama | Giriş, yenileme ve çıkış çalışıyor; çıkıştan sonra eski refresh token **401**. Geçersiz refresh token ile açılış `/session-expired`'a düştü. 3 hatalı girişten sonra "Hesap kilitlendi" (15 dk) gösterildi. Sıfırlama e-postası SMTP (Mailpit) ile geldi, bağlantı frontend'in `/reset-password` yoluna açıldı, onay **200**, yeni parolayla giriş yapıldı. Sıfırlama token'ı erişim günlüğüne yazılmadı. | FE-02/03/14/15/16/17, HTTP-07 |
| Proje CRUD, arşiv yükleme, bağımsız referans JSON | Arayüzden ZIP ile proje oluşturma, 5 referans kaydı (5 HTTP metodu), güncelleme ve silme (onaydan sonra API **404**). 51 MiB arşiv backend'in standart 413'ünü, 61 MiB vekilin JSON 413'ünü aldı. | FE-04/05/18, HTTP-06 |
| AST sonuçları, üç üretim yaklaşımı, model seçimleri | AST ekranında GET/POST/PUT/PATCH/DELETE (7 işlem). Kural tabanlı run'lar `COMPLETED`. HYBRID + gerçek Ollama: kullanılan yöntem `HYBRID`, sağlayıcı `OLLAMA`, model `qwen2.5-coder:1.5b`, fallback yok, `COMPLETED`. Model listesi sunucudan geliyor; anahtarsız Groq/Gemini arayüzde "sunucuda yapılandırılmamış" olarak gösterildi. | FE-06/07/09 |
| AnalysisRun durumları, Pytest çıktıları, fallback/doğrulama bilgisi | Gerçek sandbox: 17 test, 16 PASS + 1 FAIL (kasıtlı BOLA açığı); 17 yürütme kaydı. Test ayrıntı panelinde üretilen Pytest kodu gösterildi. İstenen/kullanılan yöntem, sağlayıcı, model ve fallback bilgisi FE-09'da gerçek run kaydından doğrulandı. | FE-08/09, `05-yurutme-sonuclari.png` |
| Canlı ilerleme, ETA, yürütme sonuçları, güvenlik bulguları | Çalışma sürerken arayüz `Analiz ediliyor` → `Taranıyor` durumlarını gösterdi; API dizisi `ANALYZING → EXECUTING → SCANNING → COMPLETED`. Sonuç ekranı `17 / 17`. 7 güvenlik bulgusu (`VERIFIED`, `UNCERTAIN`) ve araç durumları gösterildi; JSON ve PDF raporu indirildi. ETA'nın canlı gösterimi bu projede gözlenemedi (bkz. §5). | FE-08/10, `06-guvenlik-bulgulari.png`, `08-rapor.png` |
| Bağlantı, oturum ve API hataları güvenli ve anlaşılır | Backend durdurulunca arayüz "Projeler alınamadı · Lütfen daha sonra tekrar deneyin" gösterdi; ham HTML ya da iz yok. Backend dönünce toparlandı. Başka kullanıcının analizi "bulunamadı" (API 404), anonim istek 401. Gerçek analizde "Örnek veri" uyarısı yok, DEMO rotasında var (mock veri gerçek sonuç yerine kullanılmıyor). | FE-11/12/13, `10-backend-kesintisi.png` |
| Production build'de hassas bilgi yok | 54 dosya / 1,67 MB tarandı. `.env` sır değerleri, JWT/`gsk_`/`AIza`/`sk-`/özel anahtar kalıpları, `backend:8000`, `redis://`, `postgres://` bulunmadı. `.map` dosyası yok. | [`derleme-sir-taramasi.json`](evidence/derleme-sir-taramasi.json) |
| Erişilebilirlik ve yeniden başlatma davranışı | `docker compose restart frontend` sonrası `healthy`, sağlık ucu, derin bağlantı ve API vekili çalışıyor. Backend kaldırıldı ve eski IP'si dolu tutularak yeniden oluşturuldu (`172.24.0.6 → 172.24.0.7`). Vekil yeni adrese 0,4 sn'de ulaştı; frontend yeniden başlatılmadı. | REST-01/02 |
| Yapılandırmalar, kanıtlar, commit/PR repoda | Bu belge, [`evidence/`](evidence/) ve PR | — |

### 4.2 Otomatik testler

Ayrıntılar: [`evidence/test-sonuclari.txt`](evidence/test-sonuclari.txt).

- **Frontend:** Vitest **398/398** (yeni: `normalizeBaseUrl('/')` → aynı köken). `tsc -b` ve production build temiz.
- **İmaj duman testi:** [`e2e/h8-02/smoke_image.py`](../../../e2e/h8-02/smoke_image.py) backend olmadan, Compose'daki
  sertleştirmeyle çalışan container'a karşı **18/18** geçti. Kontroller:
  - sağlık ucu, SPA ve derin bağlantı;
  - önbellek başlıkları, CSP ve güvenlik başlıkları, satır içi betik yokluğu;
  - eksik asset 404, backend yokken JSON 503.

  CI'da `mvp-integration` iş akışının frontend işine eklendi. Dockerfile ya da nginx yapılandırması bozulursa
  PR kırmızı olur.
- **Backend:** yeni [`test_h8_02_client_ip.py`](../../../backend/core/tests/test_h8_02_client_ip.py). Kapsamı:
  - sahte başlıkla sınırın atlatılamaması;
  - güvenilen vekil arkasında istemci başına sayaç ve son XFF öğesinin seçilmesi;
  - geçersiz değerde `REMOTE_ADDR`'a dönülmesi;
  - ana makine adı çözümlemesi ve önbelleği, çözülemeyen ad;
  - `NUM_PROXIES == 0`.

  Bu test düzeltmeden önce **kırmızıydı** (atlatma doğrulandı). Tam takım CI eşdeğeri Linux ortamında
  **1215 passed, 15 skipped** sonuç verdi. Yerel çalıştırıcıda 5 test başarısız oldu: geçici dizin olarak verilen
  tmpfs `noexec` bağlıydı ve H8-01'in sahte `celery` betiği çalıştırılamadı. Aynı dosya varsayılan geçici dizinde
  tamamen geçti. Bu durum yalnızca yerel ortamla ilgilidir; ürün hatası değildir.

## 5. Bilinen sınırlılıklar ve devredilenler

| Konu | Durum / devredilen |
|---|---|
| Test bazında canlı ilerleme ve ETA'nın gerçek yığında gözlenmesi | Doğrulama projesi `destek_api`'nin 17 testi tek pytest oturumunda **~0,35 sn** sürüyor (yürütme kayıtlarının zaman damgaları). Arayüz 3 sn'de bir yokladığı için ara sayaçlar (`k / 17`) ve ETA bu projede ekrana düşmeden tamamlanıyor. Gözlenen: ara aşama etiketleri ve son sonuçlar (§4.1). Test bazındaki canlı gösterim ve ETA biçimlendirmesi bileşen testleriyle doğrulanır (`LiveAnalysis.test.tsx`, `liveModel.test.ts`). Daha uzun süren bir projeyle canlı gözlem #63 (H8-06) dağıtım doğrulamasında tekrarlanabilir. |
| Groq / Gemini ile canlı üretim | Bu ortamda API anahtarı yok. Arayüz sağlayıcıları sunucudan alıp "yapılandırılmamış" olarak gösteriyor (FE-06). Anahtarlı canlı üretim **#60 (H8-03)** kapsamındadır. Hibrit yaklaşım gerçek Ollama ile doğrulandı. |
| Başarısız analiz ekranı | Gerçek yığında kasıtlı bir başarısız analiz tetiklenmedi. `WORKSPACE_ERROR` gibi durumların doğru gösterimi PR #124'ün regresyon testleriyle güvence altında. |
| HTTPS | Yığın yerelde HTTP ile ve yalnızca `127.0.0.1`'de yayınlanır. TLS sonlandırma, HSTS ve dışa açık yayın **#62 (H8-05)** güvenlik sertleştirmesine bırakıldı. Arkasına bir TLS vekili konursa `TRUSTED_PROXY_HOSTS` o vekili de içermelidir. |
| CSP `style-src 'unsafe-inline'` | React `style` öznitelikleri ve grafik kütüphanesi yüzünden gerekli. Betik tarafı (`script-src 'self'`) katıdır. Nonce/hash tabanlı stil politikası #62'de değerlendirilebilir. |
| Doğrudan backend portu | `127.0.0.1:${BACKEND_PORT}` yönetim ve tanılama için açık kalır. Bu portta `X-Forwarded-For` yok sayılır (RATE-01). İstenirse kaldırılabilir; arayüz bu porta bağlı değildir. |
| Derleme sır taraması | Tarama `.env`'deki dolu sır değerlerine ve bilinen anahtar kalıplarına bakar. Bu ortamda Groq/Gemini/SMTP anahtarları boş olduğundan yalnızca kalıp taramasıyla kapsanırlar. Pakete giren tek ortam değeri `VITE_API_BASE_URL=/`'dir. |

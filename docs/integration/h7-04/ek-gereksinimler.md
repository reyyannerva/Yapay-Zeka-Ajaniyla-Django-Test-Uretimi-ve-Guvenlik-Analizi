<!-- Bu dosya scripts/h7_04_matrix.py tarafından CSV'lerden üretilir; elle düzenlemeyin. -->

# H7-04 — Zorunlu Ek Özellikler (EK-01…EK-10)

Kanonik veri: [ek-gereksinimler.csv](ek-gereksinimler.csv), [ek-alt-kontroller.csv](ek-alt-kontroller.csv). Ek gruplar ana ister paydasına (16) **katılmaz**; ayrı hesaplanır.

## 1. Dağılım (payda = 10)

| Durum | Sayı | Oran |
|---|---|---|
| Tamamlandı | 8 | %80,00 |
| Kısmen tamamlandı | 2 | %20,00 |
| Başlanmadı | 0 | %0,00 |
| Doğrulanamadı | 0 | %0,00 |

![Ek özellik durum dağılımı](figures/ek-ozellik-durumu.svg)

## 2. Gruplar

| EK | Özellik | Üst ister | Durum | Kanıt | Doğrulama | Eksik bileşen | Sorumlu / hafta |
|---|---|---|---|---|---|---|---|
| EK-01 | GET, POST, PUT, PATCH ve DELETE metotlarının tamamının desteklenmesi | İST-04, İST-16 | ◐ Kısmen tamamlandı | E5 | K-03, K-04, K-05, K-16 | Kullanıcı projelerinde gövde gerektiren başarılı POST (201) ve PUT (200) isteklerinin üretimi ve yürütülmesi (G-14) | mervecaloglu (H9-04, öneri) / Hafta 9 |
| EK-02 | Üç başarısız giriş sonrasında 15 dakika hesap kilitleme | İST-10 | ✔ Tamamlandı | E4 | K-20, K-21 | — | — / — |
| EK-03 | SMTP üzerinden e-posta ile şifre sıfırlama | İST-10 | ✔ Tamamlandı | E4 | K-21, K-22 | — | — / — |
| EK-04 | Groq ana model desteği ve LiteLLM üzerinden Gemini/Ollama entegrasyonu | İST-05, İST-11, İST-13, İST-14 | ✔ Tamamlandı | E4 | K-27, K-28, K-29, K-30, K-31, K-44, K-50, K-54 | — | — / — |
| EK-05 | Kontrollü kural tabanlı fallback | İST-05, İST-04 | ✔ Tamamlandı | E5 | K-11, K-31, K-04, K-05, K-33 | — | — / — |
| EK-06 | Test bazında canlı yürütme takibi ve tahmini kalan süre (ETA) | İST-07, İST-09, İST-12 | ✔ Tamamlandı | E4 | K-32, K-16, K-33, K-05, K-49, K-53 | — | — / — |
| EK-07 | Doğrulanmış, olası ve belirsiz güvenlik bulgularının ayrılması | İST-08, İST-16 | ✔ Tamamlandı | E4 | K-15, K-42, K-33, K-05 | — | — / — |
| EK-08 | Güvenlik bulgularına özel düzeltme önerileri | İST-08 | ◐ Kısmen tamamlandı | E4 | K-42, K-15, K-05 | Genel geri dönüş metni alan bulgular için özel öneri (ör. H7-03'te B404, security.W004) | reyyannerva (H9-05, öneri) / Hafta 9 |
| EK-09 | Kullanıcı tarafından seçilebilir PDF rapor bölümleri | İST-09 | ✔ Tamamlandı | E4 | K-55, K-49 | — | — / — |
| EK-10 | Docker Compose üzerinden bütünleşik sistem kurulumu | İST-14 | ✔ Tamamlandı | E4 | K-48, K-49, K-52, K-53 | — | — / — |

## 3. Ayrıntılar ve alt kontroller

### EK-01 — GET, POST, PUT, PATCH ve DELETE metotlarının tamamının desteklenmesi

**Durum:** ◐ Kısmen tamamlandı · **Kanıt:** E5 · **Üst ister:** İST-04, İST-16 · **İlgili issue:** #67 (öneri)

- **Kabul koşulları:** Beş metot AST'de tespit edilir; referansta tanımlanır; üç yöntemle üretilir; doğrulanır; gerçek yürütülür; sonuç kaydedilir ve arayüzde gösterilir
- **Mevcut uygulama:** AST beş metodu ve router/action eşlemelerini çıkarır; GET, PATCH, DELETE gerçek yürütmede başarılı ve olumsuz beklentilerle sınanır; POST ve PUT kullanıcı projelerinde yalnızca gövdesiz/olumsuz beklentilerle (401/403/400/405) yürütülür
- **Eksik bileşenler:** Kullanıcı projelerinde gövde gerektiren başarılı POST (201) ve PUT (200) isteklerinin üretimi ve yürütülmesi (G-14)
- **Bilinen sınırlılıklar:** Gövdeli başarılı POST/PUT yalnızca kontrollü H3 ground truth yolunda (sample_app) üretilebilir

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| GET | ✔ Tamamlandı | K-04, K-05, K-16 | Gerçek yürütmede PASS gözlendi |
| POST | ◐ Kısmen tamamlandı | K-04, K-05 | Kullanıcı projelerinde yalnızca gövdesiz/olumsuz beklentiler; başarılı 2xx gövdeli istek üretilemez (G-14) |
| PUT | ◐ Kısmen tamamlandı | K-04, K-05, K-16 | Kullanıcı projelerinde yalnızca gövdesiz/olumsuz beklentiler; başarılı 2xx gövdeli istek üretilemez (G-14) |
| PATCH | ✔ Tamamlandı | K-04, K-05, K-16 | — |
| DELETE | ✔ Tamamlandı | K-04, K-05, K-16 | — |

### EK-02 — Üç başarısız giriş sonrasında 15 dakika hesap kilitleme

**Durum:** ✔ Tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-10 · **İlgili issue:** —

- **Kabul koşulları:** 3 başarısız denemede kilit; 15 dk süre; doğru sayaç; süre sonunda giriş; güvenli hata iletisi
- **Mevcut uygulama:** django-axes; kullanıcı adı bazında; kalan süre sunucudan
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** —

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Üç başarısız denemede kilit | ✔ Tamamlandı | K-20, K-21 | LOCK-1/LOCK-2 |
| 15 dakika süre ve süre sonunda giriş | ✔ Tamamlandı | K-20, K-21 | LOCK-3/LOCK-4 |

### EK-03 — SMTP üzerinden e-posta ile şifre sıfırlama

**Durum:** ✔ Tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-10 · **İlgili issue:** —

- **Kabul koşulları:** Sıfırlama talebi; token üretimi ve süresi; SMTP gönderimi; parola değişimi; kullanılmış/geçersiz token reddi; hesap varlığı sızdırılmaz
- **Mevcut uygulama:** Django token üreticisi; PASSWORD_RESET_TIMEOUT; SMTP backend; genel yanıt
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** Doğrulama kontrollü yerel SMTP sunucusuyla (gerçek protokol); dış e-posta teslimi denenmedi (gerekli değil, ücretli servis kullanılmadı)

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Talep ve genel yanıt (hesap varlığı sızmaz) | ✔ Tamamlandı | K-21 | RESET-1 |
| SMTP ile gönderim (kontrollü sunucu) | ✔ Tamamlandı | K-21, K-22 | RESET-2 |
| Parola değişimi ve eski parolanın reddi | ✔ Tamamlandı | K-21 | RESET-3/RESET-4 |
| Kullanılmış/geçersiz token reddi | ✔ Tamamlandı | K-21 | RESET-5 |

### EK-04 — Groq ana model desteği ve LiteLLM üzerinden Gemini/Ollama entegrasyonu

**Durum:** ✔ Tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-05, İST-11, İST-13, İST-14 · **İlgili issue:** —

- **Kabul koşulları:** Groq birincil; LiteLLM katmanı; Gemini ve Ollama yapılandırması ve model seçimi; izin listesi; istenen/kullanılan sağlayıcı-model kaydı ve gösterimi; hata yönetimi
- **Mevcut uygulama:** LiteLLM ortak çağrı katmanı; Groq, Gemini ve Ollama ile güncel commit'te gerçek üretim (H8-03); izin listesi; istenen/kullanılan bilgisi API ve arayüzde; çağrı ayarları API'de (H8-06)
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** Ollama qwen2.5-coder:1.5b küçük model (H8-03'te ilk geçiş %76,5); ücretsiz katman kotaları (H8-03 Koşu 2'de Groq günlük kotası doldu)

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Groq (birincil) canlı üretim | ✔ Tamamlandı | K-27, K-50 | H8-03'te güncel commit'te (e865653) iki tam koşu |
| LiteLLM ortak çağrı katmanı | ✔ Tamamlandı | K-30 | — |
| Ollama canlı üretim | ✔ Tamamlandı | K-28, K-29 | Güncel CI (qwen2.5-coder:1.5b) |
| Gemini canlı üretim | ✔ Tamamlandı | K-50 | H8-03: gemini-3.1-flash-lite ile DIRECT_LLM ve HYBRID gerçek üretim |
| Model izin listesi; istenen/kullanılan kayıt ve gösterim | ✔ Tamamlandı | K-30, K-44, K-29 | — |

### EK-05 — Kontrollü kural tabanlı fallback

**Durum:** ✔ Tamamlandı · **Kanıt:** E5 · **Üst ister:** İST-05, İST-04 · **İlgili issue:** —

- **Kabul koşulları:** Fallback uygunluğu; sağlayıcı hatası; istenen ve kullanılan yöntem; fallback nedeni; geçerli kural tabanlı üretim; kayıt ve gösterim
- **Mevcut uygulama:** Fallback yalnızca açıkken; neden ve kullanılan yöntem kaydedilir; H7-05 D08 ile hibritte yürütülemeyen LLM adayı ikame edilir
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** Yürütme sonrası ERROR veren LLM testi için ikame yok (G-12)

### EK-06 — Test bazında canlı yürütme takibi ve tahmini kalan süre (ETA)

**Durum:** ✔ Tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-07, İST-09, İST-12 · **İlgili issue:** —

- **Kabul koşulları:** Test bazında durum; tamamlanan/toplam; süreler; güvenli log; canlı ilerleme; ETA; veri yetersizse bilinmiyor; doğru son durumlar; yenilemede kalıcılık; liste-başlık tutarlılığı
- **Mevcut uygulama:** Gerçek Docker yürütmede test bazında ilerleme ve ETA; H7-05'te özet sayılar başlıkla aynı anlık görüntüden
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** H7-03 v1.0'da ilerleme ölçümü başarısızdı (gözcü projesi: yürütme anlık görüntüsü 0, ETA yok, son durum FAILED; D01 nedeniyle); H7-05 sonrası aynı ölçümde 117 anlık görüntü ve pozitif ETA (K-05); H8-06: çalışan test gözlenen süreleri aştığında ETA artık sabit '~1 sn' yerine belirsiz gösterilir

### EK-07 — Doğrulanmış, olası ve belirsiz güvenlik bulgularının ayrılması

**Durum:** ✔ Tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-08, İST-16 · **İlgili issue:** —

- **Kabul koşulları:** VERIFIED/POSSIBLE/UNCERTAIN ayrımı; önem derecesinden ayrı; şüpheli olay akışında düşürme
- **Mevcut uygulama:** Sınıflandırma kuralları; güvenilmeyen akışta VERIFIED üretilmez; R1-a ile tahmin edilen aktörden bulgu yok
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** BOLA/BFLA ayrımı aktör ilişkisine dayanır (G-11)

### EK-08 — Güvenlik bulgularına özel düzeltme önerileri

**Durum:** ◐ Kısmen tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-08 · **İlgili issue:** #68 (öneri)

- **Kabul koşulları:** Her bulguya özel (bulguyla ilişkili) öneri; doğru OWASP sınıfı; kayıt; API ve arayüzde gösterim. Yorum: öneri bulgunun kuralına/türüne özgü olmalı; aynı genel metin tamamlanmış sayılmaz
- **Mevcut uygulama:** 24 kurala özgü öneri metni (davranışsal, AST, Django ayarları, başlıca Bandit kuralları); katalogda karşılığı olmayan Bandit kuralları için BANDIT_GENERIC, eşlenmemiş check --deploy uyarıları için CHECK_DEPLOY genel metni
- **Eksik bileşenler:** Genel geri dönüş metni alan bulgular için özel öneri (ör. H7-03'te B404, security.W004)
- **Bilinen sınırlılıklar:** Öneriler kural düzeyindedir; hedef koda özgü satır düzeyi yama üretilmez

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Davranışsal, AST ve Django ayar bulgularına özel öneri | ✔ Tamamlandı | K-42, K-15 | — |
| Tüm Bandit ve check --deploy bulgularına özel öneri | ◐ Kısmen tamamlandı | K-42, K-05 | Katalog dışı kurallar genel metin alır |
| OWASP API 2023 eşlemesi ve arayüzde gösterim | ✔ Tamamlandı | K-42, K-16 | — |

### EK-09 — Kullanıcı tarafından seçilebilir PDF rapor bölümleri

**Durum:** ✔ Tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-09 · **İlgili issue:** —

- **Kabul koşulları:** Rapor üretimi; PDF üretimi; seçilebilir bölümler; seçilenin dahil, seçilmeyenin hariç tutulması; gerçek veri; dosya indirme; erişim denetimi
- **Mevcut uygulama:** Rapor servisi ve API'si (core/reporting): seçilebilir bölümler, PDF (reportlab) ve JSON, indirme, sahiplik denetimi; arayüzde bölüm seçimi (PR #121)
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** Değerlendirme metrikleri bölümü ürün analizlerinde seçilemez (altın etiket yok)

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Rapor üretimi (gerçek analiz) | ✔ Tamamlandı | K-55, K-49 | PR #121; H8-02 FE-10 |
| PDF üretimi | ✔ Tamamlandı | K-55, K-49 | PR #121; H8-02 FE-10 |
| Seçilebilir bölümler (dahil/hariç) | ✔ Tamamlandı | K-55, K-49 | PR #121; H8-02 FE-10 |
| İndirme ve erişim denetimi | ✔ Tamamlandı | K-55, K-49 | PR #121; H8-02 FE-10 |

### EK-10 — Docker Compose üzerinden bütünleşik sistem kurulumu

**Durum:** ✔ Tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-14 · **İlgili issue:** —

- **Kabul koşulları:** Compose yapılandırması; backend; frontend; PostgreSQL; Redis; Celery worker; ortam yapılandırması; bağımlılık sırası; migration; sağlık kontrolleri; kurulum belgesi; erişilebilir uygulama
- **Mevcut uygulama:** docker-compose.yml: frontend (nginx), backend, migrate, worker, PostgreSQL, Redis, Ollama, sandbox-gate, socket-proxy, Mailpit; sağlık kontrolleri ve bağımlılık sırası; README kurulum ve işletim bölümü
- **Eksik bileşenler:** —
- **Bilinen sınırlılıklar:** Ollama CPU'da çalışır; Windows'ta OneDrive altındaki klon BuildKit hatası verebilir (README sorun giderme)

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Compose yapılandırması (backend, frontend, PostgreSQL, Redis, Celery) | ✔ Tamamlandı | K-48, K-49, K-53 | H8-01/H8-02/H8-06 |
| Kurulum belgesi ve bütünleşik başlatma | ✔ Tamamlandı | K-48, K-49, K-53 | H8-01/H8-02/H8-06 |
| Temiz ortamda kurulum (yerel temiz klon ve CI compose işi) | ✔ Tamamlandı | K-53 | H8-06 |


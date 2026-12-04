<!-- Bu dosya scripts/h7_04_matrix.py tarafından CSV'lerden üretilir; elle düzenlemeyin. -->

# H7-04 — Zorunlu Ek Özellikler (EK-01…EK-10)

Kanonik veri: [ek-gereksinimler.csv](ek-gereksinimler.csv), [ek-alt-kontroller.csv](ek-alt-kontroller.csv). Ek gruplar ana ister paydasına (16) **katılmaz**; ayrı hesaplanır.

## 1. Dağılım (payda = 10)

| Durum | Sayı | Oran |
|---|---|---|
| Tamamlandı | 5 | %50,00 |
| Kısmen tamamlandı | 3 | %30,00 |
| Başlanmadı | 2 | %20,00 |
| Doğrulanamadı | 0 | %0,00 |

![Ek özellik durum dağılımı](figures/ek-ozellik-durumu.svg)

## 2. Gruplar

| EK | Özellik | Üst ister | Durum | Kanıt | Doğrulama | Eksik bileşen | Sorumlu / hafta |
|---|---|---|---|---|---|---|---|
| EK-01 | GET, POST, PUT, PATCH ve DELETE metotlarının tamamının desteklenmesi | İST-04, İST-16 | ◐ Kısmen tamamlandı | E5 | K-03, K-04, K-05, K-16 | Kullanıcı projelerinde gövde gerektiren başarılı POST (201) ve PUT (200) isteklerinin üretimi ve yürütülmesi (G-14) | mervecaloglu (H9-04, öneri) / Hafta 9 |
| EK-02 | Üç başarısız giriş sonrasında 15 dakika hesap kilitleme | İST-10 | ✔ Tamamlandı | E4 | K-20, K-21 | — | — / — |
| EK-03 | SMTP üzerinden e-posta ile şifre sıfırlama | İST-10 | ✔ Tamamlandı | E4 | K-21, K-22 | — | — / — |
| EK-04 | Groq ana model desteği ve LiteLLM üzerinden Gemini/Ollama entegrasyonu | İST-05, İST-11, İST-13, İST-14 | ◐ Kısmen tamamlandı | E4 | K-27, K-28, K-29, K-30, K-31, K-44 | Gemini ile gerçek üretim hiç doğrulanmadı; güncel commit'te canlı Groq doğrulaması yok | mervecaloglu (H8-03) / Hafta 8 |
| EK-05 | Kontrollü kural tabanlı fallback | İST-05, İST-04 | ✔ Tamamlandı | E5 | K-11, K-31, K-04, K-05, K-33 | — | — / — |
| EK-06 | Test bazında canlı yürütme takibi ve tahmini kalan süre (ETA) | İST-07, İST-09, İST-12 | ✔ Tamamlandı | E4 | K-32, K-16, K-33, K-05 | — | — / — |
| EK-07 | Doğrulanmış, olası ve belirsiz güvenlik bulgularının ayrılması | İST-08, İST-16 | ✔ Tamamlandı | E4 | K-15, K-42, K-33, K-05 | — | — / — |
| EK-08 | Güvenlik bulgularına özel düzeltme önerileri | İST-08 | ◐ Kısmen tamamlandı | E4 | K-42, K-15, K-05 | Genel geri dönüş metni alan bulgular için özel öneri (ör. H7-03'te B404, security.W004) | reyyannerva (H9-05, öneri) / Hafta 9 |
| EK-09 | Kullanıcı tarafından seçilebilir PDF rapor bölümleri | İST-09 | ○ Başlanmadı | E2 | K-17, K-18, K-19 | Rapor üretim servisi; PDF motoru; bölüm seçimi arayüzü ve API'si; indirme; erişim denetimi; testler | reyyannerva (öneri: backend rapor/PDF servisi ve API) · mervecaloglu (öneri: bölüm seçimi arayüzü, indirme ve E2E) / Hafta 8–9 |
| EK-10 | Docker Compose üzerinden bütünleşik sistem kurulumu | İST-14 | ○ Başlanmadı | E0 | K-36 | Tüm Compose yapılandırması ve kurulum belgesi | reyyannerva (H8-01, H8-05) · mervecaloglu (H8-02, H8-06) / Hafta 8 |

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

**Durum:** ◐ Kısmen tamamlandı · **Kanıt:** E4 · **Üst ister:** İST-05, İST-11, İST-13, İST-14 · **İlgili issue:** #60

- **Kabul koşulları:** Groq birincil; LiteLLM katmanı; Gemini ve Ollama yapılandırması ve model seçimi; izin listesi; istenen/kullanılan sağlayıcı-model kaydı ve gösterimi; hata yönetimi
- **Mevcut uygulama:** LiteLLM ortak çağrı katmanı; üç sağlayıcı yapılandırması; izin listesi; istenen/kullanılan bilgisi API ve arayüzde
- **Eksik bileşenler:** Gemini ile gerçek üretim hiç doğrulanmadı; güncel commit'te canlı Groq doğrulaması yok
- **Bilinen sınırlılıklar:** Ollama qwen2.5-coder:1.5b küçük model: DIRECT_LLM 16/34 doğru

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Groq (birincil) canlı üretim | ✔ Tamamlandı | K-27 | Tarihsel (H6-06, 88cb0b7); güncel commit'te yinelenmedi |
| LiteLLM ortak çağrı katmanı | ✔ Tamamlandı | K-30 | — |
| Ollama canlı üretim | ✔ Tamamlandı | K-28, K-29 | Güncel CI (qwen2.5-coder:1.5b) |
| Gemini canlı üretim | ? Doğrulanamadı | K-30, K-04 | Yalnızca yapılandırma ve anahtarsız fallback senaryosu; yetkili anahtar yok |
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
- **Bilinen sınırlılıklar:** H7-03 v1.0'da ilerleme ölçümü başarısızdı (gözcü projesi: yürütme anlık görüntüsü 0, ETA yok, son durum FAILED; D01 nedeniyle); H7-05 sonrası aynı ölçümde 117 anlık görüntü ve pozitif ETA (K-05)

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

**Durum:** ○ Başlanmadı · **Kanıt:** E2 · **Üst ister:** İST-09 · **İlgili issue:** Öneri: yeni görev

- **Kabul koşulları:** Rapor üretimi; PDF üretimi; seçilebilir bölümler; seçilenin dahil, seçilmeyenin hariç tutulması; gerçek veri; dosya indirme; erişim denetimi
- **Mevcut uygulama:** Yalnızca Figma tasarımı, DEMO ekranında devre dışı PDF düğmesi ve Report veritabanı şeması
- **Eksik bileşenler:** Rapor üretim servisi; PDF motoru; bölüm seçimi arayüzü ve API'si; indirme; erişim denetimi; testler
- **Bilinen sınırlılıklar:** Mevcut H8–H10 issue'larında bu özelliği GELİŞTİREN bir görev yok; #65/#69/#70/#72/#73/#75 yalnızca test, doğrulama, belgeleme veya gösterim ister

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Rapor üretimi (gerçek analiz) | ○ Başlanmadı | K-17 | — |
| PDF üretimi | ○ Başlanmadı | K-18 | DEMO'da düğme devre dışı |
| Seçilebilir bölümler (dahil/hariç) | ○ Başlanmadı | K-18 | Yalnızca tasarım |
| İndirme ve erişim denetimi | ○ Başlanmadı | K-18 | DEMO JSON indirme örnek veridir |

### EK-10 — Docker Compose üzerinden bütünleşik sistem kurulumu

**Durum:** ○ Başlanmadı · **Kanıt:** E0 · **Üst ister:** İST-14 · **İlgili issue:** #58·#59·#62·#63

- **Kabul koşulları:** Compose yapılandırması; backend; frontend; PostgreSQL; Redis; Celery worker; ortam yapılandırması; bağımlılık sırası; migration; sağlık kontrolleri; kurulum belgesi; erişilebilir uygulama
- **Mevcut uygulama:** Depoda docker-compose dosyası yok; yalnızca sandbox Dockerfile'ı (sandbox, Compose kurulumunu kanıtlamaz)
- **Eksik bileşenler:** Tüm Compose yapılandırması ve kurulum belgesi
- **Bilinen sınırlılıklar:** Hafta 8 dağıtım görevlerinde planlı

| Alt kontrol | Durum | Kanıt | Not |
|---|---|---|---|
| Compose yapılandırması (backend, frontend, PostgreSQL, Redis, Celery) | ○ Başlanmadı | K-36 | — |
| Kurulum belgesi ve bütünleşik başlatma | ○ Başlanmadı | K-36 | — |


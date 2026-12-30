<!-- Bu dosya scripts/h7_04_matrix.py tarafından CSV'lerden üretilir; elle düzenlemeyin. -->

# H7-04 — 16 Ana İsterin Gerçekleşme Tablosu (Issue #55)

Kanonik veri: [ister-gerceklesme-matrisi.csv](ister-gerceklesme-matrisi.csv). Durum ve kanıt seviyesi tanımları: [README.md](README.md#3-yöntem). Kanıt kimlikleri (K-xx): [kanit-kaydi.csv](kanit-kaydi.csv). Eksiklik kimlikleri (G-xx): [eksiklik-listesi.md](eksiklik-listesi.md).

## 1. Dağılım (payda = 16)

| Durum | Sayı | Oran |
|---|---|---|
| Tamamlandı | 15 | %93,75 |
| Kısmen tamamlandı | 1 | %6,25 |
| Başlanmadı | 0 | %0,00 |
| Doğrulanamadı | 0 | %0,00 |

Kısmen tamamlanan isterler tamamlanmış sayılmaz; kesirli ağırlık kullanılmaz.

![Ana ister durum dağılımı](figures/ana-ister-durumu.svg)

## 2. Genel görünüm

| İster | Ad | Durum | Kanıt | Ek gereksinim | Ana kanıt | Kalan eksiklik | Öncelik | Hedef hafta |
|---|---|---|---|---|---|---|---|---|
| İST-01 | Proje Yükleme | ✔ Tamamlandı | E4 | — | K-01, K-02, K-04, K-49, K-53 | — | — | — |
| İST-02 | Kaynak Kod Analizi | ✔ Tamamlandı | E5 | — | K-03, K-04, K-05, K-06, K-33 | G-13 | — | — |
| İST-03 | Referans Gereksinimler | ✔ Tamamlandı | E5 | — | K-07, K-08, K-43, K-04, K-05 | — | — | — |
| İST-04 | Otomatik Test Üretimi | ◐ Kısmen tamamlandı | E5 | EK-01, EK-05 | K-02, K-04, K-05, K-09, K-10, K-11, K-45, K-50, K-53, K-59, K-61, K-62 | G-10, G-12, G-09 | Yüksek | Hafta 10 |
| İST-05 | Model Sağlayıcı Yönetimi | ✔ Tamamlandı | E4 | EK-04, EK-05 | K-27, K-28, K-29, K-30, K-31, K-37, K-44, K-50, K-54 | — | — | — |
| İST-06 | Test Doğrulama | ✔ Tamamlandı | E5 | — | K-12, K-04, K-05, K-09, K-45 | — | — | — |
| İST-07 | İzole Yürütme | ✔ Tamamlandı | E5 | EK-06 | K-13, K-14, K-16, K-32, K-04, K-05, K-47, K-52, K-53 | G-08 | — | — |
| İST-08 | Güvenlik Analizi | ✔ Tamamlandı | E5 | EK-07, EK-08 | K-15, K-16, K-42, K-04, K-05, K-33, K-53, K-60, K-63 | — | — | — |
| İST-09 | Raporlama | ✔ Tamamlandı | E4 | EK-09, EK-06 | K-16, K-49, K-53, K-55, K-02 | — | — | — |
| İST-10 | Sistem Güvenliği ve İzolasyon | ✔ Tamamlandı | E4 | EK-02, EK-03 | K-01, K-13, K-20, K-21, K-23, K-24, K-25, K-49, K-52 | G-08 | — | — |
| İST-11 | Veri Gizliliği | ✔ Tamamlandı | E3 | EK-04 | K-08, K-26, K-25, K-28, K-59, K-64 | — | — | — |
| İST-12 | Performans | ✔ Tamamlandı | E5 | EK-06 | K-13, K-29, K-31, K-32, K-38, K-58 | — | — | — |
| İST-13 | İzlenebilirlik | ✔ Tamamlandı | E4 | EK-04 | K-02, K-23, K-25, K-26, K-37, K-44, K-50, K-51, K-53, K-54, K-63 | — | — | — |
| İST-14 | Sürdürülebilirlik ve Taşınabilirlik | ✔ Tamamlandı | E4 | EK-10, EK-04 | K-30, K-35, K-24, K-48, K-49, K-52, K-53 | — | — | — |
| İST-15 | Test Edilebilirlik | ✔ Tamamlandı | E4 | — | K-39, K-38, K-33, K-04, K-43, K-46, K-51, K-53 | — | — | — |
| İST-16 | Kapsam ve Güvenilirlik | ✔ Tamamlandı | E5 | EK-01, EK-07 | K-06, K-03, K-15, K-04, K-05, K-33, K-34, K-47, K-55, K-60, K-61, K-62, K-63 | G-13 | — | — |

![İster × kanıt seviyesi](figures/ister-kanit-seviyesi.svg)

## 3. İster kartları

### İST-01 — Proje Yükleme

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E4 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Kullanıcı Django/DRF projesini arşiv dosyasıyla veya izin verilen yerel dizinden sisteme ekleyebilmelidir. Uygun olmayan proje yapıları kullanıcıya bildirilmelidir.

**Kabul koşulları (orijinal issue):**

- Geçerli bir Django/DRF projesi sisteme eklenebilir
- Geçersiz veya eksik proje yapısı açıklayıcı hata verir
- Yükleme sırasında hedef uygulama kodu çalıştırılmaz
- Yüklenen proje analiz modülüne aktarılabilir

**Durum gerekçesi:** Dört kabul koşulu arşiv kaynağı için gerçek API ve tarayıcı E2E ile doğrulandı: geçerli arşiv eklenir; açıklayıcı hata kodları; yüklemede kod çalıştırılmaz; proje AST analizine aktarılır (H7-03'te 6 proje ailesi). İster 'arşiv veya izinli dizin' der; izinli dizin kaynağı API'de sunulmaz, yalnızca yapılandırma ile açılan yönetici/test yoludur (varsayılan kapalı) — bu sınırlılık kabul koşulunu bozmaz.

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | — |
| Haftalık issue'lar | #35, #39, #41, #46, #52, #59, #63 |
| PR | #88, #93, #95, #102, #109, #126 |
| Doğrulama kanıtı | K-01, K-02, K-04, K-49, K-53 |
| H7-03 bulguları | INV-01…INV-11 geçersiz/eksik arşiv senaryoları başarılı |
| H7-05 düzeltmeleri | — |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | Ortak (haftalık görev atananları) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-10 |

### İST-02 — Kaynak Kod Analizi

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** URL, view, HTTP metodu, DRF izin sınıfları ve ayarlar Python AST ile incelenmelidir. Analiz sırasında hedef proje kodu çalıştırılmamalıdır.

**Kabul koşulları (orijinal issue):**

- Desteklenen URL, view, metot ve izin bilgileri yapılandırılmış olarak çıkarılır
- AST analizi hedef uygulama kodunu çalıştırmaz
- Desteklenmeyen yapılar yanlış sonuç üretmek yerine raporlanır
- Çıktılar test üretimi tarafından kullanılabilir

**Durum gerekçesi:** Gerçek AST motoru (H6-07) beş metodu ve izin yapılarını çıkarır, belirsizliği kodlarla raporlar ve kodu çalıştırmaz. H7-03 AST recall/precision kontrollü ölçümle doğrulandı; H7-05 sonrası randevu_api F1 0,933→1,0. Kalan küçük sınırlılık (DRF router kökü işlem listesinde görünür, desteklenmeyen olarak işaretli) kabul koşulunu bozmaz. Beş HTTP metodunun AST'de tespiti tamamlandı (EK-01'in keşif alt kontrolü); EK-01'in eksik kısmı yürütme tarafındadır (İST-04).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | — |
| Haftalık issue'lar | #22, #76, #49, #54, #56 |
| PR | #106, #112, #113 |
| Doğrulama kanıtı | K-03, K-04, K-05, K-06, K-33 |
| H7-03 bulguları | D04 (modelsiz uçlar desteklenmiyor), D05 (düz Django view kayıp); AST-A, AST-C |
| H7-05 düzeltmeleri | D04 ve D05 düzeltildi; AST-A başarılı |
| Kalan eksiklikler | G-13 |
| Öncelik / hedef hafta | — / — |
| Sorumlu | Ortak (haftalık görev atananları) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-01 |

### İST-03 — Referans Gereksinimler

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Beklenen HTTP yanıtları, kullanıcı rolleri, izin kuralları ve güvenlik yapılandırması beklentileri kaynak koddan ayrı bir JSON dosyasında tanımlanmalıdır.

**Kabul koşulları (orijinal issue):**

- Referans gereksinimler kaynak koddan bağımsız tutulur
- JSON dosyası tanımlı şemaya göre doğrulanır
- Test üretim modülü referans kuralları okuyabilir
- Nihai değerlendirme etiketleri modele aktarılmaz

**Durum gerekçesi:** Referans JSON şeması API'de doğrulanır, proje başına bağımsız saklanır ve üretim yalnızca bu kurallardan beklenen sonucu alır. İstemde cevap anahtarı yoktur; mühürlü küme hash ile korunur.

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | — |
| Haftalık issue'lar | #22, #29, #36, #46, #50 |
| PR | #78, #89, #102, #107 |
| Doğrulama kanıtı | K-07, K-08, K-43, K-04, K-05 |
| H7-03 bulguları | Referans eşleşmesi/geçersiz referans senaryoları başarılı |
| H7-05 düzeltmeleri | D07: boş planda gerçek hata kodu |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | Ortak (haftalık görev atananları) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-02 |

### İST-04 — Otomatik Test Üretimi

**Durum:** ◐ Kısmen tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** HTTP yanıtlarını, kullanıcı girişini, yetkilendirmeyi ve girdi doğrulama davranışlarını sınamak üzere otomatik Pytest testleri üretilmelidir.

**Kabul koşulları (orijinal issue):**

- Desteklenen senaryolar için Pytest kodu üretilir
- Beklenen güvenlik davranışı bağımsız referanslardan alınır
- Üretilen test dosyaları kaydedilip doğrulama aşamasına aktarılır
- Üç yaklaşım karşılaştırmalı deneylerde kullanılabilir

**Durum gerekçesi:** Kural tabanlı, doğrudan LLM ve hibrit yöntem MVP'de çalışır ve kaydedilir; beklenen sonuç referanstan alınır; üç yöntem H5-05 ve H7-03/H7-05'te eşleştirilmiş olarak karşılaştırıldı. Kullanıcı referansındaki istek gövdesiyle gövdeli başarılı POST/PUT/PATCH senaryoları ürün yolunda üretilip gerçek sandbox'ta yürütülür (G-14 kapandı, K-62). Eksik: nihai bağımsız değerlendirme (G-09, H10-02 / #71); modelsiz nesne uçlarında sahiplik çıkarımı (G-10); hibritte yürütme sonrası ERROR ikamesi (G-12).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-01, EK-05 |
| Haftalık issue'lar | #30, #31, #42, #43, #45, #52, #56, #60, #63, #67, #69, #72 |
| PR | #80, #83, #96, #97, #101, #109, #113, #127, #134, #142 |
| Doğrulama kanıtı | K-02, K-04, K-05, K-09, K-10, K-11, K-45, K-50, K-53, K-59, K-61, K-62 |
| H7-03 bulguları | D01 (fonksiyon view projesinde üretim yok); yöntem karşılaştırması RB 32 / LLM 16 / HYBRID 16 (34) |
| H7-05 düzeltmeleri | D01, D04, D08, R1-a; RB 34 / LLM 16 / HYBRID 27 |
| Kalan eksiklikler | G-10, G-12, G-09 |
| Öncelik / hedef hafta | Yüksek / Hafta 10 |
| Sorumlu | mervecaloglu (H10-02, G-09) |
| İlgili gelecek issue | #71 |
| Bağımlılıklar | İST-02, İST-03, İST-05 |

### İST-05 — Model Sağlayıcı Yönetimi

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E4 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Sistem birincil dil modeliyle çalışmalı; olanak bulunursa alternatif modeller denenebilmelidir. API erişimi veya kota sorunu yaşanırsa temel testler kural tabanlı üretilebilmelidir.

**Kabul koşulları (orijinal issue):**

- Birincil model üzerinden test üretim isteği gönderilebilir
- Sağlayıcı hatası sistemin kontrolsüz çökmesine neden olmaz
- Temel testler için kural tabanlı fallback çalışır
- Model ve çağrı ayarları tekrarlanabilirlik amacıyla kaydedilebilir

**Durum gerekçesi:** H8-03'te güncel commit'te (e865653) birincil Groq ve alternatif Gemini/Ollama ile gerçek üretim iki tam koşuda doğrulandı; gerçek sağlayıcı hataları (geçersiz anahtar, olmayan model, gerçek kota) sistemi çökertmedi; fallback açık/kapalı davranışı gerçek hatalarla doğrulandı. Model ve çağrı ayarları (istem sürümü, temperature, max_tokens) çalışma kaydında saklanır ve H8-06'dan itibaren API'de sunulur (G-04, G-05 kapandı).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-04, EK-05 |
| Haftalık issue'lar | #31, #45, #46, #52, #56, #60, #63 |
| PR | #83, #101, #102, #111, #113, #127 |
| Doğrulama kanıtı | K-27, K-28, K-29, K-30, K-31, K-37, K-44, K-50, K-54 |
| H7-03 bulguları | Gemini/Groq yalnızca anahtarsız fallback senaryolarında (LLM-xx) ölçüldü |
| H7-05 düzeltmeleri | D08 hibrit politika |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | mervecaloglu (H8-03, H8-06) |
| İlgili gelecek issue | — |
| Bağımlılıklar | Yetkili ücretsiz Gemini/Groq anahtarı (kullanıcı sağlar) |

### İST-06 — Test Doğrulama

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Üretilen testler çalıştırılmadan önce kod yapısı, sözdizimi ve bağımsız referans gereksinimlere uygunluk açısından kontrol edilmelidir. Teknik hata için en fazla bir düzeltme denemesi yapılmalıdır.

**Kabul koşulları (orijinal issue):**

- Geçersiz test kodu yürütmeden önce belirlenir
- Referansla çelişen beklentiler işaretlenir
- Teknik düzeltme sayısı en fazla birdir
- Hedef uygulama ve referans kurallar düzeltme sırasında değiştirilmez

**Durum gerekçesi:** H6-04 doğrulayıcısı sözdizimi, yapı ve referans uyumunu yürütmeden önce denetler; en fazla bir düzeltme yapılır ve özgün aday saklanır. H7-03/H7-05'te geçersiz ve doğrulanamayan kodun yürütmeye ulaşmadığı gözlendi (D08 ile hibritte ikame).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | — |
| Haftalık issue'lar | #48, #49, #54, #56 |
| PR | #100, #105, #112, #113 |
| Doğrulama kanıtı | K-12, K-04, K-05, K-09, K-45 |
| H7-03 bulguları | D08: UNVERIFIABLE LLM testi ne yürütüldü ne değiştirildi |
| H7-05 düzeltmeleri | D08 düzeltildi (hibritte 11 ikame) |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | Ortak (haftalık görev atananları) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-04 |

### İST-07 — İzole Yürütme

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Üretilen Pytest testleri Docker içinde, süre, kaynak kullanımı, ağ ve yetki sınırları uygulanarak çalıştırılmalı; sonuçlar kaydedilmelidir.

**Kabul koşulları (orijinal issue):**

- Testler ana uygulama sürecinden ayrı yürütülür
- Tanımlanan kaynak ve süre sınırları uygulanır
- Pass, fail, timeout ve altyapı hataları ayrıştırılır
- Sonuçlar raporlama için saklanır

**Durum gerekçesi:** Gerçek Docker sandbox: ağsız, root olmayan, salt okunur; CPU/bellek/PID/süre sınırları; PASS/FAIL/ERROR/TIMEOUT/OOM ayrımı; sonuçlar test bazında kaydedilir. Her PR'da gerçek Docker CI çalışır. Mimari sınırlılık: sonuç protokolü süreç içi (#114) — kabul koşullarını bozmaz, güvenilmeyen akış işaretlenir.

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-06 |
| Haftalık issue'lar | #19, #53, #54, #56, #62, #63 |
| PR | #110, #112, #113, #129 |
| Doğrulama kanıtı | K-13, K-14, K-16, K-32, K-04, K-05, K-47, K-52, K-53 |
| H7-03 bulguları | D03 (HTTPS yönlendirme → sahte FAIL), D06 (köken); v1.2 9/9 |
| H7-05 düzeltmeleri | D03, D06, çıkış kodu ↔ sonuç tutarlılığı |
| Kalan eksiklikler | G-08 |
| Öncelik / hedef hafta | — / — |
| Sorumlu | Ortak (haftalık görev atananları) |
| İlgili gelecek issue | #114 |
| Bağımlılıklar | İST-06, İST-10 |

### İST-08 — Güvenlik Analizi

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Bandit, Django dağıtım kontrolleri ve kullanıcı rollerine göre erişim testleri kullanılarak güvenlik sorunları araştırılmalıdır.

**Kabul koşulları (orijinal issue):**

- Bandit ve Django kontrol çıktıları alınır
- Rol/izin temelli güvenlik senaryoları yürütülebilir
- Her statik uyarı otomatik kesin güvenlik açığı sayılmaz
- Bulgular kanıt ve sınıflandırmalarıyla kaydedilir

**Durum gerekçesi:** Bandit, Django checklist ve sandbox içi check --deploy çalışır; rol testleri davranışsal bulgu üretir; statik uyarılar POSSIBLE/UNCERTAIN kalır; bulgular kanıt ve OWASP API 2023 ile kaydedilir; H7-05 sonrası etiketli alt kümede TP=8 FP=0 FN=0. H9-05'te uygulama güvenliği, sandbox izolasyonu ve hedef proje analizi üç ayrı katmanda doğrulandı; bağlı EK-08 tamamlandı (G-17 kapandı). G-11 (BOLA/BFLA ayrımı) kabul koşulunu bozmayan, ekip kararı bekleyen düşük öncelikli sınırlılıktır. H10-03'te yetkisiz erişim bulgusunun BOLA/BFLA türü referansın rol tablosuna dayandırıldı (G-11 kapandı, K-63).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-07, EK-08 |
| Haftalık issue'lar | #19, #53, #54, #56, #63, #68, #72 |
| PR | #110, #112, #113, #135, #142 |
| Doğrulama kanıtı | K-15, K-16, K-42, K-04, K-05, K-33, K-53, K-60, K-63 |
| H7-03 bulguları | D02: proje referansından davranışsal bulgu yok; güvenlik P=1,00 R=0,50 F1=0,667 |
| H7-05 düzeltmeleri | D02 ve R1-a (sahte VERIFIED önlendi); P=R=F1=1,00 |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | reyyannerva (H9-05) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-07, İST-03 |

### İST-09 — Raporlama

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E4 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Kullanıcı test sonuçlarını, güvenlik bulgularını ve başarı ölçümlerini görebilmeli; raporları PDF veya JSON olarak indirebilmelidir.

**Kabul koşulları (orijinal issue):**

- Test sonuçları ve güvenlik bulguları arayüzde görüntülenir
- Mevcut metrikler doğru hesaplamalarla gösterilir
- PDF veya JSON rapor indirme desteklenir
- Raporlar ilgili analiz çalışmasıyla eşleştirilir

**Durum gerekçesi:** Test sonuçları, canlı ilerleme/ETA ve güvenlik bulguları gerçek veriyle arayüzde (H8-02, H8-06). Seçilebilir bölümlü PDF/JSON rapor gerçek analizle eşleşir, indirilir ve sahiplik denetimlidir (PR #121; H8-02 FE-10). Raporda ürün metrikleri (ilk geçiş çalıştırılabilirliği, uç nokta kapsamı) doğru paydalarla hesaplanır; P/R/F1 ürün analizinde altın etiket olmadığından gösterilmez ve bu açıkça belirtilir (G-01, G-02 kapandı).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-09, EK-06 |
| Haftalık issue'lar | #25, #40, #41, #52, #53, #59, #63 |
| PR | #94, #95, #109, #110, #121, #126 |
| Doğrulama kanıtı | K-16, K-49, K-53, K-55, K-02 |
| H7-03 bulguları | — |
| H7-05 düzeltmeleri | İlerleme/özet anlık görüntü senkronu |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | mervecaloglu (PR #121, H8-02, H8-06) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-07, İST-08, İST-13 |

### İST-10 — Sistem Güvenliği ve İzolasyon

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E4 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Sistem erişimi kullanıcı yetkilerine göre düzenlenmeli, API anahtarları .env dosyasında tutulmalı ve hedef projelerin testleri ayrı bir ortamda yürütülmelidir.

**Kabul koşulları (orijinal issue):**

- Yetkisiz erişimlere karşı temel kontroller uygulanır
- API anahtarları repoya eklenmez
- Örnek ortam yapılandırması paylaşılır
- Test yürütme ortamı ana uygulamadan ayrıdır

**Durum gerekçesi:** JWT kimlik doğrulama, sahiplik (404), hesap kilidi ve SMTP sıfırlama gerçek E2E ile doğrulandı; .env.example mevcut; CI sır taraması temiz; testler ayrı Docker sandbox'ında. H7-05 JWT yarışı ve yabancı filtre 404 düzeltmeleri eklendi.

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-02, EK-03 |
| Haftalık issue'lar | #34, #38, #41, #46, #53, #56, #59, #62, #63 |
| PR | #87, #92, #95, #102, #110, #113, #126, #129 |
| Doğrulama kanıtı | K-01, K-13, K-20, K-21, K-23, K-24, K-25, K-49, K-52 |
| H7-03 bulguları | OWN-01 (yabancı filtre 200 + boş liste) |
| H7-05 düzeltmeleri | JWT refresh yarışı; OWN-01 → 404 |
| Kalan eksiklikler | G-08 |
| Öncelik / hedef hafta | — / — |
| Sorumlu | Ortak (haftalık görev atananları) |
| İlgili gelecek issue | #114 |
| Bağımlılıklar | İST-07 |

### İST-11 — Veri Gizliliği

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E3 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Test üretimi için gerekli olmayan kaynak kod bilgileri modele gönderilmemelidir. Yeterli donanım bulunursa yerel model kullanımı da değerlendirilebilmelidir.

**Kabul koşulları (orijinal issue):**

- Prompt yalnızca test üretimi için gerekli bağlamı içerir
- Gizli anahtarlar modele gönderilmez
- Veri paylaşım politikası belgelenmiştir
- Yerel model seçeneği zorunlu MVP bağımlılığı değildir

**Durum gerekçesi:** İstem yalnızca yapılandırılmış uç özeti ve referans beklentisinden kurulur; hedef kaynak kodu ve cevap anahtarı gönderilmez; sentetik gizli değerler özet/metaveri/loglarda yok; yerel Ollama isteğe bağlıdır. H9-04'te hedef kaynağa eklenen kanarya ve talimatların beş istem sürümünde de isteme girmediği doğrudan test edildi (K-59). Bütünleşik veri paylaşım politikası belgelendi (docs/architecture/veri-paylasim-politikasi.md; G-07 kapandı, K-64).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-04 |
| Haftalık issue'lar | #31, #45, #50, #76, #67, #72 |
| PR | #83, #101, #107, #106, #134, #142 |
| Doğrulama kanıtı | K-08, K-26, K-25, K-28, K-59, K-64 |
| H7-03 bulguları | — |
| H7-05 düzeltmeleri | — |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | reyyannerva (H10-03) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-05 |

### İST-12 — Performans

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Test çalışma süresi, bellek kullanımı ve token tüketimi sınırlandırılmalı; kota aşımı ve zaman aşımı hataları ele alınmalıdır.

**Kabul koşulları (orijinal issue):**

- Yürütme limitleri yapılandırılabilir
- Token ve süre ölçümleri raporlanabilir
- Kota ve zaman aşımı durumları kontrollü ele alınır
- Kaynak tüketimi deneylerde karşılaştırılabilir

**Durum gerekçesi:** Sandbox süre/bellek/CPU/PID limitleri ortamdan yapılandırılabilir; LlmCall token ve gecikme kaydeder; kota/zaman aşımı kontrollü hata koduyla ele alınır. H9-03 kontrollü stres testinde 9 servisin CPU/bellek tüketimi, kuyruk bekleme ve hat aşama süreleri ölçüldü, kural tabanlı/LLM/hibrit üretim süreleri aynı koşullarda karşılaştırıldı; betik ve ham veri tekrarlanabilir (G-06 kapandı). CPU'da Ollama ile eşzamanlı gerçek LLM analizinin 540 sn sınırını aşması ölçülmüş kapasite sınırıdır ve kontrollü TASK_TIMEOUT ile ele alınır (Hafta 10 ekip kararı).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-06 |
| Haftalık issue'lar | #45, #46, #53, #54, #66 |
| PR | #101, #102, #110, #112, #133, #136 |
| Doğrulama kanıtı | K-13, K-29, K-31, K-32, K-38, K-58 |
| H7-03 bulguları | GZC-06 TIMEOUT, BLK-01 OOM başarılı |
| H7-05 düzeltmeleri | — |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | reyyannerva (H9-03) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-07, İST-13 |

### İST-13 — İzlenebilirlik

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E4 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Analizlerin, model çağrılarının, test sonuçlarının ve hataların kayıtları tutulmalı; önceki işlemler bu kayıtlar üzerinden incelenebilmelidir.

**Kabul koşulları (orijinal issue):**

- Analiz ve test geçmişi kaybolmadan saklanır
- Kayıtlar ilgili proje ve çalışmayla ilişkilidir
- Model/istem/sürüm bilgileri tekrar deney için erişilebilir
- Gizli bilgiler loglara açık biçimde yazılmaz

**Durum gerekçesi:** Analiz, model çağrısı, yürütme ve bulgu kayıtları proje/çalışmaya bağlı ve yeniden başlatmada korunur (H8-01). H8-04 JSON loglarında request_id/task_id/analysis_run_id eşleşir, sırlar maskelenir. Model, istem sürümü, çağrı ayarları, yöntem protokolü ve güvenlik politikası sürümü çalışma kaydında ve API'de (G-05 kapandı). Uygulama commit'inin kayda yazılmaması kabul koşulunu bozmayan sınırlılık olarak G-18'de. H10-03'te uygulama sürümü ve commit'i analiz kaydına yazılır ve API'de sunulur (G-18 kapandı, K-63).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-04 |
| Haftalık issue'lar | #33, #47, #46, #52, #56, #61, #63, #72 |
| PR | #85, #104, #102, #109, #113, #128, #142 |
| Doğrulama kanıtı | K-02, K-23, K-25, K-26, K-37, K-44, K-50, K-51, K-53, K-54, K-63 |
| H7-03 bulguları | — |
| H7-05 düzeltmeleri | D08 hybrid_replaced izi; D09 filtre |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | mervecaloglu (H8-04, H8-06) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-05 |

### İST-14 — Sürdürülebilirlik ve Taşınabilirlik

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E4 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Sistem modüler geliştirilmeli, model sağlayıcısı gerektiğinde değiştirilebilmeli; Docker kurulumu ve API kullanımı belgelenmelidir.

**Kabul koşulları (orijinal issue):**

- Modüller açık arayüzlerle ayrılmıştır
- Model sağlayıcısı değişimi çekirdek mimariyi yeniden yazmayı gerektirmez
- Docker ile kurulum belgelenmiştir
- API kullanım örnekleri mevcuttur

**Durum gerekçesi:** Modüler yapı ve LiteLLM sağlayıcı soyutlaması (sağlayıcı değişimi yapılandırma ile; H8-03'te üç sağlayıcı). Docker Compose ile bütünleşik kurulum README'de belgelendi ve temiz bir klonda belgelenen adımlarla doğrulandı; CI'da aynı kurulum compose işiyle sınanır (H8-06). OpenAPI + Postman örnekleri mevcut (G-03 kapandı).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-10, EK-04 |
| Haftalık issue'lar | #18, #37, #45, #53, #58, #59, #62, #63 |
| PR | #91, #101, #110, #119, #126, #129 |
| Doğrulama kanıtı | K-30, K-35, K-24, K-48, K-49, K-52, K-53 |
| H7-03 bulguları | — |
| H7-05 düzeltmeleri | — |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | reyyannerva (H8-01) · mervecaloglu (H8-02…H8-06) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-10 |

### İST-15 — Test Edilebilirlik

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E4 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Temel modüller için birim ve entegrasyon testleri yazılmalı, deneylerin tekrarında kullanılacak bilgiler saklanmalıdır.

**Kabul koşulları (orijinal issue):**

- Temel modüller için otomatik testler mevcuttur
- Kritik modüller arası bağlantılar test edilmiştir
- Deney yapılandırmaları kayıtlıdır
- Test komutları ve tekrar adımları belgelenmiştir

**Durum gerekçesi:** 04b235f'de backend 1075 test, frontend 40 test dosyası ve agent testleri; gerçek PostgreSQL/Redis/Celery/Docker/tarayıcı entegrasyon E2E'leri her PR'da; deney manifestleri ve dondurulmuş kümeler sürümlü; tekrar komutları belgelerde. Not: kapsam maddesi 'model/istem sürümlerini saklamak' MVP çalışmalarında eksik (G-05, İST-13); deney betikleri bu bilgileri kendi raporlarında tutar. Dört kabul koşulu karşılandığı için durum korunur.

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | — |
| Haftalık issue'lar | #32, #50, #53, #54, #56, #61, #63 |
| PR | #84, #107, #110, #112, #113, #128 |
| Doğrulama kanıtı | K-39, K-38, K-33, K-04, K-43, K-46, K-51, K-53 |
| H7-03 bulguları | Değerlendirme düzeneği hataları düzeltildi (H7-03) |
| H7-05 düzeltmeleri | H6 betikleri CI'da |
| Kalan eksiklikler | — |
| Öncelik / hedef hafta | — / — |
| Sorumlu | Ortak (haftalık görev atananları) |
| İlgili gelecek issue | #64·#65 |
| Bağımlılıklar | — |

### İST-16 — Kapsam ve Güvenilirlik

**Durum:** ✔ Tamamlandı · **Kanıt seviyesi:** E5 · **Kanıt güncelliği:** Güncel

**Açıklama (orijinal issue):** Sistemin desteklediği Django/DRF yapıları, HTTP metotları ve güvenlik analizinin sınırları açıkça tanımlanmalıdır. Kaynak koddan kesin olarak doğrulanamayan endpoint, yetkilendirme ve güvenlik bulguları, doğrulanmış bulgulardan ayrı sınıflandırılmalı; sistem desteklemediği yapılarda kesin sonuç iddiasında bulunmamalıdır.

**Kabul koşulları (orijinal issue):**

- Desteklenen Django/DRF view türleri, HTTP metotları ve temel izin yapıları açıkça belgelenmiştir.
- GET, POST, PUT, PATCH ve DELETE metotları destek kapsamına alınmış; otomatik olarak çözümlenemeyen eşlemeler için sınırlılıklar belirtilmiştir.
- Dinamik veya desteklenmeyen yapılarda sistem kesin endpoint, yetki ya da güvenlik sonucu iddiasında bulunmamaktadır.
- Doğrulanmış ve belirsiz güvenlik bulguları ayrı sınıflandırılmakta; belirsizliğin nedeni raporlanmaktadır.
- Test yürütme sonuçları ile güvenlik bulgularının doğrulanma durumları birbirinden ayrılmıştır.
- Deneysel değerlendirmede yanlış pozitifler ve analiz sınırlılıkları ele alınmakta; raporlarda kapsam ve güvenilirlik bilgileri sunulmaktadır.

**Durum gerekçesi:** Destek kapsamı ve sınırlılıklar H6-07 belgesinde; beş metot AST'de desteklenir; çözülemeyen yapılar belirsizlik koduyla raporlanır; VERIFIED/POSSIBLE/UNCERTAIN ayrımı ve gerekçe; yürütme sonucu ile bulgu ayrı; H7-05'te modelsiz uçta aktör tahmini kaldırıldı (R1-a). Deney raporları FP ve sınırlılıkları içerir. Ürün raporu kapsam, sınırlılık ve bulgu güvenilirliği bilgisini sunar (PR #121; G-16 kapandı). Beş metot destek kapsamı tam: gövdeli başarılı POST/PUT/PATCH senaryoları ürün yolunda üretilip gerçek sandbox'ta yürütülür (G-19 kapandı, K-62); BOLA/BFLA türü referans rol tablosundan (G-11 kapandı, K-63). Kalan sınırlılık: DefaultRouter kökü desteklenmeyen olarak işaretli ama işlem sayımında görünür (G-13, İST-02, düşük).

| Alan | Değer |
|---|---|
| İlgili ek gereksinimler | EK-01, EK-07 |
| Haftalık issue'lar | #76, #53, #54, #56, #68, #69, #72 |
| PR | #106, #110, #112, #113, #142 |
| Doğrulama kanıtı | K-06, K-03, K-15, K-04, K-05, K-33, K-34, K-47, K-55, K-60, K-61, K-62, K-63 |
| H7-03 bulguları | INV-15 beklenti sınırlılığı; AST-C router kökü; BOLA/BFLA ayrımı |
| H7-05 düzeltmeleri | R1-a; D04/D05 belirsizlik kodları |
| Kalan eksiklikler | G-13 |
| Öncelik / hedef hafta | — / — |
| Sorumlu | reyyannerva (H10-03) |
| İlgili gelecek issue | — |
| Bağımlılıklar | İST-02, İST-08, İST-09 |


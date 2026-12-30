# H7-04 — 16 İsterin Gerçekleşme Durumu ve Kanıt Tablosu (Issue #55)

## 1. Özet

| | |
|---|---|
| Amaç | İST-01–İST-16 ve 10 zorunlu ek özelliğin MVP'deki **gerçek** durumunu kanıta dayalı belirlemek |
| Güncel durum | **Hafta 10 güncellemesi (H10-03 / #72)**: `main` @ `1df7545` + #142; ayrıntı §11'de (Hafta 9 §10, Hafta 8 §9) |
| İlk değerlendirme tabanı | `main` @ `04b235f` (H7-05 birleştirmesi; main CI başarılı, [çalıştırma 47311336206](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47311336206)) |
| Ana isterler (payda 16) | Güncel: **15 tamamlandı (%93,75)** · **1 kısmen tamamlandı (%6,25)** · 0 başlanmadı · 0 doğrulanamadı — Hafta 9'da 13 / 3; Hafta 8'de 11 / 5; H7-04 tabanında 7 (%43,75) / 9 (%56,25) |
| Ek özellik grupları (payda 10, ayrı) | Güncel: 10 tamamlandı (%100,00) · 0 kısmen · 0 başlanmadı · 0 doğrulanamadı — Hafta 9'da 9 / 1; Hafta 8'de 8 / 2; H7-04 tabanında 5 / 3 / 2 |
| Bilimsel hedefler | F1 ≥ 0,80 ve ilk geçiş ≥ %70: MVP öncesi H3-06 baseline'ında (F1 0,80, ilk geçiş %100) ve geliştirme deneylerinde ulaşıldı; **nihai bağımsız değerlendirme yapılmadı** (H9-06'da geliştirmede kullanılmamış küme bulunmadığından engellendi, §10; H10-02 / #71) |
| Ekip incelemesi | H7-04 tabanı için **tamamlandı** — mervecaloglu, 2026-12-04 ([PR #115 incelemesi](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/115#pullrequestreview-6193315560)); kararlar: [ekip-kontrolu.md](ekip-kontrolu.md) |

Eksik bir isterin doğru belgelenmesi bu denetimin başarısızlığı değildir. H7-04 gerçekleşme durumunu ölçer;
gelecek haftaların işlevlerinin şimdiden tamamlanmış olmasını gerektirmez.

| Belge | İçerik |
|---|---|
| [ister-gerceklesme-tablosu.md](ister-gerceklesme-tablosu.md) · [CSV](ister-gerceklesme-matrisi.csv) | 16 ister: genel görünüm ve ayrıntılı kartlar |
| [ek-gereksinimler.md](ek-gereksinimler.md) · [CSV](ek-gereksinimler.csv) · [alt kontroller](ek-alt-kontroller.csv) | EK-01…EK-10 |
| [kanit-kaydi.csv](kanit-kaydi.csv) | 64 kanıt kaydı (K-01…K-47 H7-04; K-48…K-55 Hafta 8; K-56…K-61 Hafta 9; K-62…K-64 Hafta 10) |
| [metrik-hedefleri.md](metrik-hedefleri.md) | F1, ilk geçiş çalıştırılabilirliği ve mutasyon skoru |
| [eksiklik-listesi.md](eksiklik-listesi.md) · [CSV](eksiklik-listesi.csv) | G-01…G-19: 6 açık, 13 kapanan (kapanış kanıtıyla tarihçede) |
| [hafta-8-10-tamamlama-plani.md](hafta-8-10-tamamlama-plani.md) | Görev eşlemesi ve iş yükü |
| [ekip-kontrolu.md](ekip-kontrolu.md) · [ekip-incelemesi.json](ekip-incelemesi.json) | İnceleme paketi ve durumu |
| [izlenebilirlik.md](izlenebilirlik.md) | 15 görev ve 11 kabul kriteri |
| [devir-notlari.md](devir-notlari.md) | H7-06 devri ve denetim birikimi |
| [figures/](figures/) · [scripts/h7_04_matrix.py](scripts/h7_04_matrix.py) | CSV'den üretilen grafikler ve doğrulama |

## 2. İster kaynakları

| Kaynak | Durum |
|---|---|
| İST-01…İST-16 GitHub issue'ları (#1–#16) | **Yetkili kaynak.** Başlık, açıklama ve kabul kriterleri aynen alındı. |
| Proje öneri formu | **Depoda ve erişilebilir kaynaklarda bulunamadı.** Öneri formuna özgü ek koşullar doğrulanamadı; issue'lar yetkili kaynak kabul edildi. |
| Zorunlu ek özellikler | Issue #55 gövdesindeki 10 madde (EK-01…EK-10 kimlikleri bu denetimde verildi; resmî kimlik yoktu). |
| Başarı hedefleri | Kök `README.md` "Deneysel Değerlendirme" tablosu. |

**Kaynak tutarsızlıkları (sessizce uzlaştırılmadı):**

1. Önceki entegrasyon belgelerinde (H7-02 ve H7-05 `izlenebilirlik.md`) bazı İST kimlikleri orijinal
   başlıklardan farklı anlamlarla kullanılmış (ör. İST-12 "Celery", İST-13 "Ekranlar", İST-15 "Değerlendirme").
   Bu matris issue #1–#16 başlıklarını kanonik kabul eder; eski belgeler tarihsel kayıttır (G-15).
2. README temel hedef uygulama olarak OWASP PyGoat'ı anar; değerlendirmelerde kontrollü fixture projeleri
   kullanıldı (D-05).
3. README üçüncü bir hedef (mutasyon skoru ≥ %50) tanımlar; ölçülmedi (D-04).
4. İST-02 kapsam maddesi "GET/POST metotlarını" der; İST-16 ve EK-01 beş metodu zorunlu kılar. Daha geniş
   (sonraki) koşul esas alındı.
5. İST issue'larında "İlgili haftalık görevler: Daha sonra bağlanacak" yazar; bağlantılar bu matrisle kuruldu.

## 3. Yöntem

### Durum karar kuralları

Bir isterin **zorunlu koşulları** = issue'daki kabul kriterleri + o istere bağlanan zorunlu ek özellikler.
Kapsam maddeleri kanıt ve sınırlılık değerlendirmesinde kullanılır.

| Durum | Kural |
|---|---|
| TAMAMLANDI | Tüm zorunlu koşullar uygulanmış, gerekli entegrasyon çalışıyor, uygun doğrulama kanıtı var; tamamlanmamış zorunlu alt gereksinim yok. Kabul koşulunu bozmayan sınırlılıklar eksiklik listesine yazılır. |
| KISMEN TAMAMLANDI | Anlamlı kısım uygulanmış; en az bir zorunlu koşul veya bağlı ek özellik eksik ya da doğrulanmamış. Eksik olduğu kanıtla belli olan koşul "doğrulanamadı" değil "kısmen" sayılır. |
| BAŞLANMADI | Gerekli işlevin esaslı uygulaması yok; yalnızca plan, tasarım, şema veya yer tutucu var. |
| DOĞRULANAMADI | Uygulama olabilir ama mevcut kanıt gereken davranışı göstermiyor ya da bir dış bağımlılık doğrulamayı engelliyor. |

### Kanıt seviyeleri (durumdan ayrı, ek bilgi)

| Seviye | Anlam |
|---|---|
| E0 | Uygulama kanıtı yok |
| E1 | Tasarım veya plan kanıtı |
| E2 | Mock, prototip veya yalnızca demo |
| E3 | Kaynak uygulaması ve kontrollü otomatik doğrulama |
| E4 | Gerçek bütünleşik ortamda doğrulama (gerçek API, PostgreSQL, Redis/Celery, Docker, tarayıcı veya gerçek sağlayıcı) |
| E5 | E4 + tekrarlanabilir bağımsız/kontrollü değerlendirme kanıtı (ör. dondurulmuş H7-03 kümesi) |

Kanıt seviyesi, isterin kabul koşulunun gerektirdiği türle birlikte okunur: bir tasarım çıktısı E1 ile
tamamlanabilir; gerçek Docker yürütmesi diyagram veya mock ile tamamlanamaz.

### Oranlar

Ana ister oranı = durum sayısı / **16** × 100. Kısmen tamamlanan ister tamamlanmış sayılmaz; kesirli ağırlık
kullanılmaz. Ek gruplar (payda 10) ve 25 alt kontrol ayrı raporlanır. Kapanmış issue oranı ve deney başarı
oranı gerçekleşme oranı yerine kullanılmaz.

## 4. Sonuç (H7-04 tabanı, `04b235f`; güncel durum §10)

| İster | Durum | Kanıt | Kalan eksiklik |
|---|---|---|---|
| İST-01 Proje Yükleme | Tamamlandı | E4 | İzinli dizin kaynağı API'de yok (sınırlılık) |
| İST-02 Kaynak Kod Analizi | Tamamlandı | E5 | G-13 (düşük) |
| İST-03 Referans Gereksinimler | Tamamlandı | E5 | — |
| İST-04 Otomatik Test Üretimi | **Kısmen** | E5 | Kullanıcı projelerinde gövdeli girdi doğrulama senaryoları yok (G-14); G-10, G-12 |
| İST-05 Model Sağlayıcı Yönetimi | Kısmen | E4 | Gemini canlı yok; çağrı ayarları kaydedilmiyor (G-04, G-05) |
| İST-06 Test Doğrulama | Tamamlandı | E5 | — |
| İST-07 İzole Yürütme | Tamamlandı | E5 | G-08 (#114, mimari) |
| İST-08 Güvenlik Analizi | **Kısmen** | E5 | Bağlı EK-08: katalog dışı bulgulara genel öneri (G-17); G-11 |
| İST-09 Raporlama | Kısmen | E4 | Rapor/PDF/JSON indirme ve metrik gösterimi yok (G-01, G-02) |
| İST-10 Sistem Güvenliği ve İzolasyon | Tamamlandı | E4 | — |
| İST-11 Veri Gizliliği | Kısmen | E3 | Bütünleşik veri paylaşım politikası yok (G-07) |
| İST-12 Performans | Kısmen | E4 | Kaynak tüketimi ölçümü/karşılaştırması yok (G-06) |
| İST-13 İzlenebilirlik | Kısmen | E4 | İstem sürümü ve çağrı ayarları saklanmıyor (G-05) |
| İST-14 Sürdürülebilirlik ve Taşınabilirlik | Kısmen | E3 | Docker Compose kurulumu yok (G-03) |
| İST-15 Test Edilebilirlik | Tamamlandı | E4 | — |
| İST-16 Kapsam ve Güvenilirlik | **Kısmen** | E5 | Ürün raporunda kapsam/güvenilirlik bilgisi yok (G-16, G-01'e bağlı) |

## 5. Çapraz bileşen denetimi (özet)

- **AST:** hedef kod çalıştırılmaz; beş metot; belirsizlik kodları; H7-05 D04/D05 ile modelsiz ve düz Django
  view'ları kapsandı. H7-03 AST: randevu_api F1 0,933 → 1,0; destek_api 0,941 (router kökü, G-13).
- **Referans JSON:** şema doğrulaması; proje bazında bağımsız; istemde cevap anahtarı yok; mühürlü küme hash ile korunur.
- **Üç yöntem:** yöntem atfı ve istenen/kullanılan model kaydı; hibrit D08 ile ikame eder.
- **Sınırlı düzeltme:** en fazla bir; özgün aday ve düzeltme geçmişi saklanır; geçersiz/doğrulanamayan kod yürütülmez.
- **Docker sandbox:** ağsız, root olmayan, salt okunur, kaynak/süre sınırları, soket yok, gizli değer yok,
  temizlik; güven sınırı #114.
- **Güvenlik analizi:** Bandit, Django checklist, sandbox içi check --deploy, AST ve davranışsal kanıt, OWASP API
  2023, tekilleştirme, VERIFIED/POSSIBLE/UNCERTAIN ve kurala özgü öneri.
- **AnalysisRun ve veri bütünlüğü:** sahiplik, Celery görev kimliği, GENERATED/EXECUTING/SCANNING/COMPLETED/FAILED
  geçişleri; üretilen testler yürütülmüş gibi gösterilmez; teknik hata hedef FAIL'inden ayrılır; meşru hedef FAIL'i
  analiz hatası sayılmaz (H7-02/H7-05 regresyonları).
- **Frontend–backend:** giriş, kilit, sıfırlama, yükleme, referans, analiz, yöntem/sağlayıcı seçimi, AST, testler,
  doğrulama/düzeltme, fallback, yürütme, ilerleme/ETA, bulgular gerçek API ile; **rapor sekmesi yer tutucu**;
  DEMO modu ayrı rotada ve "Örnek veri" uyarılı.

## 6. H7-03 ve H7-05'in yansıtılması

| | H7-03 v1.0 birincil (`0a479da`, [47174330029](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47174330029)) | H7-05 sonrası (`cec3124`, [47303947131](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47303947131)) |
|---|---|---|
| Senaryo | 90 planlı · 89 değerlendirilen · 1 uygulanamaz · 0 engellenen | Aynı |
| Başarı | 60 / 89 (%67,42) | 83 / 89 (%93,26); 23 düzelme, 0 gerileme |
| Güvenlik (etiketli alt küme) | P 1,00 · R 0,50 · F1 0,667 | P 1,00 · R 1,00 · F1 1,00 |
| Yöntem (eşleştirilmiş 34) | RB 32 · LLM 16 · HYBRID 16 | RB 34 · LLM 16 · HYBRID 27 |
| Ürün kusurları | 9 (D01–D09) | D01–D09 düzeltildi; güven sınırı kısmi (#114); 6 senaryo başarısız kalır |

H7-03'ün ayrıca raporlanan v1.1 yorumu (%69,66) ve v1.2 kontrollü sandbox ölçümü (9/9) birincil sonuçtan ayrı
tutulur (K-47). Tüm H7-03/H7-05 ölçümleri geliştirme/kontrollü kümelerdir; nihai bağımsız sonuç değildir.
**Durum etkisi:** H7-05 ile İST-02, İST-04, İST-06, İST-07, İST-08 ve İST-16'nın H7-03'te kısıtlayıcı olan
kusurları giderildi. İST-02, İST-06 ve İST-07 güncel kanıtla tamamlandı sayıldı; İST-04, İST-08 ve İST-16 ise
H7-03/H7-05 dışındaki zorunlu koşullar (girdi doğrulama, EK-08, ürün raporu) nedeniyle kısmen kaldı.

## 7. Akademik özet (H7-04 tabanı; Hafta 8 için §9, Hafta 9 için §10)

TestKalkan MVP'si, ana akışın tamamını (yükleme → gerçek AST → bağımsız referans → üç yöntemle üretim →
doğrulama/düzeltme → gerçek Docker yürütmesi → güvenlik analizi → canlı izleme) gerçek bileşenlerle ve her PR'da
çalışan uçtan uca testlerle karşılar. 16 isterin 7'si tamamlanmış, 9'u kısmen tamamlanmıştır. Kısmi isterlerin
ortak noktası **çıktı ve dağıtım katmanı** (rapor/PDF, Docker Compose), **kapsam ayrıntıları** (gövdeli girdi
doğrulama senaryoları, her bulguya özel öneri) ve **tekrarlanabilirlik/ölçüm ayrıntılarıdır** (çağrı ayarlarının
kaydı, kaynak tüketimi, sağlayıcı çeşitliliği, politika belgesi). Bilimsel hedefler MVP öncesi baseline'da ve
geliştirme deneylerinde karşılanmış; nihai bağımsız değerlendirme Hafta 9–10'a bırakılmıştır ve temiz bir
saklanan küme kararı gerektirir (metrik-hedefleri.md §4). En
önemli açıklar: seçilebilir PDF rapor (geliştirme görevi henüz tanımlı değil), Docker Compose kurulumu (Hafta 8)
ve nihai değerlendirme. MVP, sınırlılıkları açıkça söylenerek H7-06 demosuna hazırdır.

## 8. Yeniden üretim

```bash
python docs/integration/h7-04/scripts/h7_04_matrix.py check    # doğrulama + türetilmiş dosyalar güncel mi
python docs/integration/h7-04/scripts/h7_04_matrix.py render   # CSV değiştiyse tabloları ve grafikleri üret
cd backend && python -m pytest -q core/tests/test_h7_04_traceability.py
python experiments/h7_03_surprise_inputs/scripts/freeze.py sealed   # mühürlü küme bütünlüğü (içerik açılmaz)
```

## 9. Hafta 8 güncellemesi (H8-06 / #63)

**Taban:** `150a7f5` (main, H8-05 birleştirmesi) + H8-06 PR'ı. **Yöntem:** §3'teki durum karar kuralları ve kanıt
seviyeleri değişmedi; yalnızca Hafta 8'de üretilen kanıtlar (H8-01…H8-06 ve H8 öncesi kalite PR'ı #121) eklendi.
İlk H7-04 özeti [`evidence/ozet-h7-04-taban-04b235f.json`](evidence/ozet-h7-04-taban-04b235f.json) olarak saklanır.
Kapanan eksiklikler silinmez: `eksiklik-listesi.csv` içinde `durum=KAPANDI` ve kapanış kanıtıyla (`kapanis`) kalır;
doğrulama betiği kapanmış bir eksikliğin "kalan eksiklik" olarak listelenmesini ve kanıtsız kapanışı reddeder.

### 9.1 Durumu değişen isterler

| İster | H7-04 | Hafta 8 | Gerekçe (kanıt) |
|---|---|---|---|
| İST-05 Model Sağlayıcı Yönetimi | Kısmen (E4) | **Tamamlandı (E4)** | Groq, Gemini ve Ollama güncel commit'te gerçek üretimle doğrulandı (H8-03, K-50); istem sürümü ve çağrı ayarları kayıtta ve API'de (K-54). G-04, G-05 kapandı. |
| İST-09 Raporlama | Kısmen (E4) | **Tamamlandı (E4)** | Seçilebilir bölümlü PDF/JSON rapor, ürün metrikleri, indirme ve sahiplik denetimi (PR #121, K-55); gerçek yığında oluşturma/indirme (H8-02 FE-10, K-49). G-01, G-02 kapandı. |
| İST-13 İzlenebilirlik | Kısmen (E4) | **Tamamlandı (E4)** | Model/istem/çağrı ayarları/protokol sürümleri kayıtta ve API'de (K-54); JSON loglarda istek/görev/analiz kimliği eşleşmesi ve sır maskeleme (H8-04, K-51). G-05 kapandı; uygulama commit'inin kayda yazılmaması düşük öncelikli sınırlılık (G-18). |
| İST-14 Sürdürülebilirlik ve Taşınabilirlik | Kısmen (E3) | **Tamamlandı (E4)** | Docker Compose kurulumu ve README belgesi (H8-01, H8-02, H8-05); belgelenen adımlarla temiz klonda kurulum ve CI'da compose işi (H8-06, K-53). G-03 kapandı. |

Ek özellik grupları: **EK-04** (Gemini/Groq canlı, K-50), **EK-09** (seçilebilir PDF rapor, K-55) ve **EK-10**
(Docker Compose kurulumu, K-48/K-49/K-53) tamamlandı. Ayrıca **G-16** (raporda kapsam ve güvenilirlik bilgisi)
kapandı.

### 9.2 Kısmen kalan isterler ve hedefleri

| İster | Kalan eksiklik | Hedef |
|---|---|---|
| İST-04 Otomatik Test Üretimi | Nihai bağımsız değerlendirme (G-09, yüksek); gövdeli girdi doğrulama senaryoları (G-14); G-10, G-12 | Hafta 9–10 (#67, #69, #71) |
| İST-08 Güvenlik Analizi | Bağlı EK-08: katalog dışı bulgulara genel öneri (G-17); BOLA/BFLA ayrımı (G-11) | Hafta 9 (#68) |
| İST-11 Veri Gizliliği | Bütünleşik veri paylaşım politikası, istem düzeyinde kanarya testi (G-07) | Hafta 9–10 (#68, #70) |
| İST-12 Performans | Bellek/CPU ölçümü ve karşılaştırması (G-06) | Hafta 9 (#66) |
| İST-16 Kapsam ve Güvenilirlik | Bağlı EK-01: gövdeli başarılı POST/PUT kapsamı (G-19, G-14'e bağlı); G-11, G-13 | Hafta 9 (#67, #68) |

**Yeni eksiklikler:** G-18 (İST-13, düşük: uygulama sürümünün analiz kaydına yazılması, #74) ve G-19 (İST-16, orta:
EK-01 bağımlılığının istere ait kaydı). Hiçbir açık eksiklik dağıtım teslim engeli değildir; kritik öncelikli açık
eksiklik yoktur.

### 9.3 İnceleme durumu

§1'deki ekip incelemesi H7-04 tabanına aittir. Hafta 8 güncellemesi H8-06 PR'ında incelenir; ayrı bir ekip
incelemesi kaydı **uydurulmamıştır**. Hafta 8 kanıtlarının ayrıntısı: [`docs/deployment/h8-06/README.md`](../../deployment/h8-06/README.md).

## 10. Hafta 9 güncellemesi (H9-06 / #69)

**Taban:** `main` @ `6167576` (H9-01…H9-05 birleştirmeleri ve düzeltmeler, #131–#138) + H9-06 PR'ı.
**Yöntem:**
- §3'teki karar kuralları ve kanıt seviyeleri değişmedi.
- Yalnızca Hafta 9 kanıtları eklendi (K-56…K-61).
- Hafta 8 özeti [`evidence/ozet-hafta-8-150a7f5.json`](evidence/ozet-hafta-8-150a7f5.json) olarak saklanır.
- Bütünleşik değerlendirme raporu: [`docs/testing/h9-06/README.md`](../../testing/h9-06/README.md).

### 10.1 Durumu değişen isterler

| İster | Hafta 8 | Hafta 9 | Gerekçe (kanıt) |
|---|---|---|---|
| İST-12 Performans | Kısmen (E4) | **Tamamlandı (E5)** | H9-03 kontrollü stres testi (K-58) şunları ölçtü: 9 servisin CPU/bellek tüketimi, kuyruk bekleme ve hat aşama süreleri. Üç üretim yönteminin süreleri aynı koşullarda karşılaştırıldı; betik tekrarlanabilir. G-06 kapandı. Eşzamanlı gerçek LLM kapasite sınırı kontrollü TASK_TIMEOUT ile ele alınır. |
| İST-08 Güvenlik Analizi | Kısmen (E5) | **Tamamlandı (E5)** | H9-05 üç katmanlı güvenlik doğrulaması (K-60). Bağlı EK-08 tamamlandı: G-17 kapandı ve bütün bilinen Bandit/`check --deploy` kimlikleri kurala özgü öneri alır. G-11 düşük öncelikli ekip kararı olarak açık. |

Ek özellik grubu **EK-08** tamamlandı (alt kontrol "Tüm Bandit ve check --deploy bulgularına özel öneri", K-60).

### 10.2 Kısmen kalan isterler

| İster | Hafta 9 kanıtı | Kalan eksiklik | Hedef |
|---|---|---|---|
| İST-04 Otomatik Test Üretimi | H9-04 dayanıklılık (K-59); H9-06 geliştirme verisi metrikleri (K-61) | **G-09 nihai bağımsız değerlendirme: H9-06'da yapılamadı.** Geliştirmede kullanılmamış küme yok; H3-03 bağımsız değil; protokol rol ayrımı gerektirir. Ayrıca G-14, G-10, G-12 | Hafta 10 (#71, #70) |
| İST-11 Veri Gizliliği | Kaynak kanaryasının isteme girmediği doğrudan test edildi (K-59) | Bütünleşik veri paylaşım politikası belgesi (G-07) | Hafta 10 (#70, #72) |
| İST-16 Kapsam ve Güvenilirlik | K-60, K-61 | G-19 (G-14'e bağlı), G-11, G-13 | Hafta 10 (#70) |

**Dağılım:**
- Ana isterler: **13 tamamlandı / 3 kısmen** (Hafta 8: 11 / 5).
- Ek özellik grupları: **9 / 1** (Hafta 8: 8 / 2).
- Kapanan eksiklikler: G-06, G-17.
- Hiçbir açık eksiklik yazılım teslim engeli değildir.
- G-09, #69'un bağımsız değerlendirme kabul kriterlerini karşılanmamış bırakır.

### 10.3 İnceleme durumu

Hafta 9 güncellemesi H9-06 PR'ında incelenir. #69'un istediği ortak kontrol PR üzerinde yapılır. Ayrı bir ekip
incelemesi kaydı **uydurulmamıştır**. `ekip-incelemesi.json` H7-04 tabanına aittir ve değiştirilmedi.

## 11. Hafta 10 güncellemesi (H10-03 / #72)

**Taban:** `main` @ `1df7545` (H10-02 birleştirmeleri #141, #143–#145) + #142.
**Yöntem:**
- §3'teki karar kuralları ve kanıt seviyeleri değişmedi.
- Yalnızca Hafta 10 kanıtları eklendi (K-62…K-64).
- Hafta 9 özeti [`evidence/ozet-hafta-9-1df7545.json`](evidence/ozet-hafta-9-1df7545.json) olarak saklanır.

### 11.1 Kapanan eksiklikler

| Eksiklik | Kapanış | Kanıt |
|---|---|---|
| G-07 (İST-11) | Bütünleşik veri paylaşım politikası: [`docs/architecture/veri-paylasim-politikasi.md`](../../architecture/veri-paylasim-politikasi.md). Maddeler koddan doğrulandı; proje dosyalarının tarama ve yürütme için geçici klasöre yazıldığı bilgisi belgeye eklendi. | K-64 (K-59 istem kanaryası) |
| G-11 (İST-08, İST-16) | Yetkisiz erişim bulgusunun BOLA/BFLA türü referansın rol tablosundan seçilir; dayanak `classification_basis` alanına yazılır. | K-63 |
| G-14 (İST-04) | İsteğe bağlı `request_body` şemada `ff43298`'den beri var. Ürün yolunda gövdeli 2xx POST/PUT/PATCH senaryoları gerçek sandbox'ta PASS; kalıcı regresyon testi eklendi. | K-62 |
| G-18 (İST-13) | Uygulama sürümü ve commit'i analiz kaydına yazılır, API'de `generation.app_version` olarak sunulur; değer verilmezse `dev` / `null`. | K-63 |
| G-19 (İST-16) | G-14 ile birlikte: beş metodun destek kapsamı tam. | K-62 |

### 11.2 Durumu değişen isterler

| İster | Hafta 9 | Hafta 10 | Gerekçe (kanıt) |
|---|---|---|---|
| İST-11 Veri Gizliliği | Kısmen (E3) | **Tamamlandı (E3)** | Tek eksik olan veri paylaşım politikası belgelendi (G-07, K-64). |
| İST-16 Kapsam ve Güvenilirlik | Kısmen (E5) | **Tamamlandı (E5)** | Bağlı EK-01 tamamlandı: gövdeli başarılı POST/PUT/PATCH gerçek sandbox'ta PASS (G-19, K-62). G-11 kapandı (K-63). G-13 (DefaultRouter kökünün işlem sayımında görünmesi) İST-02'ye bağlı, düşük öncelikli bir sınırlılık olarak açık kalır; İST-16'nın kabul koşullarını çiğnemez. |

Ek özellik grubu **EK-01** tamamlandı (alt kontroller POST ve PUT, K-62).

### 11.3 Kısmen kalan ister

| İster | Kalan eksiklik | Hedef |
|---|---|---|
| İST-04 Otomatik Test Üretimi | **G-09 nihai bağımsız değerlendirme** (H10-02 / #71; küme muhafız tarafından hazırlanıyor, metrikler önceden kaydedildi: [`docs/evaluation/h10-02/metrik-tanimlari.md`](../../evaluation/h10-02/metrik-tanimlari.md)). Ayrıca G-10, G-12. | Hafta 10 (#71) |

**Dağılım:**
- Ana isterler: **15 tamamlandı / 1 kısmen** (Hafta 9: 13 / 3).
- Ek özellik grupları: **10 / 0** (Hafta 9: 9 / 1).
- Kapanan eksiklikler: G-07, G-11, G-14, G-18, G-19. Açık: G-08, G-09, G-10, G-12, G-13, G-15.
- Hiçbir açık eksiklik yazılım teslim engeli değildir. G-09 makalenin bağımsız değerlendirme sonucunu belirler.

Aynı dönemde birleşen ve izlenebilirliği ilgilendiren ürün değişiklikleri:
- #144: AST üretim özeti, `DEFAULT_AUTHENTICATION_CLASSES` verilmeyen projelerde DRF varsayılan kimlik doğrulamasını
  uygular; kural tabanlı üretim kimliği doğrulanmış vakaları artık düşürmez.
- #145: aktör denetimi (F-031) varsayılan olarak engelleyicidir (K-2 kararı).

### 11.4 İnceleme durumu

Hafta 10 güncellemesi #142 üzerinde incelenir. Ayrı bir ekip incelemesi kaydı **uydurulmamıştır**;
`ekip-incelemesi.json` H7-04 tabanına aittir ve değiştirilmedi.

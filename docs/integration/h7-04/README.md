# H7-04 — 16 İsterin Gerçekleşme Durumu ve Kanıt Tablosu (Issue #55)

## 1. Özet

| | |
|---|---|
| Amaç | İST-01–İST-16 ve 10 zorunlu ek özelliğin MVP'deki **gerçek** durumunu kanıta dayalı belirlemek |
| Güncel durum | **Hafta 8 güncellemesi (H8-06 / #63)**: `150a7f5` + H8-06 PR'ı; ayrıntı ve H7-04'e göre değişim §9'da |
| İlk değerlendirme tabanı | `main` @ `04b235f` (H7-05 birleştirmesi; main CI başarılı, [çalıştırma 47311336206](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47311336206)) |
| Ana isterler (payda 16) | Güncel: **11 tamamlandı (%68,75)** · **5 kısmen tamamlandı (%31,25)** · 0 başlanmadı · 0 doğrulanamadı — H7-04 tabanında 7 (%43,75) / 9 (%56,25) |
| Ek özellik grupları (payda 10, ayrı) | Güncel: 8 tamamlandı (%80,00) · 2 kısmen (%20,00) · 0 başlanmadı · 0 doğrulanamadı — H7-04 tabanında 5 / 3 / 2 |
| Bilimsel hedefler | F1 ≥ 0,80 ve ilk geçiş ≥ %70: MVP öncesi H3-06 baseline'ında (F1 0,80, ilk geçiş %100) ve geliştirme deneylerinde ulaşıldı; **nihai bağımsız değerlendirme yapılmadı** |
| Ekip incelemesi | H7-04 tabanı için **tamamlandı** — mervecaloglu, 2026-12-04 ([PR #115 incelemesi](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/115#pullrequestreview-6193315560)); kararlar: [ekip-kontrolu.md](ekip-kontrolu.md) |

Eksik bir isterin doğru belgelenmesi bu denetimin başarısızlığı değildir. H7-04 gerçekleşme durumunu ölçer;
gelecek haftaların işlevlerinin şimdiden tamamlanmış olmasını gerektirmez.

| Belge | İçerik |
|---|---|
| [ister-gerceklesme-tablosu.md](ister-gerceklesme-tablosu.md) · [CSV](ister-gerceklesme-matrisi.csv) | 16 ister: genel görünüm ve ayrıntılı kartlar |
| [ek-gereksinimler.md](ek-gereksinimler.md) · [CSV](ek-gereksinimler.csv) · [alt kontroller](ek-alt-kontroller.csv) | EK-01…EK-10 |
| [kanit-kaydi.csv](kanit-kaydi.csv) | 55 kanıt kaydı (K-01…K-47 H7-04; K-48…K-55 Hafta 8) |
| [metrik-hedefleri.md](metrik-hedefleri.md) | F1, ilk geçiş çalıştırılabilirliği ve mutasyon skoru |
| [eksiklik-listesi.md](eksiklik-listesi.md) · [CSV](eksiklik-listesi.csv) | G-01…G-19: 13 açık, 6 kapanan (kapanış kanıtıyla tarihçede) |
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

## 4. Sonuç (H7-04 tabanı, `04b235f`; güncel durum §9)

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

## 7. Akademik özet (H7-04 tabanı; Hafta 8 sonrası için §9)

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

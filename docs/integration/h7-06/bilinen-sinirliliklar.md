# Özellik Hazırlık Durumu ve Bilinen Sınırlılıklar (H7-06)

Kanonik ister durumu: [H7-04 ister matrisi](../h7-04/ister-gerceklesme-tablosu.md)
(bağımsız teknik inceleme sonrası: ana isterler 7 tamamlandı / 9 kısmen; ek gruplar 5 / 3 / 2; ekip tarafından
onaylandı, #55 AC11).

## 1. Sınıflandırma

| Sınıf | Özellikler |
|---|---|
| **1. Gerçek bütünleşik ortamda doğrulanmış (güncel commit)** | Giriş/JWT ve yenileme yarışı düzeltmesi · üç hatalı denemede 15 dk kilit · SMTP ile şifre sıfırlama (yerel SMTP sunucusu) · arşivle proje yükleme · bağımsız referans JSON doğrulaması · gerçek AST (beş metot) · kural tabanlı üretim · H6-04 doğrulama ve tek düzeltme · Celery/Redis ve AnalysisRun durumları · gerçek Docker sandbox (izolasyon sınırları) · PASS/FAIL/ERROR/TIMEOUT/SKIPPED · canlı ilerleme ve ETA · Bandit, Django checklist, sandbox içi `check --deploy`, davranışsal bulgular · VERIFIED/POSSIBLE/UNCERTAIN · sahiplik yalıtımı · kontrollü fallback · gerçek Ollama ile DIRECT_LLM/HYBRID |
| **2. Uygulanmış, doğrulaması eksik** | Gemini sağlayıcısı (yalnızca yapılandırma ve kontrollü hata yolu) · Groq (güncel commit'te canlı doğrulama yok) · izinli dizin proje kaynağı (API'de yok; yalnızca yapılandırmayla açılan yol) |
| **3. Kısmen uygulanmış** | Bulguya özel öneri (katalog dışı Bandit/`check --deploy` bulguları genel metin alır) · POST/PUT (kullanıcı projelerinde yalnızca gövdesiz/olumsuz beklentiler; gövdeli başarılı istek yok) · çağrı ayarı ve istem sürümü kaydı (yalnızca sağlayıcı/model/token/gecikme) · performans ölçümü (limitler var; CPU/bellek tüketimi ölçülmüyor) · veri paylaşım politikası (belgelere dağınık) |
| **4. Yalnızca mock veya tasarım** | DEMO rotasındaki rapor ekranı ve örnek JSON indirme · devre dışı PDF düğmesi · Figma rapor tasarımları · Report veritabanı şeması |
| **5. Henüz uygulanmamış** | Gerçek analiz için rapor üretimi · seçilebilir PDF rapor bölümleri · ürün içinde metrik gösterimi · Docker Compose ile bütünleşik kurulum · referans şemasında istek gövdesi · süreç dışı sonuç gözlemcisi (#114) · mutasyon skoru |
| **6. Tarihsel kanıt (bu teslimde yeniden çalıştırılmadı)** | Gerçek Groq üretimi (H6-06, `88cb0b7`) · H3-06 ve H5-05 metrikleri · H7-03 v1.0/v1.1/v1.2 ve H7-05 yeniden ölçümü (dondurulmuş, CI kayıtlı) · gerçek Ollama E2E (H7-05 sonrası `e3f1029`) |

## 2. Önemli sınırlılıklar

| Sınırlılık | Etki | Takip |
|---|---|---|
| Sonuç protokolü test süreciyle aynı süreçte (güven sınırı) | Kötü niyetli hedef sahte PASS bildirebilir; tutarlılık denetimleri kısmen yakalar | #114 (Orta, Hafta 9) |
| Modelsiz nesne uçlarında sahiplik belirlenemez | Sahip/sahip olmayan vakaları atlanır (H7-03 RDV-03…06) | H7-04 G-10 |
| BOLA/BFLA ayrımı aktör ilişkisine dayanır | Bazı yönetici kurallarında OWASP kategorisi tartışmalı | G-11 |
| Küçük yerel model (Ollama 1.5B) | DIRECT_LLM 16/34 | D-07 |
| Sandbox sabit bağımlılık kümesi, ağ kapalı | Ek paket isteyen projeler collection hatası verir (açıkça raporlanır) | H7-02 devir |
| `.env.example` sandbox ve izin listesi değişkenlerini içermez | Kurulumda eksik yapılandırma riski | Hafta 8 (#62) |
| Sunum makinesinde Docker/WSL2 yok | Tam canlı demo o makinede yapılamaz | [alternatif-demo-akislari.md](alternatif-demo-akislari.md) |
| Nihai bağımsız değerlendirme yapılmadı; H3-03 kümesi temiz saklanan küme değil | Bilimsel hedefler nihai olarak doğrulanmadı | #69, #71 |

**Kritik teslim engeli:** Yok. Yukarıdaki maddeler demoda açıkça söylenir ve tamamlanmış gibi gösterilmez.

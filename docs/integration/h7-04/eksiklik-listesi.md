<!-- Bu dosya scripts/h7_04_matrix.py tarafından CSV'lerden üretilir; elle düzenlemeyin. -->

# H7-04 — Önceliklendirilmiş Eksiklik Listesi

Kanonik veri: [eksiklik-listesi.csv](eksiklik-listesi.csv). Öncelik: Kritik > Yüksek > Orta > Düşük. Hiçbir eksiklik H7-06 MVP teslimini engellemez; ancak tamamlanmamış özellikler demoda tamamlanmış gibi gösterilmemelidir.

![Eksiklikler: hedef hafta ve öncelik](figures/eksiklikler-hafta-oncelik.svg)

| ID | İster / EK | Tür | Eksik | Öncelik | Sorumlu | Hedef | Issue | Teslim engeli |
|---|---|---|---|---|---|---|---|---|
| G-01 | İST-09 / EK-09 | Eksik işlev | Gerçek analiz için rapor üretimi; seçilebilir bölümlü PDF ve JSON indirme | Yüksek | İlgili haftanın sorumlusu (ekip kararı S2; yeni issue açılacak) | Hafta 8–9 | Öneri: yeni görev | Hayır (H7-06'da tamamlanmış gibi gösterilmemeli) |
| G-03 | İST-14 / EK-10 | Planlı sonraki hafta teslimi | Docker Compose ile bütünleşik kurulum ve belgesi | Yüksek | reyyannerva (H8-01, H8-05) · mervecaloglu (H8-02, H8-06) | Hafta 8 | #58·#59·#62·#63 | Hayır |
| G-09 | İST-04 | Planlı sonraki hafta teslimi | Nihai bağımsız değerlendirme (F1 ≥ 0,80; ilk geçiş ≥ %70) | Yüksek | mervecaloglu (H9-06, H10-02) | Hafta 9–10 | #69·#71 | Hayır |
| G-02 | İST-09 | Eksik işlev | Gerçek analizde başarı metriklerinin gösterimi (çalıştırılabilirlik; varsa precision/recall/F1) | Orta | İlgili haftanın sorumlusu (ekip kararı S2; yeni issue açılacak) | Hafta 9 | Öneri: G-01 görevi | Hayır |
| G-04 | İST-05 / EK-04 | Dış sağlayıcı sınırlılığı | Gemini canlı doğrulaması; güncel commit'te Groq yeniden doğrulaması | Orta | mervecaloglu (H8-03) | Hafta 8 | #60 | Hayır |
| G-05 | İST-13 | Eksik işlev | İstem sürümü ve çağrı ayarlarının (temperature, max_tokens) çalışma bazında kaydı | Orta | reyyannerva (öneri) | Hafta 8 | #61 (öneri) | Hayır |
| G-06 | İST-12 | Eksik doğrulama | Bellek/CPU tüketiminin ölçülmesi ve deneylerde karşılaştırılması | Orta | reyyannerva (H9-03) | Hafta 9 | #66 | Hayır |
| G-08 | İST-07 | Mimari sınırlılık | Sonuç protokolü güven sınırı (süreç dışı gözlemci) | Orta | Atanmamış (öneri: reyyannerva, H9-05) | Hafta 9 | #114·#68 | Hayır |
| G-14 | İST-04 / EK-01 | Eksik işlev | Kullanıcı referansında istek gövdesi tanımı (girdi doğrulama senaryoları) | Orta | mervecaloglu (H9-04, öneri) | Hafta 9 | #67 (öneri) | Hayır |
| G-16 | İST-16 | Eksik işlev | Ürün güvenlik/test raporunda desteklenen yapılar, analiz sınırlılıkları ve bulgu güvenilirlik bilgisinin sunulması | Orta | İlgili haftanın sorumlusu (ekip kararı S2; yeni issue açılacak) | Hafta 8–9 | Öneri: G-01 görevi | Hayır |
| G-07 | İST-11 | Belgeleme eksikliği | Bütünleşik veri paylaşım politikası; istem düzeyinde kanarya testi | Düşük | reyyannerva (öneri) | Hafta 9–10 | #68·#70 | Hayır |
| G-10 | İST-04 | Bilinen ürün kusuru | Modelsiz nesne uçlarında sahiplik çıkarımı (H7-03 RDV-03…06) | Düşük | mervecaloglu (H9-04, öneri) | Hafta 9 | #67 (öneri) | Hayır |
| G-11 | İST-08 / EK-07 | Bilinen ürün kusuru | BOLA/BFLA sınıflandırma ayrımı (ör. yalnızca yönetici kuralı) | Düşük | reyyannerva (H9-05, öneri) | Hafta 9 | #68 (öneri) | Hayır |
| G-12 | İST-04 / EK-05 | Bilinen ürün kusuru | Hibritte yürütme sonrası ERROR veren LLM testinin ikamesi | Düşük | mervecaloglu (H9-04, öneri) | Hafta 9 | #67 (öneri) | Hayır |
| G-13 | İST-02 | Bilinen ürün kusuru | DRF DefaultRouter kökünün (/api/) AST işlem listesinde görünmesi (H7-03 AST-C) | Düşük | reyyannerva (H9-01, öneri) | Hafta 9 | #64 (öneri) | Hayır |
| G-15 | — | Belgeleme eksikliği | Önceki izlenebilirlik belgelerinde İST başlıklarının orijinal issue'larla uyuşmaması | Düşük | reyyannerva | Hafta 10 | #70·#71 | Hayır |
| G-17 | İST-08 / EK-08 | Eksik işlev | Katalog dışı Bandit kuralları ve check --deploy uyarıları için bulguya özel öneri | Düşük | reyyannerva (H9-05, öneri) | Hafta 9 | #68 (öneri) | Hayır |

## Ayrıntılar

### G-01 — Gerçek analiz için rapor üretimi; seçilebilir bölümlü PDF ve JSON indirme

| Alan | Değer |
|---|---|
| Mevcut davranış | Rapor sekmesi 'henüz oluşturulamıyor'; PDF/JSON yalnızca DEMO örnek verisiyle |
| Gereken davranış | Seçilen bölümlerle gerçek veriden PDF/JSON üretimi ve sahiplik denetimli indirme |
| Teknik / güvenlik / akademik etki | Yeni backend servisi ve frontend akışı / Rapor erişimi sahiplik denetimi gerektirir / Ç6 çıktısı ve final demo için zorunlu |
| Bağımlılıklar | İST-07, İST-08 verileri |
| Sonraki adım | Görev tanımı ve sorumlu üzerinde ekip kararı; ardından geliştirme |
| Gerekli doğrulama | Birim + gerçek tarayıcı E2E (seçilen/seçilmeyen bölüm, indirme, yabancı kullanıcı 404) |

### G-02 — Gerçek analizde başarı metriklerinin gösterimi (çalıştırılabilirlik; varsa precision/recall/F1)

| Alan | Değer |
|---|---|
| Mevcut davranış | Metrikler yalnızca deney belgelerinde ve DEMO ekranında |
| Gereken davranış | Analiz bazında doğru hesaplanmış metrik gösterimi |
| Teknik / güvenlik / akademik etki | Metrik hesaplama ve gösterim / — / Metrik tanımlarının karışmaması gerekir (metrik-hedefleri.md) |
| Bağımlılıklar | G-01 |
| Sonraki adım | Rapor görevine dahil edilmesi |
| Gerekli doğrulama | Birim testi + E2E |

### G-03 — Docker Compose ile bütünleşik kurulum ve belgesi

| Alan | Değer |
|---|---|
| Mevcut davranış | Compose dosyası yok |
| Gereken davranış | Tüm servislerin Compose ile başlatılması, migration, sağlık kontrolü ve kurulum belgesi |
| Teknik / güvenlik / akademik etki | Dağıtım mimarisi / Gizli değerler ve ağ yapılandırması (H8-05) / Ç7 kurulum çıktısı |
| Bağımlılıklar | — |
| Sonraki adım | H8 görevleri |
| Gerekli doğrulama | GitHub Actions'ta compose up + duman testi |

### G-04 — Gemini canlı doğrulaması; güncel commit'te Groq yeniden doğrulaması

| Alan | Değer |
|---|---|
| Mevcut davranış | Gemini yalnızca yapılandırma ve kontrollü hata; Groq tarihsel |
| Gereken davranış | Her sağlayıcı için en az bir sınırlı gerçek üretim çağrısı (kayıtlı model ile) |
| Teknik / güvenlik / akademik etki | — / Anahtarlar yalnızca CI gizli değişkeninde; container'a geçirilmez / Sağlayıcı karşılaştırması iddiası için gerekli |
| Bağımlılıklar | Yetkili ücretsiz anahtar (kullanıcı) |
| Sonraki adım | H8-03 kapsamında sınırlı canlı doğrulama |
| Gerekli doğrulama | Gerçek LLM iş akışında LlmCall SUCCESS + istenen=kullanılan |

### G-05 — İstem sürümü ve çağrı ayarlarının (temperature, max_tokens) çalışma bazında kaydı

| Alan | Değer |
|---|---|
| Mevcut davranış | Yalnızca sağlayıcı/model/token/gecikme kaydedilir |
| Gereken davranış | Tekrar deney için istem sürümü ve ayarların AnalysisRun/LlmCall üzerinde saklanması |
| Teknik / güvenlik / akademik etki | Küçük şema/metaveri değişikliği / Gizli değer içermemeli / Tekrarlanabilirlik (İST-05, İST-13) |
| Bağımlılıklar | — |
| Sonraki adım | H8-04 loglama kapsamına eklenmesi (öneri) |
| Gerekli doğrulama | Birim testi + API çıktısı |

### G-06 — Bellek/CPU tüketiminin ölçülmesi ve deneylerde karşılaştırılması

| Alan | Değer |
|---|---|
| Mevcut davranış | Limitler uygulanıyor; gerçek tüketim kaydedilmiyor |
| Gereken davranış | Kontrollü stres testi ve kaynak tüketimi raporu |
| Teknik / güvenlik / akademik etki | Ölçüm altyapısı / — / Performans isteri için gerekli |
| Bağımlılıklar | İST-07 |
| Sonraki adım | H9-03 |
| Gerekli doğrulama | Tekrarlanabilir ölçüm betiği + rapor |

### G-07 — Bütünleşik veri paylaşım politikası; istem düzeyinde kanarya testi

| Alan | Değer |
|---|---|
| Mevcut davranış | İlgili ifadeler farklı README'lere dağılmış |
| Gereken davranış | Sağlayıcıya giden veri türlerini listeleyen tek belge ve istem kanarya testi |
| Teknik / güvenlik / akademik etki | — / Gizli değer sızıntısı riskinin belgelenmesi / — |
| Bağımlılıklar | — |
| Sonraki adım | Belge + tek test |
| Gerekli doğrulama | Belge incelemesi + pytest |

### G-08 — Sonuç protokolü güven sınırı (süreç dışı gözlemci)

| Alan | Değer |
|---|---|
| Mevcut davranış | Süreç içi nonce; çıkış kodu ↔ sonuç denetimi |
| Gereken davranış | Hedef kodun sonuç kanalına erişemediği gözlemci |
| Teknik / güvenlik / akademik etki | Sandbox mimarisi / Kötü niyetli hedef sahte PASS bildirebilir (yanlış negatif) / Güvenilirlik sınırı olarak raporlanır |
| Bağımlılıklar | İST-07 |
| Sonraki adım | #114 |
| Gerekli doğrulama | Saldırı senaryosu testi |

### G-09 — Nihai bağımsız değerlendirme (F1 ≥ 0,80; ilk geçiş ≥ %70)

| Alan | Değer |
|---|---|
| Mevcut davranış | Yalnızca geliştirme/kontrollü ölçümler var |
| Gereken davranış | Ekip kararıyla belirlenecek, daha önce ifşa edilmemiş ve geliştirmede kullanılmamış bir kümede yetkili tek nihai değerlendirme (H3-03 kümesi içeriği depoda açık olduğundan temiz bir saklanan küme değildir) |
| Teknik / güvenlik / akademik etki | — / — / Bilimsel hedeflerin doğrulanması için zorunlu |
| Bağımlılıklar | Ürün özelliklerinin dondurulması |
| Sonraki adım | H9-06'da nihai küme kararı ve protokolün dondurulması; H10-02'de raporlama |
| Gerekli doğrulama | Dondurulmuş protokolle tek koşu |

### G-10 — Modelsiz nesne uçlarında sahiplik çıkarımı (H7-03 RDV-03…06)

| Alan | Değer |
|---|---|
| Mevcut davranış | Sahip/sahip olmayan vakaları gerekçeli atlanır |
| Gereken davranış | Güvenilir sahiplik bilgisiyle üretim; tahmin yok |
| Teknik / güvenlik / akademik etki | AST/fixture eşleme / Tahmin sahte bulguya yol açar (R1-a) / Kapsam sınırlılığı |
| Bağımlılıklar | İST-02 |
| Sonraki adım | Araştırma; güvenli değilse atlama korunur |
| Gerekli doğrulama | Regresyon + H7-03 yeniden ölçüm |

### G-11 — BOLA/BFLA sınıflandırma ayrımı (ör. yalnızca yönetici kuralı)

| Alan | Değer |
|---|---|
| Mevcut davranış | Sahip olmayan kullanıcı her zaman BOLA (API1) |
| Gereken davranış | Referanstaki rol kümesine göre BFLA (API5) ayrımı |
| Teknik / güvenlik / akademik etki | Sınıflandırıcı kuralı / Yanlış OWASP kategorisi / OWASP eşleme doğruluğu |
| Bağımlılıklar | — |
| Sonraki adım | H9-05 |
| Gerekli doğrulama | Regresyon testi |

### G-12 — Hibritte yürütme sonrası ERROR veren LLM testinin ikamesi

| Alan | Değer |
|---|---|
| Mevcut davranış | Yalnızca yürütülemeyen adaylar ikame edilir |
| Gereken davranış | Politika kararı ve gerekirse ikinci tur ikame |
| Teknik / güvenlik / akademik etki | Hibrit politika / — / Hibrit başarı oranı |
| Bağımlılıklar | — |
| Sonraki adım | H9-04 |
| Gerekli doğrulama | Regresyon + yöntem karşılaştırması |

### G-13 — DRF DefaultRouter kökünün (/api/) AST işlem listesinde görünmesi (H7-03 AST-C)

| Alan | Değer |
|---|---|
| Mevcut davranış | Desteklenmeyen olarak işaretli ama işlem sayımında |
| Gereken davranış | İşlem listesinden çıkarılması veya ayrı listelenmesi |
| Teknik / güvenlik / akademik etki | AST çıktısı / — / AST precision |
| Bağımlılıklar | — |
| Sonraki adım | H9-01 |
| Gerekli doğrulama | Regresyon + AST metriği |

### G-14 — Kullanıcı referansında istek gövdesi tanımı (girdi doğrulama senaryoları)

| Alan | Değer |
|---|---|
| Mevcut davranış | Gövde gerektiren başarılı POST/PUT beklentileri gerekçeli atlanır |
| Gereken davranış | Referans şemasında isteğe bağlı gövde ve doğrulaması |
| Teknik / güvenlik / akademik etki | Referans şeması (İST-03) değişikliği / Gövde içeriği uydurulmamalı / Girdi doğrulama kapsamı |
| Bağımlılıklar | İST-03 |
| Sonraki adım | Şema önerisi ve ekip kararı |
| Gerekli doğrulama | Şema testi + E2E |

### G-15 — Önceki izlenebilirlik belgelerinde İST başlıklarının orijinal issue'larla uyuşmaması

| Alan | Değer |
|---|---|
| Mevcut davranış | H7-02/H7-05 izlenebilirlik tablolarında örn. İST-12 'Celery', İST-13 'Ekranlar', İST-15 'Değerlendirme' olarak geçer |
| Gereken davranış | Kanonik başlıklar (#1–#16) kullanılması |
| Teknik / güvenlik / akademik etki | — / — / İzlenebilirlik tutarlılığı |
| Bağımlılıklar | — |
| Sonraki adım | Bu matris kanonik kaynaktır; eski belgeler tarihsel kayıt olarak korunur, final raporda kanonik başlıklar kullanılır |
| Gerekli doğrulama | Belge incelemesi |

### G-16 — Ürün güvenlik/test raporunda desteklenen yapılar, analiz sınırlılıkları ve bulgu güvenilirlik bilgisinin sunulması

| Alan | Değer |
|---|---|
| Mevcut davranış | Bilgiler belgelerde ve bulgu ekranında; ürün raporu yok |
| Gereken davranış | G-01 raporunun kapsam ve güvenilirlik bölümü içermesi |
| Teknik / güvenlik / akademik etki | Rapor içeriği / Kesin olmayan sonuçların yanlış yorumlanması önlenir / İST-16 altıncı kabul koşulu |
| Bağımlılıklar | G-01 |
| Sonraki adım | G-01 görev tanımına eklenmesi |
| Gerekli doğrulama | Rapor içeriği testi |

### G-17 — Katalog dışı Bandit kuralları ve check --deploy uyarıları için bulguya özel öneri

| Alan | Değer |
|---|---|
| Mevcut davranış | BANDIT_GENERIC / CHECK_DEPLOY genel metni |
| Gereken davranış | Her bulgu türü için özel, uygulanabilir öneri |
| Teknik / güvenlik / akademik etki | Öneri kataloğu genişletmesi / Genel öneri düzeltmeyi yönlendirmez / EK-08 kabulü |
| Bağımlılıklar | — |
| Sonraki adım | Gözlenen kuralların kataloğa eklenmesi; kalanlar için kurala göre şablon |
| Gerekli doğrulama | Birim testi: bilinen her kural özel anahtar alır |


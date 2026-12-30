<!-- Bu dosya scripts/h7_04_matrix.py tarafından CSV'lerden üretilir; elle düzenlemeyin. -->

# H7-04 — Önceliklendirilmiş Eksiklik Listesi

Kanonik veri: [eksiklik-listesi.csv](eksiklik-listesi.csv). Öncelik: Kritik > Yüksek > Orta > Düşük. Hiçbir eksiklik H7-06 MVP teslimini engellemez; ancak tamamlanmamış özellikler demoda tamamlanmış gibi gösterilmemelidir. Kapanan eksiklikler silinmez; kapanış kanıtıyla ayrı tabloda tutulur.

Açık: **6** · Kapanan: **13** (toplam 19).

![Açık eksiklikler: hedef hafta ve öncelik](figures/eksiklikler-hafta-oncelik.svg)

## Açık eksiklikler

| ID | İster / EK | Tür | Eksik | Öncelik | Sorumlu | Hedef | Issue | Teslim engeli |
|---|---|---|---|---|---|---|---|---|
| G-09 | İST-04 | Planlı sonraki hafta teslimi | Nihai bağımsız değerlendirme (F1 ≥ 0,80; ilk geçiş ≥ %70) | Yüksek | mervecaloglu (H10-02) | Hafta 10 | #71 | Hayır |
| G-08 | İST-07 | Mimari sınırlılık | Sonuç protokolü güven sınırı (süreç dışı gözlemci) | Orta | Atanmamış (öneri: reyyannerva, H9-05) | Hafta 10 | #114 | Hayır |
| G-10 | İST-04 | Bilinen ürün kusuru | Modelsiz nesne uçlarında sahiplik çıkarımı (H7-03 RDV-03…06) | Düşük | mervecaloglu (H9-04, öneri) | Hafta 10 | #70 (öneri) | Hayır |
| G-12 | İST-04 / EK-05 | Bilinen ürün kusuru | Hibritte yürütme sonrası ERROR veren LLM testinin ikamesi | Düşük | mervecaloglu (H9-04, öneri) | Hafta 10 | #70 (öneri) | Hayır |
| G-13 | İST-02 | Bilinen ürün kusuru | DRF DefaultRouter kökünün (/api/) AST işlem listesinde görünmesi (H7-03 AST-C) | Düşük | reyyannerva (H9-01, öneri) | Hafta 10 | #70 (öneri) | Hayır |
| G-15 | — | Belgeleme eksikliği | Önceki izlenebilirlik belgelerinde İST başlıklarının orijinal issue'larla uyuşmaması | Düşük | reyyannerva | Hafta 10 | #70·#71 | Hayır |

## Kapanan eksiklikler

| ID | İster / EK | Eksik | Kapanış (kanıt) |
|---|---|---|---|
| G-01 | İST-09 / EK-09 | Gerçek analiz için rapor üretimi; seçilebilir bölümlü PDF ve JSON indirme | Kapandı (PR #121, b380f26): seçilebilir bölümlü PDF/JSON rapor servisi, API ve arayüzü; H8-02 FE-10 gerçek yığında oluşturma/indirme — K-55, K-49 |
| G-02 | İST-09 | Gerçek analizde başarı metriklerinin gösterimi (çalıştırılabilirlik; varsa precision/recall/F1) | Kapandı (PR #121): raporda ürün metrikleri (ilk geçiş çalıştırılabilirliği, uç nokta kapsamı, LLM çağrı/token/gecikme); P/R/F1 ürün analizinde altın etiket olmadığından gösterilmez ve bu açıkça yazılır, deneylerde raporlanır (#69, #71) — K-55 |
| G-03 | İST-14 / EK-10 | Docker Compose ile bütünleşik kurulum ve belgesi | Kapandı (H8-01 #119, H8-02 #126, H8-05 #129, H8-06): Compose kurulumu, README kurulum/işletim bölümü, temiz klonda kurulum ve CI'da compose işi — K-48, K-49, K-52, K-53 |
| G-04 | İST-05 / EK-04 | Gemini canlı doğrulaması; güncel commit'te Groq yeniden doğrulaması | Kapandı (H8-03 #127, e865653): Groq, Gemini ve Ollama ile güncel commit'te gerçek üretim, iki tam koşu — K-50 |
| G-05 | İST-13 | İstem sürümü ve çağrı ayarlarının (temperature, max_tokens) çalışma bazında kaydı | Kapandı: istem sürümü ve çağrı ayarları AnalysisRun.processing_metadata'da saklanır (d1f2c46, 732b077); H8-06'da API'de generation.protocol ve llm_settings olarak sunulur — K-54 |
| G-06 | İST-12 | Bellek/CPU tüketiminin ölçülmesi ve deneylerde karşılaştırılması | Kapandı (H9-03 #133/#136, 7520c09): 9 servisin CPU/bellek ölçümü, kuyruk ve aşama süreleri, yöntemler arası karşılaştırma ve tekrarlanabilir betik (K-58). Eşzamanlı gerçek LLM kapasite sınırı ölçüldü; Hafta 10 ekip kararı |
| G-07 | İST-11 | Bütünleşik veri paylaşım politikası; istem düzeyinde kanarya testi | Kapandı (H10-03 #142): docs/architecture/veri-paylasim-politikasi.md bütünleşik politika; maddeler koddan doğrulandı (K-64). İstem kanaryası H9-04'te (K-59) |
| G-11 | İST-08 / EK-07 | BOLA/BFLA sınıflandırma ayrımı (ör. yalnızca yönetici kuralı) | Kapandı (H10-03 #142, 9ba64dd): tür referansın rol tablosundan; dayanak classification_basis alanında; deney puanlayıcısının reference_roles tanımıyla aynı — K-63. Birincil makale metriği türden bağımsız tespittir (H10-02 metrik tanımları); tür doğruluğu ikincil |
| G-14 | İST-04 / EK-01 | Kullanıcı referansında istek gövdesi tanımı (girdi doğrulama senaryoları) | Kapandı: referans şemasında isteğe bağlı request_body (ff43298, F-009, 2026-12-04); ürün yolunda gövdeli 2xx POST/PUT/PATCH gerçek sandbox'ta PASS, kalıcı regresyon testi (H10-03 #142) — K-62 |
| G-16 | İST-16 | Ürün güvenlik/test raporunda desteklenen yapılar, analiz sınırlılıkları ve bulgu güvenilirlik bilgisinin sunulması | Kapandı (PR #121): raporda kapsam (FULL/PARTIAL), sınırlılıklar (statik çözümlenebilen uçlar, bulgu sınıflarının anlamı, sandbox, P/R/F1 yokluğu) ve AST istatistikleri — K-55 |
| G-17 | İST-08 / EK-08 | Katalog dışı Bandit kuralları ve check --deploy uyarıları için bulguya özel öneri | Kapandı (H9-05 #135, f3028b8): Bandit 1.8.6'nın 75 kuralı ve Django'nun bütün security.* denetimleri kurala özgü öneri alır; genel metin yalnızca bilinmeyen kimliklere yedek; regresyon testleri (K-60) |
| G-18 | İST-13 | Uygulama sürümünün (commit/etiket) analiz kaydına yazılması | Kapandı (H10-03 #142, 271fc28): APP_VERSION/APP_COMMIT derleme argümanları analiz kaydına generation.app olarak yazılır ve API'de generation.app_version sunulur; değer yoksa dev/null — K-63 |
| G-19 | İST-16 / EK-01 | Beş metodun destek kapsamı: gövdeli başarılı (2xx) POST/PUT senaryoları yok (EK-01 kısmen) | Kapandı (G-14 ile): gövdeli başarılı POST/PUT/PATCH senaryoları üretilir ve gerçek sandbox'ta yürütülür; beş metot destek kapsamı tam — K-62 |

## Ayrıntılar

### G-01 — Gerçek analiz için rapor üretimi; seçilebilir bölümlü PDF ve JSON indirme

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (PR #121, b380f26): seçilebilir bölümlü PDF/JSON rapor servisi, API ve arayüzü; H8-02 FE-10 gerçek yığında oluşturma/indirme — K-55, K-49 |
| Mevcut davranış | Rapor sekmesi 'henüz oluşturulamıyor'; PDF/JSON yalnızca DEMO örnek verisiyle |
| Gereken davranış | Seçilen bölümlerle gerçek veriden PDF/JSON üretimi ve sahiplik denetimli indirme |
| Teknik / güvenlik / akademik etki | Yeni backend servisi ve frontend akışı / Rapor erişimi sahiplik denetimi gerektirir / Ç6 çıktısı ve final demo için zorunlu |
| Bağımlılıklar | İST-07, İST-08 verileri |
| Sonraki adım | Görev tanımı ve sorumlu üzerinde ekip kararı; ardından geliştirme |
| Gerekli doğrulama | Birim + gerçek tarayıcı E2E (seçilen/seçilmeyen bölüm, indirme, yabancı kullanıcı 404) |

### G-02 — Gerçek analizde başarı metriklerinin gösterimi (çalıştırılabilirlik; varsa precision/recall/F1)

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (PR #121): raporda ürün metrikleri (ilk geçiş çalıştırılabilirliği, uç nokta kapsamı, LLM çağrı/token/gecikme); P/R/F1 ürün analizinde altın etiket olmadığından gösterilmez ve bu açıkça yazılır, deneylerde raporlanır (#69, #71) — K-55 |
| Mevcut davranış | Metrikler yalnızca deney belgelerinde ve DEMO ekranında |
| Gereken davranış | Analiz bazında doğru hesaplanmış metrik gösterimi |
| Teknik / güvenlik / akademik etki | Metrik hesaplama ve gösterim / — / Metrik tanımlarının karışmaması gerekir (metrik-hedefleri.md) |
| Bağımlılıklar | G-01 |
| Sonraki adım | Rapor görevine dahil edilmesi |
| Gerekli doğrulama | Birim testi + E2E |

### G-03 — Docker Compose ile bütünleşik kurulum ve belgesi

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (H8-01 #119, H8-02 #126, H8-05 #129, H8-06): Compose kurulumu, README kurulum/işletim bölümü, temiz klonda kurulum ve CI'da compose işi — K-48, K-49, K-52, K-53 |
| Mevcut davranış | Compose dosyası yok |
| Gereken davranış | Tüm servislerin Compose ile başlatılması, migration, sağlık kontrolü ve kurulum belgesi |
| Teknik / güvenlik / akademik etki | Dağıtım mimarisi / Gizli değerler ve ağ yapılandırması (H8-05) / Ç7 kurulum çıktısı |
| Bağımlılıklar | — |
| Sonraki adım | H8 görevleri |
| Gerekli doğrulama | GitHub Actions'ta compose up + duman testi |

### G-04 — Gemini canlı doğrulaması; güncel commit'te Groq yeniden doğrulaması

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (H8-03 #127, e865653): Groq, Gemini ve Ollama ile güncel commit'te gerçek üretim, iki tam koşu — K-50 |
| Mevcut davranış | Gemini yalnızca yapılandırma ve kontrollü hata; Groq tarihsel |
| Gereken davranış | Her sağlayıcı için en az bir sınırlı gerçek üretim çağrısı (kayıtlı model ile) |
| Teknik / güvenlik / akademik etki | — / Anahtarlar yalnızca CI gizli değişkeninde; container'a geçirilmez / Sağlayıcı karşılaştırması iddiası için gerekli |
| Bağımlılıklar | Yetkili ücretsiz anahtar (kullanıcı) |
| Sonraki adım | H8-03 kapsamında sınırlı canlı doğrulama |
| Gerekli doğrulama | Gerçek LLM iş akışında LlmCall SUCCESS + istenen=kullanılan |

### G-05 — İstem sürümü ve çağrı ayarlarının (temperature, max_tokens) çalışma bazında kaydı

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı: istem sürümü ve çağrı ayarları AnalysisRun.processing_metadata'da saklanır (d1f2c46, 732b077); H8-06'da API'de generation.protocol ve llm_settings olarak sunulur — K-54 |
| Mevcut davranış | Yalnızca sağlayıcı/model/token/gecikme kaydedilir |
| Gereken davranış | Tekrar deney için istem sürümü ve ayarların AnalysisRun/LlmCall üzerinde saklanması |
| Teknik / güvenlik / akademik etki | Küçük şema/metaveri değişikliği / Gizli değer içermemeli / Tekrarlanabilirlik (İST-05, İST-13) |
| Bağımlılıklar | — |
| Sonraki adım | H8-04 loglama kapsamına eklenmesi (öneri) |
| Gerekli doğrulama | Birim testi + API çıktısı |

### G-06 — Bellek/CPU tüketiminin ölçülmesi ve deneylerde karşılaştırılması

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (H9-03 #133/#136, 7520c09): 9 servisin CPU/bellek ölçümü, kuyruk ve aşama süreleri, yöntemler arası karşılaştırma ve tekrarlanabilir betik (K-58). Eşzamanlı gerçek LLM kapasite sınırı ölçüldü; Hafta 10 ekip kararı |
| Mevcut davranış | Limitler uygulanıyor; gerçek tüketim kaydedilmiyor |
| Gereken davranış | Kontrollü stres testi ve kaynak tüketimi raporu |
| Teknik / güvenlik / akademik etki | Ölçüm altyapısı / — / Performans isteri için gerekli |
| Bağımlılıklar | İST-07 |
| Sonraki adım | H9-03 |
| Gerekli doğrulama | Tekrarlanabilir ölçüm betiği + rapor |

### G-07 — Bütünleşik veri paylaşım politikası; istem düzeyinde kanarya testi

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (H10-03 #142): docs/architecture/veri-paylasim-politikasi.md bütünleşik politika; maddeler koddan doğrulandı (K-64). İstem kanaryası H9-04'te (K-59) |
| Mevcut davranış | İlgili ifadeler farklı README'lere dağılmış |
| Gereken davranış | Sağlayıcıya giden veri türlerini listeleyen tek belge ve istem kanarya testi |
| Teknik / güvenlik / akademik etki | — / Gizli değer sızıntısı riskinin belgelenmesi / — |
| Bağımlılıklar | — |
| Sonraki adım | Veri paylaşım politikası belgesi; kaynak kanaryası testi H9-04'te eklendi (K-59) |
| Gerekli doğrulama | Belge incelemesi + pytest |

### G-08 — Sonuç protokolü güven sınırı (süreç dışı gözlemci)

| Alan | Değer |
|---|---|
| Durum | Açık |
| Mevcut davranış | Süreç içi nonce; çıkış kodu ↔ sonuç denetimi |
| Gereken davranış | Hedef kodun sonuç kanalına erişemediği gözlemci |
| Teknik / güvenlik / akademik etki | Sandbox mimarisi / Kötü niyetli hedef sahte PASS bildirebilir (yanlış negatif) / Güvenilirlik sınırı olarak raporlanır |
| Bağımlılıklar | İST-07 |
| Sonraki adım | #114 süreç dışı gözlemci; H9-05 §7.5 orta önemde artık risk, teslim engeli değil |
| Gerekli doğrulama | Saldırı senaryosu testi |

### G-09 — Nihai bağımsız değerlendirme (F1 ≥ 0,80; ilk geçiş ≥ %70)

| Alan | Değer |
|---|---|
| Durum | Açık |
| Mevcut davranış | Yalnızca geliştirme/kontrollü ölçümler var |
| Gereken davranış | Ekip kararıyla belirlenecek, daha önce ifşa edilmemiş ve geliştirmede kullanılmamış bir kümede yetkili tek nihai değerlendirme (H3-03 kümesi içeriği depoda açık olduğundan temiz bir saklanan küme değildir) |
| Teknik / güvenlik / akademik etki | — / — / Bilimsel hedeflerin doğrulanması için zorunlu |
| Bağımlılıklar | Ürün özelliklerinin dondurulması |
| Sonraki adım | H9-06'da yapılamadı: geliştirmede kullanılmamış küme yok, H3-03 bağımsız değil ve protokol rol ayrımı gerektirir (docs/testing/h9-06 §6). H10-02'de protokole göre küme, mühür ve tek koşu |
| Gerekli doğrulama | Dondurulmuş protokolle tek koşu |

### G-10 — Modelsiz nesne uçlarında sahiplik çıkarımı (H7-03 RDV-03…06)

| Alan | Değer |
|---|---|
| Durum | Açık |
| Mevcut davranış | Sahip/sahip olmayan vakaları gerekçeli atlanır |
| Gereken davranış | Güvenilir sahiplik bilgisiyle üretim; tahmin yok |
| Teknik / güvenlik / akademik etki | AST/fixture eşleme / Tahmin sahte bulguya yol açar (R1-a) / Kapsam sınırlılığı |
| Bağımlılıklar | İST-02 |
| Sonraki adım | Araştırma; güvenli değilse atlama korunur |
| Gerekli doğrulama | Regresyon + H7-03 yeniden ölçüm |

### G-11 — BOLA/BFLA sınıflandırma ayrımı (ör. yalnızca yönetici kuralı)

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (H10-03 #142, 9ba64dd): tür referansın rol tablosundan; dayanak classification_basis alanında; deney puanlayıcısının reference_roles tanımıyla aynı — K-63. Birincil makale metriği türden bağımsız tespittir (H10-02 metrik tanımları); tür doğruluğu ikincil |
| Mevcut davranış | Sahip olmayan kullanıcı her zaman BOLA (API1) |
| Gereken davranış | Referanstaki rol kümesine göre BFLA (API5) ayrımı |
| Teknik / güvenlik / akademik etki | Sınıflandırıcı kuralı / Yanlış OWASP kategorisi / OWASP eşleme doğruluğu |
| Bağımlılıklar | — |
| Sonraki adım | Ekip kararı: ayrım bilimsel etiketleme protokolünü ve önceki F1 değerlerini etkiler (H9-05 §9) |
| Gerekli doğrulama | Regresyon testi |

### G-12 — Hibritte yürütme sonrası ERROR veren LLM testinin ikamesi

| Alan | Değer |
|---|---|
| Durum | Açık |
| Mevcut davranış | Yalnızca yürütülemeyen adaylar ikame edilir |
| Gereken davranış | Politika kararı ve gerekirse ikinci tur ikame |
| Teknik / güvenlik / akademik etki | Hibrit politika / — / Hibrit başarı oranı |
| Bağımlılıklar | — |
| Sonraki adım | H9-04 |
| Gerekli doğrulama | Regresyon + yöntem karşılaştırması |

### G-13 — DRF DefaultRouter kökünün (/api/) AST işlem listesinde görünmesi (H7-03 AST-C)

| Alan | Değer |
|---|---|
| Durum | Açık |
| Mevcut davranış | Desteklenmeyen olarak işaretli ama işlem sayımında |
| Gereken davranış | İşlem listesinden çıkarılması veya ayrı listelenmesi |
| Teknik / güvenlik / akademik etki | AST çıktısı / — / AST precision |
| Bağımlılıklar | — |
| Sonraki adım | H9-01 |
| Gerekli doğrulama | Regresyon + AST metriği |

### G-14 — Kullanıcı referansında istek gövdesi tanımı (girdi doğrulama senaryoları)

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı: referans şemasında isteğe bağlı request_body (ff43298, F-009, 2026-12-04); ürün yolunda gövdeli 2xx POST/PUT/PATCH gerçek sandbox'ta PASS, kalıcı regresyon testi (H10-03 #142) — K-62 |
| Mevcut davranış | Gövde gerektiren başarılı POST/PUT beklentileri gerekçeli atlanır |
| Gereken davranış | Referans şemasında isteğe bağlı gövde ve doğrulaması |
| Teknik / güvenlik / akademik etki | Referans şeması (İST-03) değişikliği / Gövde içeriği uydurulmamalı / Girdi doğrulama kapsamı |
| Bağımlılıklar | İST-03 |
| Sonraki adım | Şema önerisi ve ekip kararı |
| Gerekli doğrulama | Şema testi + E2E |

### G-15 — Önceki izlenebilirlik belgelerinde İST başlıklarının orijinal issue'larla uyuşmaması

| Alan | Değer |
|---|---|
| Durum | Açık |
| Mevcut davranış | H7-02/H7-05 izlenebilirlik tablolarında örn. İST-12 'Celery', İST-13 'Ekranlar', İST-15 'Değerlendirme' olarak geçer |
| Gereken davranış | Kanonik başlıklar (#1–#16) kullanılması |
| Teknik / güvenlik / akademik etki | — / — / İzlenebilirlik tutarlılığı |
| Bağımlılıklar | — |
| Sonraki adım | Bu matris kanonik kaynaktır; eski belgeler tarihsel kayıt olarak korunur, final raporda kanonik başlıklar kullanılır |
| Gerekli doğrulama | Belge incelemesi |

### G-16 — Ürün güvenlik/test raporunda desteklenen yapılar, analiz sınırlılıkları ve bulgu güvenilirlik bilgisinin sunulması

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (PR #121): raporda kapsam (FULL/PARTIAL), sınırlılıklar (statik çözümlenebilen uçlar, bulgu sınıflarının anlamı, sandbox, P/R/F1 yokluğu) ve AST istatistikleri — K-55 |
| Mevcut davranış | Bilgiler belgelerde ve bulgu ekranında; ürün raporu yok |
| Gereken davranış | G-01 raporunun kapsam ve güvenilirlik bölümü içermesi |
| Teknik / güvenlik / akademik etki | Rapor içeriği / Kesin olmayan sonuçların yanlış yorumlanması önlenir / İST-16 altıncı kabul koşulu |
| Bağımlılıklar | G-01 |
| Sonraki adım | G-01 görev tanımına eklenmesi |
| Gerekli doğrulama | Rapor içeriği testi |

### G-17 — Katalog dışı Bandit kuralları ve check --deploy uyarıları için bulguya özel öneri

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (H9-05 #135, f3028b8): Bandit 1.8.6'nın 75 kuralı ve Django'nun bütün security.* denetimleri kurala özgü öneri alır; genel metin yalnızca bilinmeyen kimliklere yedek; regresyon testleri (K-60) |
| Mevcut davranış | BANDIT_GENERIC / CHECK_DEPLOY genel metni |
| Gereken davranış | Her bulgu türü için özel, uygulanabilir öneri |
| Teknik / güvenlik / akademik etki | Öneri kataloğu genişletmesi / Genel öneri düzeltmeyi yönlendirmez / EK-08 kabulü |
| Bağımlılıklar | — |
| Sonraki adım | Gözlenen kuralların kataloğa eklenmesi; kalanlar için kurala göre şablon |
| Gerekli doğrulama | Birim testi: bilinen her kural özel anahtar alır |

### G-18 — Uygulama sürümünün (commit/etiket) analiz kaydına yazılması

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (H10-03 #142, 271fc28): APP_VERSION/APP_COMMIT derleme argümanları analiz kaydına generation.app olarak yazılır ve API'de generation.app_version sunulur; değer yoksa dev/null — K-63 |
| Mevcut davranış | Model, istem sürümü, çağrı ayarları, protokol, güvenlik politikası ve AST analizörü sürümleri kaydedilir; uygulama commit'i kaydedilmez (deney raporları commit ile verilir) |
| Gereken davranış | İmaj derlemesinde sürüm/commit bilgisinin üretilip analiz kaydına yazılması |
| Teknik / güvenlik / akademik etki | Derleme argümanı + kayıt alanı / — / Ürün analizlerinin hangi sürümle üretildiğinin izlenmesi |
| Bağımlılıklar | — |
| Sonraki adım | v1.0 sürüm teslimiyle birlikte (H10-05) |
| Gerekli doğrulama | Birim testi + API çıktısı |

### G-19 — Beş metodun destek kapsamı: gövdeli başarılı (2xx) POST/PUT senaryoları yok (EK-01 kısmen)

| Alan | Değer |
|---|---|
| Durum | Kapandı — Kapandı (G-14 ile): gövdeli başarılı POST/PUT/PATCH senaryoları üretilir ve gerçek sandbox'ta yürütülür; beş metot destek kapsamı tam — K-62 |
| Mevcut davranış | Beş metot AST'de çözümlenir ve yürütülür; kullanıcı projelerinde POST/PUT yalnızca gövdesiz/olumsuz beklentilerle sınanır |
| Gereken davranış | G-14 (istek gövdesi tanımı) ile gövdeli senaryoların desteklenmesi |
| Teknik / güvenlik / akademik etki | Referans şeması ve üretim / Girdi doğrulama açıkları kapsam dışı kalabilir / İST-16 ikinci kabul koşulu (beş metot destek kapsamı) |
| Bağımlılıklar | G-14 |
| Sonraki adım | G-14 ile birlikte kapanır |
| Gerekli doğrulama | Gövdeli POST/PUT senaryolarının gerçek yürütmesi |


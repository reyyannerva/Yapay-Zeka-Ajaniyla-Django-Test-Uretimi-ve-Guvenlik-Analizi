# Hafta 1–7 Issue Denetimi

Kapsam: 44 haftalık issue (#17–#50, #52–#57, #76). Tüm görev ve kabul maddeleri
[issue-maddeleri.csv](issue-maddeleri.csv) dosyasındadır (968 madde; GitHub'da yalnızca 58'inin kutusu
işaretli).

**Doğrulama derinliği (dürüst sınır):** Bu denetimde değerlendirme **issue düzeyinde** yapıldı (çıktının varlığı,
testler, CI kanıtı ve bilinen bulgular). 968 maddenin her biri tek tek yeniden doğrulanmadı. Madde bazında
doğrulama yol haritasında ayrı bir iştir (F-018).

Durum: **K** karşılandı · **KS** karşılandı, önemli sınırlılık var · **KI** kısmi.

| Issue | Konu | Durum | Güncel sınırlılık / bulgu |
|---|---|---|---|
| #17 H1-01 İsterler | K | — |
| #18 H1-02 Mimari | K | Tasarım ↔ uygulama farkı: rapor modülü yok |
| #19 H1-03 Docker/güvenlik/rapor akışı | KS | Akıştaki raporlama uygulanmadı |
| #20 H1-04 Use-case | KS | Rapor indirme kullanım durumu uygulanmadı |
| #21 H1-05 AI pipeline | K | Pipeline'daki "araç çağırmalı ajan" fikri tek istemli üretim olarak uygulandı |
| #22 H1-06 Yükleme/AST/referans akışı | K | İzinli dizin kaynağı API'de yok |
| #23 H2-01 Figma | K | — |
| #24 H2-02 Şema ve veri sözlüğü | K | `coverage_percent` ve `Report` kullanılmıyor |
| #25 H2-03 Figma (rapor ekranları) | KS | Rapor ekranları uygulanmadı |
| #26 H2-04 ER, teknoloji, prototip | K | — |
| #27 H3-01 Fixture ve senaryo | KS | PyGoat senaryosu yok |
| #28 H3-02 EDA | K | — |
| #29 H3-03 Bağımsız küme ve ground truth | KS | Küme sonradan üretici girdisi oldu; bağımsızlık yok (F-002) |
| #30 H3-04 Kural tabanlı baseline | K | — |
| #31 H3-05 LLM denemesi | KS | İstem şablonu pk'sız rota hatası bu dönemden (F-001); model ikamesi (Llama → gpt-oss) |
| #32 H3-06 İlk metrikler | KS | Mutasyon ölçülmedi; senaryo F1 formdaki eşleştirme koşullarını uygulamıyor (F-006) |
| #33 H4-01 Modeller | K | — |
| #34 H4-02 Kimlik doğrulama | K | JWT toleransı süreç içi önbellek |
| #35 H4-03 Proje yükleme | K | — |
| #36 H4-04 Analiz/referans API | K | — |
| #37 H4-05 Swagger/Postman | K | — |
| #38 H4-06 Ortam ve güvenlik | KS | `.env.example` sandbox/izin listesi değişkenlerini içermiyor |
| #39 H5-01 Proje frontend | K | — |
| #40 H5-02 Analiz frontend | KS | Rapor ekranı demo verisiyle |
| #41 H5-03 CRUD entegrasyonu | K | — |
| #42 H5-04 Üretim deneyleri | KS | Doğrudan LLM referans doğrulamasız koşulu yok (F-005) |
| #43 H5-05 Karşılaştırma | KS | Aynı; küçük geliştirme kümesi |
| #44 H5-06 Demo | KS | Demo fixture kusuru H7-05'te giderildi |
| #45 H6-01 AI servisi | K | İstem rota hatası ürüne taşındı (F-001) |
| #46 H6-02 Hata yönetimi | K | — |
| #47 H6-03 Kayıt | KS | İstem sürümü/ayar kaydı yoktu (bu dalda giderildi); test edilen commit yok |
| #48 H6-04 Doğrulama | KS | Tehlikeli çağrı politikası yok (F-004) |
| #49 H6-05 Hata analizi | K | Mühürlü küme sonuçları analize dahil |
| #50 H6-06 Uçtan uca | K | — |
| #76 H6-07 AST motoru | K | Router kökü (G-13) |
| #52 H7-01 MVP entegrasyonu | K | Güncel gerçek sağlayıcı yalnızca Ollama |
| #53 H7-02 Güvenlik ve yürütme | KS | Güven sınırı #114 |
| #54 H7-03 Sürpriz girdiler | K | Teşhis için kaynak kod/gerekçe saklanmamıştı |
| #55 H7-04 İster tablosu | KS | "İlk geçiş hedefine ulaşıldı" ifadesi MVP LLM yolunu temsil etmiyor (F-007) |
| #56 H7-05 Hata giderme | K | — |
| #57 H7-06 Demo ve teslim | KS | Demo kural tabanlı; canlı LLM yok |

Tasarım ↔ uygulama farklarının özeti: raporlama (PDF/JSON, rapor ekranları, `Report` modeli), kapsam metriği,
dağıtım (Compose, canlı bağlantı) ve stres testi tasarımda var, uygulamada yok.

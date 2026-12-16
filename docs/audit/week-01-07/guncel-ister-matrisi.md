# Güncel İster Gerçekleşme Matrisi (denetim sonrası, 2026-12-16)

Hafta 7 anlık görüntüsü değiştirilmedi: `docs/integration/h7-04/`. Bu tablo, `origin/main` (`39d5ae5`, #119/#120/#122
birleşik) + bu dal (PR #118, **birleştirilmedi**) üzerindeki kanıta göredir. Açık PR'lardaki iş (#121) "birleşmiş"
sayılmaz.

Durum sözlüğü: **DOĞRULANMIŞ TAMAM** (VERIFIED COMPLETE) · **UYGULANDI, TAM DOĞRULANMADI** (IMPLEMENTED BUT NOT FULLY
VERIFIED) · **KISMİ** (PARTIAL) · **EKSİK** (MISSING) · **ENGELLİ** (BLOCKED) · **SONRAKİ AŞAMAYA ONAYLI** (APPROVED FOR A
LATER PHASE). "Doğrulanmış" yalnızca geliştirme verisi ve CI/Compose kanıtıyla; nihai bağımsız değerlendirme
yapılmadı (Hafta 9–10, ekip onayıyla).

## Ana isterler (16)

| İster | Durum | Kanıt (bu denetim) | Kalan |
|---|---|---|---|
| İST-01 Proje yükleme | DOĞRULANMIŞ TAMAM | Compose yük testi L4: ~20 MB arşiv 201/VALID (49761065833); 52 MB → 413 `payload_too_large` (49766258801, 49767392164) | İzinli dizin kaynağı API'de yok (sınırlılık) |
| İST-02 Kaynak kod analizi | DOĞRULANMIŞ TAMAM | AST yol F1 0,984, metot F1 1,000 (`experiments/ast_accuracy`); PyGoat 38 uç / 41 işlem çıkarıldı | — |
| İST-03 Referans gereksinimler | DOĞRULANMIŞ TAMAM | Proje referansı + istek gövdesi; çakışma denetimi gövdeyi içerir | — |
| İST-04 Otomatik test üretimi | UYGULANDI, TAM DOĞRULANMADI | Geliştirmede ilk geçiş: kural 0,949, v5 0,960, hibrit 0,960, 1.5B direct-v2 0,838 (≥ %70); PyGoat gerçek yürütme (5 yöntem) | Nihai bağımsız değerlendirme; F-031 engellemesi ekip kararı |
| İST-05 Model sağlayıcı yönetimi | KISMİ | Ollama 5 modelle ölçüldü (qwen2.5-coder 1.5B/3B/7B, llama3.1:8b, deepseek-coder 6.7b); yedeğe düşüş testli | Groq/Gemini canlı doğrulaması ENGELLİ (anahtar yok) |
| İST-06 Test doğrulama | DOĞRULANMIŞ TAMAM | 76 doğrulayıcı testi; F-031 aktör denetimi kaydediliyor (kural tabanlıda 0 ret) | Aktör engellemesi ekip onayı |
| İST-07 İzole yürütme | KISMİ | Ağsız, salt-okunur, cap-drop, socket proxy (Compose E2E-07); #114 açık | **#114 güven sınırı kısmen hafifletildi; tam çözülmüş sayılmaz** (süreç dışı gözlemci, H9-05) |
| İST-08 Güvenlik analizi | UYGULANDI, TAM DOĞRULANMADI | Senaryo F1 (geliştirme, 64 mutant, F-033 sonrası): kural 0,962, v5 0,962, hibrit 0,944, direct-v2 0,923, bilimsel 0,950; F-030 yönlendirme semantiği | EK-08 katalog dışı öneri; nihai F1 |
| İST-09 Raporlama | KISMİ | Ürün: canlı yürütme, bulgu listesi | PDF/JSON rapor #121'de (açık, CI yeşil, ekip incelemesi bekliyor) |
| İST-10 Sistem güvenliği ve izolasyon | DOĞRULANMIŞ TAMAM | Compose güvenlik probları 9/9, sahiplik 404/anonim 401, kilitleme, hız sınırı (#120) | — |
| İST-11 Veri gizliliği | KISMİ | Gizli değer taraması CI'da; yerel model seçeneği ölçüldü | Bütünleşik veri paylaşım politikası belgesi (G-07) |
| İST-12 Performans | UYGULANDI, TAM DOĞRULANMADI | Gecikme p50/p95, token, Ollama belleği (MODEL_SELECTION_DECISION.md §2.4); Compose yük L1 320 okuma 0 hata p95 ≤ 20,8 ms; 3 paralel analiz ≤ 8,3 s; Redis kesintisinde 503 (F-034) | Kapasite iddiası yok (sınırlı CI ölçümü) |
| İST-13 İzlenebilirlik | UYGULANDI, TAM DOĞRULANMADI | İstem sürümü, sıcaklık, max_tokens, yöntem protokolü çalışma bazında kaydediliyor; aktör ilişkisi kaydı (F-033) | Ekranda gösterim #121'e bağlı |
| İST-14 Sürdürülebilirlik ve taşınabilirlik | DOĞRULANMIŞ TAMAM | Docker Compose (#119); H8-01 tam geçti (49761065833: analiz 11/11, yeniden başlatma 11/11, kalıcılık 5/5) | F-032 zamanlama duyarlı gözlem (ara sıra) |
| İST-15 Test edilebilirlik | DOĞRULANMIŞ TAMAM | CI: backend, frontend, gerçek sandbox E2E, gerçek Ollama (a69f417 yeşil) | — |
| İST-16 Kapsam ve güvenilirlik | KISMİ | Uç nokta kapsamı 33/35; satır kapsamı %89–100 (geliştirme) | Ürün raporunda kapsam/güvenilirlik (#121) |

**Sayım (16):** Doğrulanmış tamam 7 · Uygulandı, tam doğrulanmadı 4 · Kısmi 5 · Eksik 0 · Engelli 0 (İST-05'in bulut
bölümü engelli) · Sonraki aşamaya onaylı 0. Hafta 7'den farkı: İST-14 kısmi → doğrulanmış tamam; İST-07 tamam →
kısmi (#114 açık olduğu için daha tutucu); İST-04/08/12/13 kanıtı güçlendi ama nihai doğrulama yok.

## Ek gruplar (10)

| Ek | Durum | Not |
|---|---|---|
| EK-01 Beş HTTP metodu | UYGULANDI, TAM DOĞRULANMADI | Gövdeli POST 201 (SIP-21, KRS-22) ve PUT 200 senaryoları geliştirmede yürütüldü |
| EK-02 Hesap kilitleme | DOĞRULANMIŞ TAMAM | — |
| EK-03 SMTP şifre sıfırlama | DOĞRULANMIŞ TAMAM | Compose SMTP 3/3 |
| EK-04 Groq + LiteLLM Gemini/Ollama | ENGELLİ | Bulut anahtarı yok; Ollama doğrulandı |
| EK-05 Kural tabanlı yedek | DOĞRULANMIŞ TAMAM | — |
| EK-06 Canlı takip + ETA | DOĞRULANMIŞ TAMAM | — |
| EK-07 Doğrulanmış/olası/belirsiz ayrımı | DOĞRULANMIŞ TAMAM | — |
| EK-08 Bulguya özel öneri | KISMİ | Katalog dışı bulgular genel öneri alıyor |
| EK-09 Seçilebilir PDF bölümleri | UYGULANDI, TAM DOĞRULANMADI | #121 (Merve), açık; birleşme ekip onayı |
| EK-10 Docker Compose kurulumu | DOĞRULANMIŞ TAMAM | #119 + H8-01 |

**Sayım (10):** 6 doğrulanmış tamam · 2 uygulandı, tam doğrulanmadı · 1 kısmi · 1 engelli.

## Öneri çıktıları (7)

| Çıktı | Durum | Not |
|---|---|---|
| Ç1 Çalışan web prototipi | DOĞRULANMIŞ TAMAM | Compose yığını; tarayıcı E2E (#122) |
| Ç2 Üretim modülleri + çalıştırılabilir Pytest | UYGULANDI, TAM DOĞRULANMADI | Ürün test paketi dışa aktarımı #121'e bağlı |
| Ç3 Etiketli küme (PyGoat + fixture) | KISMİ | PyGoat geliştirme bölümü (24 kural, 37 rol beklentisi) hazır; nihai bölüm ayrıldı, açılmadı; bağımsız nihai etiketleme ekip kararı |
| Ç4 Deneysel değerlendirme raporu | KISMİ | Geliştirme ölçümleri (mutasyon, kapsam, kaynak, F1) var; nihai bağımsız koşu Hafta 9–10 |
| Ç5 Tasarım ve veritabanı belgeleri | DOĞRULANMIŞ TAMAM | — |
| Ç6 Güvenlik ve test raporları (birim, entegrasyon, stres) | UYGULANDI, TAM DOĞRULANMADI | Sınırlı yük/eşzamanlılık (L1–L5) var; tam stres testi değil |
| Ç7 Docker, API belgesi, kılavuz, v1.0, video, sunum | KISMİ | Docker + OpenAPI var; kılavuz/video/v1.0/sunum Hafta 10 |

**Nicel hedefler:** İlk geçiş ≥ %70 ve senaryo F1 ≥ 0,80 geliştirme verisinde tüm ana yöntemlerde karşılanıyor (F1
0,923–0,962; direct-v2'de 23 senaryo kanıtsız, ayrıca raporlanır). **Nihai bağımsız koşulda doğrulanmadı.**

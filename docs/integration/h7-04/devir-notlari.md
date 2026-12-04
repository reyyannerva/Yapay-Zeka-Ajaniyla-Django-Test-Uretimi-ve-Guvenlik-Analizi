# H7-04 Devir Notları

## 1. H7-06 (#57) — Canlı demo ve MVP doğrulaması için

### Gösterilebilir, gerçek ortamda doğrulanmış akışlar

| Akış | Kanıt | Not |
|---|---|---|
| Kayıt/giriş, 3 hatalı denemede 15 dk kilit, SMTP ile şifre sıfırlama | K-20, K-21 | Demo'da yerel SMTP yakalayıcı veya konsol backend'i kullanılır; dış e-posta yok |
| Arşiv yükleme, referans JSON yükleme ve doğrulama | K-01, K-07, K-02 | Demo verisi: `docs/demo/h7-05/demo-verileri/` (v2); H5-06 sürümü sandbox'ta fixture hatası verir |
| Gerçek AST analizi (beş metot, belirsizlik kodları) | K-03, K-05 | |
| Üç üretim yöntemi; istenen/kullanılan sağlayıcı-model; fallback | K-11, K-29, K-44 | Canlı LLM: yalnızca Ollama `qwen2.5-coder:1.5b` güncel olarak doğrulandı |
| Doğrulama ve en fazla bir düzeltme; hibrit ikamesi (`hybrid_replaced`) | K-12, K-33 | |
| Gerçek Docker sandbox yürütmesi, canlı ilerleme ve ETA | K-13, K-16, K-32 | Demo makinesinde Docker gerekir; yoksa CI kanıtı ve ekran görüntüleri gösterilir |
| Güvenlik bulguları (Bandit, check --deploy, davranışsal), VERIFIED/POSSIBLE/UNCERTAIN, OWASP, öneri | K-15, K-42, K-05 | H7-05 sonrası etiketli alt kümede FP = 0 |
| Kullanıcı yalıtımı (başkasının kaydına 404) | K-23 | |

### Tamamlanmış gibi gösterilmemesi gerekenler

- **PDF/JSON rapor indirme ve seçilebilir PDF bölümleri (EK-09):** gerçek analizde yok. DEMO ekranındaki JSON
  indirme örnek veridir, PDF düğmesi devre dışıdır.
- **Docker Compose ile kurulum (EK-10):** yok; Hafta 8'de planlı.
- **Gemini canlı üretimi; güncel Groq doğrulaması (EK-04):** yok; Groq başarısı tarihseldir (H6-06).
- **Başarı metriklerinin (F1, çalıştırılabilirlik) ürün içinde gösterimi:** yok. Metrikler geliştirme
  deneylerine aittir, nihai değerlendirme değildir.

### Güncel gerçekleşme dağılımı

Ana isterler (16): 7 tamamlandı (%43,75) · 9 kısmen (%56,25) · 0 başlanmadı · 0 doğrulanamadı.
Ek gruplar (10): 5 tamamlandı · 3 kısmen · 2 başlanmadı. Kaynak: [ozet.json](ozet.json).

### Demo teslim engelleri

Yok. Demo verisi v2 gerçek Docker'da `COMPLETED` (H7-05). Demo sırasında kısmen tamamlanan isterlerin eksik
kısımları açıkça söylenmelidir.

## 2. Gelecek kapsamlı geriye dönük denetim birikimi (resmî matristen ayrıdır)

| # | Alan | Konu | Kaynak |
|---|---|---|---|
| D-01 | Hafta 1–7 kabul kriterleri | Kapanmış haftalık issue'ların kutucukları GitHub'da işaretsiz; issue bazında kabul kanıtı denetimi | GitHub issue gövdeleri |
| D-02 | İzlenebilirlik | Önceki entegrasyon belgelerinde İST başlıklarının orijinal issue'larla uyuşmaması (G-15); tarihsel belgeler korunur | H7-02/H7-05 `izlenebilirlik.md` |
| D-03 | Deney yöntemi | Mühürlü H3-03 kümesi H3-04/H3-05'te üretici girdisi, H3-06'da değerlendirme; içeriği depoda açık; ürün sample_app için çalışma zamanında okur. Temiz saklanan küme kararı | `metrik-hedefleri.md` §4 |
| D-04 | Deney yöntemi | Mutasyon skoru hedefi (≥ %50) ölçülmedi | README "Deneysel Değerlendirme" |
| D-05 | Kapsam | README'de temel hedef uygulama PyGoat; kullanılmadı | README |
| D-06 | Güvenlik | Runner güven sınırı (#114); BOLA/BFLA ayrımı (G-11) | H7-05 devir A1, A3 |
| D-07 | Üretim kalitesi | Küçük yerel modelde DIRECT_LLM 16/34; UNVERIFIABLE oranı | K-05 |
| D-08 | Sağlayıcı doğrulama | Gemini hiç canlı doğrulanmadı | EK-04 |
| D-09 | API tutarlılığı | Liste filtrelerinde yabancı kimlik 404 (H7-05); diğer filtrelerin aynı kurala uyumu | H7-05 R1-c |
| D-10 | Dağıtım | Compose, sağlık kontrolleri, çok süreçli JWT tolerans önbelleği (Redis) | EK-10, H7-05 A6 |
| D-11 | Belgeleme | Bütünleşik veri paylaşım politikası (G-07); H6-07 belgesindeki H7-05 öncesi ifadeler | İST-11, K-06 |
| D-12 | Teknik borç | AST router kökü (G-13); hibrit yürütme sonrası ikame (G-12); modelsiz sahiplik (G-10) | H7-05 devir A2, A4, A5 |
| D-13 | Kapsam | Gövdeli girdi doğrulama senaryoları (G-14); izinli dizin kaynağının API'de olmaması | İST-04, İST-01 |
| D-14 | Güvenlik raporlama | Katalog dışı bulgulara genel öneri (G-17); ürün raporunda kapsam bilgisi (G-16) | EK-08, İST-16 |

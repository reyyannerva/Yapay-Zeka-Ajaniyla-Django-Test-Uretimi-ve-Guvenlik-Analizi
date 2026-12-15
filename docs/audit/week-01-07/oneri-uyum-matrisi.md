# Öneri Formu Uyum Matrisi

Kaynak: ders öneri formu (5 sayfa; depoya eklenmedi — kişisel bilgi içerir). Durum: **Uygun**, **Kısmi**,
**Yok**, **Sapma** (yapıldı ama formdaki tanımdan farklı). Taban: `main` @ `aef5f1c`.

## 0. Faz II güncellemesi (dal `docs/week-01-07-retrospective-audit`; aşağıdaki tablolar `aef5f1c` anlık görüntüsüdür)

Tümü **geliştirme** verisinde; mühürlü H3-03 kümesi ve nihai küme kullanılmadı. Nihai değerlendirme
[nihai-kume-protokolu.md](nihai-kume-protokolu.md) ile ayrı yapılacak.

| Taahhüt | Önceki durum | Güncel kanıt | Güncel durum |
|---|---|---|---|
| İlk geçiş ≥ %70 | Kısmi | Geliştirme (36 test): kural tabanlı 35/35; scaffold-v5 35/36; direct-v2 29/36; korpus (49): kural 49/49, direct-v2 42/49 | Geliştirmede karşılanıyor; nihai ölçüm yok |
| Güvenlik F1 ≥ 0,80 | Doğrulanmadı | `scenario_score_v1` (eksik kanıt TN sayılmaz) siparis+kurs: tüm yöntemlerde FP=0; pozitif örnek sayısı 2 → F1 istatistiksel olarak anlamlı değil | Ölçüm aracı var; yeterli pozitif yok |
| Mutasyon ≥ %50 | Yok | `mutation_ops_v1`, 54 eşdeğer olmayan mutant: kural 0,907; direct-v2 0,870; hibrit 0,870; scaffold-v5 0,778 | Geliştirmede karşılanıyor |
| Endpoint keşfi | — | AST ↔ çalışma zamanı URL çözümleyicisi, 15 uygulama: yol F1 0,984, işlem F1 1,000, izin kümesi 99/100 (0 yanlış) | Ölçüldü (iyimser üst sınır; PyGoat'ta kanıt zayıf) |
| Endpoint kapsamı | Yok | `endpoint_coverage_v1`: kural tabanlı 16/16; LLM varyantları 0,842–0,938 (geliştirme) | Ölçüldü |
| Kod güvenlik politikası (F-004) | Yok | `generated_code_policy_v1`; kayıtlı koşularda meşru test reddi yok | Uygun |
| "Referans doğrulaması olmadan" doğrudan LLM | Sapma | `GENERATION_DIRECT_LLM_REFERENCE_FILTER=false` (F-005); bilimsel direct-v2 28/34 | Uygun (deney yolu) |
| Senaryo sayısı / çeşitlilik | Kısmi | 258 tekil rol düzeyi senaryo, 13 uygulama ailesi, 5 metot, 4 rol | Geliştirmede karşılanıyor |
| PyGoat | Yok | Sabitlenmiş commit üzerinde statik tarama yapıldı; çalıştırma engelli (bağımlılıklar + fixture yok) | Kısmi |
| Kod kapsamı, kaynak tüketimi | Yok | Değişmedi | Yok |

## 1. Nicel hedefler (formdaki tanımlarla)

| Taahhüt | Formdaki tanım | Mevcut ölçüm | Durum |
|---|---|---|---|
| İlk geçiş çalıştırılabilirlik ≥ %70 | Düzeltme olmadan anlamlı sonuç veren test / **toplam üretilen test**; geçerli FAIL dahil | MVP, eşleştirilmiş 34 vaka (H7-05 koşusu): kural tabanlı 32/32; **doğrudan LLM 14/32 (%43,8)**; hibrit 25/32 (%78,1; kural tabanlı ikame içerir). H3-06 (MVP öncesi, n=18): %100 | Kısmi: doğrudan LLM MVP'de hedefin altındaydı; bu dalda pytest_v2 ile geliştirme verisinde 26/32 (%81,3), nihai değil. H7-04'teki "geliştirmede ulaşıldı" ifadesi MVP yolu için yanıltıcıdır |
| Güvenlik F1 ≥ 0,80 | **Senaryo düzeyi**; endpoint, açıklık türü, beklenen davranış ve test kanıtı eşleşmeli; aynı bulgu bir kez; negatif örnekler | H3-06: 0,80 (senaryo FAIL/PASS; **açıklık türü eşlemesi uygulanmadı**). H5-05 geliştirme: 1,00. H7-05: 1,00 (bulgu düzeyi, 8 etiket) | Doğrulanmadı: formdaki dört koşullu eşleştirmeyle hiç ölçülmedi |
| Mutasyon skoru ≥ %50 | Kontrollü modüllerde öldürülen eşdeğer olmayan mutant oranı | Harness yok | Yok |
| Endpoint kapsamı | En az bir geçerli testle kapsanan / keşfedilen desteklenen endpoint | Hesaplanmıyor | Yok |
| Kod kapsamı | — | `AnalysisRun.coverage_percent` alanı var; hiç doldurulmuyor | Yok |
| Gecikme, token | — | `LlmCall` kaydı | Uygun |
| Yürütme maliyeti / kaynak tüketimi | Token ve maliyet; kaynak tüketimi sonuçları | Token var; maliyet ve CPU/bellek tüketimi yok | Kısmi |

## 2. Yöntem taahhütleri

| Taahhüt | Durum | Kanıt / not |
|---|---|---|
| AST ile statik analiz; kod çalıştırılmaz | Uygun | H6-07, H7-05 |
| İlk sürümde Django view, APIView, GET/POST, temel izinler; dinamik yapılar raporlanır | Uygun (genişletildi: beş metot) | Raporlama kısmı ürün raporu olmadığından eksik |
| Referans JSON bağımsız; ground-truth etiketleri modele verilmez | Uygun | Proje referansı yolu |
| MVP birincil model: Groq açık ağırlıklı | Kısmi | Groq gerçek çağrıları tarihsel; güncel CI Ollama. Formdaki diyagram "Llama 3.3 70B"; erişilemediği için `gpt-oss-120b` kullanıldı |
| Gemini karşılaştırması, Ollama (koşullu: zaman/donanım) | Kısmi | Ollama gerçek; Gemini canlı yok |
| API/kota sorununda kural tabanlı | Uygun | |
| Yürütme öncesi sözdizimi, yapı, referans uyumu | Uygun | Kod **güvenlik politikası** denetimi yok (bulgu F-004) |
| İzole Docker: süre, kaynak, ağ, yetki | Uygun | Güven sınırı #114 |
| En fazla bir teknik düzeltme; hedef ve referans değişmez | Uygun | |
| Gerçek açığı gösteren FAIL hatalı üretim sayılmaz | Uygun | |
| Bandit, check --deploy, yetki testleri; doğrulanmış/olası/belirsiz | Uygun | |
| **"Referans doğrulaması olmadan" doğrudan LLM** ile hibrit karşılaştırması | **Sapma** | Üründeki DIRECT_LLM da referansla doğrulanıyor ve doğrulanamayan test yürütülmüyor. H3-05/H5 deneyleri ayrıca incelenmeli. Referans doğrulamasının etkisi ayrıştırılamıyor (F-005) |
| Referans ve ek doğrulamanın etkisi incelenecek | Yok | Yukarıdaki sapmaya bağlı |
| 30–40 pozitif/negatif senaryo; bağımsız gözden geçirme; son değerlendirmeden önce sabitleme | Kısmi | 38 kontrollü fixture senaryosu; **PyGoat senaryosu yok**; nihai küme bağımsızlığını yitirdi |
| Model, istem, sürüm, ayarlar kaydedilir | Kısmi → bu dalda iyileştirildi | `pytest_v2` ile istem sürümü ve ayarlar çalışma kaydına yazılıyor; commit/sürüm yok |
| PyGoat hedef proje olarak | Yok | Yalnızca `benchmarks/pygoat/README.md` planı |

## 3. İsterler (İST-01…16)

Form metinleri GitHub issue'larıyla uyumludur; issue'lar bazı maddeleri genişletir (beş metot, ek özellikler).
Güncel durum: [guncel-ister-matrisi.md](guncel-ister-matrisi.md).

## 4. Çıktılar

| Çıktı | Durum | Eksik |
|---|---|---|
| Ç1 Çalışan web prototipi | Uygun | Rapor ekranı üretmiyor |
| Ç2 Üretim modülleri ve **çalıştırılabilir Pytest dosyaları** | Kısmi | Modüller var; deney çıktıları depoda, ürün test paketi dışa aktarımı yok |
| Ç3 Etiketli küme (PyGoat + fixture, ≈30–40) | Kısmi | PyGoat yok; bağımsız nihai küme yok |
| Ç4 Deneysel değerlendirme raporu | Kısmi (Hafta 9–10) | Mutasyon, kapsam, kaynak tüketimi yok |
| Ç5 Tasarım ve veritabanı belgeleri | Uygun | Figma'daki rapor ekranları uygulanmadı |
| Ç6 Güvenlik ve test raporları (birim, entegrasyon, **stres**) | Kısmi | Stres testi yok (Hafta 9 #66) |
| Ç7 Docker dosyaları, API belgeleri, kılavuz, v1.0, video, sunum | Kısmi (Hafta 8–10) | Compose yok; kılavuz/video/v1.0 yok |

## 5. İş planı ve diğer taahhütler

| Taahhüt | Durum |
|---|---|
| İP1: use-case, mimari, AI pipeline, **≥3 hata dallı akış** | Uygun (akış diyagramlarında hata dalları var) |
| İP1: Figma ≥6 ekran, ER, şema, veri sözlüğü, EDA, baseline | Uygun |
| İP2: DB, kimlik, API, Swagger/Postman, .env.example, CRUD, 2–3 deney, MVP | Uygun (.env.example eksik değişkenler içeriyor) |
| İP3: Docker dağıtımı, log, **canlı demo bağlantısı** | Henüz (Hafta 8). "Canlı demo bağlantısı" için görev ve ortam planı gerekli |
| İP4: birim, entegrasyon, stres, güvenlik, uç durum testleri; rapor, kılavuz, video, v1.0 | Henüz (Hafta 9–10) |
| Risk B planı: kayıtlı demo videosu | Hafta 10 |
| Risk: hedeflere ulaşılamazsa küme değiştirilmeden raporlanır | İlke korunmalı |
| Kazanım: bulgular yeterliyse öğrenci bildirisi; açık kaynak | İsteğe bağlı |

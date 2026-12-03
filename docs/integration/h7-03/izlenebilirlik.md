# H7-03 İzlenebilirlik (Issue #54)

Issue #54'te 19 madde (T01–T19), 10 kabul kriteri (AC01–AC10) ve 7 ilgili ister var.

Durum değerlendirmesi değerlendirme görevinin kendisine aittir. Değerlendirmenin bulduğu ürün kusuru, kriterin
karşılanmadığı anlamına gelmez; kusurlar [hata-kayitlari.md](hata-kayitlari.md) üzerinden H7-05'e devredilmiştir.

Kısaltmalar:
- `X` = `experiments/h7_03_surprise_inputs/`
- `TS` = [test-sonuclari.md](test-sonuclari.md)
- Nihai koşu: [47174330029](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47174330029), commit `0a479da`.

## Yapılacaklar

| # | Madde | Uygulama ve kanıt | Durum |
|---|---|---|---|
| T01 | Ayrı sürpriz havuz; Hafta 10 kümesi dahil değil | 4 yeni aile + 2 gözlem fixture'ı (`X/fixtures`). Mühürlü `test_set.json` açılmadı; bayt özeti önce/CI/sonra doğrulandı | Tamamlandı |
| T02 | Daha önce kullanılmamış uç/proje; farklı URL, view, kimlik ve izin yapıları | `@api_view`, düz Django view, `re_path`, iç içe `include`, `include(list)`, APIView, generic view, ModelViewSet, router, liste/ayrıntı `@action`, Django CBV, dinamik yol, dinamik izin, `authentication_classes=[]` | Tamamlandı |
| T03 | 5 metot için pozitif ve negatif | Manifest: GET 21, POST 7, PUT 5, PATCH 4, DELETE 4 senaryo. 34 pozitif, 34 negatif, 22 karma. Gerçek PASS/FAIL ile hedefe ulaşan 5 metot (B, C, D) | Tamamlandı |
| T04 | Eksik/geçersiz referans, bozuk arşiv, bozuk Python, desteklenmeyen yapı, eksik bağımlılık | INV-01…15 | Tamamlandı |
| T05 | Kimlik, yetki, sahiplik, durum kodu, girdi doğrulama | 11 AUTH senaryosu; 400 girdi doğrulama (RDV/EKP/DST-01/02); 404/405 | Tamamlandı |
| T06 | Beklenen davranışı önceden kaydet; sonuca göre değiştirme | Dondurma `70146d4` ilk koşudan önce. Ekler `1b2b1de` ve `3b74fae` kendi koşularından önce dondu. v1.0 hiç değişmedi (`freeze.py verify`, CI) | Tamamlandı |
| T07 | Gerçek MVP'de yükleme → AST → üretim → doğrulama → sandbox → güvenlik | `X/scripts/evaluate.cjs` (yalnızca API) → gerçek Django/DRF, Celery, Redis, PostgreSQL, Docker; 24 analiz, 192 test, 163 yürütme | Tamamlandı |
| T08 | Kural, LLM ve hibrit yöntem | B+C ortak alt küme (34 vaka) üç yöntemde: 32/16/16 doğru sonuç (TS) | Tamamlandı |
| T09 | Groq, Gemini, Ollama: gerçek veya kontrollü hata | Ollama gerçek (başarı, olmayan model, gerçek zaman aşımı, erişilemez). Groq ve Gemini anahtarsız gerçek yapılandırma hataları + fallback açık/kapalı. Hız sınırı kontrollü çiftle | Tamamlandı (Groq/Gemini başarılı çağrı yok — anahtar yok) |
| T10 | Geçersiz Pytest yürütülmez; en fazla bir onarım | LLM-11 (9 INVALID, 0 yürütme), LLM-12 (REPAIRED, 1), LLM-13 (≤ 1, saklanmadı) | Tamamlandı |
| T11 | Zaman aşımı, kaynak, dosya, ağ sandbox senaryoları | v1.0 probları üretime ulaşamadı (D01, D04). v1.2 kontrollü ölçüm gerçek Docker'da 9/9 | Tamamlandı (v1.2 ile) |
| T12 | PASS/FAIL/ERROR/TIMEOUT/SKIPPED; gerçek FAIL ≠ teknik hata | 134 PASS, 12 FAIL, 17 ERROR (kural akışı). TIMEOUT (V12-GZC-06) ve SKIPPED (RES-02) gerçek Docker + PostgreSQL. RES-01: FAIL ile COMPLETED | Tamamlandı |
| T13 | Doğrulanmış/olası/belirsiz; öneri uygunluğu | SEC-01…07; POSSIBLE/UNCERTAIN/VERIFIED gözlendi; öneri her bulguda var. Etiketli alt kümede P 1,00, R 0,50 | Tamamlandı (D02 bulundu) |
| T14 | Canlı ilerleme, ETA, durumlar, hata mesajları | V12-RES-04 (63 görüntü, ETA null → 1 sn → null), RES-05 (OOM'da dürüst mesaj), RES-06 (bütünlük), gözlenen durum geçişleri | Tamamlandı |
| T15 | Ortak değerlendirme tablosu | `X/evaluation/results.{csv,json}`: senaryo, girdi türü, beklenen/gözlenen, yöntem, durum, hata kategorisi, kanıt, koşu, commit | Tamamlandı |
| T16 | Gerçek başarı oranı; değerlendirilemeyenler ayrı | 60/89 = %67,42; BLOCKED 0; NA 1 (gerekçeli); v1.1/v1.2 ayrı (TS) | Tamamlandı |
| T17 | Önem sınıflandırma, yeniden üretim, issue bağlantısı | [hata-kayitlari.md](hata-kayitlari.md): D01–D09 (Y2, O3, D4); düzenek H-01…06; kurgu C-01, C-02 | Tamamlandı |
| T18 | Backend → H7-05; frontend → H7-01 | D01–D09 → #56 (yorum bağlantısı PR'da). Yeni frontend kusuru bulunmadı; #52 kapalı, yeniden açılmadı | Tamamlandı |
| T19 | Veri, tablo, kanıt ve rapor repoda | `X/`, `docs/integration/h7-03/`, [degerlendirme-raporu.md](degerlendirme-raporu.md) | Tamamlandı |

## Kabul kriterleri

| AC | Kriter | Durum | Kanıt |
|---|---|---|---|
| AC01 | Daha önce kullanılmamış kontrollü Django/DRF girdileriyle gerçek MVP testleri | Karşılandı | T01, T02, T07; nihai koşu |
| AC02 | Pozitif ve negatif; 5 HTTP metodu | Karşılandı | T03 |
| AC03 | Kural, LLM ve hibrit incelendi | Karşılandı | T08, `method_comparison.csv` |
| AC04 | Geçersiz girdi, model hatası, fallback, sınırlı düzeltme | Karşılandı | INV-01…15, LLM-03…13 |
| AC05 | Sandbox kısıtları kontrollü senaryolarla doğrulandı | Karşılandı | v1.2 9/9 (ağ, dosya, ortam, soket, root, süre, kurcalama, bellek). v1.0 başarısızlığı D01/D04 olarak raporlandı |
| AC06 | Yürütme durumları, canlı ilerleme, ETA ve bulguların tutarlılığı | Karşılandı | T12, T13, T14 |
| AC07 | Beklenen ↔ gerçekleşen; gerçek başarı oranı | Karşılandı | `results.csv`, `metrics.json`, T16 |
| AC08 | Hatalar yeniden üretilebilir ve issue'larla ilişkili | Karşılandı | T17, T18 |
| AC09 | Bağımsız referanslar ve nihai küme bütünlüğü | Karşılandı | Referanslar dondu ve sızıntı testi var (`tests/test_integrity.py`). Mühürlü küme açılmadı, özetler değişmedi |
| AC10 | Veri dosyaları, tablo, hata kayıtları ve rapor repoda | Karşılandı | T19 |

## İlgili isterler

| İster | H7-03 katkısı |
|---|---|
| İST-01 | Uçtan uca akışın yeni projelerde gerçek yürütmesi. Kısıt: fonksiyon view projelerinde akış kırılıyor (D01) |
| İST-03 | URL, view ve yetki bilgisinin yeni yapılarda AST doğruluğu (P/R/F1). Platform sahipliği: başka kullanıcı 404, liste 200/0, anonim 401 |
| İST-04 | Statik belirsizliğin açık raporlanması (D ailesi: `DYNAMIC_ROUTE`); bilinmeyen değer uydurulmaz |
| İST-06 | Yalnızca doğrulamadan geçen testler yürütülür (LLM-11/13). UNVERIFIABLE'ın yürütme dışı kalması: D08 |
| İST-10 | Gizli bilgi: sandbox ortam probu, kanıt sır taraması, anahtarsız gerçek sağlayıcı hataları sızıntısız |
| İST-15 | Değerlendirme: dondurulmuş beklenti, kehanet, metrikler, sürümlü düzeltme |
| İST-16 | Sandbox güvenliği ve kaynak sınırları (v1.2) |

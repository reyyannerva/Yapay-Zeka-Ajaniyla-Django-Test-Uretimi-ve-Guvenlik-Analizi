# H7-06 İzlenebilirlik (Issue #57)

Kanıt kısaltmaları: DEMO-xx = `e2e/h7-06/run_demo.cjs` adımları (CI 47345231947, `77df7f9`); ekran numaraları
`evidence/ekran-goruntuleri/`.

## 1. Yapılacaklar (20)

| # | Görev | Durum | Kanıt | Sınırlılık / kalan |
|---|---|---|---|---|
| 1 | Kontrollü proje, bağımsız referans, hesaplar | Karşılandı | `destek_api` + referans (salt okunur); `create_test_users.py` (rastgele parola) | — |
| 2 | Uçtan uca prova | Karşılandı | DEMO-01…DEMO-11 (13/13) | — |
| 3 | Beş HTTP metodu | Karşılandı | DEMO-03/05/06/07 | PUT yalnızca olumsuz beklentilerle (G-14) |
| 4 | Üç yöntemin durumu | Karşılandı | RULE_BASED yeni (DEMO-04); DIRECT_LLM/HYBRID kayıtlı gerçek Ollama (H7-05) | Bu provada canlı LLM yok |
| 5 | Groq, Gemini, Ollama; model seçimi; fallback | Karşılandı (durum belgelendi) | DEMO-11 fallback; [mvp-dogrulama-raporu.md](mvp-dogrulama-raporu.md) | Gemini canlı yok; Groq tarihsel (G-04) |
| 6 | Doğrulama ve sınırlı düzeltme | Karşılandı | DEMO-06; H6-04 testleri | Bu provada düzeltme gerekmedi |
| 7 | Celery + Redis ve AnalysisRun durumları | Karşılandı | DEMO-04 anlık görüntüleri; `11` görev kimliği | — |
| 8 | Sandbox, beş sonuç türü, ilerleme, ETA (Reyyan ile birlikte) | Karşılandı | DEMO-04/07; H7-02 sonuç türleri; izolasyon 6/6; mervecaloglu onayı ([PR #116](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/116#pullrequestreview-6193316046)) | — |
| 9 | Bandit, Django kontrolleri, OWASP, sınıflar, öneriler | Karşılandı | DEMO-08, `09` | EK-08 kısmen (W004 genel öneri) |
| 10 | Sahiplik, kilit, SMTP sıfırlama | Karşılandı | DEMO-10; H5-03 E2E LOCK/RESET | Yerel SMTP sunucusu |
| 11 | H7-03 sonuçları | Karşılandı | [metrik-ozeti.md](metrik-ozeti.md) §1 | — |
| 12 | H7-05 regresyon sonuçları | Karşılandı | [test-sonuclari.md](test-sonuclari.md); H7-05 belgeleri | — |
| 13 | H7-04 tablosu | Karşılandı | [bilinen-sinirliliklar.md](bilinen-sinirliliklar.md); H7-04 matrisi (ekip onaylı) | — |
| 14 | F1 ve ilk geçiş hedefleri | Karşılandı | [metrik-ozeti.md](metrik-ozeti.md) §2 | Nihai değerlendirme yok |
| 15 | Özellik sınıflarının ayrılması | Karşılandı | [bilinen-sinirliliklar.md](bilinen-sinirliliklar.md) §1 | — |
| 16 | Alternatif akış | Karşılandı | [alternatif-demo-akislari.md](alternatif-demo-akislari.md) | — |
| 17 | Kurulum ve ortam değişkenleri | Karşılandı | [calistirma-kilavuzu.md](calistirma-kilavuzu.md) | Compose yok (G-03) |
| 18 | Teslim dosyaları | Karşılandı | Bu klasör | — |
| 19 | Hafta 8–10 eksiklikleri | Karşılandı | [hafta-8-10-devir-notlari.md](hafta-8-10-devir-notlari.md) | — |
| 20 | Ekip olarak kontrol ve GitHub'a ekleme | Karşılandı | PR #116; mervecaloglu onayı ([PR #116](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/116#pullrequestreview-6193316046)) | — |

## 2. Kabul kriterleri (10)

| # | Kriter | Durum | Kanıt | Sınırlılık |
|---|---|---|---|---|
| AC01 | Proje yüklemeden gerçek sonuçlara MVP akışı canlı gösterime hazır | Karşılandı | DEMO-01…DEMO-09 (gerçek bileşenler) | Sunum makinesinde Docker gerekir; yoksa Plan C |
| AC02 | Üç yöntem, model entegrasyonları ve fallback kanıtla doğrulandı | Karşılandı | DEMO-04, DEMO-11; H7-05 gerçek Ollama | Gemini/Groq güncel canlı değil (durum açıkça belgelendi) |
| AC03 | Gerçek AST, Pytest doğrulaması, güvenli yürütme, güvenlik analizi gösterilebilir | Karşılandı | DEMO-05…DEMO-08 | — |
| AC04 | Canlı ilerleme, ETA ve AnalysisRun durumları gerçek backend verisiyle | Karşılandı | DEMO-04; H7-05 `progress_gozcu` | Hızlı projede yürütme ortası pozitif ETA yok |
| AC05 | Bulgu sınıflandırması ve özel öneriler gösterilebilir | Karşılandı | DEMO-08, `09` | Bazı bulgular genel öneri (EK-08) |
| AC06 | Sürpriz girdi ve regresyon sonuçları belgelendi | Karşılandı | [metrik-ozeti.md](metrik-ozeti.md), [test-sonuclari.md](test-sonuclari.md) | — |
| AC07 | 16 ister ve ek özellikler güncel kanıtla açıklanabilir | Karşılandı | H7-04 matrisi; [bilinen-sinirliliklar.md](bilinen-sinirliliklar.md) | Matris ekip tarafından onaylandı (#55 AC11) |
| AC08 | Tamamlanmamış özellikler açık; kritik engeller gizlenmedi | Karşılandı | [bilinen-sinirliliklar.md](bilinen-sinirliliklar.md) | — |
| AC09 | Alternatif akış ve tekrarlanabilir çalıştırma yönergeleri | Karşılandı | [alternatif-demo-akislari.md](alternatif-demo-akislari.md), [calistirma-kilavuzu.md](calistirma-kilavuzu.md), `e2e/h7-06/run.sh` | — |
| AC10 | Teslim dosyaları, test kanıtları, commit/PR bağlantıları repoda | Karşılandı | Bu klasör; [hafta-7-teslim-ozeti.md](hafta-7-teslim-ozeti.md) | — |

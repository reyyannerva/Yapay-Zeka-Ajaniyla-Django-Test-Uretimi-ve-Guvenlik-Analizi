# H7-04 İzlenebilirlik (Issue #55)

Durum değerleri: **Karşılandı** (kanıtla), **Bekliyor** (gerçek insan eylemi gerekli).

## 1. Yapılacaklar (15)

| # | Görev | Durum | Kanıt |
|---|---|---|---|
| 1 | İST-01–16 issue'ları ve öneri formu kabul koşulları | Karşılandı | Kabul koşulları issue #1–#16'dan aynen alındı ([ister-gerceklesme-tablosu.md](ister-gerceklesme-tablosu.md)); öneri formu depoda yok, README hedefleri kullanıldı ([README.md](README.md) §2) |
| 2 | Hafta 1–7 geliştirmeleri, issue/PR ve testler | Karşılandı | Her isterde haftalık issue ve PR sütunları; [kanit-kaydi.csv](kanit-kaydi.csv) |
| 3 | Dört durumdan birinin atanması | Karşılandı | [README.md](README.md) §3 karar kuralları; CSV'de durum + gerekçe |
| 4 | Ek özelliklerin ayrı alt gereksinim olarak takibi | Karşılandı | [ek-gereksinimler.md](ek-gereksinimler.md) (EK-01…EK-10, 25 alt kontrol) |
| 5 | AST, referans JSON, üç yöntem, sınırlı düzeltme, sandbox, güvenlik analizi | Karşılandı | İST-02/03/04/06/07/08 kartları; [README.md](README.md) §5 |
| 6 | AnalysisRun durumu, üretim/yürütme ayrımı, kayıt bütünlüğü, frontend–backend | Karşılandı | [README.md](README.md) §5; K-02, K-16, K-23, K-33 |
| 7 | Issue, commit/PR, test, ekran görüntüsü, API/DB kanıtı eşlemesi | Karşılandı | 47 kanıt kaydı; yollar betikle doğrulanır |
| 8 | Mock / yalnızca kod / gerçek ortam ayrımı | Karşılandı | Kanıt seviyeleri E0–E5; K-17/K-18/K-19 (rapor: mock ve şema) |
| 9 | F1 ≥ 0,80 ve ilk geçiş ≥ %70 durumu | Karşılandı | [metrik-hedefleri.md](metrik-hedefleri.md) |
| 10 | H7-03 bulgularının yansıtılması | Karşılandı | "H7-03 bulguları" sütunu; [README.md](README.md) §6 |
| 11 | Tablo alanları (kimlik, açıklama, durum, issue/PR, kanıt, eksiklik, sorumlu, hafta) | Karşılandı | [ister-gerceklesme-matrisi.csv](ister-gerceklesme-matrisi.csv) (20 sütun) |
| 12 | Sayı ve oranlar; kısmen tamamlananlar tamamlanmış sayılmaz | Karşılandı | [ozet.json](ozet.json); betik paydanın 16 ve toplamın %100 olduğunu denetler |
| 13 | Önceliklendirme ve Hafta 8–10 görevlerine yönlendirme | Karşılandı | [eksiklik-listesi.md](eksiklik-listesi.md), [hafta-8-10-tamamlama-plani.md](hafta-8-10-tamamlama-plani.md) |
| 14 | Merve ile gerçek MVP üzerinde kontrol; H7-05 sonrası güncelleme | Karşılandı | H7-05 sonuçları K-05/K-33/K-34; mervecaloglu incelemesi ([PR #115](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/115#pullrequestreview-6193315560)); H7-06 canlı prova |
| 15 | Tablo, kanıt bağlantıları ve eksiklik listesinin repoya eklenmesi | Karşılandı | Bu klasör; H7-04 PR'ı |

## 2. Kabul kriterleri (11)

| # | Kriter | Durum | Kanıt / kalan eylem |
|---|---|---|---|
| AC01 | İST-01–İST-16'nın tamamı tabloda | Karşılandı | 16 satır; betik sıralı ve tekil olduğunu denetler |
| AC02 | Ek özelliklerin tamamı ana isterlerle ilişkili | Karşılandı | EK-01…EK-10 üst ister sütunu; betik doğrular |
| AC03 | Durumlar gerçek uygulama seviyesini yansıtıyor | Karşılandı (ekip onayıyla kesinleşir) | Durum gerekçeleri ve kanıt kayıtları |
| AC04 | Mock, doğrulanmamış ve gerçek doğrulanmış özellikler ayrı | Karşılandı | Kanıt seviyeleri; K-18 (DEMO), K-19 (şema), K-16/K-29 (gerçek) |
| AC05 | Her isterde kanıt veya açık eksiklik açıklaması | Karşılandı | Betik kuralı: kanıtsız ve eksikliksiz satır reddedilir |
| AC06 | Haftalık issue ve commit/PR izlenebilirliği | Karşılandı | Issue/PR sütunları; kanıtta test commit'i ve iş akışı bağlantısı |
| AC07 | Metrik hedefleri ve sınırlılıklar doğru | Karşılandı | [metrik-hedefleri.md](metrik-hedefleri.md) |
| AC08 | Gerçekleşme oranları doğru | Karşılandı | 7/16 = %43,75; 9/16 = %56,25; 0; 0 — betik ve test (bağımsız inceleme sonrası) |
| AC09 | Eksikler önceliklendirilmiş; sorumlu ve hedef hafta belli | Karşılandı (sorumluluk önerileri ekip onayı bekler) | [eksiklik-listesi.md](eksiklik-listesi.md) |
| AC10 | H7-03 bulguları ve H7-05 sonuçları yansıtılmış | Karşılandı | [README.md](README.md) §6; K-04/K-05 |
| AC11 | Tablo ekip tarafından kontrol edilmiş ve repoya eklenmiş | Karşılandı | mervecaloglu incelemesi, 2026-12-04 ([PR #115](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/115#pullrequestreview-6193315560)); repoya PR #115 ile eklendi ([ekip-incelemesi.json](ekip-incelemesi.json)) |

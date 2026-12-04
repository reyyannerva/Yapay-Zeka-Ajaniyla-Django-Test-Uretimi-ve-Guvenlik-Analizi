# H7-05 İzlenebilirlik (Issue #56)

Durum değerleri: **Tamam** (kanıtla doğrulandı), **Kısmi** (gerekçesi ve takip issue'su var),
**Kapsam dışı / gözlenmedi** (bu hafta ilgili hata kaydı yok; kontrol edildi).

## 1. Yapılacaklar (20)

| # | Görev | Durum | Kanıt |
|---|---|---|---|
| 1 | H7-01/02/03 hatalarını topla, önceliklendir | Tamam | [hata-kayitlari.md](hata-kayitlari.md) (önem sütunu) |
| 2 | Yeniden üretim, beklenen/gözlenen, kök neden | Tamam | [kok-neden-analizi.md](kok-neden-analizi.md); H7-03 yeniden üretim adımları |
| 3 | Sandbox bağlantı/başlatma/bağımlılık/collection/timeout/ayrıştırma | Tamam | D03 (HTTPS istemci), D06 (köken), çıkış kodu ↔ sonuç; H7-03 GZC-06 TIMEOUT, GZC-07 PROTOCOL, BLK-01 OOM başarılı |
| 4 | Kaynak sınırı, ağ, dosya, yetki, temizlik; kısıtlar zayıflatılmadan | Tamam | Sandbox ayarları değişmedi; gerçek Docker izolasyon testleri ve `leftover_sandbox_containers: 0` |
| 5 | GET/POST/PUT/PATCH/DELETE yürütme ve eşleme | Tamam | D05 (düz Django view GET), Django view'larında `force_login`; demo v2 metot dağılımı |
| 6 | PASS/FAIL/ERROR/TIMEOUT/SKIPPED sınıflandırması; uygulama ↔ teknik hata ayrımı | Tamam | D03 (sahte 301 FAIL), D06 (`TARGET_APP`), `EXIT_RESULT_MISMATCH` |
| 7 | Celery/Redis, AnalysisRun durumları, görev kimliği, başarısız işlem | Tamam | D07 (gerçek boş plan kodu), D01 (yanlış `FAILED` yerine `GENERATED`); H6-02 betiği 12/12 |
| 8 | Canlı ilerleme, tamamlanan/toplam, süre, ETA | Tamam | Özet/başlık anlık görüntü tutarlılığı (Vitest) |
| 9 | Bandit, Django checklist, `check --deploy` | Kapsam dışı / gözlenmedi | H7-03'te bu araçlar için hata kaydı yok; araçlar CI'da çalışıyor (H7-03 SEC-01 başarılı) |
| 10 | OWASP eşleme, mükerrer bulgu, VERIFIED/POSSIBLE | Tamam | D02; R1-a (sahte VERIFIED önlendi); güvenilmeyen akış POSSIBLE |
| 11 | Bulguya özgü öneriler | Tamam | Davranışsal bulgular kural anahtarına göre öneri taşır; H7-03 SEC-07 `öneri=True` |
| 12 | DB kayıtları, Project/AnalysisRun ilişkileri, API eşlemeleri | Tamam | D08 (`hybrid_replaced` izi), D09 (filtreler) |
| 13 | Sahiplik, yetkisiz erişim, hata mesajı/log sızıntısı | Tamam | R1-c (yabancı filtre 404), JWT toleransı oturumu diriltmez; CI sır taraması |
| 14 | Hedef proje / referans / ground truth değiştirilmedi; başarısızlık yapay başarıya çevrilmedi | Tamam | Mühürlü küme hash'i önce/sonra aynı; H7-03 dosyaları değişmedi; kalan 6 FAILURE raporlandı |
| 15 | Her hata için regresyon testi; öncesi/sonrası | Tamam | `test_h7_05_regressions.py`; [duzeltme-karsilastirmasi.md](duzeltme-karsilastirmasi.md) |
| 16 | Mevcut backend + E2E yeniden çalıştırma | Tamam | [test-sonuclari.md](test-sonuclari.md) |
| 17 | Frontend sorunlarında H7-01 koordinasyonu | Tamam | Frontend değişiklikleri küçük ve geriye uyumlu (özet anlık görüntüsü, hata ipucu); H7-01 E2E yeşil |
| 18 | Çözülemeyenleri ayrı issue olarak belgele | Tamam | **#114** (güven sınırı, Orta, Hafta 9); diğerleri devir A2–A7 |
| 19 | H7-04 ve H7-06'ya aktarım | Tamam | [devir-notlari.md](devir-notlari.md) §1–2 |
| 20 | Kayıtlar, kod, testler, commit/PR GitHub'da | Tamam | PR #113 |

## 2. Kabul kriterleri (11)

| # | Kriter | Durum | Kanıt |
|---|---|---|---|
| AC01 | Hatalar sınıflandırıldı ve önceliklendirildi | Karşılandı | [hata-kayitlari.md](hata-kayitlari.md) |
| AC02 | Kritik runner/sandbox/güvenlik hataları giderildi; giderilemeyen kritik sorun teslim engeli olarak belirtildi | Karşılandı | Yüksek önemli D01, D02, R1-a giderildi. Güven sınırı (Orta) **MVP teslim engeli değildir**; #114. |
| AC03 | Sonuç, AnalysisRun durumu, canlı ilerleme, ETA tutarsızlıkları giderildi | Karşılandı | D03, D06, D07, ilerleme senkronu |
| AC04 | Bulgu sınıflandırması, OWASP, öneri ve DB kayıt hataları düzeltildi | Karşılandı | D02, R1-a, D08; SEC-07 TP=3 FP=0 |
| AC05 | Sandbox kısıtları ve sahiplik denetimleri korundu | Karşılandı | Sandbox yapılandırması değişmedi; sahiplik 404 (R1-c), H7-01 MVP-15 |
| AC06 | Hedef proje ve ground truth değiştirilmedi | Karşılandı | Mühürlü küme hash'leri ([evidence/](evidence/)); `docs/demo/h5-06` ve H7-03 fixture'ları değişmedi |
| AC07 | Regresyon testleri; öncesi/sonrası belgelendi | Karşılandı | `test_h7_05_regressions.py`; [duzeltme-karsilastirmasi.md](duzeltme-karsilastirmasi.md) |
| AC08 | Mevcut testler yeniden çalıştırıldı; başarısızlıklar raporlandı | Karşılandı | [test-sonuclari.md](test-sonuclari.md) (ara turlardaki başarısızlıklar dahil) |
| AC09 | Çözülemeyen/kapsam dışı sorunlar issue'larla ilişkilendirildi | Karşılandı | #114; devir A2–A7 hedef haftalarıyla |
| AC10 | Sonuçlar ister tablosuna ve MVP doğrulamasına aktarıldı | Karşılandı | [devir-notlari.md](devir-notlari.md) §1 (H7-04 #55), §2 (H7-06 #57) |
| AC11 | Kod, test sonuçları, commit/PR GitHub'da | Karşılandı | PR #113 |

## 3. İlgili isterler

| İster | Kapsam | H7-05 kanıtı |
|---|---|---|
| İST-07 | İzole yürütme ve test bazında sonuçlar | D03, D05, D06, çıkış kodu ↔ sonuç; H7-03 GZC/BLK/INV |
| İST-08 | Bulgular: sınıf, önem, kanıt, öneri | D02, R1-a; SEC-07 |
| İST-10 | Gizli değer / bilgi sızıntısı yok | R1-c (404), JWT toleransı, CI sır taraması |
| İST-12 | Celery / durum geçişleri / hata yönetimi | D07; H6-02 betiği |
| İST-13 | Ekranlar gerçek API verisiyle | İlerleme senkronu, JWT-RACE, LLM-OLLAMA arayüz adımı |
| İST-15 | Değerlendirme: dondurulmuş beklenti, sürümlü sonuç | H7-05 sonrası yeniden ölçüm (r1 ve son), H7-03 sonuçları korunarak |
| İST-16 | Sandbox güvenliği ve kaynak sınırları | Kısıtlar değişmedi; gerçek Docker; #114 |

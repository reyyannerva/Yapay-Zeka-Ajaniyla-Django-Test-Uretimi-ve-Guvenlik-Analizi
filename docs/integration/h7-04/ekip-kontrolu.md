# H7-04 — Ekip Kontrolü (İnceleme Paketi)

**Durum: TAMAMLANDI.** Merve Çaloğlu (mervecaloglu) matrisi 2026-12-04'te PR #115 üzerinde kendi hesabıyla
inceledi ve AC11'in karşılandığını yazdı: [inceleme kaydı](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/115#pullrequestreview-6193315560). Kararlar aşağıda ve
[ekip-incelemesi.json](ekip-incelemesi.json) dosyasındadır.

## Ekip kararları (S1–S5)

| # | Karar |
|---|---|
| S1 | 7 tamamlandı / 9 kısmen dağılımı onaylandı |
| S2 | PDF rapor (G-01) için yeni issue; kişi bazlı bölme yok, ilgili haftanın sorumlusu tamamlar |
| S3 | Groq ve Gemini canlı doğrulaması H8-03'te (#60); Gemini anahtarını mervecaloglu sağlar; doğrulanamazsa tamamlanmış sayılmaz |
| S4 | Nihai değerlendirme yeni, ifşa edilmemiş bir kümeyle H9-06'da (#69) tek koşu |
| S5 | Mutasyon skoru kararı H9-06'da; README'deki PyGoat ifadesi düzeltilecek |
| Not | Repoya giren `.pyc` dosyaları Hafta 8'de `.gitignore` ile temizlenecek |

## İnceleme talebi (tarihsel)

Aşağıdaki bölüm inceleme öncesinde hazırlanan talep metnidir. Issue #55'in AC11 kriteri, tablonun ekip tarafından gerçekten kontrol edilmesini ister.
Bu belge bir inceleme **talebidir**; inceleme kanıtı değildir. Gerçek inceleme yalnızca PR üzerindeki
inceleme kaydıyla (GitHub "Review") belgelenir ve [ekip-incelemesi.json](ekip-incelemesi.json) yalnızca o
bağlantılar eklendiğinde güncellenir. Doğrulama betiği bağlantısız bir "TAMAMLANDI" durumunu reddeder.

## İncelenecekler (≈ 20 dakika)

1. [ister-gerceklesme-tablosu.md](ister-gerceklesme-tablosu.md) — 16 isterin durumu ve gerekçesi
   (7 tamamlandı, 9 kısmen tamamlandı; bağımsız teknik inceleme sonrası).
2. [ek-gereksinimler.md](ek-gereksinimler.md) — 10 zorunlu ek özellik (5 tamamlandı / 3 kısmen / 2 başlanmadı).
3. [eksiklik-listesi.md](eksiklik-listesi.md) — G-01…G-17 öncelik ve hedef haftalar.
4. [hafta-8-10-tamamlama-plani.md](hafta-8-10-tamamlama-plani.md) — sorumluluk önerileri ve iş yükü.
5. [metrik-hedefleri.md](metrik-hedefleri.md) — F1 ve ilk geçiş hedeflerinin durumu.

## Karar gerektiren sorular

| # | Soru | Neden önemli |
|---|---|---|
| S1 | İST-04, İST-05, İST-08, İST-09, İST-11, İST-12, İST-13, İST-14 ve İST-16 için "kısmen tamamlandı" kararına katılıyor musunuz? Tamamlandı saydığımız yedi isterden itiraz ettiğiniz var mı? | AC03 — durumların gerçek uygulama seviyesini yansıtması |
| S2 | PDF rapor görevi (G-01) için yeni bir issue açılsın mı; backend servisi reyyannerva, bölüm seçimi arayüzü mervecaloglu olarak bölünsün mü? | Mevcut H8–H10 issue'larında rapor üretimini geliştiren görev yok |
| S3 | Gemini/Groq canlı doğrulaması (G-04) H8-03'te yapılabilir mi; ücretsiz ve yetkili anahtar var mı? | EK-04 tamamlanamaz |
| S4 | Nihai değerlendirme hangi kümeyle ve hangi tarihte tek koşu olarak yapılacak? (H3-03 kümesi H3-04/H3-05'te girdi, H3-06'da değerlendirme olarak kullanıldı ve içeriği depoda açık; temiz saklanan küme değil.) | Bilimsel hedeflerin geçerliliği |
| S5 | Mutasyon skoru (README hedefi ≥ %50) ölçülecek mi, kapsam dışı mı bırakılacak? PyGoat kullanılmayacaksa README güncellenmeli mi? | Kaynak tutarsızlıkları |

## Gerçek incelemenin kaydı

1. PR'da mervecaloglu'dan inceleme istenir (PR açıklamasında belirtilir).
2. İnceleme yorumları/değişiklik istekleri işlenir; durum değişiklikleri CSV'lerde yapılır ve betikle yeniden üretilir.
3. Onay verildiğinde inceleme bağlantısı `ekip-incelemesi.json` dosyasına eklenir, `durum` TAMAMLANDI yapılır,
   izlenebilirlik.md'de AC11 güncellenir ve ancak bundan sonra Issue #55 kapatılır.

Teknik teslim (bu klasör) PR #115 ile "Refs #55" olarak birleştirilebilir; main dalında zorunlu inceleme kuralı
yoktur. Birleştirme, AC11'in karşılandığı anlamına **gelmez**.

## Bağımsız teknik inceleme (insan incelemesi değildir)

Matris, ekip incelemesinden önce bağımsız bir otomatik teknik incelemeden geçirildi. Bu inceleme AC11'deki
ekip kontrolünün yerine geçmez. Başlıca sonuçlar ve uygulanan düzeltmeler:

| Bulgu | Düzeltme |
|---|---|
| İST-16 altıncı kabul koşulu (raporlarda kapsam/güvenilirlik) karşılanmıyor | İST-16 → Kısmen; G-16 |
| İST-04 açıklamasındaki girdi doğrulama senaryoları kullanıcı projelerinde üretilemiyor | İST-04 → Kısmen; EK-01 → Kısmen (POST/PUT gövdeli başarı) |
| EK-08: katalog dışı Bandit/check --deploy bulguları genel öneri alıyor | EK-08 → Kısmen; İST-08 → Kısmen (bağlı ek özellik kuralı); G-17 |
| Mühürlü kümenin geçmiş kullanımı eksik/yanlış anlatılmıştı | metrik-hedefleri.md §4, K-09, G-09, D-03 düzeltildi |
| İST-01 gerekçesi izinli dizin kaynağını abartıyordu | Gerekçe ve K-01 sınırlılığı düzeltildi |
| M1 geliştirme deneyi gibi; M4 yanlış örneklemle anlatılmıştı | M1 bağımsız baseline; M4 n=48 / 8 |
| F1 tanımında teknik hata kuralı eksikti | Kusurlu senaryoda FN kuralı eklendi |
| Küçük kayıt hataları (K-01, K-16, K-29, K-45; #65; iş yükü farkı; İST-16 metin noktalaması) | Düzeltildi |

Sonuç dağılımı: ana isterler 7 tamamlandı / 9 kısmen (önce 10 / 6); ek gruplar 5 / 3 / 2 (önce 7 / 1 / 2).
Doğrulayıcıya "tamamlanmamış bağlı ek özellik varken ister TAMAMLANDI olamaz" kuralı eklendi.

# H7-04 — Ekip Kontrolü (İnceleme Paketi)

**Durum: BEKLİYOR.** Issue #55'in AC11 kriteri, tablonun ekip tarafından gerçekten kontrol edilmesini ister.
Bu belge bir inceleme **talebidir**; inceleme kanıtı değildir. Gerçek inceleme yalnızca PR üzerindeki
inceleme kaydıyla (GitHub "Review") belgelenir ve [ekip-incelemesi.json](ekip-incelemesi.json) yalnızca o
bağlantılar eklendiğinde güncellenir. Doğrulama betiği bağlantısız bir "TAMAMLANDI" durumunu reddeder.

## İncelenecekler (≈ 20 dakika)

1. [ister-gerceklesme-tablosu.md](ister-gerceklesme-tablosu.md) — 16 isterin durumu ve gerekçesi
   (10 tamamlandı, 6 kısmen tamamlandı).
2. [ek-gereksinimler.md](ek-gereksinimler.md) — 10 zorunlu ek özellik (7 / 1 / 2 başlanmadı).
3. [eksiklik-listesi.md](eksiklik-listesi.md) — G-01…G-15 öncelik ve hedef haftalar.
4. [hafta-8-10-tamamlama-plani.md](hafta-8-10-tamamlama-plani.md) — sorumluluk önerileri ve iş yükü.
5. [metrik-hedefleri.md](metrik-hedefleri.md) — F1 ve ilk geçiş hedeflerinin durumu.

## Karar gerektiren sorular

| # | Soru | Neden önemli |
|---|---|---|
| S1 | İST-05, İST-11, İST-12, İST-13, İST-14 ve İST-09 için "kısmen tamamlandı" kararına katılıyor musunuz? Tamamlandı saydığımız on isterden itiraz ettiğiniz var mı? | AC03 — durumların gerçek uygulama seviyesini yansıtması |
| S2 | PDF rapor görevi (G-01) için yeni bir issue açılsın mı; backend servisi reyyannerva, bölüm seçimi arayüzü mervecaloglu olarak bölünsün mü? | Mevcut H8–H10 issue'larında rapor üretimini geliştiren görev yok |
| S3 | Gemini/Groq canlı doğrulaması (G-04) H8-03'te yapılabilir mi; ücretsiz ve yetkili anahtar var mı? | EK-04 tamamlanamaz |
| S4 | Nihai değerlendirme hangi kümeyle ve hangi tarihte tek koşu olarak yapılacak (mühürlü H3-03 kümesi H3-06'da bir kez kullanılmıştı)? | Bilimsel hedeflerin geçerliliği |
| S5 | Mutasyon skoru (README hedefi ≥ %50) ölçülecek mi, kapsam dışı mı bırakılacak? PyGoat kullanılmayacaksa README güncellenmeli mi? | Kaynak tutarsızlıkları |

## Gerçek incelemenin kaydı

1. PR'da mervecaloglu'dan inceleme istenir (PR açıklamasında belirtilir).
2. İnceleme yorumları/değişiklik istekleri işlenir; durum değişiklikleri CSV'lerde yapılır ve betikle yeniden üretilir.
3. Onay verildiğinde inceleme bağlantısı `ekip-incelemesi.json` dosyasına eklenir, `durum` TAMAMLANDI yapılır,
   izlenebilirlik.md'de AC11 güncellenir. Ancak bundan sonra PR "Closes #55" ile birleştirilir.

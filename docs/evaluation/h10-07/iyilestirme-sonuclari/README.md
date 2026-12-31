# Sonradan iyileştirme koşusu 52858892128 — sonuçlar (bağımsız değil)

> **Statü.** Bu koşu bağımsız değerlendirme değildir. Küme, nihai koşudan sonra açılmış ve düzeltmelerin kök neden
> analizinde kullanılmıştır. Makaledeki önceden kayıtlı sonuçlar (koşu 52833939609, `v1.0-rc1`, `c7d1a0b`) geçerlidir
> ve bu koşunun sonuçlarıyla değiştirilmez. Burada ölçülen, düzeltmelerin **bu kümede** amaçlanan etkiyi gösterip
> göstermediğidir. Yeni projelere genellenebilirlik bu koşuyla gösterilmez.

## Koşu kaydı

| Öğe | Değer |
|---|---|
| CI koşusu | 52858892128 (`h10-02-nihai-kosu.yml`, `mod=iyilestirme`), 27/27 iş başarılı |
| Ürün commit'i | `826d9f6` (dal `fix/h10-07-v1-teknik-duzeltmeler`, PR #156) |
| Protokol | `../iyilestirme-protokolu.md`, koşudan önce aynı commit'te sabitlendi |
| Küme | Açık nihai küme. Mühür doğrulaması 88/88 dosya birebir aynı, `ok: true` (`muhur-dogrulama.json`) |
| Modeller, tekrar, yöntemler | Dondurma manifestiyle aynı: qwen2.5-coder:3b ve 1.5b, 3 tekrar, 5 yöntem, 25 koşu |
| Maliyet | Ücretli API yok; LLM çağrılarının tümü koşucuda yerel Ollama 0.9.0'a gitti |
| Dosyalar | `sonuclar.{json,md}` (puanlayıcı), `karsilastirma.{json,md}` (`../karsilastir.py`), `senaryo-tablosu-v1.csv` ve `senaryo-analizi-v1.md` (Merve Çaloğlu'nun `experiments/final_analysis/senaryo_tablosu.py` aracıyla, PR #155), `ci-arsiv-SHA256SUMS.txt` (155 artefakt dosyasının özeti) |

Merve'nin aracı rc1 arşivine uygulandığında PR #155'teki `senaryo-tablosu.csv` bayt bayt yeniden üretildi (1125 satır).
Bu nedenle iki koşu aynı araçla karşılaştırıldı.

## Özet (karar tekrarı 1; ayrıntı `karsilastirma.md`)

| Model / yöntem | Doğru sonuç rc1 → v1 | Tespit TP/FP/FN/denenmeyen rc1 → v1 | F1 türden bağımsız | F1 tür eşleşmeli | Kapsam duyarlılığı F1 |
|---|---|---|---|---|---|
| Kural tabanlı | 29/45 → 45/45 | 10/0/0/7 → 15/0/0/0 | 1,000 → 1,000 | 0,900 → 1,000 | 0,800 → 1,000 |
| 3B, beş LLM yönteminin her biri (3 tekrar) | 29/45 → 45/45 | 9/0/0/8 → 15/0/0/0 | 1,000 → 1,000 | 0,889 → 1,000 | 0,750 → 1,000 |
| 1.5B iskelet (v5) | 29/45 → 45/45 | 9/0/0/8 → 15/0/0/0 | 1,000 → 1,000 | 0,889 → 1,000 | 0,750 → 1,000 |
| 1.5B hibrit | 28/45 → 41/45 | 9/0/0/8 → 13/0/1/1 | 1,000 → 0,963 | 0,889 → 0,963 | 0,750 → 0,929 |
| 1.5B doğrudan (direct-v2) | 17/45 → 24/45 | 4/0/0/15 → 6/0/1/10 | 1,000 → 0,923 | 1,000 → 0,923 | 0,421 → 0,571 |
| 1.5B doğrudan, bilimsel | 19/45 → 27/45 | 5/0/1/13 → 7/0/2/6 | 0,909 → 0,875 | 0,909 → 0,875 | 0,500 → 0,636 |

İlk geçiş (ham):
- Kural tabanlı ve 3B yöntemlerin tamamında 1,000.
- 1.5B'de: iskelet 1,000, hibrit 1,000, direct-v2 0,622, bilimsel 0,778.
- rc1'deki karşılıkları: kural tabanlı 0,689, 3B 0,733.

Atlanan senaryo bütün koşularda 12'den 0'a indi. Kural tabanlı yöntemin ürettiği test 31'den 45'e çıktı, LLM
yöntemlerininki 33'ten 45'e.

## Olumsuz ve sınırlayıcı bulgular (eksiksiz)

1. **1.5B'de yeni FN'ler.** Tümü model kaynaklı; ürün tespit kuralından değil.
   - ETK-09-USER: direct-v2, bilimsel ve hibrit yöntemlerde, 3 tekrarın üçünde de. Beklenen 403, gözlenen 400:
     model geçersiz bir istek gövdesi üretti, istek doğrulamada reddedildi ve açıklığa ulaşmadı.
   - ETK-01-USER: bilimsel yöntem, 3 tekrar. LLM testi 404 ile geçti, ama senaryo açıklı. Model, hedef kaydı
     yanlış adresledi.
   - rc1'de bu senaryolar denenmemiş sayılıyordu; düzeltmeden sonra denendiler ve kaçırıldılar. Ön kayıtlı F1'in
     düşmesinin nedeni budur (direct-v2 1,000 → 0,923; hibrit 1,000 → 0,963).
2. **Senaryo düzeyinde geriye dönüşler (1.5B).**
   - direct-v2, 3. tekrar: rc1'de doğru olan 3 senaryo bu koşuda yanlış (MSR-09-OWNER, MSR-11-OWNER,
     ETK-02-ANONYMOUS).
   - Bilimsel, 2. tekrar: 2 senaryo (MSR-02-USER, ETK-01-OWNER).
   - Temperature 0'da bile 1.5B çıktısı tekrarlar arasında değişiyor. Kural tabanlı ve 3B yöntemlerde geriye dönüş
     yok (0/45).
3. **Hibrit 1.5B'de 17 test kural tabanlı yedektir** (rc1'de 13). Bu testlerin doğru sonucu LLM'e yazılamaz.
   3B yöntemlerde yedek test yok; 45 testin 45'i de LLM üretimi ve ilk geçişte geçerli.
4. **Maliyet arttı.**
   - Senaryo sayısı arttığı için token yaklaşık %33–35 arttı (3B direct-v2: 29 765 → 39 868).
   - LLM süresi arttı (3B direct-v2, 1. tekrar: 1335 → 2243 sn).
5. **LLM katkısı.**
   - 3B'de beş LLM yöntemi kural tabanlı yöntemle senaryo düzeyinde birebir aynı (45/45, aynı TP/TN). LLM yöntemleri
     kural tabanlı yöntemi geçmedi.
   - 1.5B'de doğrudan yöntemler geride kaldı.
   - Önceden kayıtlı sonuçtaki yorum değişmez: LLM üstünlüğü gösterilmedi.
6. **Tavan etkisi ve yanlılık.**
   - 45/45 ve F1 1,000 bu kümede tavandır. Düzeltmeler bu kümenin kök neden analiziyle tasarlandı; bu sonuç
     iyimser yanlıdır.
   - Yeni bir bağımsız kümede yeniden ölçülmedi.
7. **Referans kapsamı.** Senaryo kümesi, AST'nin bulduğu 34 işlemden 26'sını kapsıyor. Kuralı olmayan 8 işlem
   ölçülmedi (`../README.md`, "Açık kümede referans kapsamı").

# Makale için doğrulanmış sonuç özeti (H10-07)

Hazırlayan: Reyyan Erva Gökkaya · Alıcı: Merve Çaloğlu · Tarih: 2026-12-31

Bu not, makalede kullanılabilecek doğrulanmış sayıları ve bunların kaynak dosyalarını bir araya getiriyor. Senin
bilimsel analizini (PR #155) tekrarlamıyor; aynı araçla üretilmiş ek koşu ve düzeltme kayıtlarını ekliyor.

## 1. Sürümler ve statü

| | v1.0-rc1 | v1 düzeltmeli |
|---|---|---|
| Commit | `c7d1a0b` (etiket `v1.0-rc1`, değişmedi) | `826d9f6` (PR #156; `main`'e birleşti: `b7dab61`) |
| Koşu | 52833939609 | 52858892128 |
| Statü | **Bağımsız, önceden kayıtlı.** Makalenin birincil sonucu | **Bağımsız değil.** Sonradan iyileştirme değerlendirmesi |
| Kaynak | `docs/kilavuz/deney-tekrarlanabilirlik.md` §3 | `docs/evaluation/h10-07/iyilestirme-sonuclari/` |

Mühür, etiketler, manifest ve ham sonuçlar değişmedi. Açık küme koşudan önce mühre karşı yeniden doğrulandı:
88/88 dosya.

## 2. Ortak tablonu açıklayan sayılar (rc1)

Bu sayılar senin `senaryo-tablosu.csv` dosyandan doğrulandı. Tablo, aracın rc1 arşivine uygulanmasıyla bayt bayt
yeniden üretildi.

- **12 atlanan senaryo** bütün yöntemlerde ortak. Hepsi ürün tarafından gerekçeyle atlandı; nedenleri B1 (10, hepsi
  uygulama_3) ve B2 (2: ETK-06-USER, ETK-07-OWNER).
- Bu 12 senaryonun **6'sı** güvenlik tespit kümesinde (24 senaryo): SHP-03-USER, SHP-04-USER, SHP-05-OWNER,
  SHP-06-USER, SHP-08-USER, SHP-09-OWNER.
- **Yöntem başına denenmeyen güvenlik senaryosu:**
  - kural tabanlı: 7 = bu 6 + ETK-07-USER (B2: rota parametresi uyuşmazlığı);
  - 3B LLM yöntemleri: 8 = bu 6 + ETK-07-USER + ETK-01-USER (B3: slug ile adreslenen 404 testi güvenlik testi
    sayılmadı).
- **29/45 ile 31/45 ve 33/45 farkı:** MSR-07-OWNER ve ETK-03-USER FAIL'lerinde gözlenen durum kaydedilmedi (B4).
  Kayıt düzeltmeli keşifsel analiz bu yüzden yüksek çıkıyor. 29/45 ön kayıtlı sonuçtur; ötekiler keşifseldir ve ayrı
  tutulmalıdır.
- **MSR-09-USER (B5):** etiket doğru (API5, BFLA); ürün BOLA diye sınıfladı. Ürün hatasıydı; etiket değiştirilmedi.

## 3. Düzeltmeler (PR #156)

B1–B6 ve referans kapsam denetimi: `docs/evaluation/h10-07/README.md`. Her biri için önce başarısız olan, düzeltmeden
sonra geçen regresyon testi var: `backend/core/tests/test_h10_07_v1_duzeltmeler.py`, 37 test. CI 7/7 yeşil.

## 4. Sonradan iyileştirme koşusu (bağımsız değil)

Önceden sabitlenen protokol: `docs/evaluation/h10-07/iyilestirme-protokolu.md`. Aynı modeller, yöntemler, tekrarlar
ve metrikler kullanıldı. Tablolar `iyilestirme-sonuclari/karsilastirma.md` dosyasında.

| | rc1 | v1 |
|---|---|---|
| Doğru sonuç: kural tabanlı ve 3B'nin beş yöntemi (3 tekrar) | 29/45 | 45/45 |
| Tespit TP/FP/FN/denenmeyen: kural tabanlı | 10/0/0/7 | 15/0/0/0 |
| Tespit: 3B LLM yöntemleri | 9/0/0/8 | 15/0/0/0 |
| F1 tür eşleşmeli: kural tabanlı / 3B | 0,900 / 0,889 | 1,000 / 1,000 |
| Kapsam duyarlılığı F1: kural tabanlı / 3B | 0,800 / 0,750 | 1,000 / 1,000 |
| 1.5B direct-v2: doğru sonuç, ön kayıtlı F1 | 17/45, 1,000 | 24/45, 0,923 |
| 1.5B bilimsel (1. tekrar): doğru sonuç, ön kayıtlı F1 | 19/45, 0,909 | 27/45, 0,875 |
| 1.5B hibrit (1. tekrar): doğru sonuç, ön kayıtlı F1 | 28/45, 1,000 | 41/45, 0,963 |

**Olumsuz bulgular.** Ayrıntısı `iyilestirme-sonuclari/README.md` dosyasında.

- 1.5B'de yeni FN'ler var ve hepsi model kaynaklı:
  - ETK-09-USER: beklenen 403, gözlenen 400; geçersiz gövde nedeniyle açıklığa ulaşılmadı.
  - ETK-01-USER: test 404 ile geçti; açık kaçırıldı.
- 1.5B'de senaryo düzeyinde geriye dönüşler var: direct-v2 3. tekrarda 3, bilimsel 2. tekrarda 2.
- 1.5B hibritte 17 test kural tabanlı yedek.
- Senaryo sayısı arttığı için token yaklaşık %33–35 arttı.

## 5. Makalede önerilen ifade

> v1.0-rc1 ile yapılan önceden kayıtlı bağımsız değerlendirmede kural tabanlı yöntem ve 3B LLM yöntemleri 45 senaryonun
> 29'unda doğru sonuç verdi. Koşudan sonra yapılan kök neden analizi, dört ürün hatasını (kaynak çözümleme, iç içe
> rota, slug tabanlı güvenlik sınıflandırması, gözlenen durum kaydı) ve bir sınıflandırma hatasını ortaya çıkardı.
> Düzeltmelerden sonra aynı düzenekle yapılan ve bağımsız olmayan sonradan iyileştirme değerlendirmesinde bu
> yöntemler 45/45'e ulaştı. Küme kök neden analizinde kullanıldığı için bu sonuç iyimser yanlıdır ve genellenebilirlik
> kanıtı değildir. İki koşuda da LLM yöntemlerinin kural tabanlı yönteme üstünlüğü gösterilmedi.

## 6. Sınırlılıklar (makaleye)

- Düzeltmeler yeni bir bağımsız kümede ölçülmedi.
- Senaryo kümesi, AST'nin bulduğu 34 işlemin 26'sını kapsıyor; 8 işlemin referans kuralı yok.
- Birden çok kullanıcı FK'sı olan modellerde ve dinamik yapılarda sahiplik belirlenmiyor; vakalar gerekçeyle
  atlanıyor.
- 1.5B çıktısı, sıcaklık 0'da bile tekrarlar arasında değişiyor.
- PyGoat taahhüdü kısmen karşılandı (önceki denetim kararı).

## 7. Senden beklenenler

Teknik iş kalmadı; PR #156 `main`'e birleşti. Senden yalnızca şunlar bekleniyor:

1. LICENSE tercihin. Lisansı ikimiz birlikte seçeceğiz; ben tek başıma seçmedim. v1.0 yalnızca bu kararı bekliyor.
2. Makalede bu sayıları kullanırken §1'deki statü ayrımının korunması.

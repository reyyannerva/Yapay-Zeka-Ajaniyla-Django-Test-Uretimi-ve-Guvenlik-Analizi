# TestKalkan v1.0 — sürüm notları

> Yayım durumu: v1.0 yayımlandı. Düzeltmeler `b7dab61` ile `main`'e girdi; lisans MIT (ortak karar).

## Hangi sürüm değerlendirildi?

- **`v1.0-rc1` (`c7d1a0b`)**: Makalede değerlendirilen, değişmeyen deney sürümüdür. Nihai bağımsız koşu 52833939609
  bu kodla yapıldı. Makaledeki bütün nicel sonuçlar bu sürüme aittir.
- **`v1.0`**: rc1'den sonra yapılan teknik düzeltmeleri içeren teslim sürümüdür. Değişiklikler aşağıda. Bu
  değişikliklerin etkisi bağımsız bir kümede **ölçülmedi**. Düzeltmeler regresyon testleriyle doğrulandı. Aynı,
  artık açılmış kümede yapılan koşu (52858892128) sonradan yapılan teknik iyileştirme doğrulamasıdır; **bağımsız
  değerlendirme değildir** ve makaledeki rc1 sonuçlarının yerine geçmez (`docs/evaluation/h10-07/README.md`).

## rc1'den sonraki düzeltmeler

- **B1:** Fonksiyon tabanlı view'larda ve `get_object_or_404(Model.objects…)` kalıbında kaynak modeli, arama alanı ve
  sahip alanı çıkarılıyor.
- **B2:** İç içe rotalarda üst ve alt kaynak parametreleri ayrı çözülüyor. Çocuk kaydın yoldaki üst kaynağa aitliği
  denetleniyor. İç içe koleksiyonda sahiplik üst kaynaktan belirleniyor. Belirsiz sahiplikte aktör tahmin edilmiyor.
- **B3:** Slug ile adreslenen kaynaklarda 404 nesne gizleme testleri LLM yolunda da güvenlik testi olarak
  sınıflandırılıyor. Doğrulanan açıklık bulgu olarak raporlanıyor.
- **B4:** Gözlenen HTTP durumu her FAIL'de kaydediliyor (güvenlik bulgusu adayından bağımsız).
- **B5:** Sahibin de reddedildiği gereksinimlerde yetkisiz erişim BFLA (API5:2023) olarak sınıflandırılıyor.
- **B6:** Kural tabanlı planlayıcı 409 (durum çakışması) beklentisini üretiyor; kaynağın değişmediği doğrulanıyor.
- **Referans kapsam denetimi:** AST'nin bulduğu ama referansta kuralı olmayan işlemler raporda ve arayüzde listeleniyor. Bu işlemler için beklenen davranış üretilmiyor.

## Bilinen sınırlılıklar

`docs/kilavuz/bilinen-sinirliliklar.md` geçerlidir. Bu sürüm için ek notlar:

- Kaynak modeli yalnızca statik kanıttan çıkarılır (`queryset`, `serializer_class`, `get_object_or_404`,
  `Model.objects.filter/get`). Dinamik yapılarda model ve sahiplik belirsiz kalır; ilgili vakalar gerekçeyle atlanır.
- Birden çok kullanıcı ForeignKey'i olan modelde sahip alanı belirlenmez; sahip ve sahip olmayan vakaları atlanır.

## Lisans

MIT (`LICENSE`), iki geliştiricinin ortak kararı. MIT yalnızca ekibin geliştirdiği yazılımı kapsar; üçüncü taraf
bileşenler ve modeller kendi lisanslarına tabidir (README, "Üçüncü taraf lisansları";
`docs/kilavuz/ucuncu-taraf-lisanslari.md`).

## Düzeltmelerden sonra aynı düzenekte koşu (bağımsız değil)

Koşu 52858892128: kural tabanlı ve 3B LLM yöntemleri 45/45 doğru sonuç verdi (rc1'de 29/45). 1.5B doğrudan yöntemlerde yeni FN'ler var. Bu sonuç makaledeki önceden kayıtlı sonucun yerine geçmez; ayrıntı ve olumsuz bulgular: `docs/evaluation/h10-07/iyilestirme-sonuclari/README.md`.

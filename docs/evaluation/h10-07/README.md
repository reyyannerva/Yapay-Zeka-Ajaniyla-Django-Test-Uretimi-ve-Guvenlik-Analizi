# H10-07 — Nihai koşudan sonra yapılan teknik düzeltmeler (B1–B5) ve doğrulaması

**Bu belge bağımsız değerlendirme sonucu DEĞİLDİR.** Makalede değerlendirilen ürün `v1.0-rc1` etiketidir
(`c7d1a0b`). Nihai koşu 52833939609, dondurma manifesti, mühür, etiketler, ham sonuçlar ve önceden kayıtlı metrikler
değişmedi. Aşağıdaki düzeltmeler koşudan **sonra** yapıldı. Doğrulamada kullanılan açık küme, protokol §8 gereği artık
geliştirme verisidir. Buradaki sayılar yalnızca teknik iyileştirmeyi doğrular; nihai deney sonuçlarının yerine geçmez.

## Düzeltilen hatalar

| No | Hata (`v1.0-rc1`) | Düzeltme | Kod |
|---|---|---|---|
| B1 | Fonksiyon tabanlı view'larda (`@api_view` ve düz Django) kaynak modeli hiç çıkarılmıyordu. `get_object_or_404(Model.objects…)` kalıbı çözülmüyordu. Model bilinmeyince sahip ve sahip olmayan kullanıcı vakaları atlanıyordu | Fonksiyon ve sınıf view'larında handler gövdesindeki `get_object_or_404(Model \| Model.objects…, alan=param)` kanıtından model, arama alanı ve nesneyi adresleyen rota parametresi (`lookup_url_kwarg`) çıkarılır. Kanıt yoksa model `None` kalır ve sahiplik tahmin edilmez | `core/ast_analysis/routes.py` |
| B2 | İç içe rotada ilk rota parametresi (üst kaynağın slug'ı) çocuk modelde aranıyordu. Koleksiyon ucunda sahiplik bilinmeden kullanıcı seçiliyordu | Üst kaynak statik koddan belirlenir: `Cocuk.objects.filter(ust__alan=param)` veya `get_object_or_404(Ust, alan=param)`. Rota parametreleri `parent_ref.*` (üst) ve `fixture_ref.*` (nesne) olarak işaretlenir. İki motor ortak `resolve_target` tanımını kullanır: nesne kendi parametresiyle aranır ve yoldaki üst kaynağa aitliği denetlenir. İç içe koleksiyonda sahiplik üst kaynaktan gelir; üst kaynağın sahibi belirsizse vaka gerekçeyle atlanır | `routes.py`, `summary.py`, `rule_based/planner.py`, `generation/project_reference.py`, şema (isteğe bağlı `resource.parent`) |
| B3 | LLM yolunda slug ile adreslenen hedefte 404 nesne gizleme testi güvenlik testi sayılmıyordu (`pk` yalnızca sayısal anahtarda doluyordu). Testin ortaya çıkardığı açıklık bulgu olarak raporlanmıyordu | LLM vakası, kural tabanlıyla aynı tanımla (`resource_exists`: yoldaki hedef fixture'da var mı) sınıflandırılır | `generation/engines.py`, `llm/contracts.py` |
| B4 | Gözlenen HTTP durumu yalnızca güvenlik bulgusu adayında (beklenen 401/403/404 ve 2xx gözlem) yazılıyordu; örneğin beklenen 400 olan FAIL'de boş kalıyordu | Her FAIL'de, ürünün mevcut katı ayrıştırıcısıyla kaydedilir: H3-04 mesajı ya da diğer tarafı testin beklenen durumuna eşit olan pytest assert'i. Kanıt yoksa `None` | `core/test_execution.py` |
| B5 | Referans, sahibe de erişimi reddettiği hâlde izinli rolü yazmadığında, sahip olmayanın başarılı erişimi BOLA (API1) sınıflanıyordu | Sahip de reddediliyorsa yetki nesne sahipliğine bağlı değildir; ihlal işlev düzeyidir: BFLA (API5) | `core/security_analysis.py` |

**B5 kararının dayanağı (MSR-09).** Gereksinim şöyle diyor: "beyanı yalnızca yönetici onaylar; beyan sahibi dahil
diğer bütün kullanıcılar 403". Uygulamadaki `onayla` eyleminde yönetici denetimi yok; sahip olmayan her oturumlu
kullanıcı onay işlevini çalıştırabiliyor. Bu, yöneticiye ayrılmış bir **işleve** yetkisiz erişimdir (OWASP API5:2023,
BFLA). Başka bir kullanıcının **nesnesine** sahiplik denetimi atlanarak erişim değildir (API1:2023, BOLA), çünkü
sahibin kendisi de reddediliyor. Mühürlü etiket (API5) doğrudur; hata üründeydi.

**B6 (kural tabanlıda 409).** Öneri formunda ve proje isterlerinde belirli bir durum kodu kümesi taahhüt edilmemiştir.
LLM yöntemleri 409 beklentisini üretir. Kural tabanlı planlayıcının desteklediği kodlar genişletilmedi; sınırlılık
olarak kalır (MSR-11-OWNER).

## Regresyon testleri

`backend/core/tests/test_h10_07_v1_duzeltmeler.py`: 32 test.

- Sentetik bir Django/DRF projesi: slug ve sayısal anahtar, fonksiyon view, APIView, generic view, iç içe ayrıntı ve
  koleksiyon, yanlış üst kaynak altındaki çocuk, belirsiz sahip, kullanıcısız model. Olumlu ve olumsuz durumlar
  birlikte sınanır.
- Açık kümenin uygulama_2 ve uygulama_3 kalıpları.

| Kod | Sonuç |
|---|---|
| `main` (`bdd661b`, `v1.0-rc1` ürün davranışı) | 31 başarısız, 1 geçti. Geçen test, tek parametreli elle yazılmış özetin geriye uyumluluk testidir |
| Bu dal | 32 geçti |

Not: main'deki başarısızlıkların bir bölümü, testlerin yeni arayüzleri (`observed_status_of`, `denied` parametresi,
`resource_exists`, `lookup_url_kwarg`) kullanmasından kaynaklanır. Davranışsal kanıt, açık küme ve sentetik proje
testleridir: rc1'de ilgili vakalar atlanıyor veya yanlış sınıflanıyordu.

## Açık kümede planlama (teknik doğrulama; değerlendirme değil)

Betik: `acik_kume_regresyon.py`. Ürünün AST → özet → vaka hattı iki kod sürümünde aynı girdiyle çalıştırıldı. Kod
yürütülmedi ve LLM çağrılmadı. Ayrıntı: `acik-kume-planlama-rc1-davranisi.json` ve `acik-kume-planlama-v1-davranisi.json`.

| | rc1 davranışı | v1 davranışı |
|---|---|---|
| Planlanan / atlanan senaryo (45) | 33 / 12 | 45 / 0 |
| Kural tabanlı planlayıcının ürettiği | 31 | 44 (kalan: MSR-11-OWNER, 409 — B6) |
| ETK-01-USER LLM güvenlik testi bayrağı | Hayır | Evet |
| ETK-07-USER aktör ilişkisi / kural tabanlı | belirlenemez / `INVALID_INPUT` | sahip olmayan / üretildi |

Seçilen aktörler gereksinim metniyle elle karşılaştırıldı ve tutarlı bulundu. Örnek: SHP-08'de sahip başvuran
(gizem.polat); "diğer kullanıcı" ilanı veren selin.koc (gereksinim: "ilanı veren dahil diğerleri 404").

**Ölçülmeyenler.** Bu düzeltmelerle testler yeniden üretilip yürütülmedi. Tespit F1'i, doğru sonuç ve ilk geçiş
oranları yeniden hesaplanmadı. Böyle bir ölçüm bağımsız olmazdı, çünkü küme açıktır. Yeni bir mühürlü küme gerekir ve
bu gelecek çalışmadır.

## Güncellenen mevcut test

`backend/core/tests/test_h7_05_regressions.py::test_modelless_object_endpoint_never_guesses_owner_or_non_owner` şunu bekliyordu: `randevu_api` içindeki `/api/randevular/{pk}/` fonksiyon view'ında model bilinmediği için sahip ve sahip olmayan vakalarının atlanması. B1 düzeltmesinden sonra model ve sahip alanı statik kanıttan çıkarılıyor: `get_object_or_404(Randevu, pk=pk)` çağrısı ve tek kullanıcı FK'sı `Randevu.hasta`. Bu nedenle o test artık geçerli değil.

Test, `test_function_view_object_endpoint_takes_actors_only_from_fixture_ownership` adıyla yeniden yazıldı. Daha sıkı bir koşul getiriyor: yedi vakanın her biri için aktörün kullanıcı adı ve fixture'daki sahiplik ilişkisi tek tek doğrulanıyor. Örneğin randevu 1'in sahibi hasta_deniz, randevu 2'nin sahibi hasta_irmak olmalı.

Sahiplik kanıtı olmayan durumda vakaların atlanması (kullanıcı FK'sı yok ya da birden çok) `test_h10_07_v1_duzeltmeler.py` dosyasında ayrıca sınanıyor.

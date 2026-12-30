# Yöntem notu: kümenin hazırlanması ve yapay zekâ kullanımı

Makalenin yöntem ve sınırlılıklar bölümleri için kaynak notudur. Gizli arşivde saklanır.

## Hazırlama süreci

1. Muhafız, küme hazırlama kılavuzunu (Sürüm 1, ardından Sürüm 2) proje deposundan ayrı bir klasörde ve yeni
   bir yapay zekâ ajanı oturumunda verdi. Ajanın depo, ürün kodu, istemler, puanlayıcı ve önceki deney
   sonuçlarına erişimi yoktu. Klasör dışını okuma ve yazma, git, gh, ağ indirme araçları ve alt ajan kullanımı
   yerel ayarlarla engellendi. Tek dış erişim, PyPI'dan Django ve DRF kurulumuydu.
2. Ajan üç uygulama alanı, senaryo dağılımı ve kusur ataması önerdi. Muhafız tasarımı, 18 kusurlu senaryoyu ve
   gereksinim metinlerini onayladı (2026-12-30).
3. Gereksinim metinleri koddan önce yazıldı. Beklenen durum kodları bu metinlerden alındı.
4. Uygulama kodu, fixture'lar, `reference.json` ve `ground_truth.json` ajan tarafından yazıldı. Son üçü tek bir
   tanım dosyasından (`qa/kume_tanimi.py`) deterministik olarak üretildi.
5. Etiketler gerçek davranışla doğrulandı. Her senaryo, rolü karşılayan her fixture kullanıcısıyla iki kanaldan
   çalıştırıldı: Django test istemcisi ve 127.0.0.1 üzerinden gerçek HTTP. Her istekten önce veritabanı
   başlangıç durumuna döndürüldü. Durum koduna ek olarak veritabanı farkı ve yanıt içeriği denetlendi, yani
   yasaklı işlemin gerçekten gerçekleşip gerçekleşmediği kontrol edildi. İki bağımsız koşunun sonuçları
   karşılaştırıldı.
6. Muhafız her etiketi tek tek inceleyip onaylar. Çapraz kontrolcü, dondurmadan sonra en az %25'lik bir
   örneklemi yalnızca gereksinim metniyle kontrol eder. Bu not yazıldığında **ikisi de yapılmamıştı**.
   Ajan, 45 senaryonun gereksinim, etiket ve davranış tutarlılığını ayrıca "yapay zekâ destekli doğrulama"
   olarak kaydetti (`inceleme/yz-dogrulama.csv`). Bu kayıt insan onayı yerine geçmez. Makalede insan onayı
   ancak muhafız onayı (`inceleme/onaylar.csv`) varsa raporlanmalıdır. Aksi hâlde etiketler "yapay zekâ
   destekli doğrulanmış, insan onayı bekleyen" olarak raporlanmalıdır (bkz. sapma kaydı S7).

## Yapay zekâ kullanımı

Uygulama kodu, gereksinim metinleri, fixture'lar, etiket dosyaları ve kalite kontrol betikleri bir büyük dil
modeli ajanı (Claude, Anthropic) tarafından, muhafızın yönlendirmesi ve onaylarıyla üretildi. Etiketler,
modelin tahminine değil gereksinim metnine, muhafızın onayladığı kusur listesine ve gözlenen HTTP davranışına
dayanır. Ajan, değerlendirilen ürünü çalıştırmadı, çıktılarını görmedi ve kümeyi ürüne göre ayarlamadı.

## Sınırlılıklar

- Sentetik ve küçük uygulamalar (her biri 5–6 uç nokta) gerçek üretim sistemlerinin karmaşıklığını tam olarak
  temsil etmez.
- Kodun ve kusurların tümü aynı model tarafından yazıldı. Adlandırmada, yapıda ve kusur kalıplarında modele
  özgü eğilimler olabilir; bu da kümenin çeşitliliğini sınırlar.
- Kusur ataması ve etiketleme insan kararına dayanır. Etiketleme hatası ve araştırmacı yanlılığı riski vardır.
  Çapraz kontrol bu riski yalnızca örneklem düzeyinde azaltır.
- Küme geliştirme verisinden ayrı hazırlandı. Ancak bu, değerlendirilen modellerin ön eğitim verisinde benzer
  kalıpların bulunmadığı anlamına gelmez.
- 45 senaryo küçük bir örneklemdir. Güven aralıkları geniş çıkacaktır.
- Durum kodları, tek tip bir kimlik doğrulama düzeni (Basic + Session; anonim istek 401) varsayar.

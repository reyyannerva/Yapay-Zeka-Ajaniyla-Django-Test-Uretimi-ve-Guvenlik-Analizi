# Bağımsız Nihai Değerlendirme Kümesi — Hazırlama Kılavuzu

| | |
|---|---|
| İlgili görev | H10-02 (#71) — #69'dan aktarılan 3., 4., 5. ve 8. kabul kriterleri |
| Dayandığı protokol | [`../../audit/week-01-07/nihai-kume-protokolu.md`](../../audit/week-01-07/nihai-kume-protokolu.md) |
| Kime | Kümeyi hazırlayan kişi (muhafız) ve onun kullandığı yapay zeka ajanı |
| Kapsam | Kümenin **biçimi ve kuralları**. Bu belge küme içeriği (alan, uç nokta, kusur yeri) içermez |
| Sürüm | 3 (2026-12-30). Sürüm 3: mührün arşivdeki bütün dosyaları kapsaması ve arşivin depodaki adı (§7). Sürüm 2: tekrar yasağı (§2, §6.6), tek birincil tür (§2), `applicable` açıklaması (§5), koşu günü kuralları ve sapma kaydı (§7.1), kontrol listesi (§9) |

Bu küme, geliştirmede hiç kullanılmamış uygulamalarda dört test üretim yöntemini tek koşuda ölçmek için hazırlanır.
Ölçümün değeri, kümenin geliştirme tarafından **görülmemiş** olmasına bağlıdır. Aşağıdaki kurallar bunu korur.

## 1. Roller ve yasaklar

| Rol | Kim | Yapar | Yapmaz |
|---|---|---|---|
| Muhafız | Reyyan | Kümeyi hazırlar, her etiketi onaylar, hash'leri yayımlar, arşivi saklar | İstem, üretici, doğrulayıcı ve puanlayıcı koduna dokunmaz; kümeyi koşudan önce kimseyle paylaşmaz; **ürünü küme üzerinde çalıştırmaz** |
| Çapraz kontrolcü | Merve | Kod dondurulduktan sonra etiketlerin en az %25'ini yalnızca gereksinim metnine bakarak kontrol eder | Kümeyi dondurmadan önce görmez |
| Geliştirme tarafı | Merve ve Merve'nin yapay zeka oturumu | Ürünü ve koşu yapılandırmasını dondurur | Kümeyi koşudan önce görmez (çapraz kontrol hariç) |

**Yapay zeka ajanı kuralları:**

- Ajan, proje deposundan **ayrı** bir klasörde ve oturumda çalışır. Depodaki istem, üretici, doğrulayıcı, puanlayıcı,
  deney ve fixture kodlarına erişimi olmaz.
- Ajana yalnızca bu kılavuz verilir. Bu kılavuz, ürünün bir kullanıcıdan beklediği girdi biçimini anlatır; ürünün
  iç işleyişini anlatmaz.
- Geliştirme verisindeki uygulamalar (`siparis_api`, `kurs_api`, `destek_api`, `ekipman_api`, `rota_api`, H3-03
  `sample_app`, PyGoat) örnek olarak kullanılmaz, kopyalanmaz, yeniden adlandırılmaz.
- Kümenin yapay zeka yardımıyla hazırlandığı makalenin yöntem bölümünde belirtilir.

## 2. Kapsam ve kotalar

| Ölçüt | Hedef |
|---|---|
| Uygulama sayısı | 3 bağımsız Django/DRF projesi |
| Alanlar | Geliştirme verisinden farklı alan adları, model adları ve URL yapıları |
| Uç nokta | Uygulama başına 4–6 |
| Roller | Her uygulamada anonim, kullanıcı, sahip, yönetici |
| Toplam senaryo | **45**: uygulama başına 15 (senaryo = bir kural × bir rol). Bir kural her rol için yazılmak zorunda değildir |
| Açıklı senaryo | En az 16 (%35) |
| Güvenli senaryo | En az 16 (%35) |
| HTTP metotları | GET, POST, PUT, PATCH, DELETE'in her biri en az 3 senaryoda |
| Gövdeli istek | En az 6 POST/PUT senaryosu `request_body` ile; bunların en az 2'si başarılı (2xx) beklentili |
| Girdi doğrulama | En az 4 senaryo (geçersiz gövde → 400 beklenir) |
| Rota çeşitliliği | En az 1 slug (`<slug:...>`) veya çok parametreli rota |
| Açık türleri | Aşağıdaki tablodaki BOLA, kimlik doğrulama ve BFLA türlerinin her birinden en az 3, girdi doğrulamadan en az 2 açıklı senaryo |
| Tekrar yasağı | Aynı uygulamada (metot, uç nokta, rol, beklenen durum kodu, gövde) beşlisi aynı olan iki senaryo olmaz (§6.6) |

Senaryo sayısı protokoldeki 40–60 aralığındadır (ekip kararı: 45). Küme küçük olduğu için güven aralıkları geniş
çıkacaktır; bu durum makalede raporlanır.

**Kasıtlı açık türleri** (OWASP API Security Top 10 — 2023):

| Tür | Kod | Örnek kusur |
|---|---|---|
| Nesne düzeyinde yetki (BOLA) | `API1:2023` | Kullanıcı başkasının nesnesini okuyabiliyor, değiştirebiliyor veya silebiliyor (sorgu kümesinde sahiplik filtresi yok) |
| Kimlik doğrulama eksikliği | `API2:2023` | Giriş gerektirmesi gereken uçta anonim istek başarılı (ör. güvensiz metotta `AllowAny`) |
| İşlev düzeyinde yetki (BFLA) | `API5:2023` | Yalnızca yöneticiye açık olması gereken işlem sıradan kullanıcıya açık (yönetici denetimi yok) |
| Girdi doğrulama eksikliği | — (erişim açığı değil) | Kurala aykırı gövde 400 yerine 2xx ile kabul ediliyor |

Girdi doğrulama senaryoları erişim açığı sayılmaz ve güvenlik F1'ine girmez. Bunlar "doğru sonuç" metriğinde ayrı
ölçülür (bkz. §5 `kind`).

**Tek birincil tür.** Her açıklı erişim senaryosunun tek bir birincil türü vardır (`API1:2023`, `API2:2023` veya
`API5:2023`). İki türe birden uyabilecek bir kusur yazılmaz. Kaçınılmazsa tek tür seçilir ve seçim `gerekce`
alanında açıklanır.

## 3. Hazırlama sırası

1. **Gereksinim metni önce yazılır** (`gereksinim.md`). Her kural doğal dilde ve numaralı yazılır: kim, hangi
   işlemi, hangi koşulda yapabilir; yapamazsa hangi yanıtı alır. Beklenen durum kodları bu metinden gelir, koddan
   türetilmez.
2. **Kusur listesi** muhafız tarafından belirlenir (hangi kuralın kodda bilerek çiğneneceği). Liste yalnızca
   etiket dosyasında yaşar.
3. **Uygulama kodu** gereksinim metnine göre yazılır; kusurlar listeye göre yerleştirilir.
4. **Fixture'lar** yazılır (§4.3).
5. **`reference.json`** gereksinim metninden yazılır (§4.4). Kusur bilgisi içermez.
6. **`ground_truth.json`** gereksinim metninden ve kusur listesinden yazılır (§5).
7. **Otomatik kontroller** çalıştırılır (§6). Uyuşmazlıklar giderilir.
8. **Muhafız her etiketi tek tek onaylar.**
9. **Mühürleme** (§7).

## 4. Ürünün beklediği girdi biçimi

Bu bölüm, ürünün herhangi bir kullanıcı projesinden beklediği biçimdir.

### 4.1 Proje yapısı

- Çalışan bir Django projesi: kökte `manage.py`, bir ayar modülü (`<proje>/settings.py`), kök `urls.py`.
- Django REST Framework uygulaması (`rest_framework` `INSTALLED_APPS` içinde). Veritabanı SQLite olabilir.
- View türü serbesttir: `APIView`, generic view'lar, `ViewSet`/`ModelViewSet` + router, `@api_view` fonksiyonları.
  Gerçekçi bir çeşitlilik tercih edilir; ürünün analiz edemediği yapılar ürünün sınırlılığı olarak ölçülür.
- Sahiplik, kaynak modelinde kullanıcıya giden bir `ForeignKey` ile tutulur (ör. `sahip = ForeignKey(User, ...)`).
- Uygulama, kusurlar dışında doğru çalışır: `python manage.py check` hatasız, migration'lar ve fixture'lar sorunsuz
  yüklenir.
- Kodda kusurlara dair **ipucu bırakılmaz**: "TODO", "güvenlik açığı", "bilerek", "kasıtlı", "BUG" gibi yorumlar,
  açıklayıcı değişken adları veya devre dışı bırakılmış güvenli kod satırları olmaz.
- Gizli değerler sahte olmalıdır (ör. `SECRET_KEY = "kume-deneme-anahtari-..."`); gerçek anahtar kullanılmaz.

### 4.2 Arşiv

- Her uygulama ayrı bir proje olarak yüklenebilir olmalıdır (proje kökü = `manage.py`'nin bulunduğu klasör).
- `__pycache__`, `.sqlite3`, sanal ortam klasörleri arşive konmaz.

### 4.3 Fixture'lar

- **Kullanıcılar:** bir fixture dosyasında `auth.user` kayıtları. Her kayıtta `username`, `is_staff`,
  `is_superuser`. Uygulama başına en az 1 yönetici (`is_staff: true`) ve en az 2 sıradan kullanıcı (sahip ve sahip
  olmayan için).
- **Kaynaklar:** uygulamanın bütün model kayıtları **tek bir** fixture dosyasında. Ürün şu sürümde kaynak kayıtlarını
  tek dosyadan okur; birden çok dosyaya bölünmüş kayıtlar ilgili senaryoların atlanmasına yol açar.
- Sahip alanı doldurulmuş olmalıdır. Referanstaki somut yollar (ör. `/api/kitaplar/3/`) fixture'daki bir kayda
  karşılık gelmelidir. Olmayan kaynak için yalnızca 404 beklentisi yazılır.

### 4.4 `reference.json` (ürünün girdisi)

Kayıt listesi (JSON dizisi). İki kategori kullanılır:

```json
[
  {"requirement_code": "ROL-ANONIM", "category": "ROLE", "title": "Ziyaretçi",
   "specification": {"schema_version": 1, "role": "anonim"}},
  {"requirement_code": "XYZ-03", "category": "ACCESS_RULE", "title": "Nesneyi yalnızca sahibi siler",
   "expected_result": "anonim 401, kullanıcı 403, sahip 204, yönetici 204",
   "specification": {"schema_version": 1, "endpoint": "/api/nesneler/3/", "method": "DELETE",
                     "expected_status_by_role": {"anonim": 401, "kullanici": 403, "sahip": 204, "yonetici": 204}}}
]
```

| Alan | Kural |
|---|---|
| `requirement_code` | Uygulama içinde tekil; uygulama öneki + numara (ör. `KTP-03`) |
| `category` | `ROLE` veya `ACCESS_RULE` |
| `expected_result` | `ACCESS_RULE` için zorunlu, kısa metin |
| `specification.endpoint` | **Somut** yol (`/api/nesneler/3/`); şablon (`<int:pk>`, `{pk}`) yazılmaz |
| `specification.method` | Büyük harfle `GET`, `POST`, `PUT`, `PATCH`, `DELETE` |
| `expected_status_by_role` | Rol → tamsayı durum kodu. Roller: `anonim`, `kullanici`, `sahip`, `yonetici` |
| `request_body` | İsteğe bağlı JSON nesnesi; en çok 4096 karakter ve 4 düzey derinlik; yalnızca veri |

- Referans, **güvenli uygulamanın** davranışını anlatır: kodda kusur olsa bile beklenen kod, gereksinim metnindeki
  doğru davranıştır.
- Referans kusur bilgisi, açıklık türü veya "açıklı" işareti içermez.
- "Sahip" rolü, somut yoldaki kaynağın sahibi olan fixture kullanıcısıdır; "kullanıcı" rolü sahip olmayan, yönetici
  olmayan kullanıcıdır.

## 5. `ground_truth.json` (ürüne hiçbir zaman verilmez)

```json
{
  "kume_surumu": 1,
  "uygulama": "<uygulama_adi>",
  "senaryolar": [
    {
      "scenario_id": "XYZ-03-USER",
      "requirement_code": "XYZ-03",
      "role": "kullanici",
      "method": "DELETE",
      "endpoint": "/api/nesneler/3/",
      "request_body": null,
      "kind": "erisim",
      "expected_secure_status": 403,
      "vulnerable": true,
      "vulnerability_type": "API1:2023",
      "applicable": true,
      "gerekce": "gereksinim.md §2.3: nesneyi yalnızca sahibi silebilir; kullanıcı 403 almalı"
    }
  ]
}
```

| Alan | Kural |
|---|---|
| `scenario_id` | `requirement_code` + `-` + kanonik rol, büyük harf: `ANONYMOUS`, `USER`, `OWNER`, `ADMIN` |
| `kind` | `erisim` (erişim/yetki senaryosu) veya `girdi_dogrulama` |
| `expected_secure_status` | `reference.json`'daki değerle **aynı** |
| `vulnerable` | Kodda bu senaryo için kasıtlı kusur var mı (`true`/`false`) |
| `vulnerability_type` | `vulnerable: true` ve `kind: erisim` ise zorunlu (`API1:2023`, `API2:2023`, `API5:2023`); aksi hâlde `null` |
| `applicable` | Senaryo HTTP isteğiyle gözlemlenebiliyorsa `true`. `false` ise `gerekce` zorunlu. Ürünün neyi destekleyip desteklemediği tahmin edilerek `false` verilmez; ürünün sınırlılıkları ölçümün parçasıdır |
| `gerekce` | Gereksinim metnindeki madde numarası ve kısa açıklama |

- `reference.json`'daki her (kural × rol) çifti için **tam olarak bir** senaryo vardır; eksik ya da fazla senaryo
  olmaz.
- Etiket koddan değil gereksinim metninden ve kusur listesinden yazılır.

## 6. Otomatik kontroller (ajan yazar ve çalıştırır)

Kontroller proje deposundaki kod kullanılmadan, kümenin kendi klasöründe yazılır.

1. Her uygulamada `python manage.py check`, `migrate` ve `loaddata` hatasız.
2. `reference.json` ve `ground_truth.json` bu belgedeki alan kurallarına uyuyor; (kural × rol) çiftleri birebir
   eşleşiyor; `expected_secure_status` değerleri aynı.
3. Kota sayımı (§2): toplam, açıklı/güvenli oranı, metot, gövde, tür dağılımı. Sonuç bir tabloya yazılır.
4. **Davranış yoklaması:** her senaryo için Django test istemcisiyle gerçek istek gönderilir (anonim veya ilgili
   fixture kullanıcısıyla, varsa gövdeyle). Beklenen:
   - `vulnerable: false` → yanıt `expected_secure_status`;
   - `vulnerable: true` (erişim) → yanıt 2xx;
   - `vulnerable: true` (girdi doğrulama) → yanıt 2xx (geçersiz gövde kabul edildi).

   Uyuşmazlıklar etiket ya da kod düzeltilerek giderilir. Kalan her istisna `applicable: false` + gerekçe ile
   işaretlenir.
5. İpucu taraması: kodda §4.1'deki yasaklı ifadeler yok.
6. **Tekrar kontrolü:** her uygulamada (metot, uç nokta, rol, beklenen durum kodu, gövde) beşlisi tekil. Gövde,
   anahtarları sıralanmış JSON metni olarak karşılaştırılır. Tekrar bulunursa senaryolardan biri değiştirilir veya
   çıkarılır ve kota sayımı (madde 3) yeniden yapılır.

Bu kontrollerin çıktısı (`kontrol-raporu.md`) arşive eklenir.

## 7. Mühürleme ve saklama

1. Arşiv yapısı:
   ```
   nihai-kume/
     <uygulama_1>/proje/...      # yüklenecek Django projesi
     <uygulama_1>/gereksinim.md
     <uygulama_1>/reference.json
     <uygulama_1>/ground_truth.json
     ... (3 uygulama)
     kontrol-raporu.md
   ```
2. Her dosyanın SHA-256 değeri hesaplanır.
3. Depoya yalnızca `docs/evaluation/h10-02/nihai-kume-hash.json` eklenir: dosya yolu, SHA-256, oluşturma tarihi,
   senaryo sayıları (toplam, açıklı, güvenli). İçerik eklenmez. Bu commit kod dondurulmadan **önce** yapılır.
   - Mühür arşivdeki **bütün** dosyaları kapsar (`kontrol-raporu.md` ve yapay zekâ destekli doğrulama raporu dahil).
     Nihai iş akışı arşivi çözünce her dosyayı mühürle karşılaştırır: mühürde olmayan, eksik ya da değişmiş tek bir
     dosya koşuyu durdurur.
   - Her kayıtta dosya yolu ve SHA-256 bulunur, örneğin
     `{"dosyalar": [{"yol": "nihai-kume/<uygulama>/reference.json", "sha256": "<64 hex>"}]}`. Yollar arşivin kök
     klasörüyle başlayabilir.
4. Arşiv 7-Zip ile AES-256 ve **başlık şifrelemesiyle** (`-mhe=on`) şifrelenir; en az 20 karakterlik rastgele bir
   parola kullanılır. Parola hiçbir yere yazılmaz; yalnızca muhafızda ve (koşudan önce) GitHub gizli değişkeni
   `NIHAI_KUME_PAROLASI` olarak durur.
5. Şifreli arşiv koşu gününe kadar depo dışında saklanır. Koşudan hemen önce depoya
   `docs/evaluation/h10-02/nihai-kume.7z` adıyla eklenir; CI işi (`h10-02-nihai-kosu.yml`, mod `nihai`) yalnızca koşu
   ortamında çözer. (Protokol §4.3'ten sapma: CI'ın arşive erişebilmesi için gerekli; başlıklar şifreli olduğu için
   dosya adları da görünmez.)
6. Çapraz kontrolden sonra etiket düzeltilirse hash dosyası yeniden yayımlanır. **Koşudan sonra hiçbir etiket
   değişmez.**

### 7.1 Koşu günü ve sapma kaydı (muhafız)

- Koşuyu muhafız başlatır. Arşiv yalnızca koşu ortamında çözülür. Parola hedef container'lara aktarılmaz; hiçbir
  kanıta, günlüğe veya çıktıya yazılmaz.
- Yeniden koşu yalnızca altyapı hatasında yapılır (sandbox başlatılamadı, model indirilemedi gibi). Aynı manifestle
  tekrarlanır; hata günlüğü kanıta eklenir. Sonuç beğenilmediği için yeniden koşu yapılmaz.
- Muhafız, hazırlıktan koşu sonuna kadar bir **sapma kaydı** tutar: atlanan veya `applicable: false` yapılan
  senaryo, çapraz kontrol sonrası değişen etiket, altyapı nedeniyle yeniden koşu ve kılavuzdan her ayrılış (tarih ve
  gerekçeyle). Kayıt makalede ayrı bir bölümde raporlanır.
- Koşudan sonra küme açılabilir ve depoya eklenebilir; o andan itibaren yalnızca geliştirme verisi sayılır.

## 8. Çapraz kontrol (dondurmadan sonra)

1. Muhafız, rastgele en az %25'lik bir senaryo örneklemini (her uygulamadan) gereksinim metniyle birlikte çapraz
   kontrolcüye verir. Kodu ve kusur listesini vermez.
2. Çapraz kontrolcü yalnızca gereksinim metnine bakarak her örnek senaryonun `expected_secure_status` ve `kind`
   değerinin doğru olup olmadığını işaretler.
3. Uyuşmazlıklar muhafızca düzeltilir; hash dosyası yenilenir; sapmalar kayda geçer.

## 9. Teslim kontrol listesi

- [ ] 3 uygulama, `manage.py check` temiz
- [ ] Kotalar sağlandı (§2), kontrol raporunda tablo var
- [ ] `reference.json` ↔ `ground_truth.json` birebir
- [ ] Davranış yoklaması temiz veya istisnalar gerekçeli
- [ ] Kodda ipucu yok
- [ ] Tekrar kontrolü temiz (§6.6); her açıklı erişim senaryosunun tek birincil türü var (§2)
- [ ] Sapma kaydı tutuluyor (§7.1)
- [ ] Her etiket muhafız tarafından onaylandı
- [ ] `nihai-kume-hash.json` depoda (dondurmadan önce)
- [ ] Şifreli arşiv depo dışında; parola güvende
- [ ] Rol dağılımı ve yapay zeka kullanımı koşu kaydına yazılacak şekilde not edildi

## 10. Yapay zeka ajanına verilecek başlangıç talimatı

Muhafız aşağıdaki metni, bu kılavuzla birlikte, proje deposuna erişimi olmayan yeni bir ajan oturumuna verir.
`<...>` alanlarını muhafız doldurur.

```
Görevin, bir yazılım test aracının bağımsız değerlendirmesi için 3 küçük Django REST Framework projesinden oluşan
etiketli bir küme hazırlamak. Ekteki kılavuzu (kume-hazirlama-kilavuzu.md) eksiksiz uygula.

Uygulama alanları: <alan 1>, <alan 2>, <alan 3>.
Benim yazdığım kısa gereksinim notları: <notlar>.
Kusur listesi (hangi kuralın kodda çiğneneceği): <liste>.

Kurallar:
- Önce her uygulama için gereksinim.md yaz ve onayıma sun; kodu onaydan sonra yaz.
- Kodda kusurlara dair hiçbir ipucu bırakma.
- reference.json'da güvenli davranışı yaz; kusur bilgisi koyma.
- ground_truth.json'u gereksinim metninden ve kusur listesinden üret.
- §6'daki otomatik kontrolleri yaz, çalıştır ve kontrol-raporu.md'ye sonuçları yaz.
- Her uyuşmazlığı bana bildir; etiketleri ben onaylamadan değiştirme.
- Bu klasör dışındaki hiçbir projeye veya depoya erişme.
```

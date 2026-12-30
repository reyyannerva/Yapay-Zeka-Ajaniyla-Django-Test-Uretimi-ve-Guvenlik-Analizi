# Nihai Bağımsız Değerlendirme Kümesi: Protokol ve Muhafız İş Akışı

Durum: **protokol (taslak)**. Küme bu denetimde oluşturulmadı, görülmedi ve çalıştırılmadı. Koşu H9-06'da (#69)
yapılacaktır (ekip kararı S4, [ekip-incelemesi.json](../../integration/h7-04/ekip-incelemesi.json)). Bu belge,
kümenin geliştirme verisinden ayrı kalması ve sonucun önceden sabitlenmiş koşullarla tek seferde alınması
için gereken adımları tanımlar.

> **H10-02 güncellemesi (Refs #71).** Koşu H9-06'dan Hafta 10'a (#71) aktarıldı. Metrikler, paydalar ve istatistik
> yöntemi [metrik-tanimlari.md](../../evaluation/h10-02/metrik-tanimlari.md) ile önceden kaydedildi. Aşağıdaki
> §4.2, §5 ve §7 bu belgeyle uyumlu hâle getirildi; bunlarla çelişen bir ifade kalırsa metrik tanımları geçerlidir.
> Kümenin bileşimi ve hazırlanışı için [küme hazırlama kılavuzu](../../evaluation/h10-02/kume-hazirlama-kilavuzu.md)
> geçerlidir.

## 1. Neden yeni küme

- H3-03 mühürlü kümesi üretici girdisi olarak kullanıldı ve senaryo kimlikleri ile beklentileri belgelerde açık.
  Nihai bağımsız değerlendirme için kullanılamaz ([bilimsel-yontem-ve-veri.md](bilimsel-yontem-ve-veri.md) §1).
- H7-03 aileleri (`destek_api`, `ekipman_api`), `rota_api`, `siparis_api` ve `kurs_api` bu denetimde istem
  karşılaştırması ve mutasyon için kullanıldı. Bunlar **geliştirme verisidir**.

## 2. Roller

| Rol | Görev | Kısıt |
|---|---|---|
| Muhafız (custodian) | Kümeyi yazar veya toplar, etiketler, şifreler, hash'i yayımlar, koşuyu başlatır | İstem, doğrulayıcı veya puanlayıcı üzerinde çalışmaz; koşudan önce kümeyi kimseyle paylaşmaz |
| Çapraz kontrolcü | Etiketleri hedef kodu çalıştırmadan, yalnızca gereksinim metninden kontrol eder | Muhafızdan farklı kişi; istem ayarlamaz |
| Geliştirici(ler) | Ürünü ve deney yapılandırmasını dondurur | Kümeyi koşudan önce görmez |

Ekip iki kişi olduğu için rol ayrımı şöyle önerilir: kümeyi istem ve doğrulayıcı üzerinde çalışmayan kişi hazırlar,
diğer kişi yalnızca etiket örneklemini kontrol eder (aşağıda §4.4). Danışman veya üçüncü bir kişi çapraz kontrol
yaparsa bağımsızlık güçlenir. Kim olursa olsun, rol dağılımı koşu kaydına yazılır.

## 3. Kapsam ve boyut

- **40–60 rol düzeyinde senaryo.** En az 2 yeni proje ailesi ve sabitlenmiş PyGoat modüllerinden, DRF dışı
  durum koduyla gözlemlenebilen bir alt küme.
- **Denge:** pozitif (açıklık var) ve negatif (güvenli) senaryolar; hedef en az %35 pozitif, en az %35 negatif.
- **Çeşitlilik:** beş HTTP metodu, en az üç rol, nesne sahipliği (BOLA), işlev düzeyi yetki (BFLA), kimlik
  doğrulama, girdi doğrulama (istek gövdeli), en az bir slug veya çok parametreli rota.
- **Birincil kategori:** her senaryonun tek bir birincil açıklık türü vardır (OWASP API Top 10 2023 kodu).
- **Tekilleştirme:** (aile, metot, uç nokta, rol, beklenen durum, gövde) anahtarıyla; envanter betiği
  (`experiments/scenario_inventory/inventory.py`) yalnızca **sayım** için muhafızın yerel kopyasında çalıştırılır.

## 4. Muhafız iş akışı

### 4.1 Oluşturma
1. Hedef projeler geliştirme ailelerinden **farklı alan adları, model adları ve URL yapılarıyla** yazılır veya
   sabitlenmiş bir commit'ten alınır. Geliştirme fixture'larından kopya kod kullanılmaz.
2. Beklentiler hedef çalıştırılmadan, gereksinim metninden yazılır (önce gereksinim, sonra kod).
3. Kasıtlı kusurların yeri ve türü yalnızca etiket dosyasında tutulur; kod yorumlarında ipucu bırakılmaz.

### 4.2 Etiket biçimi
Her senaryo `scenario_score_v2` puanlayıcısının `LabeledScenarioV2` alanlarını taşır (aktör = senaryonun rolü):

| Alan | Açıklama |
|---|---|
| `scenario_id` | Ailenin önekiyle tekil kimlik |
| `endpoint`, `method` | Somut yol ve HTTP metodu |
| `vulnerable` | Bu rol için açıklık var mı |
| `expected_secure_status` | Güvenli uygulamada beklenen durum kodu |
| `vulnerability_type` | OWASP API kodu (pozitiflerde zorunlu) |
| `applicable` | Senaryo HTTP isteğiyle gözlemlenebiliyorsa `true`; `false` ise gerekçe zorunlu. Ürünün neyi destekleyip desteklemediği tahmin edilerek `false` verilmez; ürünün sınırlılıkları ölçümün parçasıdır (H10-02) |

Ek olarak ürünün girdisi olan bağımsız referans JSON'u (ACCESS_RULE, ROLE, isteğe bağlı `request_body`) ayrı
dosyada tutulur. Referans dosyası kusur etiketini **içermez**.

### 4.3 Mühürleme
1. Küme (projeler + referans + etiketler) tek arşivde toplanır; SHA-256 hash'leri dosya başına hesaplanır.
2. Arşiv depo dışında şifreli tutulur (örneğin muhafızın özel deposu veya şifreli arşiv). Depoya yalnızca
   `nihai-kume-hash.json` (dosya adı + hash + oluşturma tarihi) eklenir.
3. Hash commit'i, dondurma commit'inden **önce** yapılır.

### 4.4 Çapraz kontrol
Etiketler önce bağımsız bir yapay zekâ oturumunca tam doğrulanır (yapay zekâ destekli doğrulama; kararı muhafız
verir, rapor mühürlenir). Dondurmadan sonra ve **nihai koşudan önce** çapraz kontrolcü rastgele en az %25'lik bir
örneklemde gereksinim metni ile etiketi karşılaştırır. Uyuşmazlıklar
muhafızca düzeltilir ve **koşudan önce** yeni hash yayımlanır. Koşudan sonra etiket değişikliği yapılmaz.

## 5. Dondurma (koşudan önce)

Tek bir `nihai-kosu-manifest.json` commit'lenir:

- ürün commit SHA'sı; `PROMPT_VERSION` ve seçilen `LLM_PROMPT_VERSION`; `generated_code_policy_v1`;
  `generation_protocol_v1`; `GENERATION_DIRECT_LLM_REFERENCE_FILTER` değeri (bilimsel doğrudan LLM: `false`);
- sağlayıcı, model, Ollama sürümü, sıcaklık, `max_tokens`, zaman aşımı;
- puanlayıcı `scenario_score_v2` (birincil `match_type=False`, ikincil `match_type=True`), mutasyon
  `mutation_ops_v1` + `mutation_harness_v2`; metrik tanımlarının commit'i;
- `GENERATION_ACTOR_CHECK_BLOCKING` değeri (H10-02 kararı: `true`);
- modeller (H10-02 kararı: Ollama `qwen2.5-coder:3b` ve `qwen2.5-coder:1.5b`) ve tekrar sayısı (3); nihai iş akışı
  (`h10-02-nihai-kosu.yml`) bu iki değeri manifestten okur;
- yöntemler: kural tabanlı, doğrudan LLM (yapılandırılmış bağlam), iskelet destekli LLM (ayrı satır), hibrit;
- birincil metrikler ve paydaları (§7).

Manifest commit'inden sonra ürün, istem, doğrulayıcı ve puanlayıcı değişmez.

## 6. Koşu

1. Muhafız arşivi yalnızca koşu ortamına (geçici CI işi veya izole makine) çözer; çözme anahtarı hedef
   container'lara aktarılmaz ve kanıta yazılmaz.
2. Her yöntem için tek koşu. **Yeniden koşu** yalnızca altyapı hatasında (sandbox başlatılamadı, model
   indirilemedi) ve aynı manifestle yapılır; hata günlüğü kanıta eklenir. Test sonucu beğenilmediği için
   yeniden koşu yapılmaz.
3. LLM yöntemleri için değişkenlik: aynı manifestle 3 tekrar; ortalama ve aralık raporlanır. Sıcaklık 0 ise
   tekrarların birebir aynı çıkması beklenir ve bu durum ayrıca not edilir.
4. Fallback ile üretilen kural tabanlı testler LLM sonucuna **sayılmaz**; ayrı satırda raporlanır.

## 7. Raporlanacak metrikler (payda ile)

Tam tanımlar, aralık yöntemleri ve eşleştirilmiş karşılaştırma: [metrik-tanimlari.md](../../evaluation/h10-02/metrik-tanimlari.md).

| Metrik | Tanım | Payda |
|---|---|---|
| İlk geçiş çalıştırılabilirlik | Onarımdan önce ilk doğrulamada VALID | Referanstaki planlı senaryolar (her ACCESS_RULE rol satırı) |
| Aktör düzeltmeli ilk geçiş | İlk geçişte VALID ve aktörü doğru | Referanstaki planlı senaryolar |
| Doğru sonuç | Dondurulmuş beklentiyle uyum | Uygulanabilir senaryolar |
| Senaryo F1 (birincil) | Uç nokta + metot + aktör + beklenen davranış + kanıt; **türden bağımsız**; tekilleştirilmiş; negatifler dahil | Etiketli, denenmiş senaryolar (denenmemişler ayrıca sayılır) |
| Senaryo F1, tür eşleşmeli ve tür doğruluğu (ikincil) | Birincil + açıklık türü (OWASP API 2023) | Etiketli, denenmiş senaryolar / doğru ya da yanlış türlü bulgular |
| Bulgu F1 | Ayrı ölçüm | Bulgu düzeyi |
| Mutasyon skoru | Özgünde PASS, mutantta FAIL | Yoklama altında eşdeğer olmayan mutantlar |
| Uç nokta kapsamı | En az bir geçerli testi olan uç nokta | Desteklenen, bulunan uç noktalar |
| Gecikme, token, maliyet | Çağrı başına ve toplam | LLM çağrıları |

İlk geçiş çalıştırılabilirlik tek başına raporlanmaz. Bu denetimde `pytest_v3`, 36/36 çalıştırılabilir test
üretirken yalnızca 15/34 doğru sonuç verdi (çalıştırma 47406266425). Yanlış kimlikle çalışan bir test de geçerli
bir FAIL üretir.

## 8. Sonrası

- Sonuç, hedeflere ulaşılsın ya da ulaşılmasın, değiştirilmeden raporlanır.
- Küme koşudan sonra açılabilir ve depoya eklenebilir. Bundan sonra yalnızca geliştirme verisi sayılır.
- Sapmalar (atlanan senaryo, altyapı yeniden koşusu, değiştirilen etiket) ayrı bir bölümde listelenir.

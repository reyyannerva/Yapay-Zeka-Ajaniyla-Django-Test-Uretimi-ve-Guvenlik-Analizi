# H10-02 — Metrik tanımları ve istatistik yöntemi (ön kayıt)

> Refs #71. Bu belge bağımsız nihai kümenin koşusundan **önce** dondurulur. Nihai sonuçlar yalnızca burada tanımlanan
> metriklerle, burada tanımlanan paydalarla ve burada tanımlanan karşılaştırmalarla raporlanır. Koşudan sonra
> tanım değiştirilirse değişiklik ve gerekçesi makalede ayrıca belirtilir; özgün tanımla hesaplanan sonuç da verilir.

Uygulama: [`experiments/paper_stats/dev_stats.py`](../../../experiments/paper_stats/dev_stats.py) (tablolar),
[`agent/evaluation/significance.py`](../../../agent/evaluation/significance.py) (aralıklar ve testler),
[`experiments/security_eval/score_security.py`](../../../experiments/security_eval/score_security.py) (senaryo
puanlaması), [`experiments/paper_stats/actor_replay.py`](../../../experiments/paper_stats/actor_replay.py) (aktör
denetimi). Nihai küme: [`experiments/final_eval/`](../../../experiments/final_eval/) (mühür doğrulama, etiketle
puanlama, istatistik) ve [`h10-02-nihai-kosu.yml`](../../../.github/workflows/h10-02-nihai-kosu.yml). Geliştirme
verisiyle üretilmiş tablolar: [gelistirme-istatistikleri.md](gelistirme-istatistikleri.md).

## 1. Ekip kararları

| Karar | İçerik | Gerekçe |
|---|---|---|
| **G-11** | Birincil güvenlik metriği **türden bağımsız tespittir**. Açıklık türünün (BOLA / BFLA / kimlik doğrulama eksikliği) doğruluğu **ikincil** metriktir. Ürünün tür seçimi ayrıca referansın rol tablosuna bağlanır (PR #142); bu, ikincil metriği iyileştirir, birincil metriğin tanımını değiştirmez. | Geliştirme verisindeki bütün FN'ler, açığın bulunduğu ama BOLA/BFLA türünün karıştırıldığı vakalardır (§7). Tür eşleşmesini birincil saymak, "açık bulundu mu?" ile "doğru adlandırıldı mı?" sorularını tek sayıda karıştırır. İkisi ayrı raporlanır. |
| **K-2** (revize) | Aktör denetimi **engelleyicidir** (`GENERATION_ACTOR_CHECK_BLOCKING=true`, varsayılan): kimliği doğrulanmış rolde isteği anonim gönderen ya da anonim rolde kimlik doğrulayan test INVALID olur; doğrudan LLM'de yürütülmez, hibritte kural tabanlı eşdeğeriyle değiştirilir. Referans süzgeci kapalı bilimsel doğrudan LLM protokolü etkilenmez. Ham ilk geçiş oranının yanında **aktör düzeltmeli** oran da raporlanır. | Sözdizimsel olarak geçerli ama yanlış aktörle istek atan bir test çalışır görünür ama gereksinimi sınamaz. Önce yalnızca uyarı olması kararlaştırılmıştı, çünkü denetimin yanlış alarm oranı bilinmiyordu. Geliştirme verisinde kural tabanlı 99 testte 0 yanlış alarm görüldü. Geliştirme tabloları engellemeden önceki ürünle üretildi; aktör düzeltmeli sütun, engellemenin etkisine yakın bir tahmindir. |

| **Model** | Nihai koşu iki yerel modelle: Ollama `qwen2.5-coder:3b` ve `qwen2.5-coder:1.5b`; her yöntem her modelde 3 tekrar. Ayrıntı: [MODEL_SELECTION_DECISION.md](../../audit/week-01-07/MODEL_SELECTION_DECISION.md). | Ücretsiz, kotasız, veri koşucudan çıkmaz; 3B güncel referansla beş uygulamada ölçülmüş en iyi saf LLM sonucuna sahip. Groq ücretsiz kotası 3 tekrarlı koşuyu günlere bölerdi. |
| **İstemler** | Değişmez: doğrudan LLM ve hibrit `pytest_v2`, iskelet `pytest_v5_scaffold`. Deneysel `pytest_v6` (birleşmemiş dal) kullanılmaz. | Geliştirme sonuçlarının hepsi bu istemlerle ölçüldü; v6'nın güncel ürünle ölçümü yok ve eklenmesi yeni geliştirme deneyi gerektirirdi. |
| **Etiket doğrulaması** | Muhafızın etiketleri bağımsız bir yapay zekâ oturumunca (yalnızca küme, gereksinim metni ve kılavuzla) tam doğrulanır ve **yapay zekâ destekli doğrulama** olarak kaydedilir; değişiklik kararını muhafız verir ve sapma kaydına yazar; doğrulama raporu arşive girip mühürlenir. Buna ek olarak dondurmadan sonra, **nihai koşudan önce** en az %25'lik insan çapraz kontrolü yapılır. | İnsan onayı yerine geçmez; tam kapsamlı ikinci okuma sağlar. Ürün geliştirmede de aynı model ailesi kullanıldığı için "aynı aile" sınırlılığı makalede belirtilir. |
| **Mevcut araç temel çizgisi** | Schemathesis temel çizgisi koşulmaz. | Ekip kararı (kapsam). Kural tabanlı yöntem deterministik temel çizgidir; eksiklik makalede sınırlılık olarak yazılır. |

## 2. Değerlendirme birimi ve etiketler

- **Senaryo**, bir erişim kuralının bir rol satırıdır. Kimliği `<gereksinim kodu>-<kanonik rol>` biçimindedir
  (örn. `KRS-09-ANONYMOUS`).
- **Puanlama birimi**: proje × varyant × senaryo. Varyant, özgün uygulama ya da eşdeğer olmayan (NON_EQUIVALENT)
  bir mutanttır.
- **Etiket kahini**: mutasyon düzeneğinin bağımsız HTTP yoklamasıdır. Üretilen testleri kullanmaz.
  - Senaryonun isteği varyantta 2xx dönerse senaryo **açıklıdır**.
  - Beklenen ret kodunu dönerse **güvenlidir**.
  - Başka bir kod dönerse etiket **belirsizdir** ve senaryo puanlanmaz (gerekçesiyle raporlanır).
- **Açıklık türü** (OWASP API Security Top 10 2023):
  - anonim aktör → kimlik doğrulama eksikliği (API2);
  - kaynak sahibi → BFLA (API5);
  - sahip olmayan kullanıcı ya da yönetici için tür, referansın rol tablosundan gelir (`labeling="reference_roles"`).
  - Duyarlılık analizi için eski, rota şekline dayalı etiketleme (`route_kwargs`) korunur.
- **Ağırlıklandırma** (sahte şişirmeyi önlemek için):
  - Özgün varyantta bütün senaryolar puanlanır.
  - Mutantta yalnızca etiketi özgünden **değişen** senaryolar puanlanır.
  - Etiketi değişmeyen güvenli bir senaryoda tespit iddia edilirse bu FP olarak eklenir.
- Nihai kümede etiket kahini, kümenin kendi `ground_truth.json` dosyasıdır (muhafız hazırlar, koşudan önce
  mühürlenir; bkz. küme hazırlama kılavuzu, PR #141). Puanlama kuralları aynıdır.

### 2.1 Nihai kümede puanlama

- **Tek varyant**: özgün uygulama; mutant yoktur. Her senaryo tek birimdir.
- **Tespit kümesi**: `kind = erisim` ve beklenen güvenli durumu ret (401/403/404) olan senaryolar. Ürün yalnızca
  erişim kuralları için güvenlik bulgusu üretir; girdi doğrulama ve 2xx beklentili senaryolar tespit F1'ine girmez.
- **Açıklık türü**: etiketin OWASP kodu (API1 → BOLA, API2 → kimlik doğrulama eksikliği, API5 → BFLA).
- **Doğru sonuç** (protokol §7), payda uygulanabilir **bütün** senaryolar (girdi doğrulama dahil): açıklı senaryoda
  doğru sonuç gözlenen durumu 2xx olan FAIL, güvenli senaryoda PASS'tir. Test üretilmemiş, yürütülmemiş ya da başka
  sonuç vermiş senaryo doğru sayılmaz.
- **Kural tabanlı yöntem** deterministiktir: tek koşulur ve her model tablosunda aynı satırla karşılaştırılır.
- **Eşleştirilmiş karşılaştırma ailesi**: her model ve her tekrar için o tekrardaki bütün yöntem çiftleri (kural
  tabanlı dahil); Holm düzeltmesi aile içinde.
- **Mühür**: çözülen her dosya `nihai-kume-hash.json` ile birebir eşleşmeden hiçbir yöntem koşmaz; etiketler
  yalnızca puanlama adımında okunur, ürüne verilmez.
- **Deneme koşusu** (dondurmadan önce): aynı iş akışı, geliştirme uygulamalarından üretilmiş aynı biçimde bir
  kümeyle (destek, ekipman, rota; 40 senaryo), iki model, bütün yöntemler, tek tekrar. Etiketler H9-06 bağımsız
  yoklama kahininden (`experiments/lifecycle/oracle.json`) türetilir. Amaç zinciri ve süreyi sınamaktır; sonuçları
  geliştirme verisidir. Tekrar birleştirme mantığı birim testleriyle sınanır.

## 3. Güvenlik tespiti

Tespit, ürünün `AUTH_TEST` kaynaklı bulgusudur. Bir tespitin senaryo için **geçerli sayılması** için:

1. tespitin uç nokta, metot ve aktör bilgisi senaryoyla aynı olmalı;
2. tespitteki beklenen durum, senaryonun beklenen güvenli durumuyla aynı olmalı;
3. gözlenen durum 2xx olmalı;
4. tespitin kanıtı olmalı: yürütme kanıtlı FAIL ya da VERIFIED bulgu;
5. yalnızca tür eşleşmeli puanlamada: tespitin türü etiketin türüyle aynı olmalı.

Kanıtsız iddialar (POSSIBLE/UNCERTAIN, gözlenen durumu olmayan FAIL, ERROR) karışıklık matrisine girmez;
"belirsiz tespit" olarak ayrıca sayılır. Teknik hata açıklık sayılmaz. Aynı senaryoya birden çok tespit tek kayıttır.

| Sonuç | Birincil (türden bağımsız, `match_type=False`) | İkincil (tür eşleşmeli, `match_type=True`) |
|---|---|---|
| TP | Açıklı senaryoda geçerli tespit | Açıklı senaryoda geçerli ve **türü doğru** tespit |
| FN | Açıklı senaryoda geçerli tespit yok | Açıklı senaryoda tür eşleşmeli geçerli tespit yok |
| FP | Güvenli senaryoda tespit | Güvenli senaryoda tespit |
| TN | Güvenli senaryoda tespit yok | Güvenli senaryoda tespit yok |
| MISMATCH | — | Açıklı senaryoda yalnızca yanlış türlü tespit; **hem FP hem FN** sayılır |

- **Denenmemiş senaryo**: yürütme kanıtı olmayan senaryodur. Kanıt, PASS sonucu ya da gözlenen durumu kayıtlı FAIL
  sonucudur. Denenmemiş senaryo F1 paydasına girmez; sayısı her tabloda ayrı sütunda verilir. Böylece az test üreten
  bir yöntemin F1'i, kapsam bilgisi saklanarak yükseltilmiş olmaz.
- **Metrikler**:
  - Precision = TP / (TP + FP)
  - Recall = TP / (TP + FN)
  - F1 = 2·TP / (2·TP + FP + FN)
  - Payda 0 ise değer tanımsızdır ("—"); 0 yazılmaz. F1 yalnızca kendi paydası 0 ise tanımsızdır: açıklar varken
    hiçbir şey tespit etmeyen yöntem (precision tanımsız) F1 = 0 alır. (İlk uygulama bu durumu tanımsız sayıyordu;
    PR #147'de tanıma uyduruldu, geliştirme tabloları değişmedi.)
- **Tür doğruluğu** (ikincil, bulgu düzeyi): doğru türlü bulgular / (doğru türlü + yanlış türlü bulgular). Yalnızca
  açıklı senaryolardaki bulgular sayılır.

## 4. Çalıştırılabilirlik

- **Planlı senaryo (payda)**: referanstaki her `ACCESS_RULE` kuralının her rol satırıdır. Payda yöntemden
  bağımsızdır ve H9-06 denetimindeki [`experiments/lifecycle/audit.py`](../../../experiments/lifecycle/audit.py)
  ile aynı tanımı kullanır. "Üretilen + atlanan" toplamı payda olarak **kullanılmaz**: ürünün izini kaybettiği vakalar
  paydadan sessizce düşerdi (bkz. §7, ROT-01-USER).
- **Ham ilk geçiş oranı** = ilk doğrulamada (onarımdan önce) VALID olan test sayısı / planlı senaryo sayısı.
- **Aktör düzeltmeli ilk geçiş oranı** (K-2) = ilk geçişte VALID olup aktörü doğru olan test sayısı / planlı senaryo
  sayısı. "Aktör doğru", testin rolün gerektirdiği kimlik durumunu (anonim ya da kimliği doğrulanmış) kurmasıdır;
  denetim hangi kullanıcının seçildiğini değil, kimlik doğrulamanın yapılıp yapılmadığını sınar.
  Aktör denetimi engelleyiciyken (nihai koşu) ilk geçişte VALID olan bir testin aktörü zaten doğrudur. Bu yüzden
  bilimsel protokol dışındaki yöntemlerde iki oran nihai koşuda çakışır; fark yalnızca geliştirme verisinde görülür.
  - Aktör denetimi, ürünün kendi denetimidir: `check_reference_alignment`, `actor_match` sonucu.
  - Karar verilemeyen aktör (`None`) doğru sayılır ve sayısı ayrı sütunda verilir.
  - Geliştirme koşuları (49752394942, commit `d8c9f83`) `actor_match` alanından **önce** (`007df4e`) üretildi. Bu
    yüzden alan, kayıtlı test kaynağı üzerinde aynı ürün fonksiyonuyla **statik olarak yeniden hesaplanır**.
    Doğrulama: kural tabanlıda 0 uyumsuzluk çıkar ve yayımlanan direct-v2 doğruluğu (0,768) birebir yeniden üretilir.
  - Nihai koşuda alan ürün tarafından doğrudan kaydedilir.
- **Yedek (fallback) testler**: LLM yönteminde kural tabanlı yedekle üretilen testler LLM sonucuna sayılmaz; ayrı
  satırda verilir (protokol §6.4). Hibritin politika gereği kural tabanlı testle değiştirdiği adaylar hibritin
  sonucudur, çünkü hibrit yöntem budur.
- **Gerekçesiz eksik**: planlanıp ne üretilen ne de gerekçeyle atlanan senaryodur. Adı tabloda listelenir.

## 5. Mutasyon skoru

Mutasyon skoru = öldürülen mutantlar / eşdeğer olmayan mutantlar. Eşdeğer mutantlar paydaya girmez.

## 6. İstatistik yöntemi

| Amaç | Yöntem | Not |
|---|---|---|
| Oranların %95 aralığı (precision, recall, ilk geçiş, mutasyon skoru, tür doğruluğu) | **Wilson skor aralığı** | Uç değerlerde (0 ya da n başarı) Wald aralığı gibi çökmez. Örneğin 53/53 recall için alt sınır 0,932'dir. |
| F1'in %95 aralığı | **Yüzdelik bootstrap** | Birimler üzerinden yeniden örnekleme yapılır; 10 000 örneklem, tohum 0 (deterministik). |
| İki yöntemin eşleştirilmiş karşılaştırması | **Kesin McNemar** (iki yönlü binom) | Ölçüt, birimin doğru (TP ya da TN) olup olmadığıdır. Uyuşmazlık az olacağı için ki-kare yaklaşımı kullanılmaz. |
| Çoklu karşılaştırma | **Holm** düzeltmesi | Yöntem çiftlerinin tamamı tek aile sayılır. Hem ham p hem Holm p raporlanır; karar Holm p ≤ 0,05 ile verilir. |

**Eşleştirmenin birim kümesi.** Puanlayıcı, değişmeyen güvenli senaryoyu yalnızca tespit iddia edilmişse yazar. Bu
yüzden puanlanan birimler yönteme göre değişir ve iki yöntemin kesişimi bütün uyuşmazlıkları dışarıda bırakır. İlk
denemede bütün çiftler 0/0 çıkmıştı; bu yöntem bu hatayı önler. Kurallar:

- Birim kümesi, bütün yöntemlerin puanlanan birimlerinin **birleşimidir**.
- Bir yöntemde yazılmamış bir birimi yöntem o varyantta **denediyse**, birim o yöntem için **örtük TN** sayılır
  (denendi, iddia yok, etiket güvenli).
- Yöntem birimi **denemediyse**, birim o yöntemin karşılaştırmalarından çıkarılır ve sayısı raporlanır.

**Bilinen sınırlılıklar** (makalede belirtilir):

- **Tavan durumunda bootstrap aralığı çöker.** Hiç hatası olmayan bir yöntemde (F1 = 1) yeniden örneklemenin
  hepsi 1 verir ve aralık [1; 1] çıkar. Bu, belirsizliğin sıfır olduğu anlamına gelmez. Bu durumda Wilson aralıkları
  belirleyicidir.
- **Denenmemiş birimlerin dışlanması**, az kapsamlı yöntemi karşılaştırmada kayırabilir. Bu yüzden kapsam
  (denenmemiş sayısı) her tabloda ayrıca verilir.
- **Birimler bağımsız değildir.** Aynı senaryonun mutantları birbirine bağımlıdır; aralıklar bu yüzden iyimser
  olabilir. Bu yüzden nihai kümede özgün uygulamadaki tespit (her senaryo tek birim) birincil sonuçtur;
  mutantlar dahil toplam tablo ikincildir.
- **LLM tekrarları.** Protokol §6 gereği LLM yöntemleri aynı manifestle 3 kez koşulur.
  - Nokta tahminleri 3 tekrarın ortalaması ve en küçük–en büyük aralığıdır.
  - Eşleştirilmiş test her tekrar için ayrı hesaplanır ve üçü de raporlanır.
  - Karar **1. tekrara** göre verilir (önceden belirlenmiştir). Tekrarlar farklı sonuç verirse bu ayrıca belirtilir.

## 7. Geliştirme verisi bulguları

Tam tablolar: [gelistirme-istatistikleri.md](gelistirme-istatistikleri.md).

### 7.1 Dondurulacak ürün sürümüyle yeniden koşu (güncel tablolar)

Kaynaklar: mutasyon CI 52790413698, teşhis CI 52790391879; ikisi de `e40afd0` (#142, #144, #145 sonrası), Ollama
`qwen2.5-coder:1.5b`, beş uygulama, ayarlar önceki koşularla aynı. Paydalar: 64 eşdeğer olmayan mutant (aynı), 102
planlı senaryo (önceki teşhis koşusu, referanslara SIP-21, KRS-22, KRS-23 eklenmeden önceydi: 99).

- **Tür doğruluğu bütün yöntemlerde 1,000** (önce 0,947–0,962): BOLA/BFLA türü artık referansın rol tablosundan
  seçiliyor (#142). Tür eşleşmeli ve türden bağımsız F1 aynı çıkıyor.
- **Küme yine tavanda.** Türden bağımsız F1: kural tabanlı, iskelet, direct-v2 ve hibrit 1,000; bilimsel protokol
  0,976. Tek fark yine iki mutantta `KRS-09-ANONYMOUS` için 2 FP; önceki koşuda direct-v2 ve hibritteydi, bu koşuda
  bilimsel protokolde (referans süzgeci kapalı). Hiçbir çift anlamlı değil (ham p ≥ 0,5, Holm p = 1).
- **Kural tabanlı kayıp giderildi.** Gerekçesiz eksik yok; kural tabanlı ilk geçiş 98/102 = 0,961 (#144). Kalan 4
  eksik, ürünün gerekçeyle atladığı senaryolardır (sahiplik verisi yok).
- **Aktör denetimi engelleyici (#145).** direct-v2'de yanlış aktörlü test artık ilk geçişte VALID sayılmıyor: ham ve
  aktör düzeltmeli oran aynı (0,775). Bilimsel protokol engellenmez: ham 0,873, aktör düzeltmeli 0,765 (11 yanlış
  aktör). Hibrit, geçersiz adayları kural tabanlıyla değiştirdiği için 0,961.
- Mutasyon skoru: bilimsel protokol 59/64 (önce 56/64); diğerleri değişmedi.

### 7.2 Önceki koşular (kararların gerekçesi; geçmiş kayıt)

Kaynaklar:

- mut5, CI koşusu 49760319601 (commit `b3d484c`);
- mut6, CI koşusu 49766345575 (commit `1549f4c`);
- teşhis, CI koşusu 49752394942 (commit `d8c9f83`);
- model: Ollama `qwen2.5-coder:1.5b`.

- **Geliştirme kümesi tavanda.**
  - Türden bağımsız F1: kural tabanlı ve iskelet destekli LLM 1,000; bilimsel protokol 1,000; hibrit 0,981;
    direct-v2 0,974.
  - Yöntemler arasındaki tek fark, iki mutantta `KRS-09-ANONYMOUS` için direct-v2 ve hibritin ürettiği 2 FP'dir.
  - Hiçbir çift anlamlı değildir: ham p ≥ 0,5, Holm p = 1.
  - Sonuç: geliştirme verisi yöntemleri ayırt edemiyor. Bağımsız ve daha zor bir nihai küme bu yüzden zorunludur.
- **Bütün FN'ler tür karışıklığıdır (G-11'in gerekçesi).**
  - Tür eşleşmeli puanlamada her yöntemde 2 FN var (kural tabanlı TP 51 / FP 2 / FN 2 / TN 45, F1 0,962).
  - Bu 2 FN'nin ikisi de türden bağımsız puanlamada TP olur. Açık bulunmuş, yalnızca BOLA/BFLA türü karışmıştır.
  - Yayımlanan tür eşleşmeli değerler birebir yeniden üretilir: 0,962 / 0,923 / 0,950 / 0,944.
  - Örnek: `DST-06-USER` ("talebi yalnızca personel kapatır"). Kural yalnızca yöneticiye izin verdiği için açık BFLA'dır; ürün aktör ilişkisine (sahip olmayan) bakıp BOLA demişti. PR #142 türü referansın rol tablosundan seçer; geliştirme değerleri bu değişiklikten önceki commit'lere aittir.
    Kalan fark: kuralda hiçbir role 2xx verilmemişse ürün aktör ilişkisine (sahip olmayan → BOLA), puanlayıcı rota şekline (nesne rotası → BOLA) bakar. Nihai kümede tür, muhafızın etiketinden gelir.
- **Aktör düzeltmesi (K-2) sıralamayı değiştiriyor.**
  - Hibritin ham ilk geçiş oranı 0,960, aktör düzeltmeli oranı 0,879; kural tabanlı ise 0,949.
  - Yani küçük modelde hibrit, ham oranda kural tabanlının üstünde, gereksinimi doğru sınama oranında altındadır.
  - direct-v2'de 0,838 → 0,768 (7 yanlış aktör).
- **Ürün bulgusu: kimlik doğrulama mekanizması yanlış çıkarılıyor** (`rota_api / ROT-01-USER`; ayrı PR'da
  düzeltildi: özet artık uç nokta düzeyiyle aynı kuralı izler).
  - Kural tabanlı yöntem bu senaryoyu ne üretmiş ne de gerekçeyle atlamış. Kural tabanlı ilk geçiş oranının 94/99
    olmasının nedeni budur.
  - Neden statik olarak yeniden üretildi:
    - rota_api `REST_FRAMEWORK` sözlüğünü tanımlıyor ama `DEFAULT_AUTHENTICATION_CLASSES` anahtarını vermiyor;
    - `core/ast_analysis/summary.py` bu durumda mekanizmayı `["unknown"]` yazıyor;
    - kural tabanlı planlayıcı da kullanıcılı bütün vakaları `UNSUPPORTED_AUTH` ile reddediyor.
  - DRF, anahtar eksikken varsayılan Session + Basic kimlik doğrulamasını uygular; doğru çıkarım budur.
  - O koşuda ret iz bırakmadı. Reddi tanı kaydına yazan F-027 izlemesi (`64346dd`), koşunun commit'i `d8c9f83`'ten
    sonra
    birleştirildi (iki commit arasındaki süre 8 dakikadır). Güncel ürün reddi tanı olarak kaydeder, ama vakayı
    yine üretmez.
  - **Nihai kümeye etkisi**: bu kalıbı kullanan bir uygulamada kural tabanlı yöntem ve hibritin kural tabanlı yedeği
    kullanıcılı vakaları kaybeder. Düzeltme dondurmadan önce yapılır; kümeyi ürüne göre uyarlamak yerine ürün
    düzeltilir.

## 8. Nihai küme protokolünden sapmalar

[Nihai küme protokolü](../../audit/week-01-07/nihai-kume-protokolu.md) §5 ve §7 ile aşağıdaki farklar vardır.
Bu farklar protokole işlendi (H10-02 güncellemesi). Dondurma manifestine bu belgenin commit'i yazılır.

| Protokol | Bu belge | Gerekçe |
|---|---|---|
| §7 ilk geçiş paydası: "tüm üretilen testler" | Referanstaki planlı senaryolar (§4) | Üretilen testlere bölmek, vakayı hiç üretmeyen yöntemi ödüllendirir. H9-06'da yayımlanan değerler de zaten planlı paydayla (99) hesaplanmıştı. |
| §7 senaryo F1: "uç nokta + açıklık türü + …" (tür eşleşmeli) | Birincil: türden bağımsız; tür eşleşmeli F1 ve tür doğruluğu ikincil (§3) | G-11 kararı. |
| §5 puanlayıcı `scenario_score_v1`, `mutation_harness_v1` | `scenario_score_v2` (`match_type` seçeneğiyle), `mutation_harness_v2` | v1 tespiti yalnızca uç nokta + metotla eşler: aynı uçta bir aktör için doğru tespit, diğer aktörün senaryosunda FP sayılır. v2 eşleşmeye aktörü, davranış yorumunu ve kanıt koşulunu ekler; geliştirme sonuçları v2 ile üretildi. |
| §7 "Doğru sonuç" | Aktör düzeltmeli ilk geçiş (§4) ile birlikte | K-2 kararı. |
| §5 manifest | `GENERATION_ACTOR_CHECK_BLOCKING=true` de kaydedilir | K-2 (revize) kararı yöntem davranışını değiştirir. |
| — | Wilson / bootstrap / kesin McNemar + Holm (§6) | Protokolde istatistik yöntemi tanımlı değildi. |
| Plan: güçlü model Groq `openai/gpt-oss-120b` | Ollama `qwen2.5-coder:3b` + `qwen2.5-coder:1.5b` (§1) | Ücretsiz kota 3 tekrarlı koşuyu günlere bölerdi; ücretli kullanım ve Gemini ücretsiz katmanı ekip kararıyla seçilmedi. |
| §4 etiket onayı: muhafız | Muhafız + yapay zekâ destekli tam doğrulama; insan çapraz kontrolü (%25) dondurmadan sonra, **koşudan önce** (§1) | Düzeltme gerekirse mühür koşudan önce yenilenebilsin; koşudan sonra etiket değişmez. |
| Plan: Schemathesis temel çizgisi | Koşulmaz (§1) | Kapsam kararı. |
| Deneme koşusu kapsamı tanımlı değildi | 3 geliştirme uygulaması, iki model, bütün yöntemler, tek tekrar (§2.1) | Zincirin bütün mekanizmaları ve nihai ölçekteki süre sınanır; tekrar mantığı birim testinde. |
| §7 metrik listesi: mutasyon skoru, bulgu F1, uç nokta kapsamı, gecikme/token/maliyet | Bağımsız kümede mutasyon skoru ve bulgu F1 üretilmez; uç nokta kapsamı, gecikme ve token koşu kanıtından (`diagnostic.json`) yalnızca betimsel raporlanır, çıkarımsal test yapılmaz; maliyet yerel model nedeniyle API ücreti 0'dır, CI süresi raporlanır | Bağımsız kümede mutant yoktur (§2.1); mutasyon skoru geliştirme verisiyle (§7.1) raporlanır. Bulgu düzeyi F1, senaryo F1'i (birincil) ile aynı bulgulardan türetildiği için ayrı hipotez taşımaz. Bu kapsam dondurma manifestinde (`metrik_kapsami`) sabitlendi. |

## 9. Yeniden üretim

Girdiler CI artefaktlarıdır ve depoda değildir. Yerel arşivde tutulurlar (makaleyle birlikte Zenodo'ya konacak).
SHA-256 özetleri [gelistirme-istatistikleri.md](gelistirme-istatistikleri.md) dosyasının kaynaklar tablosundadır.
Çıktı deterministiktir: aynı girdiyle iki çalıştırma bayt bayt aynı JSON üretir.

```bash
python experiments/paper_stats/dev_stats.py \
  --mutation <arşiv>/52790413698/mutation-mut6-*/mutation.json \
  --diagnostic <arşiv>/52790391879/llm-diagnostic-cov-*/diagnostic.json \
  --json docs/evaluation/h10-02/gelistirme-istatistikleri.json \
  --md docs/evaluation/h10-02/gelistirme-istatistikleri.md
```

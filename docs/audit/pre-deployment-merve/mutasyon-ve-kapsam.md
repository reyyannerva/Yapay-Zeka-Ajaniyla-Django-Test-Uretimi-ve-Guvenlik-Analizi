# Mutasyon testi ve kapsam (Aşama F)

Dal: `improvement/merve-pdq-mutation` (taban `improvement/merve-pdq-ai`; beş geliştirme fixture'ı ve ölçülmüş test
kaynakları bu dalda). Kod: `experiments/pdq_mutation/`.

## Soru

Üretilen testler, hedef uygulamanın güvenlik ve doğrulama davranışındaki **küçük, gerçekçi bozulmaları** yakalıyor mu?
Yöntemler (kural tabanlı, saf doğrudan LLM, yapılandırılmış bağlam LLM, iskelet destekli LLM, hibrit) arasında fark
var mı, ve hibritte LLM'in kural tabanlıya **ek** katkısı var mı? Senaryo doğruluğu (34/34) tavana ulaştığı için bu,
yöntemleri ayırt edebilecek ikinci bir ölçüttür.

## Kapsam ve veri

- Hedefler: `destek_api`, `ekipman_api`, `rota_api`, `kurs_api`, `siparis_api` (yalnızca geliştirme fixture'ları;
  mühürlü H3-03 kümesi ve gelecekteki nihai küme kullanılmaz).
- Testler: ürün akışının **yürüttüğü** üretilmiş testler (doğrulamadan geçmemiş aday yok), 10 yöntem/model varyantı,
  828 test. Kaynak: yerel 7b/Groq matrisi ve CI 1.5b tekrarlarının ilk tekrarı (`r1`). Manifesto SHA-256 ile
  dondurulur (`frozen_tests.json`).
- Mutantlar: 12 işleç, 68 aday (`mutants.json`, envanter SHA-256 `f2a3bfb1…`). Koşudan önce donduruldu; koşu her
  mutantı yeniden üretip dosya özetini doğrular.

| İşleç | Ne bozar |
|---|---|
| `PERM_DROP` | `permission_classes` listesinden bir sınıf çıkar (kimlik doğrulama / BFLA) |
| `PERM_WEAKEN` | IsAdminUser → IsAuthenticated, IsAuthenticated → AllowAny |
| `OBJ_PERM_TRUE` | nesne/istek izni her zaman True (BOLA) |
| `CMP_NEGATE` | karşılaştırma tersine (== ↔ !=, in ↔ not in) |
| `BOUNDARY` | sınır kayması (< ↔ <=, > ↔ >=) |
| `BOOLOP_SWAP` | or ↔ and (sahip-veya-personel) |
| `STAFF_TRUE` | `is_staff` → True (ayrıcalık yükseltme) |
| `QUERYSET_UNSCOPE` | `.filter(sahip=…)` → `.all()` (veri sızıntısı) |
| `STATUS_CHANGE` | yanıt durum sabiti değişir |
| `VALIDATION_DROP` | doğrulayıcıdaki `raise ValidationError` kaldırılır |
| `READ_ONLY_DROP` | `read_only_fields`'ten alan çıkar (toplu atama) |
| `DEFAULT_PERM` | `DEFAULT_PERMISSION_CLASSES` → AllowAny |

Kolay mutant seçilmedi: işleçlerin ürettiği **tüm** sözdizimi geçerli adaylar koşulur. Aynı mutasyonlu kaynağı
üreten adaylar tekilleştirilir.

## Yürütme

Ürünün kendi `build_workspace` + `SandboxRunner` yolu: ağsız, root olmayan, salt okunur Docker sandbox. Her proje için
önce **mutasyonsuz temel koşu**, sonra her mutant için aynı testler. Bir mutantta tüm yöntemlerin testleri tek
çalışma alanında koşar (yöntem başına ayrı modül).

## Öldürme kuralı

- Yalnızca temel koşuda **PASS** olan test öldürme kanıtı olabilir.
- Mutantta o test **assert FAIL** vermelidir (sandbox `FAIL` = AssertionError); gözlenen HTTP durumu kayda geçer.
- ERROR (fixture/import/toplama), TIMEOUT ve altyapı hatası **öldürme sayılmaz**.
- Mutant, yöntem başına: `KILLED`, `SURVIVED`, `AMBIGUOUS` (öldüren yok ama uygun test teknik hata verdi),
  `TIMEOUT`, `NO_ELIGIBLE` (yöntemin o projede temelde PASS testi yok; paydaya girmez).
- Mutasyonlu proje yüklenemezse mutant `INVALID`; paydaya girmez, sayısı raporlanır.
- Hiçbir yöntemin öldüremediği geçerli mutant **eşdeğer aday**; belirsizler ve eşdeğer adaylar **insan incelemesi
  bekliyor** olarak kalır. Eşdeğerlik iddia edilmez.

Skor iki sınırla verilir: **alt sınır** = öldürülen / değerlendirilen (incelemesiz); **üst sınır** = öldürülen /
(değerlendirilen − eşdeğer aday).

## Kapsam ölçümü

- **Kod kapsamı:** her yöntemin testleri aynı sandbox çalışma alanında `coverage.py` (7.6.1) altında koşar; yalnızca
  hedefin davranış dosyaları (views, permissions, serializers, models) ölçülür. Bunun için yalnızca deneyde kullanılan
  türev imaj `testkalkan-sandbox:pdq-cov` kullanılır; ürün imajı değişmez.
- **Endpoint (işlem) kapsamı:** ürünün AST analizinin keşfettiği (metot, yol) işlemlerinden, yöntemin temelde
  PASS/FAIL ile yürüttüğü testlerin gittiği işlemlerin oranı (testin hedefi referanstaki senaryo tanımından okunur).
- TestKalkan'ın kendi birim test kapsamından ayrıdır.

## Sonuçlar (koşu `tam-3a6a732`, 2026-12-06)

Kanıt: `experiments/pdq_mutation/results/tam-3a6a732/` (`mutation_results.json`, `summary.json`, `summary.md`).
68 mutantın hepsi geçerli (yüklenemeyen 0). Temel koşuda her yöntemin testleri ürün koşusuyla aynı sonucu verdi.

| Yöntem (ilk tekrar) | Değerlendirilen | Öldürülen | Hayatta | Belirsiz | Alt sınır | Üst sınır | RB'ye ek öldürülen |
|---|---|---|---|---|---|---|---|
| kural tabanlı | 68 | 43 | 19 | 6 | 0,632 | 0,878 | — |
| saf doğrudan, 7b v6 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |
| saf doğrudan, 1.5b v6 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |
| yapılandırılmış bağlam, 7b v6 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |
| yapılandırılmış bağlam, Groq gpt-oss-120b v6 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |
| yapılandırılmış bağlam, 1.5b v6 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |
| yapılandırılmış bağlam, 1.5b **v2** | 68 | 41 | 21 | 6 | 0,603 | 0,837 | 0 |
| iskelet destekli, 7b v5 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |
| hibrit, 7b v6 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |
| hibrit, 1.5b v6 | 68 | 43 | 19 | 6 | 0,632 | 0,878 | 0 |

Üst sınırın paydası: 68 − 19 eşdeğer aday = 49.

| İşleç | En az bir yöntemce öldürülen | Eşdeğer aday | Belirsiz |
|---|---|---|---|
| BOOLOP_SWAP | 3 | 0 | 0 |
| BOUNDARY | 3 | 2 | 0 |
| CMP_NEGATE | 8 | 1 | 0 |
| DEFAULT_PERM | 0 | 5 | 0 |
| OBJ_PERM_TRUE | 3 | 0 | 0 |
| PERM_DROP | 9 | 2 | 3 |
| PERM_WEAKEN | 9 | 3 | 3 |
| QUERYSET_UNSCOPE | 1 | 1 | 0 |
| READ_ONLY_DROP | 0 | 5 | 0 |
| STAFF_TRUE | 2 | 0 | 0 |
| STATUS_CHANGE | 2 | 0 | 0 |
| VALIDATION_DROP | 3 | 0 | 0 |

### Yorum

1. **Yöntemler mutasyonda ayırt edilemiyor.** v6 istemiyle her LLM varyantı (saf, yapılandırılmış, iskelet, hibrit;
   1.5b, 7b ve Groq) kural tabanlıyla **aynı 43 mutantı** öldürüyor ve öldürme kanıtı sayısı da aynı (yöntem başına
   86 test-mutant çifti; 1.5b v2'de 64). LLM'in kural tabanlıya ek öldürdüğü mutant **0**; hibritte yalnızca LLM motorlu testlerin ek
   katkısı da **0**. Bunun nedeni ölçümle uyumlu: v6 istemi senaryoyu, istek satırlarını ve beklenen durumu verdiği
   için LLM testleri kural tabanlı testlerin işlevsel kopyası oluyor. Senaryo doğruluğundaki tavan (34/34) burada da
   görülüyor.
2. **Tek fark istem sürümünden:** 1.5b + v2 iki mutantı kaçırıyor (`kurs_api` kontenjan sınırı ve kayıt durum kodu);
   kurs projesinde v2'nin temelde PASS veren testi 21, diğerlerinde 23.
3. **Yöntemlerin ortak kör noktaları** (tüm varyantlarda hayatta kalan 19 mutant; analist notu, nihai eşdeğerlik
   kararı insan incelemesine bırakıldı):
   - `READ_ONLY_DROP` ×5 (`sahip`/`durum` yazılabilir hâle geliyor): toplu atama açığı; hiçbir test bu alanları
     göndermiyor. Büyük olasılıkla **eşdeğer değil**, senaryo boşluğu.
   - `PERM_DROP`/`PERM_WEAKEN` (ekipman detay ve bakım raporu, kurs DELETE): anonim isteğin bu uçlara gittiği test
     yok. Büyük olasılıkla eşdeğer değil, senaryo boşluğu.
   - `BOUNDARY` ×2 (kurs kontenjan alt sınırı, sipariş adet alt sınırı): sınır değeri testi yok.
   - `QUERYSET_UNSCOPE` (rota): listeye başkalarının kaydı giriyor ama durum kodu değişmiyor; testler yalnızca durum
     doğruladığı için yakalanamıyor.
   - `DEFAULT_PERM` ×5 ve `destek_api` DEBUG ayarı: uçların hepsi açık `permission_classes` taşıdığı için varsayılan
     izin test edilen davranışı etkilemiyor olabilir. **Eşdeğer adayı** olarak en güçlü grup.
4. **Belirsiz 6 mutant:** izin kaldırıldığında uygulama anonim istekte `ValueError`/`TypeError` ile çöküyor (gerçek
   sunucuda 500). Testler bunu assert FAIL değil ERROR olarak görüyor; kurala göre öldürme sayılmadı. İnsan incelemesi
   bunları "yakalandı" kabul ederse alt sınır 49/68 = 0,721 olur.

**Sonuç:** Geliştirme kümesinde LLM yöntemlerinin kural tabanlıya ölçülebilir ek katkısı yok. Bu sonuç, plandaki
4b maddesinin (hibritte LLM'den kural tabanlının üretmediği **ek** senaryo adayları: gövde/sınır varyantları,
sahip-olmayan/BFLA yolları) neden gerekli olduğunu gösteriyor: hayatta kalan mutantların çoğu tam olarak bu
sınıflarda.

## Kapsam sonuçları (koşu `tam-18e5c55`, 2026-12-06)

Kanıt: `experiments/pdq_mutation/results/kapsam-18e5c55/coverage_results.json` (imaj `testkalkan-sandbox:pdq-cov`,
coverage 7.6.1, aynı dondurulmuş test manifestosu `96b64680…`). 50 yöntem × proje ölçümünün hepsinde coverage
çıktısı alındı; altyapı hatası yok.

Hücre: **satır kapsamı · kapsanan / keşfedilen işlem** (keşfedilen: destek 9, ekipman 8, kurs 8, rota 3, siparis 9).

| Yöntem (ilk tekrar) | destek_api | ekipman_api | kurs_api | rota_api | siparis_api |
|---|---|---|---|---|---|
| kural tabanlı | 0,978 · 7/9 | 0,959 · 7/8 | 1,0 · 8/8 | 0,864 · 3/3 | 1,0 · 8/9 |
| v6'lı tüm LLM varyantları (saf, yapılandırılmış, iskelet, hibrit; 1.5b, 7b, Groq; 8 varyant) | 0,978 · 7/9 | 0,959 · 7/8 | 1,0 · 8/8 | **0,909** · 3/3 | 1,0 · 8/9 |
| yapılandırılmış bağlam, 1.5b **v2** | 0,978 · 6/9 | 0,878 · 7/8 | 0,970 · 7/8 | 0,864 · 3/3 | 1,0 · 7/9 |

v6'lı sekiz varyantın değerleri birbirinin aynısı (ayrı satırlar `coverage_results.json`'da).

- **Ölçülebilir tek LLM katkısı:** rota'da v6'lı LLM varyantları kural tabanlının üretmediği `ROT-01-USER` (kimlikli
  liste) testini üretiyor; `notlar/views.py`'de 1 ek satır (16 deyimin 13'ü → 14'ü). Aynı uç kural tabanlıda anonim testle
  zaten kapsandığı için işlem kapsamı değişmiyor. Bu test yalnızca durum kodunu doğruladığından rota
  `QUERYSET_UNSCOPE` mutantını öldürmüyor (mutasyonda ek katkı yine 0).
- **Hiçbir yöntemin gitmediği uçlar:** `GET /api/` (API kökü, destek ve siparis), `GET /api/talepler/` (destek liste)
  ve `GET /api/ekipmanlar/{pk}/` (ekipman detay). Ekipman detayı mutasyonda hayatta kalan `PERM_DROP`/`PERM_WEAKEN`
  mutantlarıyla örtüşüyor.
- 1.5b + v2, kaçırdığı senaryolar nedeniyle hem satırda hem işlemde geride; mutasyondaki iki kaçırılan mutantla
  tutarlı.
- Satır kapsamının yüksek olması (0,86–1,0) küçük fixture'ların sonucudur; satırı yürütmek davranışı doğrulamak
  değildir: satır kapsamı bu kadar yüksekken mutasyonda 19 mutant hayatta kalıyor.

## Sınırlılıklar

- Fixture'lar küçüktür (proje başına 8–18 mutant); sonuçlar bu beş geliştirme uygulamasına özgüdür.
- Testler yalnızca HTTP durum kodunu doğrular. Durumu değiştirmeyen davranış bozulmaları (ör. sahiplik süzgecinin
  kaldırılmasıyla listeye başkalarının kaydının girmesi) bu testlerle yakalanamaz; bu bir ölçüm sonucudur, eşdeğerlik
  değildir.
- Testler her yöntemin ilk tekrarından alınır; tekrarlar arası test kaynağı farkı ayrıca raporlanmaz.

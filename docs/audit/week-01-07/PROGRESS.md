# Hafta 1–7 Denetimi ve Faz II — İlerleme (devam noktası)

Dal: `docs/week-01-07-retrospective-audit` (taslak PR #118; birleştirilmedi). Taban `main` @ `aef5f1c`;
`6c1b0db`'de `main` @ `39d5ae5` (PR #120, #122) dala birleştirildi (tek çakışma `.gitignore`, `main` sürümü alındı;
geçmiş yeniden yazılmadı).

## Faz A — tamam (commit'ler `0801bc4`…`cf7748a`, düzeltmeler `0708dce`, `e7bfee9`)
- Bytecode: `.gitignore`; izlenen 4 `.pyc` kaldırıldı (H7-03 bütünlük manifesti `__pycache__` hariç tutuyor). `1cf51aa` boş commit (yanlışlıkla; içerik `d1f2c46`'da kaldırılmıştı).
- DST-09-USER gerilemesi: kök neden — v2 istemindeki istek satırı atamasız (`api_client.put(...)`). `pytest_v3` istek satırını `response = ...` ile verir.
- **Varsayılan istem `pytest_v2`'ye geri alındı (`e7bfee9`).** Matris 47406266425'te v3 eşleştirilmiş 34 vakada 15/34'e geriledi (v2: 26/34, iki koşuda aynı): 1.5B model kimlik doğrulama satırını yoruma çevirip atladı → anonim istek 401 → "FAIL (401≠400)". v3 seçilebilir kalır.
- Sürümlü istemler: v1 (dondurulmuş, `prompt_v1.py`), v2, v3, v4 (tek role özgü), v5_scaffold (iskelet destekli; doğrudan LLM sayılmaz). Atıf: v1 `unstructured_llm`, v2–v4 `structured_context_llm`, v5 `scaffold_assisted_llm`.
- F-004 güvenlik politikası: `agent/test_generation/validation/policy.py` (`generated_code_policy_v1`), engelleyici, düzeltilmez, DB `REJECTED_POLICY`.
- F-005: `GENERATION_DIRECT_LLM_REFERENCE_FILTER=false` ile önerideki doğrudan LLM (referans filtresiz; politika/sözdizimi/izole yürütme korunur). Protokol çalışma meta verisinde `generation.protocol`.
- Senaryo düzeyi puanlayıcı: `agent/evaluation/scenario_scoring.py` (`scenario_score_v1`) + 12 test.

## Faz B — matris 47406266425 (`cf7748a`; destek+ekipman+rota, qwen2.5-coder:1.5b, Ollama 0.9.0)

Payda: üretilen test sayısı (36; DST-03-OWNER planlayıcıda MISSING_SCENARIO_DATA ile atlandı). "Doğru" = H7-05
eşleştirilmiş 34 vaka (32 yürütülen + 2 beklenen atlama), dondurulmuş beklentiyle. İlk geçiş = düzeltmesiz PASS/FAIL.

| Varyant | Atıf | Sonuçlar | İlk geçiş | Doğru (34) | Token (istem/yanıt) | LLM süresi |
|---|---|---|---|---|---|---|
| rule-based | kural | 33 PASS / 2 FAIL (35 test) | 35/35 | 34/34 | — | — |
| direct-v2 | structured_context | 25 PASS / 4 FAIL / 5 ERROR / 2 UNVERIFIABLE | 29/36 | 26/34 | 25657 / 4783 | 410 s |
| direct-v3 | structured_context | 14 PASS / 22 FAIL | 36/36 | 15/34 | 25441 / 4428 | 695 s |
| direct-v3 bilimsel (filtresiz) | structured_context | 13 PASS / 23 FAIL | 36/36 | 14/34 | 25441 / 4403 | 630 s |
| direct-v4 | structured_context | 35 ERROR / 1 UNVERIFIABLE | 0/36 | 2/34 | 21289 / 5546 | 565 s |
| scaffold-v5 | scaffold_assisted | 33 PASS / 2 FAIL / 1 REJECTED_POLICY | 35/36 | 33/34 | (kayıp, aşağı bkz.) | (kayıp) |
| hybrid-v3 | structured_context | 14 PASS / 22 FAIL (fallback yok) | 36/36 | 15/34 | 25441 / 4428 | 679 s |

Gözlemler:
- **İlk geçiş çalıştırılabilirlik tek başına yanıltıcıdır:** v3 36/36 "çalıştırılabilir" ama yalnızca 15/34 doğru;
  yanlış kimlikle çalışan test geçerli bir FAIL üretir. Raporlarda doğruluk her zaman yanında verilmelidir.
- v4: model import satırlarını tamamen attı → `NameError: User` (35/36). Statik doğrulayıcı tanımsız adı yakalamıyor
  (yürütmede ERROR olur) — bulgu F-024 adayı.
- v5: `llm_calls=17` (çalıştırma başına) LLM'in çağrıldığını gösterir; teşhis betiğinin eşleme ifadesi v5 başlığını
  ("Senaryo: X") tanımadığı için token/gecikme senaryolara bağlanamadı. `e7bfee9`'da düzeltildi; yeniden ölçüm 49648818575.
- Sıcaklık sabit: v3 ve hybrid-v3 aynı token sayıları → çıktı belirlenimci; değişkenlik için tekrar yerine farklı
  sıcaklık/tohum gerekir (yapılmadı).
- Mühürlü küme bütünlüğü her varyantta kayıtlı hash'le eşleşti (`sealed_integrity.json`).

### Geliştirme yeniden koşusu 49648818575 (`6c1b0db`, varsayılan v2)

| Varyant | Sonuçlar | İlk geçiş | Doğru (34) | Token | Not |
|---|---|---|---|---|---|
| direct-v2 | 25 PASS / 4 FAIL / 5 ERROR / 2 UNVERIFIABLE | 29/36 | 26/34 | 25657 / 4783 | Üçüncü koşuda da 26/34 (belirlenimci) |
| direct-v2 bilimsel (filtresiz) | 27 PASS / 4 FAIL / 5 ERROR | 31/36 | 28/34 | 25657 / 4783 | Filtre 2 doğru testi UNVERIFIABLE diye ayıklıyordu |
| hybrid-v2 | 27 PASS / 4 FAIL / 5 ERROR (34 LLM + 2 kural) | 31/36 | 28/34 | 25657 / 4783 | 2 fallback kural testi LLM'e **sayılmaz**: LLM payı 26/34 |
| scaffold-v5 | 33 PASS / 2 FAIL / 1 ret | 35/36 | 33/34 | 12595 / 3482 | Ayrı yöntem (iskelet destekli) |

LLM süresi aynı yapılandırmada 410–711 s arasında değişti (CI gürültüsü); token sayıları birebir aynı.

### Korpus (siparis_api + kurs_api) — 49653848406 (`f57adcc`, F-025 sonrası)

Güvenlik senaryosu = erişim reddi bekleyen rol senaryosu (siparis 10, kurs 8); kasıtlı kusur: SIP-16-USER, KRS-12-USER
(BFLA). "NA" = test kanıt üretmedi (ERROR, yürütülmedi veya yanlış aktör); TN sayılmaz (F-027).

| Varyant | siparis TP/FP/FN/TN/NA | kurs TP/FP/FN/TN/NA | İlk geçiş (49 test) | Token |
|---|---|---|---|---|
| rule-based | 1/0/0/9/0 | 1/0/0/7/0 | 49/49 | — |
| direct-v2 | 1/0/0/7/2 | 0/0/0/7/1 | 42/49 | 34771 / 6878 |
| direct-v2 bilimsel | 1/0/0/7/2 | 0/0/0/7/1 | 44/49 | 34771 / 6878 |
| hybrid-v2 | 1/0/0/7/2 | 0/0/0/7/1 | 44/49 | 34771 / 7008 |
| scaffold-v5 | 1/0/0/8/1 | 1/0/0/4/3 | 31/49 | 17685 / 3452 |

- F-025 doğrulandı: doğrudan LLM ilk kez davranışsal bulgu üretti (SIP-16-USER, VERIFIED).
- v5 redleri (siparis 5, kurs 13) güvenlik politikası değil: model iskelet yerine yalnızca assert satırını döndürdü
  (`MISSING_TEST_FUNCTION` + `REFERENCE_MISMATCH`). v5 istem tasarımı sınırı; ekip kararı.
- Tüm koşularda `generated_code_policy_v1` meşru bir testi reddetmedi.

## Faz D — mutasyon
- Harness uçtan uca doğrulandı (duman 49653840400: destek_api, 3 mutant, 3 öldürüldü). `mutation_ops_v1`: 64 mutant
  (7 kopya ayıklandı); yoklama altında 8 eşdeğer.
- 49661062771 (`5c920f0`; 5 proje; öldürme = özgün PASS → mutant FAIL; ERROR/TIMEOUT öldürme değil):

| yöntem | eşdeğer değil | öldürülen | skor | not |
|---|---|---|---|---|
| rule-based | 54 | 49 | **0,907** | 2 HARNESS_ERROR (aynı ad çakışması, `15c7f78` ile giderildi; paydada değil) |
| scaffold-v5 (iskelet işleme öncesi) | 54 | 42 | 0,778 | kurs 7/16: 13 test assert-yalnız çıktı nedeniyle yürütülmedi (`125433c` ile ele alındı) |
| direct-v2 | 54 | 47 | 0,870 | özgün projede 10 ERROR/NOT_EXECUTED test öldüremez |
| hybrid-v2 | 54 | 47 | 0,870 | 4 yedek kural testi (LLM sayılmadı) |

- **Yeniden koşu 49667201836 (`541acd8`; yeni senaryolar, ad düzeltmesi, iskelet işleme, F-024):** 64 mutant, 56 eşdeğer
  değil, 0 HARNESS_ERROR. rule-based, scaffold-v5 (iskelet işlemeli), bilimsel direct-v2 ve hybrid-v2 **54/56 = 0,964**; direct-v2
  **52/56 = 0,929**. Hayatta kalan 2 mutant:
  `ekipman views PERM_ALLOWANY:3` (GET /api/bakim-raporu/ anonim 401→200; H7-03 referans kümesi dondurulmuş olduğu için
  senaryo eklenmedi — belgelenmiş kapsam boşluğu) ve `rota views PERM_ALLOWANY:0` (anonim 403→500; ROT-01-ANONYMOUS
  testi ERROR verdi, tutucu öldürme kuralı ERROR'ı saymaz).
- Rule-based'de hayatta kalan 5 mutantın tamamı anonim erişimi açan mutantlar; ilgili uç noktalarda anonim senaryo
  yoktu (senaryo kapsamı boşluğu, test kalitesi değil). `a3a6163`: SIP-17..20, KRS-18..21, ROT-04/05 eklendi —
  gereksinim metni ve kimlik doğrulama yapılandırmasından türetildi, özgün uygulamada bağımsız yoklamayla doğrulandı
  (10/10 beklenen = gözlenen). Yeniden koşu (yeni senaryolar + ad düzeltmesi + iskelet işleme + F-024, `541acd8`, 5 yöntem): 49667201836.
- Nihai küme protokolü: [nihai-kume-protokolu.md](nihai-kume-protokolu.md).

## F-024 — tanımsız ad denetimi (`d2c1b1a`)
- Doğrulayıcıya `UNDEFINED_NAME` (engelleyici) eklendi; tek düzeltme yalnızca sabit eşlemedeki importları ekler.
- Kayıtlı 640 üretilen test üzerinde (47406266425, 49648818575, 49653848406): NameError ile biten 70 testin 70'i
  işaretlendi; 86 kural tabanlı testin hiçbiri işaretlenmedi; diğer 21 işaret toplanamayan (assert-yalnız v5) ya da
  yürütülmemiş testler. **Düzeltme:** `d2c1b1a` commit mesajındaki "1,031" sayısı hatalıdır; doğru sayı 640'tır
  (geçmiş yeniden yazılmadı).

## İskelet işlemeli v5 (`125433c`) ve model taraması
- 49664901700, qwen2.5-coder:1.5b, 5 proje, 85 test: **85/85 yürütüldü** (81 PASS, 4 FAIL — bilinen kusurlar), 0
  reddedilen; token 30280 / 6934. Önceki assert-yalnız redleri (kurs 13, siparis 5) giderildi.
- 3B ve 7B v5 taraması (49664567027, 49664560350) iskelet işleme ÖNCESİ commit'te (`15c7f78`) koştu: 3B 11/85
  yürütüldü, 7B 0/85 (tüm çıktılar assert-yalnız → MISSING_TEST_FUNCTION). Yöntem farkı değil, sürüm farkı;
  `2720065` üzerinde yeniden koşu: 49672837362, 49672842937.

| model / varyant | commit | yürütülen | PASS / FAIL | token (istem / tamamlama) | toplam LLM süresi |
|---|---|---|---|---|---|
| 1.5B scaffold-v5 | `125433c` | 85/85 | 81 / 4 | 30280 / 6934 | 880 s |
| 3B direct-v2 | `15c7f78` | 85/85 | 81 / 4 | 60428 / 11280 | 3278 s |
| 3B scaffold-v5 | `2720065` | 95/95 (yeni 10 senaryo dahil) | 91 / 4 | 33794 / 2468 | 1162 s |
| 7B scaffold-v5 | `2720065` | 95/95 | 91 / 4 | 33794 / 1425 | 2177 s |
| 7B direct-v2 bilimsel | `15c7f78` | 85/85 | 81 / 4 | 60428 / 8809 | 4868 s |
| 7B direct-v3 | `15c7f78` | 85/85 | 81 / 4 | 60460 / 8781 | 5949 s |
| 7B direct-v4 | `15c7f78` | 85/85 | 81 / 4 | 51135 / 7976 | 5239 s |
| 7B hybrid-v2 | `15c7f78` | 85/85 (0 yedek kural testi) | 81 / 4 | 60428 / 8809 | 6348 s |
| 7B direct-v2 | `15c7f78` | 85/85 | 81 / 4 | 60428 / 8809 | 6403 s |

  **Yorum:** 1.5B'de v3 (15/34 doğru) ve v4 (0/36 yürütülebilir, NameError) başarısızdı; 7B'de dört istem de
  85/85 yürütüldü ve aynı sonuçları verdi. İstem duyarlılığı büyük ölçüde küçük model sınırıdır. İskelet destekli v5,
  her boyutta en düşük token ve süreyle aynı sonucu verir (7B'de tamamlama tokenı 8809 → 1425). Öneri (ekip kararı):
  varsayılan model/istem seçimi için 3B + v5 veya 1.5B + v5; 7B CPU'da 2–3 kat yavaş. Tekrarlanabilirlik (sıcaklık 0, `780b0a9`,
  49682942267 / 49682947802): 1.5B + v5 iki koşu, 3B + v5 iki koşu (+ `2720065`'teki üçüncü) — 95 testin sonucu
  her koşuda aynı (91 PASS / 4 FAIL). 3B tamamlama tokenı koşular arasında 2468–2780 arasında değişti (sıcaklık 0'da
  bile tam deterministik değil); süre 711–1211 s (çalıştırıcı gürültüsü). 7B ve diğer istemler tek koşu.
  4 FAIL her koşuda aynı bilinen yetkilendirme kusurlarıdır (DST-04, EKP-07, SIP-16, KRS-12 → VERIFIED bulgu). Tüm
  sayılar geliştirme verisidir; GitHub barındırılan CPU çalıştırıcısında süreler gürültülüdür (tek koşu).

## Ölçümler (geliştirme)
- AST keşif doğruluğu: [experiments/ast_accuracy](../../../experiments/ast_accuracy/README.md) — yol F1 0,984, işlem F1
  1,000, izin kümesi 99/100 (0 yanlış, 1 çekimser), kimlik doğrulama 106/106 (15 uygulama; iyimser üst sınır).
- Endpoint kapsamı: [experiments/endpoint_coverage](../../../experiments/endpoint_coverage/README.md) — kural tabanlı
  16/16; LLM varyantları 0,842–0,938.

## Onay bekleyen kararlar (uygulanmadı)
- **Hibrit yeniden tasarımı** (LLM'in planlayıcının atladığı senaryoları da üstlenmesi): yöntem tanımını ve tarihsel
  paydaları değiştirir. Ölçülen tavan: geliştirmede 38 senaryonun 2'si (DST-03-OWNER, EKP-03-OWNER;
  MISSING_SCENARIO_DATA), korpusta 0/49. Kazanç sınırlı; ekip kararı.
- **#114 süreç dışı gözlemci**: mimari değişiklik, Hafta 9 H9-05 (#68) kapsamında; dokunulmadı.
- **F-026 durum ayrımı**: raporlama tarafı (#121 ile çakışmamak için) — rapor betiğinde `validation_errors` türüne
  göre sayım önerildi; migrasyon gerektiren ayrı durum ekip kararı.
- **Gerçek PyGoat koşusu**: türetilmiş çevrimdışı sandbox imajı + dış kullanıcı fixture'ı gerekir (≈3 gün).

## Faz C — sürüyor
- Envanter: `experiments/scenario_inventory/` — 259 satır, **258 tekil** rol düzeyi senaryo, 15 etiket / 13 ayrı uygulama
  ailesi (sample_app iki etikette, ekipman_varyant varyant). Tekilleştirme anahtarı kanonik gövdeyi içerir. Rol:
  anonim 73, kullanıcı 97, sahip 50, yönetici 38; metot: GET 85, POST 57, PUT 35, PATCH 45, DELETE 36; gövdeli 67; 2xx 114.
  Mühürlü H3-03 kümesi açılmadı ve sayılmadı.
- İstek gövdesi desteği (`request_body`, isteğe bağlı, ≤4096 karakter, ≤4 düzey; yalnızca veri): serializer, frontend doğrulayıcı, proje referansı vakaları.
- F-009 slug kaynak eşleme: proje referansı + planlayıcı (snapshot kayıt pk'sıyla).
- Yeni aileler `siparis_api`, `kurs_api` (`5d53211`). İlk korpus koşusu 47407590563 dört varyantta da referans
  yüklemesinde düştü: çakışma denetimi aynı uç nokta+metot+rol için farklı gövdeli kuralları (SIP-01 201 / SIP-02 400)
  çelişkili sayıyordu. `0708dce`: gövde, çakışma anahtarına eklendi (aynı gövdeli kurallar hâlâ denetlenir; birim testi).
  Yeniden koşu: 49647767784.

## Faz III — nihai mühendislik tamamlama (2026-12-16)

Commit'ler (hepsi bu dalda, birleştirilmedi): `d8c9f83` PyGoat/kapsam altyapısı · `64346dd` F-029/F-030 ·
`3be7983` senaryo puanlayıcı v2 + mutasyon tohumlu güvenlik kümesi · `8970836` sınır senaryoları, genişletilmiş yoklama,
yaşam döngüsü denetimi · `68b07dc`/`897ae39` dağıtım öncesi Compose doğrulaması · `007df4e`/`d25c033` F-031 aktör
denetimi (kayıt; engelleme bayrağı kapalı) · `dbe5b7e` BOLA/BFLA etiketi referans rol tablosundan · `1c5be13` bulgu
kimlikleri · `b3d484c` F-033 · `a69f417`/`1549f4c` yük ölçümü düzeltmeleri · `c77fbd5` F-034 · `c319476` model
karşılaştırması ve ister matrisi.

Ölçümler (geliştirme verisi; ayrıntı [MODEL_SELECTION_DECISION.md](MODEL_SELECTION_DECISION.md)):
- Yaşam döngüsü (99 planlı, 5 uygulama, 49752394942): ilk geçiş kural 0,949 · v5 0,960 · hibrit 0,960 · direct-v2
  0,838; senaryo doğruluğu kural 0,949 · v5 0,960 · hibrit 0,879 · direct-v2 0,768.
- Güvenlik senaryo F1 (64 mutant, 69 varyant): kural 0,962; v5 0,604 → **0,962** (F-033 sonrası, mut5 49760319601);
  direct-v2 0,692 → 0,923 / bilimsel 0,707 → 0,950 / hibrit 0,778 → 0,944 (mut6 49766345575, `1549f4c`).
- 3B güncel referans (49761211780, 102 planlı): direct-v2, bilimsel, hibrit 0,961 doğruluk, 0 yanlış, 0 yedek.
- deepseek-coder:6.7b direct-v2 (2 uygulama): 0,776, 10 yanlış.
- PyGoat güncel HEAD (49767461227): sonuçlar önceki koşuyla aynı; F-029 kural tabanlıda 14 üretilmeyen vakayı yazıyor;
  direct-v2 8 FAIL'in tamamı `actor_match=False`.
- Mutasyon: 64 mutantın tamamı genişletilmiş yoklamada eşdeğer DEĞİL; 59/64 = 0,922 (kural, v5, bilimsel, hibrit),
  direct-v2 57/64. Önceki 54/56 ölçümü eski yoklama ve 8 "eşdeğer" dışlamasıyla yapılmıştı; geçmiş kayıt korunur.
- Kapsam: uç nokta 33/35 (direct-v2 32/35); satır %89–100, dal %50–100; kurulum tabanı %13–22.
- Dağıtım öncesi (49761065833, 49766258801): H8-01 51/52 ve 52/52 (E2E-06 zamanlamaya bağlı, F-032); refresh duman
  testi 5/5 tur; yük L1 320 okuma 0 hata p95 10,5–20,8 ms; L2 tek 201 + yedi 409; L3 3 paralel analiz ≤ 8,3 s; L4
  20 MB kabul / 52 MB 413; L5 Redis kesintisi 500 → F-034 ile 503 (49767392164'te doğrulandı). H8-E2E-06 4 koşunun 3'ünde SCANNING'i kaçırdı (F-032).
- Mühürlü küme ve H7-03 dondurulmuş girdiler: `freeze.py sealed` ok, `freeze.py verify` 74 dosya değişmedi.

CI: `4ff1f22` üç iş akışında başarılı. Tüm doğrulama koşuları tamamlandı.

## Bekleyen
Ekip kararları (model/istem/sağlayıcı, F-031 engellemesi, #114 mimarisi, #121 ve #118 birleştirme, nihai değerlendirme
yetkisi) — ayrıntı [final-rapor.md](final-rapor.md) §N–O.

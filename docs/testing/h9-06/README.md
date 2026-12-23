# H9-06 / #69 — Hafta 9 Test Sonuçlarının Bütünleşik Değerlendirmesi

Bu rapor, Hafta 9'da yapılan birim, entegrasyon, uçtan uca, stres, AI dayanıklılık ve güvenlik testlerini tek
yerde toplar. Kural tabanlı, LLM ve hibrit üretim yöntemlerinin mevcut ölçümlerini proje hedefleriyle karşılaştırır.
Yeni uzun deney koşturulmadı. Sayılar ham dosyalardan betikle üretildi: `ham/`, `araclar/`, `tablolar.md`.

## 0. Kısa sonuç

- **Test yürütme:** Hafta 9 sonunda `main` CI'da backend 1626 test (1614 PASS, 12 gerekçeli SKIPPED), frontend 430 test, gerçek Docker 6 test ve 115 uçtan uca adım; FAIL 0, ERROR 0 (koşu 51411733378). Başarısızlıkların tamamı açıklanmıştır (§3.3).
- **Performans (H9-03):**
  - 32 adımın 31'i PASS.
  - 50 VU'da okuma P95 18–19 ms; bekleme süresiz streste 244–251 istek/sn ve sıfır hata.
  - LLM-01 FAIL kaldı. Nedeni, CPU'da çalışan Ollama ile eşzamanlı iki gerçek LLM analizinin kapasite sınırıdır (§4).
- **AI dayanıklılık (H9-04):**
  - 3 sağlayıcı × 8 hata sınıfı doğru sınıflandırılır.
  - Kaynak koddaki prompt injection metni isteme ulaşmaz.
  - Güvenli olmayan model çıktısının 8/8'i engellenir.
- **Güvenlik (H9-05):**
  - Ürün kodunda Bandit 0 HIGH.
  - Üretim profilinde `check --deploy` temiz.
  - Teslimi engelleyen kritik güvenlik sorunu yok.
  - #114 orta önemde artık risk olarak kaldı.
- **Bağımsız nihai değerlendirme: YAPILAMADI (ENGELLİ).**
  - Depoda geçerli bir bağımsız nihai küme yok. H3-03 kümesi üretici girdisi olarak kullanıldığı için bağımsız değil.
  - Protokolün istediği rol ayrımı bu oturumda sağlanamaz (§6).
  - Bu nedenle #69'un 3., 4. ve 5. kabul kriterleri **karşılanmadı**. Hedef karşılaştırmasındaki F1 ve ilk geçiş
    değerleri **geliştirme verisidir**; kabul kanıtı değildir.
- **İster matrisi (kanonik H7-04):** 13 tamamlandı / 3 kısmen (Hafta 8: 11 / 5). Ek özellik grupları 9 / 1
  (Hafta 8: 8 / 2).

## 1. Kanıt türleri

| Tür | Anlamı | Bu raporda |
|---|---|---|
| Gerçek yürütme (CI) | GitHub Actions `mvp-integration` günlüğündeki pytest/Vitest özetleri ve uçtan uca adım satırları | §3 |
| Gerçek model | Ollama `qwen2.5-coder:1.5b` (CI), Groq `openai/gpt-oss-120b`, Gemini `gemini-3.1-flash-lite` (H8-03) | §5, §7 |
| Sahte (mock) | `litellm.completion` yerine sahte işlev; hata sınıflandırması ve fallback | Yalnızca §5'te ve "mock" etiketiyle; gerçek çağrı sayılmaz |
| Geliştirme verisi | Denetim (PR #118) mut5/mut6 koşuları, H8-03, H9-02 | §7; **bağımsız değerlendirme değildir** |
| Bağımsız nihai küme | Geliştirmede hiç kullanılmamış, mühürlü küme | **Yok** (§6) |

## 2. H9-01 … H9-05 kanıtları

| Görev | Issue | PR | Test edilen baş | Birleştirme | Doğrulama koşuları | Rapor |
|---|---|---|---|---|---|---|
| H9-01 Backend ve veritabanı birim testleri | #64 (kapalı) | #131 | `c967ee2` | `a2ff38a` | PR 51311540459 ✓; main 51313575612 ✓ | [`h9-01`](../h9-01/README.md) |
| H9-02 Entegrasyon ve uçtan uca | #65 (kapalı) | #132 | `b92b75a` | `42fd731` | PR 51325707649 ✓; gerçek LLM 51325707623 ✓; main 51329299934 ✓ | [`h9-02`](../h9-02/README.md) |
| H9-03 Stres ve performans | #66 (kapalı) | #133, #136 | `7520c09` | `1e5db18` | PR 51380291798 ✓; stres tur-4 51380291830 (31/32); main 51383096567 ✗ (aşağıda) | [`h9-03`](../h9-03/README.md) |
| H9-04 AI uç durum dayanıklılığı | #67 (kapalı) | #134 | `8d495be` | `edc587f` | PR 51389317438 ✓; main 51393634440 ✗ (aşağıda) | [`h9-04`](../h9-04/README.md) |
| H9-05 Güvenlik testleri | #68 | #135 | `f3028b8` | `9555043` | PR 51395999000 ✓ (dört iş) | [`h9-05`](../h9-05/README.md) |
| PDQ-REPORT bekleme düzeltmesi | — (Refs #65) | #137 | `e0c4925` | `af0ba62` | PR 51397746294 ✓ (dört iş) | §3.3 |
| Rapor listesi tutarlılık düzeltmesi | — (Refs #65) | #138 | `e89b44a` | `6167576` | PR 51407496563 ✓ (dört iş; R-UI-04/05 tam 2 satır) | §2 |

**Üç kırmızı `main` koşusu gizlenmedi:**

1. `1e5db18` (H9-03 birleştirmesi), koşu 51383096567.
   - Gerçek Docker işinde canlı yürütmenin test süresi, olay işleme gecikmesi kadar kısa ölçülüyordu.
   - H9-03 PR'ı, doğrulaması bitmeden erken birleştirilmişti.
   - Kusur H9-04 kapsamında giderildi (`ba7b289`, regresyon `test_h9_04_event_arrival_time.py`).
   - Sonraki `main` koşusunda gerçek Docker işi geçti.
2. `edc587f` (H9-04 birleştirmesi), koşu 51393634440.
   - Compose işinde PDQ-REPORT R-UI-04 adımı "rapor listesinde 0 satır" ile düştü.
   - Ekran görüntüsünde rapor oluşturulup indirilmişti, ancak liste hâlâ yükleniyordu. Bu bir test yarışıdır
     (100 koşuda ilk kez görüldü).
   - PR #137, sayımdan önce yükleme göstergesinin kaybolmasını bekler. Beklenen satır sayısı (tam 2) değişmedi.
3. `af0ba62` (#137 birleştirmesi), koşu 51401863337.
   - Aynı adım bu kez "1 satır" ile düştü. R-UI-05 de "1 satır" verdi.
   - Ekran görüntüsü gerçek bir arayüz tutarsızlığı gösterdi. "Rapor #2 hazır" bildirimi ve tamamlanmış indirme
     görünürken liste eski kalmıştı ve düğme hâlâ "Rapor hazırlanıyor…" diyordu.
   - Veritabanında iki rapor vardı (R-UI-06 "Rapor #2"yi sildi). Neden: oluşturma sonrası düğme, listenin
     yeniden yüklenmesini bekliyordu.
   - PR #138 raporu listeye hemen ekler ve regresyon testi ekler. Test eski kodda başarısız, yenide başarılı.
   - E2E sayımı, tam 2 satıra en çok 30 sn içinde ulaşılmasını bekler; beklenen değer değişmedi.

## 3. Test sayıları

### 3.1 Kategori bazında son durum

Kaynak: `main` @ `6167576` (Hafta 9'un bütün birleştirmeleri), `mvp-integration` koşusu [51411733378](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51411733378), dört işin dördü başarılı. Ham çıktı: [`ham/test-sayilari.json`](ham/test-sayilari.json)
(`araclar/ci_test_sayilari.py`). Her test yalnızca bir kategoride sayılır. Uçtan uca "adım", betiklerin kimlikli
`PASS/FAIL` satırıdır. Kimliksiz duman kontrolleri sayılmaz.

| Kategori | Birim | Toplam | PASS | FAIL | ERROR | SKIPPED |
|---|---|---:|---:|---:|---:|---:|
| Backend birim/entegrasyon (pytest, PostgreSQL 16 + Redis) | test | 1626 | 1614 | 0 | 0 | 12 |
| Frontend birim/bileşen (Vitest) | test | 430 | 430 | 0 | 0 | 0 |
| Gerçek Docker sandbox (pytest) | test | 6 | 6 | 0 | 0 | 0 |
| Gerçek Docker + tarayıcı işi (H7-02, H7-01, H5-03) | uçtan uca adım | 78 | 78 | 0 | 0 | 0 |
| Docker Compose temiz kurulum işi (H8-06, H9-02 PDQ-REPORT) | uçtan uca adım | 37 | 37 | 0 | 0 | 0 |

Test sayıları ile uçtan uca adım sayıları toplanmaz; birimleri farklıdır. HTTP istek sayıları (H9-03: 29 871 okuma/stres
isteği) ve model çağrı sayıları (H9-02: 49, H9-03: 85 gerçek Ollama çağrısı) ayrı ölçümlerdir ve bu tabloya girmez.

TIMEOUT sonucu yalnızca ürünün yürüttüğü hedef testlerde vardır; Hafta 9 CI test paketlerinde TIMEOUT veya ERROR
yoktur. Ürünün PASS/FAIL/ERROR/TIMEOUT/SKIPPED sonuçlarını üretip gösterdiği, H8-06 OUT-01 ve H9-02 uçtan uca
adımlarıyla gerçek yığında doğrulanmıştır.

### 3.2 Hafta 9 boyunca değişim (çift sayım yok)

Kaynak: [`ham/hafta9-ci-gecmisi.json`](ham/hafta9-ci-gecmisi.json). Her aşama, ilgili PR başının `mvp-integration`
koşusudur. Artış, ardışık satırların farkıdır. Bir test yalnızca eklendiği aşamada sayılır.

| Aşama | Commit | Koşu | Uçtan uca adımlar: Docker Compose temiz kurulum işi | Backend birim/entegrasyon (pytest) | Frontend birim/bileşen (Vitest) | Gerçek Docker sandbox (pytest) | Uçtan uca adımlar: gerçek Docker + tarayıcı işi |
|---|---|---|---:|---:|---:|---:|---:|
| Hafta 8 sonu (taban) | `af2a337` | 51226737665 | 17 | 1444; 14 atlandı | 419 | 6 | 78 |
| H9-01 #64 (PR #131 başı) | `c967ee2` | 51311540459 | 17 | 1496 (+52); 12 atlandı | 419 | 6 | 78 |
| H9-02 #65 (PR #132 başı) | `b92b75a` | 51325707649 | 37 (+20) | 1523 (+27); 12 atlandı | 429 (+10) | 6 | 78 |
| H9-03 #66 (PR #133 başı) | `7520c09` | 51380291798 | 37 | 1532 (+9); 12 atlandı | 429 | 6 | 78 |
| H9-04 #67 (PR #134 başı) | `8d495be` | 51389317438 | 37 | 1600 (+68); 12 atlandı | 429 | 6 | 78 |
| H9-05 #68 (PR #135 başı) | `f3028b8` | 51395999000 | 37 | 1626 (+26); 12 atlandı | 429 | 6 | 78 |

Hafta 9 toplam artış: backend **+182** test (1444 → 1626), frontend **+10** (419 → 429), Compose işinde **+20** uçtan uca adım (17 → 37). Gerçek Docker pytest (6) ve gerçek Docker + tarayıcı işi (78 adım) değişmedi. Backend'de atlanan test sayısı 14'ten 12'ye düştü (gerçek Redis testleri H9-01'de CI'ya alındı).

![Test sonuçları](grafikler/02-test-sonuclari.png)

### 3.3 Atlanan ve başarısız testler

- **Backend 12 SKIPPED:** H9-01 §2/§5'te tek tek gerekçelendirildi.
  - 9 gerçek Docker testi aynı iş akışının `integration` işinde zorunlu olarak koşar.
  - 3 test canlı Groq anahtarı ister.
  - Atlanan hiçbir test gizlenmedi veya `xfail` yapılmadı.
- **Hedef uygulamadaki bilinen 1 FAIL (DST-04):** üründe yürütülen `destek_api` testlerinden biridir. Kasıtlı bir
  yetkilendirme açığını yakalayan **geçerli assertion başarısızlığıdır**. Teknik üretim hatası sayılmaz (§7.3).
- **Yerel ortam farkları** (Windows, yalnızca geliştirme makinesi): sembolik bağ ayrıcalığı, yol ayırıcısı,
  izole Bandit modülü. Aynı testler Linux CI'da geçer. Bu farklar CI sayılarına karışmaz.

## 4. Performans (H9-03)

Ayrıntı: [`../h9-03/README.md`](../h9-03/README.md). Asıl veri tur-3 (`6112944`, AMD EPYC 7763); düzeltme sonrası
doğrulama tur-4 (`7520c09`). Bu ortam CI çalıştırıcısıdır, üretim ortamı değildir.

| Ölçüm | tur-3 | tur-4 | Not |
|---|---|---|---|
| Okuma yükü R50: throughput / P95 | 49,76 istek/sn / 18,26 ms | 49,71 / 19,12 ms | Hata 0 |
| Stres S50 (bekleme yok): throughput / P95 | 251,4 / 274,82 ms | 244,5 / 263,67 ms | Hata 0, 5xx 0, zaman aşımı 0 |
| Toplam okuma + stres isteği (tur-3) | 29 871 | — | Beklenmeyen hata oranı %0 |
| 50 eşzamanlı RULE_BASED analiz | 50/50 COMPLETED; son bitiş 118,6 sn; tamamlanma P95 114,6 sn | — | Kuyruk beklemesi doğrusal büyür (worker eşzamanlılığı 2) |
| Worker yeniden başlatma (10 analiz kuyruktayken) | 10/10 COMPLETED, yinelenen yürütme yok | — | |
| Tepe bellek / sınır | backend 0,42; worker 0,44; ollama 0,36; sandbox 0,07 | — | Hiçbir durdurma koşulu tetiklenmedi |
| REC-01 (toparlanma) | FAIL (kusur) | **PASS** (P95 17,5 ms; taban 16,69 ms) | `c89b6db` düzeltmesi doğrulandı |
| LLM-01 (gerçek Ollama, eşzamanlı çift) | FAIL (kusur) | **FAIL** (kapasite) | Aşağıda |

**Darboğaz: eşzamanlı gerçek LLM üretimi.**
- Tek bir sıcak analiz şöyle ölçüldü:
  - DIRECT_LLM ~335 sn; HYBRID ~337 sn.
  - Her biri 17 model çağrısı yapar; çağrı başına ~19,7 sn sürer.
- Aynı anda iki HYBRID analizi koşulduğunda ikisi de 540 sn'lik görev sınırını aştı. Sonuç kontrollüydü: TASK_TIMEOUT,
  ANALYZING→FAILED, bağlantı hatası 0.
- Bu bir kusur değil, CPU'da çalışan 1,5B modelin kapasite sınırıdır. Ölçüt gevşetilmedi.
- Çözüm seçenekleri (GPU, eşzamanlılık sınırı, bulut sağlayıcı) ekip kararıdır ve Hafta 10'a bırakıldı (§11).

Grafikler: [`../h9-03/grafikler/`](../h9-03/grafikler/) (01 yanıt süresi/throughput, 02 başarı/hata, 03 CPU/bellek,
04 kuyruk, 05 aşamalar, 06 üretim yöntemleri, 07 toparlanma).

## 5. AI uç durum ve dayanıklılık (H9-04)

Ayrıntı: [`../h9-04/README.md`](../h9-04/README.md). Yeni testlerin hepsi **mock** ile çalışır, gerçek çağrı yoktur.
Gerçek model kanıtları ayrı satırlarda verilir.

| Grup | Sonuç | Tür |
|---|---|---|
| Sağlayıcı × hata sınıflandırması (Groq/Gemini/Ollama × hız sınırı, kota, zaman aşımı, bağlantı, model yok, kimlik, istek hatası, servis yok) | 24/24 doğru tür. Geçici hatalar 2 çağrı, kalıcı hatalar 1 çağrı | Mock (gerçek LiteLLM istisna sınıfları) |
| Geçersiz sağlayıcı yanıtı | 9/9 çökme yok → `invalid_output` | Mock |
| Fallback izlenebilirliği (istenen/son yöntem, neden, model) | 12/12 | Mock |
| Hedef kaynaktaki prompt injection kanaryası isteme | 0/5 istem sürümünde sızma | Mock |
| Güvenli olmayan çıktı → `SECURITY_POLICY` | 8/8 engellendi, onarım 0 | Mock |
| Talimata uyan çıktı doğrulanmış sayıldı mı | 0/3 | Mock |
| Gerçek model: Groq / Gemini / Ollama ile uçtan uca üretim | 17/17, 17/17, 13/17 ilk geçişte geçerli | Gerçek (H8-03 Koşu 1) |
| Gerçek model: yük altında Ollama | 85 gerçek çağrı; eşzamanlı çiftte TASK_TIMEOUT (kontrollü) | Gerçek (H9-03) |

**Hata kategorileri birbirinden ayrı tutulur:**
- **Model servis hataları** (`rate_limit`, `quota`, `timeout`, `connection`, `model_not_found`, `auth`) analiz
  kaydında `error_kind` olarak saklanır. Üretim kalitesi hatası sayılmazlar.
- **Teknik üretim hataları** (sözdizimi, collection, güvenlik politikası, referans uyuşmazlığı) doğrulayıcıda
  INVALID/UNVERIFIABLE olur ve yürütülmez.
- **Geçerli assertion başarısızlıkları** yürütmede FAIL olarak kalır ve hata sayılmaz.

## 6. Bağımsız nihai değerlendirme denetimi

**Sonuç: Engellendi. Bağımsız değerlendirme yapılmadı ve başarılı gösterilmedi.**

| Denetim | Bulgu | Kaynak |
|---|---|---|
| H3-03 kümesinin bütünlüğü | Mühürlü dosyaların özeti kayıtlı özetle aynı (`test_set.json`, `ground_truth.json`; dosyalar açılmadan) | [`ham/yapilandirma-kaydi.json`](ham/yapilandirma-kaydi.json) |
| H3-03 kümesinin bağımsızlığı | **Bağımsız değil.** H3-04/H3-05'te üretici girdisi olarak kullanıldı; senaryo kimlikleri ve beklentiler belgelerde görünür | `docs/audit/week-01-07/bilimsel-yontem-ve-veri.md` §1 |
| Geliştirmede kullanılmamış nihai küme | **Yok.** PyGoat `split.json` yalnızca modül ayırır; ayrılan modüllerin çoğu olumsuz senaryodur ve kapalı bir zemin doğrusu (ground truth) yoktur | `experiments/pygoat_eval/`, `docs/audit/week-01-07/nihai-kume-protokolu.md` |
| Protokolün rol ayrımı | Küme sorumlusu istem/doğrulayıcı üzerinde çalışmayan bir kişi, çapraz denetçi ise farklı bir kişi olmalıdır. Bu oturumda sağlanamaz | `nihai-kume-protokolu.md` |
| Ekip kararı S4 | "Nihai değerlendirme daha önce ifşa edilmemiş, geliştirmede kullanılmamış yeni bir kümeyle H9-06'da tek koşu" | `docs/integration/h7-04/ekip-incelemesi.json` |

**Neden yeni küme bu görevde oluşturulmadı:**
- Kümeyi oluşturan ile sistemi geliştiren aynı kişi olursa, protokolün bağımsızlık koşulu baştan bozulur.
- Geliştirme verisini "bağımsız" diye yeniden adlandırmak, talimatta yasaklanan eşdeğer olmayan karşılaştırmadır.

**Yapılanlar:**
- Mühür bütünlüğü doğrulandı.
- Yapılandırma sabitlendi (§7.1). Böylece Hafta 10'da yapılacak tek koşu bugünkü sürümle karşılaştırılabilir.
- Bağımsız değerlendirme ve kalan kabul kriterleri H10-02'ye (#71) devredildi (§11).

## 7. Üretim yöntemlerinin karşılaştırması (geliştirme verisi)

### 7.1 Yapılandırma kaydı

[`ham/yapilandirma-kaydi.json`](ham/yapilandirma-kaydi.json) (`araclar/yapilandirma_kaydi.py`) şunları kaydeder:
- commit;
- istem, kural, doğrulayıcı, güvenlik analizi ve sistem yapılandırması dosyalarının SHA-256 özetleri;
- ürün varsayılanları:

| Ayar | Varsayılan |
|---|---|
| Sağlayıcı | `groq` |
| Groq modeli | `openai/gpt-oss-120b` |
| Gemini modeli | `gemini-3.1-flash-lite` |
| Ollama modeli (Compose) | `qwen2.5-coder:1.5b` |
| İstem sürümü | boş (ürün varsayılanı) |
| İstek zaman aşımı | 60 sn |

Bu kayıt, sonradan yapılacak bağımsız koşunun aynı yapılandırmayla yapıldığını denetlemek içindir. Bu görevde
üretim varsayılanları değiştirilmedi.

### 7.2 Güvenlik tespiti ve üretim kalitesi

Tablolar `araclar/metrikler.py` ile kanonik koşu sayılarından yeniden hesaplandı. Betik, kaynak belgedeki değerlerle
0,0006'dan büyük fark görürse hata verir. Tam tablolar: [`tablolar.md`](tablolar.md).

**Veri ve yöntem:**
- **Veri:** 5 geliştirme uygulaması, 99 planlı senaryo ve 64 mutant (`mutation_ops_v1`, `scenario_score_v2`).
- **Model:** `qwen2.5-coder:1.5b`.
- **Koşular:** mut5 49760319601 ve mut6 49766345575 (denetim PR #118,
  `docs/audit/week-01-07/MODEL_SELECTION_DECISION.md`).

**Eşleştirme kuralı:** senaryo düzeyindedir.
- Pozitif senaryo: hatalı (mutant) uygulamada en az bir testin başarısız olması beklenir.
- TP: beklenen başarısızlık gözlendi.
- FN: test geçti.
- FP: doğru uygulamada test başarısız oldu.
- "Denenmemiş" sütunu, yöntemin test üretemediği senaryolardır. Bu senaryolar paydadan çıkarılmaz; ayrı gösterilir.

| Yöntem | TP | FP | FN | Denenmemiş | Precision | Recall | F1 | Mutasyon skoru | İlk geçiş çalıştırılabilir (99) | Yedek/ikame |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Kural tabanlı | 51 | 2 | 2 | 0 | 0,962 | 0,962 | **0,962** | 59/64 = 0,922 | 0,949 | — |
| Doğrudan LLM (direct-v2) | 36 | 4 | 2 | 23 | 0,900 | 0,947 | **0,923** | 57/64 = 0,891 | 0,838 | — |
| Doğrudan LLM, bilimsel protokol | 38 | 2 | 2 | 18 | 0,950 | 0,950 | **0,950** | 56/64 = 0,875 | 0,859 | — |
| Hibrit (hybrid-v2) | 51 | 4 | 2 | 1 | 0,927 | 0,962 | **0,944** | 59/64 = 0,922 | 0,960 | 13/99 senaryoda kural tabanlı ikame |

**Doğrudan LLM'in F1 değeri yanıltıcı biçimde yüksek görünebilir.** Değer, yalnızca test üretebildiği senaryolar
üzerinden hesaplanır. Örneğin direct-v2 23 senaryo için test üretemedi. Bu nedenle yöntemleri F1 tek başına değil,
**denenmemiş** sütunuyla birlikte karşılaştırın.

**Mutasyon skoru:**
- Yalnızca aynı 64 mutantlık kümeden (mut5/mut6) alınır.
- H8-03 ve H9-02 koşularında mutant yoktur. Bu nedenle o koşular için mutasyon skoru hesaplanmadı; farklı
  kümeler karıştırılmadı.

### 7.3 İlk geçiş, düzeltme/ikame sonrası ve yürütme sonucu (gerçek koşular)

| Kaynak | Yöntem / sağlayıcı | Üretilen | İlk geçişte VALID | Düzeltme/ikame sonrası | İkame | PASS | FAIL (geçerli assertion) | ERROR (teknik) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| H8-03 Koşu 1 | Kural tabanlı | 17 | 17 (1,000) | 17 | 0 | 16 | 1 | 0 |
| H8-03 Koşu 1 | Doğrudan LLM, Ollama 1.5B | 17 | 13 (0,765) | 13 | 0 | 12 | 1 | 0 |
| H8-03 Koşu 1 | Hibrit, Ollama 1.5B | 17 | 13 (0,765) | 17 | 4 | 16 | 1 | 0 |
| H8-03 Koşu 1 | Doğrudan LLM, Groq | 17 | 17 (1,000) | 17 | 0 | 16 | 1 | 0 |
| H8-03 Koşu 1 | Doğrudan LLM, Gemini | 17 | 17 (1,000) | 17 | 0 | 16 | 1 | 0 |
| H9-02 (CI 51322891617) | Doğrudan LLM, Ollama 1.5B | 17 | 13 (0,765); sözdizimi 14/17 | 13 | 0 | 12 | 1 | 0 |
| H9-02 (CI 51322891617) | Hibrit, Ollama 1.5B | 17 | 13 (0,765) | 17 | 4 | 16 | 1 | 0 |

**Sözdizimi, collection ve çalıştırılabilirlik ayrı ayrı:**
- Ürün doğrulayıcısı önce sözdizimini denetler (AST). Ardından güvenlik politikasını ve referans uyumunu denetler.
- Collection ve çalıştırılabilirlik yalnızca VALID testlerde ölçülür. Bu testler sandbox'ta yürütülür.
- H9-02 koşusunda direct LLM için ayrıntı:
  - 14/17 sözdizimi geçerli;
  - 13/17 doğrulayıcıdan VALID;
  - yürütülen 13 testin hepsi toplandı ve çalıştı (12 PASS + 1 geçerli FAIL; collection hatası 0).
- H8-03 koşusu sözdizimi sayısını ayrı kaydetmediği için o sütun boş bırakıldı ("—" `tablolar.md` §3).

**Ayrımlar:**
- DST-04 FAIL'i bütün yöntemlerde aynıdır. Hedef uygulamadaki kasıtlı açığı yakalayan geçerli bir assertion'dır.
- "Düzeltme" ile "ikame" ayrı sayılır:
  - Düzeltme, teknik onarımdır; bu koşularda 0'dır.
  - İkame, hibritte geçersiz LLM testinin yerine kural tabanlı testin konmasıdır.
  - Bu nedenle hibritin ilk geçiş oranı (0,765) ile ikame sonrası değeri (17/17) ayrı verilmiştir.

### 7.4 Üretim süresi ve fallback oranı

| Yöntem | Analiz süresi (tek, yük yok) | Model çağrısı | Fallback / ikame oranı | Kaynak |
|---|---|---|---|---|
| Kural tabanlı | 3,84 sn (toplam tamamlanma; üretim ~0,1 sn) | 0 | — | H9-03 §4.2–4.3 |
| Doğrudan LLM, Ollama 1.5B (CPU) | ~335 sn | 17 | Sağlayıcı hatasında fallback; H9-03'te 0 | H9-03 §7.6 |
| Hibrit, Ollama 1.5B (CPU) | ~337 sn | 17 | İkame 4/17 (H8-03, H9-02); 13/99 (mut6) | H9-03 §7.6, `tablolar.md` |

### 7.5 HTTP metotları ve senaryo kapsamı

| Kapsam | Durum | Kanıt |
|---|---|---|
| GET, PATCH, DELETE | AST'de çıkarılır, üretilir ve gerçek yürütmede başarılı ve olumsuz beklentilerle sınanır | K-03, K-04, K-05, H9-02 |
| POST, PUT | AST'de çıkarılır. Kullanıcı projelerinde yalnızca gövdesiz/olumsuz beklentilerle (400/401/403/405) yürütülür. **Gövdeli başarılı (2xx) POST/PUT yok** | G-14, G-19 (açık) |
| Kimlik doğrulama (401) ve yetkilendirme (403/404) | Üç yöntemde de üretilir ve yürütülür | H8-03, H9-02 |
| Girdi doğrulama (geçerli/geçersiz gövde) | Kullanıcı referans şemasında istek gövdesi olmadığından **üretilemez** | G-14 (açık) |

## 8. Güvenlik (H9-05)

Ayrıntı: [`../h9-05/README.md`](../h9-05/README.md).

| Katman | Sonuç |
|---|---|
| Ürün kodu Bandit (152 dosya, 16 587 satır) | 0 HIGH; 24 MEDIUM/LOW bulgu, hepsi kabul veya yanlış pozitif olarak gerekçelendirildi |
| `check --deploy` | Üretim profili: sorun yok (1 susturulmuş). Yerel HTTP profili: beklenen W004/W008/W012/W016 |
| Bağımlılık taraması | pip-audit: 96 paket, 1 bulgu (pillow, düzeltme yok, erişilemez). npm üretim: `react-router` v6 ve `zod` v3 (erişilemez, Hafta 10) |
| Sahiplik matrisi | 19 yetkisiz istek → 404; nesneler değişmedi |
| JWT | Yanlış tür, sahte imza, değiştirilmiş `exp`, `alg: none` ve 10 bozuk başlık → 401 |
| Kilitleme, sıfırlama | Kilit yönetici girişinden aşılamıyor; sıfırlama uç noktaları hız sınırlı; token ve parola loglara düşmüyor |
| Sandbox (gerçek Docker, CI) | Ağ yok, uid 10001, salt okunur kök, `cap_drop ALL`, `no-new-privileges`, Docker soketi yok, kaynak sınırları uygulanıyor |
| Bulgu sınıflandırması | VERIFIED yalnızca davranışsal kanıt veya sandbox içinde `check --deploy` ile verilir; POSSIBLE/UNCERTAIN statik bulgulardır. OWASP eşlemesinde yalnızca API Top 10 2023 kullanılır |
| Öneri kataloğu | G-17 kapandı: Bandit 1.8.6'nın 75 kuralı ve Django'nun bütün `security.*` denetimleri kurala özgü öneri alır |

**Önem ve durum özeti (H9-05 §9–10):**

| Önem | Kayıt |
|---|---|
| Kritik | **Yok** |
| Orta | #114 (protokol bütünlüğü), R1 (eski Ollama sürümü), R2 (sandbox imajı paketleri), R10 (çekirdek paylaşımı) |
| Düşük | R5, R9, R11, G-11 |

**Teslim engeli: yok.**

## 9. Hedef karşılaştırması

![Hedef karşılaştırması](grafikler/01-hedef-karsilastirma.png)

| Hedef | Gerçekleşen (geliştirme verisi) | Karar |
|---|---|---|
| F1 ≥ 0,80 | Kural tabanlı 0,962; direct-v2 0,923; bilimsel 0,950; hibrit 0,944 | Geliştirme verisinde **sağlanıyor**. **Bağımsız küme olmadığından kabul kriteri olarak doğrulanmadı** |
| İlk geçiş çalıştırılabilirlik ≥ %70 | Kural tabanlı %94,9; direct-v2 %83,8; bilimsel %85,9; hibrit %96,0 (99 senaryo). Gerçek koşu: Ollama %76,5; Groq ve Gemini %100 | Geliştirme verisinde **sağlanıyor**. **Bağımsız küme olmadığından kabul kriteri olarak doğrulanmadı** |

## 10. Tarihsel karşılaştırma

[`tablolar.md`](tablolar.md) §4. **Kümeler farklıdır; satırlar eşdeğer deney değildir.**

| Hafta | Küme | Kural tabanlı F1 | LLM F1 | Hibrit F1 | İlk geçiş (kural / LLM / hibrit) |
|---|---|---:|---:|---:|---|
| 3 (H3-06) | H3-03, 18 senaryo (bağımsız değil) | 0,800 | 0,800 | — | 1,00 / 1,00 / — |
| 5 (H5-04/H5-05) | Katman A 20 senaryo; katman B 17 senaryo (3 pozitif) | 1,000 | 1,000 | 1,000 | 1,00 / 1,00 / 1,00 |
| 7 (H7-03/H7-05) | Sürpriz girdiler, 34 senaryo | — | — | — | 1,00 / 0,60 / 0,60 |
| 8 (denetim, H8-03) | 5 uygulama, 99 senaryo + 64 mutant | 0,962 | 0,923 | 0,944 | 0,949 / 0,838 / 0,960 |
| 9 (H9-02/H9-03) | `destek_api` 17 senaryo, gerçek Ollama | — | — | — | 1,00 / 0,765 / 0,765 (ikame sonrası 1,00) |

**Yorum:**
- Hafta 3 ve 5'in küçük kümelerinde değerler tavana yakındı. Hafta 7'deki sürpriz girdiler LLM'in zayıf yönünü
  gösterdi.
- Hafta 8–9'da değerler, daha büyük geliştirme kümesinde hedeflerin üzerinde. LLM'in ilk geçiş oranı model
  boyutuna ve sağlayıcıya bağlıdır.
- **Hiçbiri bağımsız nihai sonuç değildir.**

## 11. İster gerçekleşme matrisi (kanonik H7-04)

Güncelleme yalnızca kanonik matriste yapıldı: [`../../integration/h7-04/`](../../integration/h7-04/) README §10,
CSV'ler, K-56…K-61 kanıtları. İkinci bir matris oluşturulmadı.

| İster | Hafta 8 | Hafta 9 | Gerekçe |
|---|---|---|---|
| İST-12 Performans | Kısmen | **Tamamlandı** | G-06 kapandı: 9 servisin CPU/bellek ölçümü, kuyruk ve aşama süreleri, tekrarlanabilir betik (H9-03) |
| İST-08 Güvenlik Analizi | Kısmen | **Tamamlandı** | Bağlı EK-08 tamamlandı (G-17, H9-05). G-11 düşük öncelikli ekip kararı olarak açık |
| İST-04 Otomatik Test Üretimi | Kısmen | Kısmen | G-09 bağımsız değerlendirme engelli; G-14, G-10, G-12 açık |
| İST-11 Veri Gizliliği | Kısmen | Kısmen | Kaynak kanaryası testi eklendi (H9-04). Bütünleşik veri paylaşım politikası belgesi yok (G-07) |
| İST-16 Kapsam ve Güvenilirlik | Kısmen | Kısmen | G-19 (G-14'e bağlı), G-11, G-13 açık |

Toplam: **13 tamamlandı / 3 kısmen** (Hafta 8: 11 / 5). Ek özellik grupları: **9 / 1** (EK-08 tamamlandı; EK-01
kısmen).

## 12. Zorunlu özelliklerin doğrulama durumu

| Özellik | Durum | Son kanıt |
|---|---|---|
| Hesap kilitleme | Tamamlandı | H9-05 (yönetici girişinden aşılamıyor), H9-01, H8-01 |
| SMTP şifre sıfırlama | Tamamlandı | H9-01 (e-postadaki bağlantıyla tek kullanımlık sıfırlama), H9-05 (hız sınırı, log sızıntısı yok), H8-01 Mailpit |
| Üç model entegrasyonu (Groq, LiteLLM üzerinden Gemini, Ollama) | Tamamlandı | H8-03 gerçek üretim (K-50); H9-04 hata matrisi (mock); her PR'da gerçek Ollama iş akışı |
| Canlı test ilerlemesi | Tamamlandı | H9-02 tarayıcı adımları; H9-04 `ba7b289` geliş anı düzeltmesi |
| ETA | Tamamlandı | H8-06 FLOW-04 (deterministik sözleşme), H9-03 ETA yoklaması |
| Güvenlik bulgusu sınıflandırması (VERIFIED/POSSIBLE/UNCERTAIN) | Tamamlandı | H9-05 §8.2, K-15 |
| Bulguya özel düzeltme önerisi (EK-08) | Tamamlandı (Hafta 9) | H9-05 G-17 |
| Seçilebilir bölümlü PDF rapor | Tamamlandı | K-55, H9-02 PDQ-REPORT; oluşturma sonrası liste tutarlılığı PR #138 |
| Beş HTTP metodu (EK-01) | **Kısmen** | Gövdeli başarılı POST/PUT yok (G-14/G-19) |
| Bağımsız nihai değerlendirme | **Engelli** | §6 |
| Eşzamanlı gerçek LLM analizi (CPU) | **Sınırlı** (kapasite) | H9-03 LLM-01 |
| #114 süreç dışı gözlemci | **Henüz yapılmadı** | Hafta 10 |

## 13. Açık sorunlar (öncelik sırasıyla)

| Öncelik | Sorun | Tür | Teslim engeli | Hafta 10 |
|---|---|---|---|---|
| 1 Yüksek | Bağımsız nihai değerlendirme yapılmadı (G-09) | Akademik / kabul kriteri | Akademik teslim için evet; yazılım teslimi için hayır | #71 |
| 2 Orta | #114: hedef kod sonuç protokolünü taklit edebilir | Güvenlik (bütünlük) | Hayır | #114 |
| 3 Orta | Eşzamanlı gerçek LLM üretiminde kapasite sınırı (CPU Ollama) | Performans darboğazı | Hayır | #70 (ekip kararı) |
| 4 Orta | Gövdeli POST/PUT ve girdi doğrulama senaryoları (G-14, G-19) | Kapsam | Hayır | #70 |
| 5 Orta | R1 Ollama sürümü, R2 sandbox imajı, R10 çekirdek paylaşımı | Güvenlik (artık risk) | Hayır | #70, #72 |
| 6 Düşük | Veri paylaşım politikası belgesi (G-07) | Belge | Hayır | #70, #72 |
| 7 Düşük | G-11 BOLA/BFLA ayrımı; G-10; G-12; G-13 | Doğruluk | Hayır | #70 |
| 8 Düşük | R5 `react-router`/`zod`, npm geliştirme bağımlılıkları, R11 | Bağımlılık | Hayır | #70 |
| 9 Düşük | G-18 uygulama sürümünün analiz kaydına yazılması | İzlenebilirlik | Hayır | #74 |

## 14. Hafta 10 planı (başlatılmadı)

| Issue | Sorumlu | Bu rapordan devreden iş |
|---|---|---|
| #70 H10-01 | reyyannerva | §13'teki 3–8. maddeler: kapasite kararı, G-14/G-19, artık riskler, bağımlılık geçişleri |
| #71 H10-02 Nihai rapor ve AI değerlendirmesi | mervecaloglu | **Bağımsız nihai küme:** protokole göre küme sorumlusu ve çapraz denetçi, mühürleme, §7.1 yapılandırmasıyla tek koşu; #69'un 3–5. kabul kriterleri |
| #72 Kullanım kılavuzu | reyyannerva | Veri paylaşım politikası (G-07), dağıtım güvenlik notları (R10) |
| #73 Video | mervecaloglu | — |
| #74 v1.0 sürümü | reyyannerva | G-18 |
| #75 Sunum | mervecaloglu | — |
| #114 | — | Süreç dışı gözlemci |

## 15. #69 kabul kriterleri

| # | Kriter | Durum | Kanıt |
|---|---|---|---|
| 1 | Bütün test türleri tek raporda | Karşılandı | §3–§8 |
| 2 | Sayılar gerçek çıktılarla destekleniyor | Karşılandı | `ham/test-sayilari.json`, `ham/hafta9-ci-gecmisi.json` |
| 3 | Üç yöntem aynı bağımsız senaryolarda karşılaştırıldı | **Karşılanmadı** (engelli) → H10-02 (#71) | §6. Aynı **geliştirme** senaryolarında karşılaştırma §7'de |
| 4 | Bağımsız küme geliştirmede kullanılmadı | **Uygulanamadı:** bağımsız küme yok → H10-02 (#71) | §6. H3-03 kümesi bağımsız değil |
| 5 | TP/FP/FN/P/R/F1 bağımsız ground truth üzerinden | **Karşılanmadı** → H10-02 (#71) | Değerler geliştirme ground truth'u üzerinden (§7.2) |
| 6 | İlk geçiş ile düzeltme/fallback sonrası ayrı | Karşılandı | §7.3 |
| 7 | Geçerli FAIL, teknik hata ve model servis hatası ayrı | Karşılandı | §5, §7.3 |
| 8 | Hedefler gerçek sonuçlarla karşılaştırıldı | Kısmen; bağımsız kısım → H10-02 (#71) | §9. Gerçek ama geliştirme verisi; bağımsız kısım karşılanmadı |
| 9 | Ölçülemeyen/ulaşılamayan açıkça belirtildi | Karşılandı | §6, §7.2 (mutasyon), §9, §12 |
| 10 | Performans, dayanıklılık, güvenlik tablo ve grafiklerle | Karşılandı | §4, §5, §8; grafikler 01–02 ve H9-03 01–07 |
| 11 | 16 ister tablosu güncellendi | Karşılandı | §11 |
| 12 | Zorunlu özellikler ve eksikler belgelendi | Karşılandı | §12 |
| 13 | Kritik güvenlik sorunları ve teslim engelleri | Karşılandı | §8, §13 |
| 14 | Hafta 10 işleri ve öncelikler | Karşılandı | §13, §14 |
| 15 | Rapor, ham veriler, betikler, bağlantılar repoda | Karşılandı | Bu klasör |

**Issue durumu:** #69, 3–5. kabul kriterleri karşılanmadığı ve 8. kriter kısmen karşılandığı için PR #139 ile otomatik
kapatılmadı. Daha sonra Reyyan'ın onayıyla bu kriterler H10-02 (#71) görevine resmen aktarıldı (gerekçeler iki
issue'da kayıtlı) ve #69 kapatıldı. Aktarılan kriterler **karşılanmamış** olarak kalır.

**Ekip kontrolü:** Reyyan, PR #139'un CI kontrolleri başarılı olduğunda birleştirilmesine onay verdi. Bu onay,
raporun ayrıntılı incelemesinin tamamlandığı veya bağımsız bilimsel değerlendirmenin yapıldığı anlamına gelmez.

## 16. Yeniden üretim

```bash
# CI test sayıları (gh oturumu gerekir)
python docs/testing/h9-06/araclar/ci_test_sayilari.py <run_id> > docs/testing/h9-06/ham/test-sayilari.json
# Yapılandırma kaydı ve mühür bütünlüğü (mühürlü dosyalar açılmaz)
python docs/testing/h9-06/araclar/yapilandirma_kaydi.py
# Metrikler, tablolar ve grafikler (matplotlib)
python docs/testing/h9-06/araclar/metrikler.py
# Kanonik ister matrisi
python docs/integration/h7-04/scripts/h7_04_matrix.py check
```

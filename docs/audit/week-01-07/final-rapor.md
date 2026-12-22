# TestKalkan — Nihai Mühendislik Tamamlama, Bilimsel Doğrulama ve Dağıtım Öncesi Kalite Güvencesi Raporu

Tarih: 2026-12-16 · Dal: `docs/week-01-07-retrospective-audit` (taslak PR #118, **birleştirilmedi**) · Tüm sayılar
**geliştirme verisidir**; korunan nihai değerlendirme kümesi açılmadı, model seçimi/istem/doğrulayıcı ayarı için
kullanılmadı. Resmî bağımsız nihai değerlendirme yapılmadı. Proje tamamlanmış ilan edilmemektedir.

---

## A. Depo durumu

- `origin/main`: `39d5ae5` (#122, Merve'nin ürün kalitesi işi; öncesinde #119 Compose, #120 kimlik/önbellek). Dal bu
  commit'i içeriyor; teammate değişiklikleri üzerine yazılmadı, geçmiş yeniden yazılmadı, zorla gönderim yok.
- Çalışma dalı: `docs/week-01-07-retrospective-audit` → PR #118 (taslak). Bu aşamanın commit'leri: `d8c9f83`,
  `64346dd`, `3be7983`, `8970836`, `68b07dc`, `897ae39`, `007df4e`, `dbe5b7e`, `1c5be13`, `b3d484c`, `d25c033`,
  `a69f417`, `1549f4c`, `c319476`, `c77fbd5`, `4ff1f22` (L5 503 şartı) ve belge güncellemeleri.
- Açık PR'lar: #121 (Merve, PDF/JSON rapor; MERGEABLE, CI yeşil, inceleme kararı yok) — **çakışma yok**; yalnızca
  doğrulandı, kopyası yapılmadı. #98 (eski H5-06).
- CI: `4ff1f22` (son kod commit'i) üzerinde mvp-integration 49767403126, h3-04 49767403062, h7-01 49767403056 —
  hepsi başarılı; `a69f417` üzerinde de (49761075336 / 49761075231 / 49761075307) başarılı.
- Entegrasyon bağımlılıkları: #118 ve #121'in ekip incelemesi/birleştirme onayı; #114 mimari kararı.

## B. Tamamlanan iyileştirmeler

| Kimlik | Sorun | Kök neden | Çözüm | Kanıt | Önce → sonra |
|---|---|---|---|---|---|
| F-029 | Kural tabanlı planlı senaryolar iz bırakmadan düşüyordu (PyGoat 12 beklenen-302; ROT-01-USER) | Üretilmeyen sonuçlar tanıya yazılmıyordu | Her üretilmeyen vaka kod/ayrıntıyla tanıya yazılır; 302 temel çizgi kararı korunur | Birim testi; CI | sessiz düşüş → izlenebilir (ROT-01-USER: UNSUPPORTED_AUTH) |
| F-030 | Django oturum görünümünde anonim GET'in 302'si erişim reddi sayılmıyordu | Red yalnızca 401/403/404 | Anonim + GET/HEAD + 30x = kimlik doğrulama reddi | 6 saf + 2 DB testi, CI yeşil | PyGoat anonim senaryoları güvenlik testi olarak işaretlenir |
| F-031 | LLM testi yanlış aktörle istek atıyordu | Referans uyumu aktörü denetlemiyordu | `actor_match` kaydı; engelleme `GENERATION_ACTOR_CHECK_BLOCKING` (varsayılan kapalı) | 76 doğrulayıcı testi; kayıtlı tüm koşularda yeniden oynatma: kural tabanlıda 0 ret; reddedilecek LLM testlerinin yalnızca 2'si PASS ve ikisi de assert'siz | Kayıt var; engelleme ekip kararı |
| F-033 | Aynı senaryo LLM testinde BFLA, kural tabanlıda BOLA sınıflanıyordu | Aktör ilişkisi yalnızca kural tabanlı docstring'den okunuyordu | Planlayıcı ilişkisi iki motor için `generation_metadata.actor_relation` | 3 test; mut5 49760319601, mut6 49766345575 | F1: v5 0,604 → 0,962; direct-v2 0,692 → 0,923; bilimsel 0,707 → 0,950; hibrit 0,778 → 0,944 |
| F-034 | Redis kesintisinde analiz isteği 500 | Hız sınırı geçmişi Redis'ten okunurken hata işlenmiyordu | Redis bağlantı/zaman aşımı → 503 `service_unavailable` (istek reddedilir) | 3 saf + 1 DB testi (CI yeşil); Compose L5 49767392164: 503 | 500 → 503 |
| Ölçüm | Güvenlik etiketi rota şeklinden türetiliyordu | Personel-yalnız kurallar BOLA etiketleniyordu | Tür referans rol tablosundan; eski etiket duyarlılık olarak raporlanır | `score_security.py` 5 test | kural tabanlı F1 0,868 → 0,962 (etiket düzeltmesi) |
| Ölçüm | 8 mutant "yoklamada eşdeğer" sayılıp paydadan çıkıyordu | Yoklama her referans yolunu GET'lemiyordu | Genişletilmiş yoklama + sınır senaryoları (SIP-21, KRS-22, KRS-23) | mut4/mut5 | 64/64 eşdeğer değil; hiçbiri paydadan çıkarılmadı |
| Dağıtım ölçümü | Yük denetiminde sayfalama ve 413 okuma hataları (kendi betiğim) | Düz liste ucu; sunucunun gövdeyi okumadan kapatması | Düzeltildi | 49766258801: L1–L5 5/5 | — |

## C. Model karşılaştırması ve bekleyen ekip kararı

Tam tablo: [MODEL_SELECTION_DECISION.md](MODEL_SELECTION_DECISION.md). Özet (1.5B = `qwen2.5-coder:1.5b`, Ollama):

| Model / yöntem | Planlı | İlk geçiş | Onarım sonrası | Doğruluk | Güvenlik F1 | Mutasyon | Uç nokta | s/test (p95) | Ollama bellek |
|---|---|---|---|---|---|---|---|---|---|
| Kural tabanlı | 99 | 0,949 | 0,949 | 0,949 | 0,962 | 0,922 | 33/35 | 0 | — |
| 1.5B v5 iskelet | 99 | 0,960 | 0,960 | 0,960 | 0,962 | 0,922 | 33/35 | 7,2 (8,7) | ~1,4 GiB |
| 1.5B direct-v2 | 99 | 0,838 | 0,838 | 0,768 | 0,923† | 0,891 | 32/35 | 14,1 (16,7) | ~1,4 GiB |
| 1.5B direct-v2 bilimsel | 99 | 0,859 | 0,859 | 0,788 | 0,950† | 0,875 | 33/35 | 19,8 | ~1,4 GiB |
| 1.5B hibrit-v2 | 99 | 0,960 | 0,960 | 0,879 | 0,944 | 0,922 | 33/35 | 17,5 (21,1) | ~1,4 GiB |
| 3B v5 iskelet | 99 | 0,960 | 0,960 | 0,960 | — | — | 33/35 | 12,1 (20,8) | ~2,4 GiB |
| 3B direct-v2 / bilimsel / hibrit | 102 | 0,961 | 0,961 | 0,961 (0 yanlış) | — | — | 33/35 | 34,5 (40,8) | ~2,4 GiB |
| 7B direct-v2 (eski referans) | 87 | 0,977 | 0,977 | 0,977 | — | — | — | — | — |
| llama3.1:8b v5 / direct-v2 (2 uygulama) | 49 | 0,980 / 0,857 | 0,980 / 0,857 | 0,980 / 0,857 | — | — | — | 27,5 / 80,8 | ~6 GiB |
| deepseek-coder:6.7b v5 / direct-v2 (2 uygulama) | 49 | 0,000 / 0,980 | 0,980 / 0,980 | 0,980 / 0,776 | — | — | — | 57,5 / 116,2 | ~7,8 GiB |

† F1 yalnızca denenen senaryolar üzerinde; 23 (bilimselde 18) senaryo yürütme kanıtı üretmedi, ayrıca raporlanır.
Groq ve Gemini **değerlendirilemedi** (anahtar yok). 99/102 payda farkı: `8970836`'da eklenen 3 sınır senaryosu.

Önerilen yapılandırmalar (7 kategori) belge §3'tedir. **Nihai model, sağlayıcı, istem ve üretim yapılandırması
seçimi Reyyan ve Merve'nin ortak kararını beklemektedir; ürün varsayılanı değiştirilmedi.**

## D. Bilimsel sonuçlar

- Paydalar: 5 geliştirme uygulamasında 99 planlı rol senaryosu (4'ü üründe atlanır, paydada kalır); güvenlik
  değerlendirmesinde 69 varyant (özgün + 64 eşdeğer olmayan mutant, puanlanan yalnızca değişen senaryolar), 24 etiketi
  belirsiz senaryo (yoklama 400/500) ayrı raporlandı; yürütme kanıtı olmayan senaryolar TN sayılmadı ("denenmemiş").
- Senaryo düzeyi (F-033 sonrası): kural ve v5 TP 51, FP 2, FN 2, TN 45 → F1 0,962; hibrit-v2 TP 51 / FP 4 / FN 2 →
  0,944; direct-v2 0,923 (23 denenmemiş); bilimsel 0,950 (18 denenmemiş). Tüm yöntemler geliştirmede F1 ≥ 0,80; 0,90
  hedefini de geçiyor. Ortak kalan hata DST-06-USER (ürün BOLA, referans BFLA); LLM yöntemlerindeki ek 2 FP
  KRS-09-ANONYMOUS yanlış aktörlü testtir (F-031).
- Bulgu düzeyi (ayrı): 53 bulgu, 51 doğru tür, 2 yanlış tür → kesinlik 0,962. direct-v2'de 2 bulgu güvenli senaryoda
  (KRS-09-ANONYMOUS yanlış aktör; F-031).
- Mutasyon: 64 mutant (`mutation_ops_v1`), hepsi genişletilmiş yoklamada gözlenebilir. Öldürülen 59 (0,922); hayatta
  kalan 5'i dondurulmuş referanslarda senaryosu olmayan isteklerdedir. Önceki 54/56 (≈%96,4) eski yoklamayla ve 8
  mutant dışlanarak hesaplanmıştı; o kayıt tarihî gözlem olarak korunur, yenisiyle karşılaştırılamaz.
- Kapsam: uç nokta 33/35; satır %89–100; dal %50–100 (ekipman %50).
- Bölümler: H3-03 mühürlü küme ve `benchmarks/reference_cases` yalnızca hash ile denetlendi (ok); H7-03 referansları
  dondurulmuş (74 dosya değişmedi); PyGoat geliştirme/nihai bölümü `experiments/pygoat_eval/split.json`.
- Sınırlar: tek CPU çalıştırıcısı (gürültülü süre), çoğu koşu tek tekrar, bulut sağlayıcılar ölçülmedi, etiket
  kahini ürünün kendi yoklama düzeneğidir (bağımsız insan etiketi değil), nihai bağımsız koşu yok.

## E. PyGoat

- Sabit commit `adeyosemanputra/pygoat@2aa4cc14…`, yalnızca CI'da klonlanır; ağsız türetilmiş sandbox imajı; ana
  makinede çalıştırılmadı; dışarı açılmadı; uygulama davranışı değiştirilmedi.
- Geliştirme bölümü: 24 kural (PYG-01..24), 37 rol beklentisi; AST 38 uç / 41 işlem; 35 planlı, 2 atlanan.
- Gerçek yürütme (49752389995, `d8c9f83`, 1.5B): kural tabanlı 23/23 PASS (12 beklenen-302 senaryoyu ifade edemez;
  F-029 ile artık izlenir); v5 35/35 PASS; direct-v2 26 PASS / 9 FAIL (eksik kimlik satırı; yanlış güvenlik bulgusu
  yok); hibrit 27/8. Satır/dal kapsamı: kural %38,1/%12,1, v5 %39,6/%16,2, direct-v2 %37,2/%11,4 (kurulum tabanı
  %18,1/%0).
- Güncel HEAD (`4ff1f22`) ile yeniden koşu 49767461227: sonuçlar aynı (kural 23/23, v5 35/35, direct-v2 ve hibrit
  27/8); F-029 doğrulandı — kural tabanlı üretemediği 14 planlı vakayı (12 beklenen-302 + 2 veri eksik) tanıya yazıyor.
  direct-v2'nin 8 FAIL'inin tamamı `actor_match=False` (kimlik satırı yok → 401 veya giriş yönlendirmesi 302), 27
  PASS'ın tamamı `True`: F-031 engellemesi açılırsa hibrit bu 8 adayı yedeğe düşürür. Yanlış güvenlik bulgusu yok.
  Nihai bölüm açılmadı.

## F. Senaryo envanteri

299 satır, **298 tekil** rol düzeyi senaryo, 16 etiket / 14 uygulama ailesi (PyGoat geliştirme dahil; PyGoat'sız
262/261). Metot: GET 110, POST 72, PUT 35, PATCH 45, DELETE 36. Rol: anonim 95, kullanıcı 107, sahip 50, yönetici 46.
Gövdeli 75; 2xx 124. Bu denetimde 5 uygulamada 99 planlı senaryo üretildi/yürütüldü; envanterin geri kalanı
(H7-03 dondurulmuş aileler, sample_app) önceki koşularda ölçüldü, bu aşamada yeniden koşulmadı.

## G. Hibrit katkı

- LLM'in kural tabanlıya ölçülen ek değeri: kural tabanlının ifade edemediği senaryoları üretmesi — geliştirmede
  ROT-01-USER (UNSUPPORTED_AUTH), PyGoat'ta beklenen-302 olan 12 senaryo (v5 35/35 PASS, kural 23).
- 3B ile hibrit-v2 ve doğrudan: 0,961, 0 yanlış, 0 yedek (102 planlı) — kural tabanlının 0,949'unun üstünde
  (ROT-01-USER dahil). Geliştirmede hibrit-v2 (1.5B): 13 LLM adayı kural tabanlıyla değiştirildi (LLM sayılmadı);
  senaryo doğruluğu 0,879, kural tabanlının 0,949'unun **altında** — küçük modelde yanlış aktörlü ama sözdizimsel geçerli adaylar hibrit
  filtresinden geçiyor (F-031 engellemesi bunu hedefler; ekip kararı).
- İskelet destekli v5'in yüksek doğruluğu büyük ölçüde deterministik iskelete aittir (model büyüdükçe iskelet payı
  artıyor); saf LLM katkısı olarak raporlanmamalıdır.

## H. Performans ve stres

- Compose (4 çekirdek, 15 GiB): L1 8 eşzamanlı okuyucu × 40 istek: 0 hata, 565–1049 istek/s, p95 10,5–20,8 ms,
  p99 ≤ 27,9 ms. L2 aynı projeye 8 eşzamanlı analiz: tek 201, yedi 409. L3 3 kullanıcının paralel analizi: hepsi
  COMPLETED, aynı sonuç sayıları, çapraz erişim 404, ≤ 8,3 s. L4 20 MB arşiv 201; 52 MB 413 (gövde okunmadan).
  L5 Redis kesintisi: 503 `service_unavailable` (F-034 sonrası, 49767392164; öncesinde 500), kayıt kalmıyor, Redis
  dönünce analiz tamamlanıyor. Dört Compose koşusunda yük adımları son iki koşuda 5/5.
- Kapsayıcı tepe değerleri (yük sırasında): backend ~421 MiB / %122 CPU, worker ~283 MiB / %100, postgres ~46 MiB.
- LLM: 1.5B 7–17 s/test, 3B 12 s/test, 8B sınıfı 27–81 s/test (CPU). Ollama belleği 1,4–7,8 GiB.
- Bu ölçümler sınırlıdır; üretim kapasitesi iddiası değildir.

## I. Güvenlik

- Giderilen: F-030 (yönlendirme semantiği), F-033 (tür tutarlılığı), F-034 (kesintide 500), F-031 kaydı.
- Regresyon: Compose güvenlik probları 9/9; sahiplik B 404 / anonim 401; gizli değer taraması her yapıt yüklemesinden
  önce (eşleşme yok); hız sınırı atlanmıyor.
- **#114 (süreç dışı gözlemci): AÇIK.** Sandbox sonuç protokolü nonce + stdin ile kısmen hafifletilmiştir; güven sınırı
  tam çözülmüş **değildir**. Mimari değişiklik H9-05 kapsamında ekip kararıdır; bu aşamada dokunulmadı.
- Kalan risk: F-031 engellemesi kapalı (yanlış aktörlü LLM testi yanlış AUTHN bulgusu üretebilir; mut4'te 2 kez).

## J. Ürün bütünlüğü

Backend ve frontend `main`'de; Compose yığını H8-01 ile doğrulandı; tarayıcı E2E (#122). PDF/JSON raporlama #121'de
(açık) — birleşmeden İST-09/İST-16 kısmi kalır. Rastgele kullanıcı projelerinde güvenlik F1 / mutasyon skoru gibi
yalnızca kıyas verisinde anlamlı metrikler gösterilmez (#121 bu ilkeyi izliyor).

## K. İster matrisi

[guncel-ister-matrisi.md](guncel-ister-matrisi.md): 16 ana isterden 7 doğrulanmış tamam, 4 uygulandı/tam
doğrulanmadı, 5 kısmi; 10 ek gruptan 6 / 2 / 1 kısmi / 1 engelli (EK-04 bulut); 7 çıktıdan 2 doğrulanmış tamam,
2 uygulandı/tam doğrulanmadı, 3 kısmi.

## L. Nihai regresyon

- CI (`a69f417`): backend 1173 geçti / 14 atlandı / 0 başarısız; frontend 382 geçti (43 dosya); gerçek Docker sandbox
  E2E 6 geçti; kural tabanlı temel çizgi 132 / 378 / 43 (Ubuntu + Windows); gerçek Ollama H7-01 başarılı. `4ff1f22`
  (F-034 testleri dahil) üç iş akışında da başarılı.
- Yerel: doğrulayıcı 76/76; puanlayıcılar 12/12; yeni backend saf testleri geçti. Yerelde Postgres ve Bandit eklentisi
  olmadığından DB testleri ve 3 Bandit testi hata veriyor — değişiklikten bağımsız, önceden var (CI'da geçiyor).
- Doğrulama koşuları tamamlandı: mut6, 3B güncel, PyGoat güncel, predeploy F-034, deepseek.

## M. Dağıtım hazırlığı

- Giderilen: Compose kurulumu, migration (temiz / mevcut / eşzamanlı), kalıcılık, sağlık uçları, SMTP, sınırlı yük,
  büyük arşiv sınırı, Redis kesintisi davranışı.
- Kalan: F-032 (H8-E2E-06 1,5 s yoklama aralığında SCANNING'i kaçırabiliyor — 4 koşunun 3'ünde; analiz her seferinde
  COMPLETED; yeniden başlatma sonrası aynı denetim 4/4 geçti) betik sahibinin kararı; genel dağıtım yapılmadı ve yetkilendirilmedi; bulut LLM anahtarları gizli
  yönetimde tanımlı değil.

## N. Ekip onayı gereken kararlar

1. **Nihai model ve sağlayıcı:** MODEL_SELECTION_DECISION.md §3 (7 öneri, hepsi onay bekliyor); bulut ölçümü için
   anahtar gerekli.
2. **Nihai istem yapılandırması:** varsayılan `pytest_v2` korunuyor; v5 iskeletin atıf biçimi ("iskelet destekli",
   saf LLM değil) onaylanmalı.
3. **Bilimsel protokol:** BOLA/BFLA etiketinin referans rol tablosundan türetilmesi; F-031 engellemesinin açılması
   (doğrudan/hibrit sonuçlarını değiştirir); kural tabanlı 302 desteği (temel çizgi kararı).
4. **Mutant eşdeğerlik incelemesi:** 8 eski "eşdeğer" mutantın gözlenebilir olduğu gösterildi; 5 hayatta kalan için
   dondurulmuş referanslara senaryo eklenmemesi kararı (eklenirse yeni referans sürümü gerekir).
5. **Büyük güvenlik mimarisi:** #114 süreç dışı gözlemci.
6. **PR entegrasyonu:** #118 ve #121 incelemesi/birleştirmesi (ben birleştirmedim).
7. **Resmî nihai değerlendirme yetkisi:** Hafta 9–10; korunan küme ancak bu onayla açılır.

## O. Kalan işler

| İş | Neden | Öncelik | Kalan uygulama | Kaynak | Onay | Sonraki adım |
|---|---|---|---|---|---|---|
| 3B direct-v2 güvenlik F1 ve mutasyon | Ölçülmedi (yalnızca 1.5B ile) | Orta | 3B ile mutasyon koşusu | CI ~3 sa | — | Ekip 3B'yi aday sayarsa koş |
| Bulut sağlayıcı ölçümü | Anahtar yok | Orta | Aynı matris Groq/Gemini ile | API anahtarı (gizli yönetim) | Ekip + maliyet | Anahtar tanımlanınca matris koşusu |
| F-031 engellemesi | Yöntem davranışı değişir | Orta | Bayrak açma + yeniden ölçüm | CI | Ekip | Karar sonrası mut/diagnostic |
| #114 | Mimari | Yüksek | Süreç dışı gözlemci | 2–3 gün | Ekip | H9-05 |
| F-032 | Betik sahibi Merve | Düşük | Durum geçmişi veya kanıt tabanlı denetim | 0,2 gün | Merve | Ekip içi görüşme |
| İST-09/16 rapor | #121 açık | Yüksek | İnceleme + birleştirme | — | Ekip | #121 incelemesi |
| İST-11 veri paylaşım politikası | Belge yok | Orta | Politika belgesi | 0,5 gün | Ekip | Hafta 9 |
| Nihai bağımsız değerlendirme | Yetki yok | Yüksek | Protokole göre koşu | CI | Ekip | Hafta 9–10 |
| Ç7 kılavuz, video, v1.0, sunum | Plan | Orta | Hafta 10 | — | — | Hafta 10 |

## Kabul kapıları

| # | Kapı | Durum | Kanıt / gerekçe |
|---|---|---|---|
| 1 | Depo senkronu ve entegrasyon | GEÇTİ | `main` `39d5ae5` dalda; çakışma yok; geçmiş korunmuş; birleştirme yapılmadı |
| 2 | Bilimsel yöntem doğruluğu | KISMİ | Yöntem tanımları değişmedi; denenmemiş ≠ TN; yedek ≠ LLM; iskelet ayrı. Etiketleme revizyonu ve F-031 ekip onayı bekliyor |
| 3 | Model karşılaştırma bütünlüğü | KISMİ | 5 yerel model (1.5B/3B/7B qwen, llama3.1:8b, deepseek 6.7b) ölçüldü; bulut ENGELLİ (anahtar yok); 3B güvenlik/mutasyon ölçülmedi |
| 4 | Senaryo doğruluğu ve yürütme kalitesi | GEÇTİ (geliştirme) | Kural 0,949, v5 0,960, 0 yanlış; ilk geçiş ≥ %70 tüm ana yöntemlerde; nihai doğrulama yok |
| 5 | Güvenlik puanlama geçerliliği | GEÇTİ (geliştirme) | Etiketler bağımsız yoklamadan; senaryo/bulgu düzeyi ayrı; denenmemiş ≠ TN; F1 0,923–0,962 tüm yöntemlerde |
| 6 | Mutasyon değerlendirme geçerliliği | GEÇTİ | 64/64 paydada; eşdeğerlik iddiası yok; ERROR öldürme sayılmıyor; hayatta kalanlar açıklandı |
| 7 | Gerçek PyGoat değerlendirmesi | GEÇTİ (geliştirme bölümü) | Sabit commit, izole sandbox, 5 yöntem gerçek yürütme, kapsam; nihai bölüm açılmadı |
| 8 | Uç nokta ve kod kapsamı | GEÇTİ | 33/35 uç; satır %89–100; PyGoat %37–40 |
| 9 | Kaynak ve stres ölçümü | KISMİ | Sınırlı yük L1–L5 5/5, kaynak örnekleme; tam stres/kapasite testi değil |
| 10 | Güvenlik ve kullanıcı izolasyonu | KISMİ | Probe 9/9, sahiplik 404; **#114 açık** |
| 11 | Raporlama ve ürün entegrasyonu | KISMİ | #121 açık, birleşmedi |
| 12 | Zorunlu ister bütünlüğü | KISMİ | 16'dan 7 doğrulanmış tamam; 5 kısmi |
| 13 | Nihai regresyon | GEÇTİ | `a69f417` CI: 1173 + 382 + 6 + temel çizgi, 0 başarısız; `4ff1f22` üç iş akışı başarılı |
| 14 | Dağıtım hazırlığı | KISMİ | Compose doğrulandı, yük 5/5, F-034 doğrulandı; F-032 aralıklı (4'te 3); genel dağıtım yetkisi yok |

Bu aşama, bağımsız nihai değerlendirme, ekip kararları ve yetkili dağıtım işleri tamamlanmadan proje tamamı için
tamamlanmış sayılmaz.

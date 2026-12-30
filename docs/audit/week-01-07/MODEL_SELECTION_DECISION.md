# Model seçimi — karşılaştırma ve karar

## Karar (2026-12-30, Reyyan ve Merve, H10-02 / #71)

Nihai bağımsız değerlendirme **iki yerel açık ağırlıklı modelle** yapılır: **Ollama `qwen2.5-coder:3b`** ve
**Ollama `qwen2.5-coder:1.5b`**. Bütün yöntemler (kural tabanlı, doğrudan LLM ürün ayarı ve bilimsel protokol,
iskelet destekli v5, hibrit) iki modelde de 3 tekrarla koşulur. İstemler değişmez: doğrudan LLM ve hibrit
`pytest_v2`, iskelet `pytest_v5_scaffold`. Karar dondurmadan sonra değiştirilmez.

Gerekçe (yalnızca bu belgedeki mevcut geliştirme ölçümleri; yeni model deneyi yapılmadı):

- **Kanıt:** 3B, güncel referansla ve beş uygulamanın tamamında ölçülen tek büyük model; iskeletsiz doğrudan LLM'de
  0,961 senaryo doğruluğu ve 0 yanlış test (§2.1). 7B'nin doğrudan LLM sonucu yalnızca eski referansla (87 senaryo)
  ölçüldü; llama3.1:8b ve deepseek-coder:6.7b yalnızca iki uygulamada tarandı ve daha zayıf kaldı.
- **Süre:** test başına LLM gecikmesi 3B'de 34,5 s, 7B'de yaklaşık 56–74 s (§2.4). 45 senaryoluk kümede 25 paralel
  CI işiyle nihai koşu yaklaşık 1–1,5 saat sürer.
- **Maliyet ve kota:** ücretsiz, kotasız; veri GitHub koşucusundan çıkmaz (İST-11). Groq `openai/gpt-oss-120b`
  ücretsiz katmanda günde 100 istek ve 200K token ile 3 tekrarlı koşuyu en az 3–5 güne bölerdi; ücretli kullanım
  ekip kararıyla tercih edilmedi. Gemini ücretsiz katmanında gönderilen içerik sağlayıcı tarafından
  kullanılabildiği için bağımsız kümenin dışarı çıkması kabul edilmedi.
- **Öneri formu:** belirli bir model ya da ücretli sağlayıcı zorunlu değildir; Groq ilk MVP için belirtilmiş,
  sağlayıcı değiştirilebilirliği İST-14 kapsamındadır ve kota riski risk tablosunda öngörülmüştür.
- **Model boyutu ekseni:** 1.5B ve 3B yan yana boyutun etkisini gösterir.

Sınırlılık (makalede belirtilir): büyük ya da ticari bir modelle nihai ölçüm yoktur; sonuçlar küçük yerel modeller
için geçerlidir. Geliştirme ölçümleri yalnızca geliştirme verisidir; nihai kümede model seçimi yapılmadı.

## Karar öncesi karşılaştırma (geçmiş kayıt)

> **Durum (karar öncesi):** Aşağıdaki öneriler Reyyan ve Merve'nin ortak onayına bağlıydı; karar yukarıdadır. Ürün varsayılanı
> değiştirilmedi: `LLM_DEFAULT_PROVIDER=groq`, Groq modeli `openai/gpt-oss-120b`, Ollama modeli `llama3`,
> varsayılan istem `pytest_v2` (`agent/test_generation/llm/__init__.py`). Hiçbir model kaldırılmadı; tüm deney
> yapılandırmaları ortam değişkeni / API seçimiyle seçilebilir durumda.

Tüm sayılar **geliştirme verisidir** (5 kontrollü uygulama: destek, ekipman, rota, sipariş, kurs; PyGoat geliştirme
bölümü ayrıca belirtilir). Mühürlü nihai küme açılmadı, model seçiminde kullanılmadı. Ölçümler GitHub barındırılan
4 çekirdekli CPU çalıştırıcısında (Intel Xeon 6975P-C, 15 GiB RAM, GPU yok) yapıldı; süreler çalıştırıcı gürültüsü
içerir ve aynı anda koşan işler birbirini etkileyebilir.

## 1. Yöntem tanımları (değiştirilmedi)

| Yöntem | Ne üretir | LLM başarısı sayılır mı |
|---|---|---|
| Kural tabanlı (RULE_BASED) | H3-04 deterministik üretici | Hayır (LLM yok) |
| Doğrudan LLM, referans filtreli (direct-v2) | Model tam test yazar; referansla çelişen aday reddedilir | Evet |
| Doğrudan LLM, bilimsel (direct-v2-scientific) | Aynı, referans filtresi kapalı (yalnızca kaydedilir) | Evet |
| İskelet destekli (scaffold-v5r, `pytest_v5_scaffold`) | Model yalnızca assert döndürürse deterministik iskelete yerleştirilir | Kısmen: "rendered" ayrı sayılır, saf LLM üretimi DEĞİL |
| Hibrit (hybrid-v2) | Geçersiz LLM adayı yerine kural tabanlı test | Yedek testler LLM sayılmaz |

## 2. Karşılaştırma

### 2.1 Doğruluk ve yürütülebilirlik (payda = tüm planlı senaryolar; ürün atlamaları paydada)

Kaynak: `experiments/lifecycle/audit.py`, `oracle.json` (kahin: bağımsız HTTP yoklaması).

| Sağlayıcı / model | İstem / yöntem | Koşu (commit) | Planlı | İlk geçiş yürütülebilir | Onarım sonrası | Senaryo doğruluğu | Yanlış | İskeletle tamamlanan |
|---|---|---|---|---|---|---|---|---|
| — | kural tabanlı | 49752394942 (`d8c9f83`) | 99 | 0,949 | 0,949 | 0,949 | 0 | — |
| Ollama `qwen2.5-coder:1.5b` | v5 iskelet | 49752394942 | 99 | 0,960 | 0,960 | 0,960 | 0 | 20/95 |
| Ollama `qwen2.5-coder:1.5b` | direct-v2 | 49752394942 | 99 | 0,838 | 0,838 | 0,768 | 7 | — |
| Ollama `qwen2.5-coder:1.5b` | direct-v2 bilimsel | 49752394942 | 99 | 0,859 | 0,859 | 0,788 | 7 | — |
| Ollama `qwen2.5-coder:1.5b` | hibrit-v2 | 49752394942 | 99 | 0,960 | 0,960 | 0,879 (LLM payı 0,747) | 8 | 13 yedek |
| Ollama `qwen2.5-coder:3b` | v5 iskelet | 49753901017 (`3be7983`) | 99 | 0,960 | 0,960 | 0,960 | 0 | 80/95 |
| Ollama `qwen2.5-coder:3b` | direct-v2 | 49761211780 (`a69f417`) | 102 | 0,961 | 0,961 | 0,961 | 0 | — (saf LLM) |
| Ollama `qwen2.5-coder:3b` | direct-v2 bilimsel | 49761211780 | 102 | 0,961 | 0,961 | 0,961 | 0 | — |
| Ollama `qwen2.5-coder:3b` | hibrit-v2 | 49761211780 | 102 | 0,961 | 0,961 | 0,961 | 0 | 0 yedek |
| Ollama `qwen2.5-coder:3b` | direct-v2 | 49664567027 (`15c7f78`, eski referans) | 87 | 0,977 | 0,977 | 0,977 | 0 | — |
| Ollama `qwen2.5-coder:7b` | v5 iskelet | 49672842937 (`2720065`) | 99 | 0,960 | 0,960 | 0,960 | 0 | 95/95 |
| Ollama `qwen2.5-coder:7b` | direct-v2 / bilimsel / v3 / v4 / hibrit | 49664560350 (`15c7f78`, eski referans) | 87 | 0,977 | 0,977 | 0,977 | 0 | — |
| Ollama `llama3.1:8b` | v5 iskelet (destek+sipariş) | 49753892984 | 49 | 0,980 | 0,980 | 0,980 | 0 | 41/48 |
| Ollama `llama3.1:8b` | direct-v2 (destek+sipariş) | 49753892984 | 49 | 0,857 | 0,857 | 0,857 | 0 | — (6 UNVERIFIABLE, yürütülmedi) |
| Ollama `deepseek-coder:6.7b` | v5 iskelet (destek+sipariş) | 49753886173 | 49 | 0,000 | 0,980 | 0,980 | 0 | 0 (48/48 tek onarım: eksik `reverse` importu) |
| Ollama `deepseek-coder:6.7b` | direct-v2 (destek+sipariş) | 49753886173 | 49 | 0,980 | 0,980 | 0,776 | 10 | — |

Notlar:
- 0,960 tavanı: 99 planlı senaryonun 4'ü üründe atlanıyor (MISSING_SCENARIO_DATA, sahiplik bilgisi tahmin
  edilmiyor); atlananlar paydadan çıkarılmadı.
- Kural tabanlı 0,949: ROT-01-USER kural tabanlı sözleşmede desteklenmiyor (UNSUPPORTED_AUTH: AST kimlik
  mekanizmasını belirleyemedi). F-029 ile artık tanıya yazılıyor; LLM yöntemleri bu senaryoyu üretiyor.
- İskelet yönteminde "doğruluk" büyük ölçüde iskelete aittir: model büyüdükçe yalnızca assert döndürme oranı artıyor
  (1.5B 20/95, 3B 80/95, 7B 95/95, llama3.1:8b 41/48). Bu yüzden v5 doğruluğu **model kalitesinin ölçüsü değildir**.
- Payda farkı: `d8c9f83` koşularında 99, `a69f417` koşularında 102 planlı senaryo var (`8970836`'da eklenen sınır
  senaryoları SIP-21, KRS-22, KRS-23). Her ikisinde de 4 ürün atlaması paydada kalır (tavan 0,960 / 0,961).
- **3B direct-v2 güncel referansla 0,961 ve 0 yanlış**; iskelet kullanılmadan ulaşılan en yüksek saf LLM sonucudur
  (1.5B direct-v2: 0,768). 7B direct-v2 yalnızca eski referansta (87) ölçüldü.
- llama3.1:8b ve deepseek yalnızca 2 uygulamada tarandı (destek, sipariş); 5 uygulamalı sonuçlarla doğrudan
  karşılaştırılamaz.

### 2.2 Güvenlik (senaryo düzeyi) ve mutasyon

Kaynak: `experiments/security_eval/score_security.py` (`scenario_score_v2`, etiketler bağımsız yoklama kahininden;
tür referans rol tablosundan). 64 mutant, `mutation_ops_v1`, genişletilmiş yoklama (her referans yoluna GET).
"Denenmemiş" = yürütme kanıtı yok; TN sayılmaz, F1 dışında ayrıca raporlanır. "Desteklenmeyen" = yoklama 400/500
verdi, etiket belirsiz (24, tüm yöntemlerde aynı).

| Yöntem (1.5B) | Koşu (commit) | TP | FP | FN | TN | Denenmemiş | Kesinlik | Duyarlılık | F1 | Mutasyon skoru |
|---|---|---|---|---|---|---|---|---|---|---|
| kural tabanlı | mut5 49760319601 (`b3d484c`) | 51 | 2 | 2 | 45 | 0 | 0,962 | 0,962 | **0,962** | 59/64 = 0,922 |
| v5 iskelet | mut5 49760319601 (`b3d484c`) | 51 | 2 | 2 | 45 | 0 | 0,962 | 0,962 | **0,962** | 59/64 = 0,922 |
| v5 iskelet (F-033 öncesi) | mut4 49754809183 (`8970836`) | 32 | 21 | 21 | 45 | 0 | 0,604 | 0,604 | 0,604 | 59/64 |
| direct-v2 | mut6 49766345575 (`1549f4c`) | 36 | 4 | 2 | 37 | 23 | 0,900 | 0,947 | **0,923** | 57/64 = 0,891 |
| direct-v2 bilimsel | mut6 | 38 | 2 | 2 | 40 | 18 | 0,950 | 0,950 | **0,950** | 56/64 = 0,875 |
| hibrit-v2 | mut6 | 51 | 4 | 2 | 44 | 1 | 0,927 | 0,962 | **0,944** | 59/64 = 0,922 |
| direct-v2 (F-033 öncesi) | mut4 | 27 | 13 | 11 | 37 | 23 | 0,675 | 0,711 | 0,692 | 57/64 = 0,891 |
| direct-v2 bilimsel (F-033 öncesi) | mut4 | 29 | 13 | 11 | 39 | 19 | 0,690 | 0,725 | 0,707 | 59/64 = 0,922 |
| hibrit-v2 (F-033 öncesi) | mut4 | 42 | 13 | 11 | 44 | 1 | 0,764 | 0,793 | 0,778 | 59/64 = 0,922 |

- F-033 (bulgu türünün testi yazan motora bağlı olması) düzeltmesi F1'i iskelette 0,604 → 0,962, direct-v2'de
  0,692 → 0,923, bilimselde 0,707 → 0,950, hibritte 0,778 → 0,944'e çıkardı.
- **direct-v2'nin F1'i yalnızca denenen senaryolar üzerindedir: 23 senaryo (bilimselde 18) yürütme kanıtı üretmedi**
  (ERROR, yürütülmedi, UNVERIFIABLE); bunlar TN/FN sayılmadı, ayrıca raporlanır. Değerlendirme kapsamı kural tabanlı ve
  iskeletten düşüktür.
- direct-v2 bilimselin mutasyon skoru iki koşuda 59/64 (mut4) ve 56/64 (mut6): sıcaklık 0'da da LLM çıktısı tam
  belirlenimci değil; tek koşu sonuçları bu oynaklıkla okunmalıdır.
- Kural tabanlıda kalan 2 FP/2 FN aynı senaryodur (DST-06-USER: personel işlevi nesne rotasında; ürün BOLA, referans
  BFLA). Gerçek bir sınıflandırma ayrışmasıdır; sayımda bırakıldı.
- direct-v2'deki 2 "güvenli senaryoda bulgu": KRS-09-ANONYMOUS LLM testi öğrenci kimliğiyle istek atıyor (özgünde 401
  yerine 403 gördü). F-031 aktör denetimi bunu yakalar; engelleme bayrağı kapalı (ekip onayı).
- Tür etiketlemesinin eski (rota şekline dayalı) sürümüyle F1: kural tabanlı 0,868 (duyarlılık analizi;
  `score_security.py` iki etiketlemeyi de yazdırır).
- Hayatta kalan 5 mutant tüm yöntemlerde aynıdır ve dondurulmuş referanslarda senaryosu olmayan isteklerdedir
  (ekipman GET ayrıntı ×3, anonim bakım raporu, rota anonim 403→500); paydadan çıkarılmadı.

### 2.3 Kapsam

| Yöntem | Uç nokta kapsamı (35 AST işlemi) | Satır kapsamı (destek / ekipman / rota / sipariş / kurs) | Dal kapsamı |
|---|---|---|---|
| kural tabanlı | 33/35 = 0,943 | 98,1 / 96,2 / 88,9 / 100 / 100 % | 100 / 50 / — / 100 / 100 % |
| 1.5B v5 iskelet | 33/35 | 98,1 / 96,2 / 92,6 / 100 / 100 % | aynı |
| 3B v5 iskelet | 33/35 | 98,1 / 96,2 / 92,6 / 100 / 100 % | aynı |
| 3B direct-v2 / bilimsel / hibrit | 33/35 | ölçülmedi (bu koşuda kapsam kapalı) | — |
| 1.5B direct-v2 | 32/35 = 0,914 | 98,1 / 96,2 / 88,9 / 100 / 100 % | aynı |
| 1.5B direct-v2 bilimsel | 33/35 | aynı | aynı |
| 1.5B hibrit-v2 | 33/35 | 98,1 / 88,5 / 88,9 / 100 / 100 % | aynı |

Kapsanmayan iki işlem (GET talep listesi, GET ekipman ayrıntısı) referansta senaryosu olmayan işlemlerdir.
Yalnızca kurulumla (test yok) satır kapsamı %13–22.

### 2.4 Kaynak, gecikme, token

| Model / istem | LLM gecikmesi (s/test) ort. / p50 / p95 | Prompt / tamamlama tokenı (toplam) | Ollama tepe bellek | Model boyutu |
|---|---|---|---|---|
| qwen2.5-coder:1.5b v5 | 7,2 / 7,6 / 8,7 | 33 794 / 7 817 (95 test) | ~1,4 GiB | ~1 GB |
| qwen2.5-coder:1.5b direct-v2 | 14,1 / 14,3 / 16,7 | 67 439 / 12 894 | ~1,4 GiB | |
| qwen2.5-coder:1.5b hibrit-v2 | 17,5 / 17,5 / 21,1 | 67 439 / 12 665 | ~1,4 GiB | |
| qwen2.5-coder:3b v5 | 12,1 / 10,5 / 20,8 | 33 794 / 2 468 | ~2,4 GiB | ~1,9 GB |
| qwen2.5-coder:3b direct-v2 (102 test) | 34,5 / 34,7 / 40,8 | 69 644 / 12 874 | ~2,4 GiB | |
| qwen2.5-coder:7b v5 / direct-v2 | 2177 s / 4868–6403 s toplam (önceki koşular) | — / 1 425; 7 976–8 809 | ölçülmedi | ~4,7 GB |
| llama3.1:8b v5 (48 test) | 27,5 / 25,7 / 42,4 | 14 593 / 1 186 | ~5,9 GiB | ~4,9 GB |
| llama3.1:8b direct-v2 (48 test) | 80,8 / 77,8 / 117,8 | — / 5 161 | ~6,0 GiB | |
| deepseek-coder:6.7b v5 (48 test) | 57,5 / 58,6 / 63,3 | — / 4 937 | ~7,8 GiB | ~3,8 GB |
| deepseek-coder:6.7b direct-v2 (48 test) | 116,2 / 118,9 / 131,3 | 51 091 / 8 751 | ölçülmedi | |
| kural tabanlı | 0 (5 proje harness ≈ 8,5 s, RSS 110 MB) | 0 | — | — |

### 2.5 Sağlayıcı erişimi, gizlilik, tekrarlanabilirlik

| Sağlayıcı | Erişim (bu çalışma) | Gizlilik | Hız sınırı | Tekrarlanabilirlik |
|---|---|---|---|---|
| Ollama (yerel/CI) | Erişildi | Kod makineden çıkmaz | Yok (CPU sınırlı) | Sıcaklık 0: 1.5B/3B v5 üçer koşuda 95 testin sonucu aynı; 3B tamamlama tokenı 2468–2780 arası oynadı |
| Groq (`openai/gpt-oss-120b`, ürün varsayılanı) | **Erişilemedi**: depoda ve yerelde API anahtarı yok | Kod üçüncü tarafa gider | Sağlayıcı kotası (QUOTA_EXCEEDED → yedeğe düşüş test edildi, sahte istemciyle) | Ölçülmedi |
| Gemini (`gemini-1.5-flash`) | **Erişilemedi**: anahtar yok | Kod üçüncü tarafa gider | Sağlayıcı kotası | Ölçülmedi |

## 3. Öneriler — HEPSİ REYYAN VE MERVE'NİN ORTAK ONAYINA BAĞLIDIR

1. **En yüksek test kalitesi (öneri, onay bekliyor):** Saf LLM üretimi için `qwen2.5-coder:3b` + `pytest_v2` doğrudan
   yöntem — güncel referansta 0,961 doğruluk, 0 yanlış, iskelet yok (tavan 0,961). 7B eski referansta aynı düzeyde
   (0,977/87) ama CPU'da 3–8 kat yavaş. 3B direct-v2'nin güvenlik F1'i ve mutasyon skoru henüz ölçülmedi (1.5B ile
   ölçüldü). İskelet destekli v5 aynı doğruluğa ulaşır ama katkısı iskelete aittir.
2. **En iyi kalite/gecikme dengesi (onay bekliyor):** `qwen2.5-coder:1.5b` + `pytest_v5_scaffold` — 7,2 s/test,
   0,960 doğruluk, F1 0,962, mutasyon 0,922; testlerin 75/95'i model tarafından tam yazıldı.
3. **En iyi yerel ve gizlilik koruyan (onay bekliyor):** Ollama `qwen2.5-coder:3b` + `pytest_v5_scaffold` (kod dışarı
   çıkmaz; 2,4 GiB; 12 s/test; üç koşuda aynı sonuç). Alternatif: 1.5B (daha hafif).
4. **En iyi bulut yapılandırması:** **Değerlendirilemedi (BLOCKED).** Groq ve Gemini anahtarları bu ortamda yok;
   ücretli hizmet açılmadı, sınır aşılmadı. Ekip anahtarla ölçüm yapmadan bulut önerisi verilmemelidir.
5. **En kaynak verimli (onay bekliyor):** `qwen2.5-coder:1.5b` + `pytest_v5_scaffold` (~1,4 GiB, en düşük token).
6. **En iyi hibrit (onay bekliyor):** 3B + hibrit-v2 (0,961, 0 yanlış, 0 yedek) veya 1.5B + hibrit-v2 (ilk geçiş 0,960,
   doğruluk 0,879, 13 yedek; F1 0,944, mutasyon 0,922). 1.5B hibritte kalan yanlış testlerin tamamı yanlış aktörlüdür:
   PyGoat'ta 8 FAIL'in 8'i `actor_match=False`, 27 PASS'ın 27'si `True` — F-031 engellemesi açılırsa bu adaylar
   yedeğe düşer (ekip kararı). Özgün katkı: kural tabanlının üretemediği senaryolar (ROT-01-USER; PyGoat'ta 12
   beklenen-302).
7. **Güvenilir yedek (onay bekliyor):** Kural tabanlı (RULE_BASED) — LLM'siz, deterministik, 0,949 doğruluk, F1 0,962,
   mutasyon 0,922; mevcut `fallback_enabled` davranışı korunmalı.

## 4. Bilinen sınırlar

- Tüm metrikler 5 kontrollü geliştirme uygulaması + PyGoat geliştirme bölümüdür; genelleme nihai bağımsız
  değerlendirme olmadan iddia edilemez.
- CPU çalıştırıcısı süreleri gürültülü; eşzamanlı işler birbirini yavaşlatır. Ölçümler tek koşu (v5 1.5B/3B hariç).
- llama3.1:8b ve deepseek yalnızca iki uygulamada tarandı.
- Bulut sağlayıcıları ölçülmedi.
- Aktör denetimi (F-031) yalnızca kaydediliyor; engelleme açılırsa doğrudan/hibrit sonuçları değişir (ekip kararı).

## 5. Dağıtım etkileri

- Yerel Ollama ile 1.5B/3B: Compose `ollama` servisi yeterli (CI'da ~1,4–2,4 GiB). 7B+ için bellek ≥ 6–8 GiB ve
  CPU'da 3–8 kat daha uzun analiz süresi.
- Varsayılan değişikliği (sağlayıcı, model, istem) yalnızca ekip kararıyla `LLM_DEFAULT_PROVIDER`, `OLLAMA_MODEL`,
  `OLLAMA_ALLOWED_MODELS`, `LLM_PROMPT_VERSION` üzerinden yapılmalıdır; kod değişikliği gerekmez.

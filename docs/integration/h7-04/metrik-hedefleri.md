# H7-04 — Bilimsel Başarı Hedeflerinin Ölçüm Durumu

## 1. Kaynak ve tanımlar

Hedefler proje README'sinin "Deneysel Değerlendirme" bölümündeki tabloda tanımlıdır (`README.md`;
README bunları açıkça "proje hedefleri; elde edilmiş deney sonuçları değildir" diye niteler). Ölçüm protokolü
H3-06 değerlendirme metodolojisindedir (`docs/evaluation/h3-06/methodology.md` §1–§4).

| Hedef | Değer | Tanım (kaynak) | Birim / pay–payda |
|---|---|---|---|
| Güvenlik tespiti F1 | ≥ 0,80 | "Etiketli güvenlik senaryolarında precision ve recall arasındaki denge" (README) | Senaryo düzeyi ikili sınıflandırma: bilinen kusurlu senaryoda testin FAIL vermesi TP; kusursuz senaryoda FAIL → FP; teknik hata veya eksik test **kusursuz** senaryoda matristen çıkarılır, **kusurlu** senaryoda FN sayılır (H3-06 §4) |
| İlk geçişte çalıştırılabilirlik | ≥ %70 | "Otomatik düzeltme yapılmadan anlamlı bir test sonucu üretebilen testlerin oranı" (README) | Pay: onarımsız ilk çıktıdan PASS veya FAIL (anlamlı sonuç) alan senaryo; payda: değerlendirilen senaryo. Düzeltme hariçtir (H3-06 §1, §3) |

README aynı tabloda üçüncü bir hedef de tanımlar: **Mutasyon skoru ≥ %50**. Issue #55 yalnızca ilk iki hedefi
istese de bu hedef de kayda geçirilir: hiçbir aşamada ölçülmedi (H3-06: "Bu aşamada ölçülmedi").

**Karıştırılmaması gerekenler:** AST uç/metot keşfi F1'i, H7-03 senaryo başarı oranı, pytest PASS oranı,
doğrulama geçerliliği ve düzeltme sonrası çalıştırılabilirlik bu iki hedefin yerine **kullanılamaz**.

## 2. Mevcut ölçümler

| # | Ölçüm | Küme / alt küme | Yöntem · model | n | Sonuç | Sınıf | Kanıt |
|---|---|---|---|---|---|---|---|
| M1 | H3-06 ilk metrikler | H3-03 bağımsız test kümesi (18 senaryo) | Kural tabanlı ve Groq LLM (ilk geçiş) | 18 | F1 = 0,80 (P 1,00 · R 0,67; TP 2, FP 0, TN 15, FN 1); ilk geçiş %100 (18/18) | Bağımsız küme, MVP öncesi baseline, Docker'sız; nihai değil | K-09 |
| M2 | H5-05 Katman B | Kontrollü geliştirme kümesi (17 senaryo, 5 metot) | RB / Groq `gpt-oss-120b` / hibrit | 17 | Üç yöntemde F1 = 1,00; ilk geçiş %100 (17/17) | Geliştirme | K-10 |
| M3 | H5-05 Katman A | H5-04 geliştirme senaryoları | RB / LLM / hibrit | 20 | F1 ölçülemedi (bilinen kusur yok); ilk geçiş %100 | Geliştirme | K-10 |
| M4 | H6 nihai senaryo genişletmesi | 48 senaryo (Katman C'nin 15 "mühürlü test" senaryosu dahil) | RB / Groq LLM / hibrit | RB 48 · LLM/hibrit 8 | RB F1 0,909; LLM 1,000; hibrit 1,000 | Geliştirme + Katman C testi | K-45 |
| M5 | H7-03 güvenlik etiketli alt kümesi (v1.0) | Sürpriz girdi, gerçek MVP | Bulgu düzeyi (3 davranışsal + 5 statik/yapılandırma etiketi) | 8 | P 1,00 · R 0,50 · F1 0,667 | Kontrollü, tarihsel | K-04 |
| M6 | Aynı alt küme, H7-05 sonrası | Aynı dondurulmuş v1.0 | Aynı | 8 | P 1,00 · R 1,00 · F1 1,00 (TP 8, FP 0, FN 0) | Kontrollü, güncel | K-05 |

**M5/M6 notu:** Birim, README tanımından farklıdır (senaryo değil, etiketli bulgu). Bu nedenle F1 hedefiyle
doğrudan karşılaştırılmaz; ürünün güvenlik bulgusu doğruluğunun göstergesidir.

**İlk geçiş çalıştırılabilirliği MVP'de ölçülmedi.** H7-03/H7-05 ölçümleri doğrulama ve en fazla bir
düzeltmeden sonra yürütme sonucunu kaydeder; H3-06 protokolündeki "onarımsız ilk çıktı" ayrımı bu ölçümlerde
yoktur. Gösterge olarak (hedefle karşılaştırılmadan): H7-05 sonrası eşleştirilmiş alt kümede DIRECT_LLM
(Ollama `qwen2.5-coder:1.5b`) 32 üretimin 21'i VALID/REPAIRED, 11'i UNVERIFIABLE; yürütülen 21 testin 14'ü
anlamlı sonuç (13 PASS, 1 FAIL), 7'si ERROR verdi (K-05).

## 3. Hedef bazında durum

| Hedef | Geliştirme deneylerinde | Nihai bağımsız değerlendirme | Durum | Kalan ölçüm |
|---|---|---|---|---|
| F1 ≥ 0,80 | M1'de (bağımsız H3-03 kümesi, MVP öncesi baseline, n=18, 3 pozitif) hedefe tam eşit; geliştirme deneyleri M2 ve M4'te aşıldı | **Yapılmadı** | **DOĞRULANAMADI** (nihai) | H9-06 (#69) / H10-02 (#71): dondurulmuş protokolle tek nihai koşu |
| İlk geçiş ≥ %70 | M1 (bağımsız baseline) ve M2–M3 (geliştirme) %100 | **Yapılmadı** | **DOĞRULANAMADI** (nihai) | Aynı; ayrıca MVP ölçümünde onarım öncesi/sonrası ayrımının kaydı |

Bu ölçümlerde hedeflere ulaşılması yalnızca **o ölçümlerde** ulaşıldığı anlamına gelir; M1 MVP öncesi baseline'dır ve (§4) temiz bir saklanan kümede yapılmış nihai değerlendirme değildir. Nihai
bağımsız performans iddiası Hafta 9–10 değerlendirmesinden önce yapılamaz.

## 4. Sınırlılıklar ve dikkat edilecekler

- **Mühürlü küme (yalnızca üst veri ve belgelerden incelendi; içerik açılmadı):** H3-03 kümesi
  (`test_set.json`, `ground_truth.json`) 62a7929 ile oluşturuldu (#29) ve o tarihten beri içeriği değişmedi
  (hash önce/sonra ok: `evidence/sealed_integrity_before.json`, `evidence/sealed_integrity_after.json`).
  Ancak **temiz bir saklanan küme değildir**:
  - `ground_truth.json`, H3-04 ve H3-05'te üreticilerin girdisiydi (her iki üretim raporu; `methodology.md` §2);
  - H3-06'da resmî değerlendirme için kullanıldı (M1);
  - 18 senaryo kimliği, güvenli beklentiler ve 3 bilinen kusur `evaluation_manifest.json` ve `methodology.md` §1'de açık metindedir;
  - sample_app için ürün `ground_truth.json`'u çalışma zamanında okur (`backend/core/generation/fixtures.py`), CI manifest testi `test_set.json`'u ayrıştırır;
  - H6-05 hata analizi H3-06 sonuçlarını içerir.
  Ayar (tuning) için kullanıldığına dair kanıt yoktur. Hiçbir belge bu kümeyi Hafta 10 nihai kümesi olarak açıkça
  adlandırmaz. Bu nedenle nihai bağımsız değerlendirme için **ekip kararıyla, daha önce ifşa edilmemiş ve
  geliştirmede kullanılmamış** bir küme belirlenmeli ve H9-06'da kayda geçirilmelidir (G-09, denetim birikimi D-03).
- **Küçük örneklem:** M1'de pozitif sınıf 3 senaryodur; tek bir FN, F1'i 0,80 sınırına düşürür.
- **Sağlayıcı farkı:** M1–M4 Groq; H7-03/H7-05 Ollama `qwen2.5-coder:1.5b` (küçük yerel model). Sonuçlar
  modeller arasında karşılaştırılmaz.
- **Mutasyon skoru (≥ %50):** README hedefi ve İST-09 kapsam maddesi; hiçbir aşamada ölçülmedi. Ölçülüp ölçülmeyeceği H9-06'da kararlaştırılmalıdır (denetim birikimi D-04).
- **Hedef uygulama:** README, OWASP PyGoat'ı "temel hedef uygulama" olarak anar; Hafta 1–7 değerlendirmelerinde PyGoat kullanılmadı (kontrollü fixture projeleri kullanıldı). Kaynak tutarsızlığı olarak kayıtlıdır (README.md §2, denetim birikimi D-05).

# H6-05 — AI Test Üretimi Çıktılarının Hata Analizi ve Değerlendirmesi (#49)

Bu rapor, Hafta 3–5 üretim deneyleri (kural tabanlı / Groq LLM / hibrit) ile Hafta 6 backend
servislerinin çıktılarını **mevcut gerçek sonuçlar üzerinden** inceler. Teknik test üretim hatalarını,
model/servis kaynaklı sorunları, referans uyumsuzluklarını ve gerçek test başarısızlıklarını birbirinden
ayırır; ölçülebilir metrikleri hesaplama yöntemiyle birlikte verir. **Sonuç uydurulmamıştır**; tüm sayılar
kaynak dosyalardan türetilir (`aggregate.py` ile yeniden üretilebilir).

## 1. Veri kaynakları

| Kaynak | Küme | Senaryo | Pozitif (kusur) | Yürütme | Dosya |
|---|---|---|---|---|---|
| H3-06 (#32) | test seti | 18 | 3 | Gerçek Pytest | `experiments/h3_06_baseline_evaluation/results/metrics.json` |
| H5-05 (#43) Katman A | dev | 20 | 0 | Gerçek Pytest | `experiments/h5_05_hybrid_experiment/results/metrics_summary.json` |
| H5-05 (#43) Katman B | kontrollü uzantı | 17 | 3 | Gerçek Pytest | aynı dosya |
| H6 backend (#45/#48/#47) | kontrollü fixture | 38 üretilen test | — | **Yürütme yok** (statik doğrulama) | `backend/core/generation/examples/`, `docs/integration/h6-02/evidence/real_integration_results.json` |

H3-06 ve H5-05'te üretilen testler bağımsız ground truth'a göre **gerçekten çalıştırılmıştır**. H6 backend
bu kapsamda testi yürütmez (gerçek Pytest yürütmesi gelecek hafta / #50 öncesi Docker sandbox'a aittir);
H6 çıktısı **statik doğrulamadan** (H6-04) geçer. Bu nedenle yürütme metrikleri H3-06/H5-05'ten, statik
doğrulama ve servis davranışı ise H6'dan alınır.

## 2. Hata kategorileri (ortak sınıflandırma)

- **Teknik üretim hatası:** sözdizimi hatası, geçersiz Pytest yapısı, bozuk çıktı formatı, eksik test
  senaryosu, toplama (collection) hatası, zaman aşımı, ortam hatası. (Yürütme sonuçları: `SYNTAX_INVALID`,
  `COLLECTION_ERROR`, `TIMEOUT`, `ERROR`, `NO_ARTIFACT`, `ENVIRONMENT_ERROR`.)
- **Referans uyumsuzluğu:** üretilen testin endpoint/metot/rol/beklenen durum kodu bakımından bağımsız
  referansla çelişmesi (statik: H6-04 `REFERENCE_MISMATCH` / `UNVERIFIABLE`).
- **Model/servis hatası:** sağlayıcı kota/bağlantı/timeout/erişim, geçersiz model çıktısı, model bulunamadı
  (H6 `error_kind`: `quota`, `rate_limit`, `timeout`, `connection`, `service_unavailable`,
  `model_not_found`, `bad_request`, `invalid_output`, `auth`).
- **Gerçek test başarısızlığı (teknik hata DEĞİL):** teknik olarak geçerli ve çalışabilen bir testin,
  hedef uygulamadaki gerçek bir kusuru ortaya çıkararak `FAIL` vermesi (bilinen kusur = TP).
- **Kaçırılan kusur (FN):** gerçek kusur var ama test `PASS` verdi (tespit edilemedi).

## 3. Ölçülebilir metrikler (gerçek, yeniden üretilebilir)

`aggregate.py` çıktısı (`results/metrics_summary.json`). Havuzlanmış (8 yöntem-koşusu, H3-06 + H5-05):

| Metrik | Değer | Pay/Payda | Not |
|---|---|---|---|
| Sözdizimi geçerli | %100 | 147/147 | senaryo-yöntem çifti |
| İlk geçişte çalıştırılabilir | %100 | her koşuda 1.0000 | **hedef ≥ %70 — karşılandı** (otomatik düzeltme olmadan) |
| Teknik üretim hatası | **0** | 0/147 | hiçbir koşuda `SYNTAX_INVALID`/`COLLECTION_ERROR`/`TIMEOUT`/`ERROR` yok |
| PASS | 134 | — | |
| FAIL | 13 | — | **tamamı TP** (bilinen kusur tespiti), teknik hata değil |

İlk geçişte çalıştırılabilirlik **%100 ≫ %70 hedefi**; H5-05'te hesaplanan sonuç bu değerlendirmede
teyit edildi, yeni H6 backend çıktısı (38 test, statik doğrulama **VALID**, 0 sözdizim hatası) bu tabloyla
tutarlıdır (farklılık yok).

### Precision / Recall / F1 (bağımsız ground truth; yalnızca pozitif içeren kümelerde)

| Kaynak / küme | Yöntem | Precision | Recall | F1 | Hedef F1 ≥ 0.80 |
|---|---|---|---|---|---|
| H3-06 test seti | kural / LLM | 1.0000 | 0.6667 (2/3) | 0.8000 (4/5) | Karşılandı |
| H5-05 Katman B | kural / LLM / hibrit | 1.0000 | 1.0000 (3/3) | 1.0000 | Karşılandı |
| H5-05 Katman A | tümü | Ölçülemedi | Ölçülemedi | Ölçülemedi | Ölçülemedi (0 pozitif) |

Katman A'da pozitif (kusur) bulunmadığından P/R/F1 **ölçülemez**; tahmini üretilmemiştir.

## 4. HTTP metodu kapsamı ve gerçek başarısızlıklar

Beş metodun tamamı değerlendirmede temsil edilir (kümeler birleşik): GET, POST, PUT, PATCH, DELETE.
(POST yalnızca H3-06 test setinde yoktur; H5-05 A/B'de vardır — §6 öneri.)

Gerçek test başarısızlıkları (TP) — hepsi durum-değiştiren metotlarda sahiplik atlatma (IDOR):

| Kaynak | Senaryo | Metot | Beklenen | Gözlenen | Sınıf |
|---|---|---|---|---|---|
| H3-06 | SC-FLW-001 | PUT | 403 | 200 | TP (kural+LLM) |
| H3-06 | SC-FLW-002 | DELETE | 403 | 204 | TP (kural+LLM) |
| H5-05 B | SC-TKX-001 | PUT | 403 | 200 | TP (kural+LLM+hibrit) |
| H5-05 B | SC-TKX-002 | PATCH | 403 | 200 | TP (kural+LLM+hibrit) |
| H5-05 B | SC-TKX-003 | DELETE | 403 | 204 | TP (kural+LLM+hibrit) |

**Kaçırılan kusur (FN):** H3-06 `SC-FLW-003` (GET, içerik sapması) — üretilen test içerik düzeyinde
doğrulama yapmadığından (CONTENT_ASSERTION_UNSUPPORTED) kusur tespit edilemedi; H3-06 recall'ını 2/3'e
düşüren tek örnektir.

## 5. Fallback, sınırlı düzeltme ve servis davranışı (H6)

- **Sınırlı otomatik düzeltme (H6-04, ≤1):** İncelenen üretim çıktılarında **sözdizim/biçim hatası
  olmadığından düzeltme tetiklenmemiştir** (0 düzeltme). Mekanizma (markdown çiti/metin ayıklama) ve
  "ikinci düzeltme engeli" H6-04 birim testleriyle doğrulanmıştır.
- **Kontrollü fallback (H6-01):** Sağlayıcı hatası/erişilemezlikte kural tabanlıya düşüş; ilk yöntem,
  hata sınıfı ve son yöntem kaydedilir (H6-01 testleri + `AnalysisRun.processing_metadata`). Bu
  değerlendirmedeki başarılı koşularda fallback gerekmemiştir.
- **Gerçek servis gözlemleri** (`docs/integration/h6-02/evidence/real_integration_results.json`, 13/13 PASS):
  gerçek Redis + Celery worker + Groq ile üretim → **GENERATED, 38 test, yürütme durumu yok** (R-06);
  izin listesinde olup sağlayıcıda bulunmayan model → **`LLM_MODEL_NOT_FOUND`** (R-08); Redis kapalı →
  **503 `queue_unavailable` + FAILED/QUEUE_ERROR**, yanıltıcı başarı yok (R-10); loglarda/çıktıda
  parola/JWT/API anahtarı (canary) **sızmadı** (R-11/R-12). Ayrıca bu ortamda model adı değişikliği
  (`llama-3.3-70b-versatile` kaldırıldı → `openai/gpt-oss-120b`) ve LiteLLM tiktoken indirme/yol sorunu
  gözlendi ve giderildi.

## 6. Bulgular, sınırlılıklar ve öneriler

**Bulgular:** Üç yöntem de (kural/LLM/hibrit) bu veri setlerinde **teknik olarak yüksek kaliteli** kod
üretiyor (sözdizim %100, ilk geçiş çalıştırılabilirlik %100, 0 teknik hata). Yöntemler arasında teknik
kalite farkı gözlenmedi; hibritin katkısı çoğunlukla kural tabanlıyla örtüşüyor (H5-05 A'da 20'de 19 ortak,
1 birleşik). Gerçek zayıflık **içerik düzeyi doğrulama** (tek FN) ve **test seti metot/örneklem kapsamı**.

**Sınırlılıklar:** Örneklem küçük (dev 20, test 18, kontrollü 17); genellenebilirlik sınırlı. H6 backend
gerçek yürütme yapmaz (yürütme verisi H3-06/H5-05'ten). Pozitifsiz kümede (A) P/R/F1 ölçülemez.

**Öncelikli öneriler** (ilgili bileşen/issue'ya yönlendirilmiştir; bu issue kapsamında yeni servis
geliştirilmemiştir):

| # | Öneri | Gerekçe (kanıt) | İlgili |
|---|---|---|---|
| P1 | İçerik düzeyinde doğrulama (status dışı gövde/alan kontrolü) | Tek FN SC-FLW-003 (recall 2/3) | referans şeması + kural/LLM üretim |
| P1 | Gerçek AST entegrasyonu (kontrollü fixture yerine) | H6 girdi kalitesi; "gerçek-AST pending" | #76 |
| P2 | Gerçek Pytest yürütme motoru (izole Docker) | H6 backend yürütme yapmıyor | gelecek hafta / #50 öncesi |
| P2 | Test seti metot dengesi (H3-06'da POST yok, PATCH az) | kapsam tablosu | benchmarks/scenarios |
| P3 | Model erişilebilirlik yapılandırması + net hata | `LLM_MODEL_NOT_FOUND` (R-08), model kaldırma | ops/docs (mevcut: GROQ_MODEL) |
| P3 | Örneklem büyüklüğünü artırma | küçük N | veri seti genişletme |

**Zaten uygulananlar (bu hafta):** referans uyumunda `reverse()`/fonksiyon-kapsamı iyileştirmesi (#47/#48),
`UNVERIFIABLE` ayrımı (#47), kontrollü fallback + hata sınıflandırma (#45/#46), sır maskeleme (#46).

## 7. Kanıt / yeniden üretim

- Metrikler ve tablo: `experiments/h6_05_error_analysis/results/` (`metrics_summary.json`,
  `method_metrics.json`, `error_analysis_table.{json,csv}`), `aggregate.py` ile üretilir.
- Kaynak gerçek sonuçlar: H3-06 ve H5-05 `results/`; H6 servis kanıtı `docs/integration/h6-02/evidence/`.
- Gizli API anahtarı / hassas veri bu rapora dahil edilmemiştir.

---

## 8. Düzeltme notu (Hafta 6 nihai denetimi, 2026-12-02 — yukarıdaki bölümler değiştirilmedi)

- **"H6 backend → 38 test (R-06)" ifadesi (§1, §3, §5):** Bu sayı, H6-06 (#50) öncesindeki kontrollü fixture /
  `sample_app` yolundan gelir (backend beklenen sonuçları her projede H3-03 ground truth'undan okuyordu). H6-06
  ile üretim, projenin kendi bağımsız referansından yapılır. Güncel H6-02 provasında R-06 (H5-06 demo projesi +
  demo referansı) **20 test** üretiyordu; Hafta 6 nihai denetiminde gövdesi zorunlu başarılı POST/PUT
  beklentileri artık uydurma boş gövdeyle üretilmediği için (gerekçeli `SKIPPED`, `MISSING_SCENARIO_DATA`) bu
  sayı **15** olur (5 atlanan: 3 × başarılı oluşturma, 2 × başarılı tam güncelleme). 38 test yalnızca
  referanssız `sample_app` yolunda (H6-06 E-07) geçerlidir.
- **§6 P1 "Gerçek AST entegrasyonu":** #76 (H6-07) ve #50 (H6-06) ile kapanmıştır.
- **§1 "Yürütme yok":** Ürün backend'i hâlâ test yürütmez (`GENERATED ≠ COMPLETED`). Aşağıdaki §9 yürütmesi
  kontrollü deney çalıştırıcısında (`agent.evaluation`, ayrı pytest süreci) yapılmıştır, ürün API'sinde değil.

## 9. 103 benzersiz senaryo genişlemesi (Katman C, 48 yeni senaryo)

Kaynak: `experiments/h6_final_scenario_expansion/` (`results/evaluation.json`). H6-02 §5.2 planı 8 aile ve
metot dağılımıyla birebir uygulandı; ground truth üretimden önce yazıldı, hedefe karşı bağımsız kehanetle
**48/48** doğrulandı ve donduruldu (`layer_c/FROZEN.json`; v1.0.0 → v1.1.0 düzeltmesi tarihçede). Mühürlü
H3-03 test kümesi açılmadı. Tekillik: tam ve anlamsal anahtarda **103/103** benzersiz (`dedup.py`).

| Sayı (ayrı ayrı) | Değer |
|---|---|
| Benzersiz değerlendirme senaryosu | **103** = H3-01 38 + H5-05 Katman B 17 + Katman C 48 |
| Katman C senaryo×yöntem çifti | 64 (kural 48 + LLM 8 + hibrit 8) |
| Katman C üretilen pytest fonksiyonu | 64 (her çiftte tek fonksiyon) |
| Statik doğrulamadan (H6-04) geçen | 64/64 `VALID`, 0 onarım |
| Gerçekten yürütülen (PASS/FAIL) | 63/64 (LLM SC-CFG-003: `NoReverseMatch` → ERROR) |

| Yöntem (Katman C) | Senaryo | Gerçek yürütme | TP / FP / FN / TN | F1 |
|---|---|---|---|---|
| Kural tabanlı (tümü) | 48 | 48/48 (%100) | 5 / 0 / 1 / 42 | 0.909 |
| — geliştirme aileleri | 33 | 33/33 | 3 / 0 / 1 / 29 | 0.857 |
| — mühürlü test aileleri (OBJ/STA/HTB) | 15 | 15/15 | 2 / 0 / 0 / 13 | 1.000 |
| Groq LLM (temsilî alt küme) | 8 | 7/8 (%87.5) | 3 / 0 / 0 / 4 (+1 dışlandı) | 1.000 |
| Hibrit (aynı alt küme) | 8 | 8/8 (%100) | 3 / 0 / 0 / 5 | 1.000 |

**H6-05 kategorileriyle karşılaştırma.** Sözdizimi ve ilk geçiş teknik geçerliliği önceki kümelerle aynı (%100).
Yeni gözlemler: (1) **statik geçerlilik ≠ yürütme** — LLM testi statik olarak `VALID` (referans uyumu kesin)
iken koleksiyon ucunda `reverse(..., kwargs={"pk": None})` ile çalışma anında hata verdi; hibrit bu adayı
kural tabanlıyla değiştirdi. (2) Tek FN yine **içerik düzeyi** kusurdur (SC-CFG-001, taslak ifşası; durum kodu
200 doğru, gövde yanlış) — §6 P1 önerisi geçerliliğini korur. (3) Kural tabanlı üreticinin rol doğrulaması bir
**ground truth yazım hatasını** (SC-HTB-001 rol/fixture çelişkisi) yürütmeden önce yakaladı.

**Sınırlılıklar.** 6 kusurun tamamı hedefteki iki gerçek kök nedene (nesne düzeyi yetki yok; filtrelemesiz
liste) dayanır; bağımsız kusur türü sayısı düşüktür. LLM/hibrit yalnız 8 senaryoluk önceden seçilmiş alt kümede
koşturuldu (kota). Sonuçlar kontrollü `sample_app` içindir; gerçek projelere genellenemez.

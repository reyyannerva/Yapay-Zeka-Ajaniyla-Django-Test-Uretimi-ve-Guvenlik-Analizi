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

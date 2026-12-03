# H7-03 Devir Notları

## 1. H7-05'e (#56) devredilen ürün kusurları (öncelik sırasıyla)

| Öncelik | Kayıt | Özet | Doğrulama önerisi |
|---|---|---|---|
| 1 | D01 (Yüksek) | Modele bağlı uç yoksa üretim tamamen `FIXTURE_DATA_MISSING` | `randevu_api`, `ekipman_fixturesiz` yeniden koşulduğunda anonim ve kaynaksız beklentiler üretilmeli |
| 2 | D02 (Yüksek) | Proje referansı testlerinden davranışsal VERIFIED bulgu üretilmiyor | `destek_api` DST-04-USER FAIL → `AUTHZ_OBJECT_ACCESS` / API1:2023 VERIFIED |
| 3 | D04 (Orta) | Modelsiz APIView/Django CBV `UNSUPPORTED_ENDPOINT` | EKP-07 (BFLA) ve ETK-08 üretilmeli; v1.1 gözcü/bellek çalışmalı |
| 4 | D03 (Orta) | `SECURE_SSL_REDIRECT=True` hedefte tüm testler 301 ile FAIL | `ekipman_https`: sonuçlar `ekipman_api` ile aynı olmalı. **D02 düzeltilmeden önce yapılmalı**; aksi halde sahte VERIFIED riski var |
| 5 | D08 (Orta) | Hibrit politika UNVERIFIABLE testleri tutuyor ama bunlar yürütülmüyor | HYBRID ortak alt kümede yürütme sayısı ≥ kural tabanlı |
| 6 | D07, D05, D06, D09 (Düşük) | Yanıltıcı `REFERENCE_INVALID`; düz Django view AST'de yok; fixture hatası kökeni; `?project=` filtresi | [hata-kayitlari.md](hata-kayitlari.md) |

Yeniden üretim: `bash experiments/h7_03_surprise_inputs/scripts/run_ci.sh deterministic` (+ `llm`), ardından
`python experiments/h7_03_surprise_inputs/scripts/score.py`. Ya da `h7-03-surprise-evaluation` iş akışını
`workflow_dispatch` ile çalıştırın.

**Önemli:** H7-05'teki düzeltmelerden sonra yeniden değerlendirme, dondurulmuş v1.0 beklentilerine karşı
yapılmalıdır. Beklentiler değiştirilmemeli; sonuçlar ayrı bir değerlendirme sürümü olarak raporlanmalıdır.

## 2. Önceki devir maddeleri (korunur)

| Madde | Durum |
|---|---|
| JWT refresh-token yarışı (H7-01 §3.1) | Açık |
| Demo fixture `created_at` eksikliği | Açık |
| İlerleme çubuğu / liste eşzamanlılığı (H7-02 §3.7) | Açık; H7-03'te yeniden üretilemedi (arayüz örneklemesi D01/D04 nedeniyle yürütmesiz çalışmaya denk geldi) |
| Sonuç protokolü güven sınırı | Açık (mimari). v1.2'de tespitin çalıştığı yeniden doğrulandı |
| TIMEOUT ve SKIPPED gerçek kalıcılığı | **Kapatıldı** (RES-02, V12-GZC-06) |
| Sabit sandbox bağımlılık kümesi | Açık kapsam sınırı (INV-11'de doğru davranış: ERROR, uydurma yok) |

## 3. Frontend

Bu değerlendirmede yeni bir frontend kusuru bulunmadı; ekran görüntüleri `evidence/ekran-goruntuleri/` altında.
H7-01 (#52) kapalıdır ve yeniden açılmadı. İlerleme/liste eşzamanlılığı H7-05'te izlenir.

## 4. Değerlendirme altyapısı notları

- Değerlendirme ortamında JWT erişim süresi 240 dk'dır. Bu yalnızca CI test ortamı içindir; uzun gerçek LLM koşularında gerekir.
- Gerçek LLM işi yaklaşık 20–25 dk sürer (4 koşu × ~4–6 dk + 2 hata senaryosu). Ollama modeli her koşuda indirilir (~1 GB).
- Artifact saklama süresi 14 gündür. Kalıcı ham gözlemler `experiments/h7_03_surprise_inputs/evaluation/raw/` altındadır.

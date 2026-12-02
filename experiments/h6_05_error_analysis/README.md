# H6-05 — AI Test Üretimi Hata Analizi ve Değerlendirmesi (#49)

Hafta 3–5 üretim deneyleri (kural/LLM/hibrit) ve Hafta 6 backend servislerinin çıktıları üzerinde
**mevcut gerçek sonuçlara** dayalı hata analizi. Yeni deney/servis geliştirilmez; sonuç uydurulmaz.

## İçerik

- `aggregate.py` — H3-06 ve H5-05 gerçek sonuç JSON'larını okuyup birleşik hata analizi tablosu + metrik
  özeti üretir (yeniden üretilebilir).
- `results/` — üretilen çıktılar: `metrics_summary.json` (havuzlanmış + kaynak×yöntem), `method_metrics.json`,
  `error_analysis_table.{json,csv}` (PASS olmayan/hata-analizine giren satırlar).
- `reports/degerlendirme-raporu.md` — veri kaynakları, hata kategorileri, metrikler (ilk-geçiş
  çalıştırılabilirlik vs %70, P/R/F1), teknik hata ↔ gerçek başarısızlık ayrımı, fallback/düzeltme/servis
  davranışı, bulgular, sınırlılıklar ve önceliklendirilmiş öneriler.

## Yeniden üretim

```bash
# Depo kökünden:
backend/bvenv/Scripts/python.exe experiments/h6_05_error_analysis/aggregate.py
```

## Özet bulgu

147 senaryo-yöntem çiftinde **0 teknik üretim hatası**, sözdizim %100, ilk geçişte çalıştırılabilirlik
%100 (hedef ≥ %70). 13 `FAIL`'in tamamı **gerçek güvenlik kusuru tespitidir** (TP; IDOR sahiplik atlatma,
PUT/PATCH/DELETE), teknik hata değildir. Tek kaçırılan kusur (FN): H3-06 `SC-FLW-003` (GET içerik sapması).
Ayrıntı ve öneriler için rapora bakın.

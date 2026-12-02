# Şema değişiklikleri — H6-01 / Issue #45

Bu belge, AI test üretimi servisinin backend'e entegrasyonu (H6-01) kapsamında kanonik veri modeline
yapılan değişiklikleri kaydeder. Mevcut şema korunur; yalnızca aşağıdaki ekleme yapılmıştır.

## `analysis_runs.status` — yeni değer: `GENERATED`

**Migration:** `backend/core/migrations/0003_analysisrun_generated_status.py`

`AnalysisRunStatus`'a `GENERATED` ("Üretim tamamlandı") durumu eklendi. Bu, **üretim-yalnızca** akışının
**terminal** durumudur: üretim ve statik doğrulama tamamlandığında, ancak gerçek Pytest **yürütmesi**
henüz entegre olmadığından, çalıştırma `EXECUTING`/`SCANNING`/`COMPLETED` yerine `GENERATED` ile sonlanır.
Böylece "üretim tamamlandı" ile gerçek yürütmenin tamamlandığı (`COMPLETED`) karıştırılmaz
(İST-14 / akademik dürüstlük; #45 kabul kriteri).

Etkilenen kısıtlar (yeniden oluşturuldu, aynı ad):

- `ck_analysis_runs_status_valid` — izinli değerler kümesine `GENERATED` eklendi (artık 10 değer).
- `ck_analysis_runs_progress_requires_start` — `GENERATED` için `started_at` doludur.
- `ck_analysis_runs_finished_iff_terminal` — terminal küme artık `GENERATED`, `COMPLETED`, `FAILED`,
  `CANCELLED`; `GENERATED` için `finished_at` doludur.

`ACTIVE_RUN_STATUSES` değişmedi (GENERATED aktif değil, terminaldir); dolayısıyla "proje başına tek aktif
çalıştırma" kısıtı GENERATED'i aktif saymaz ve üretim bitince yeni analiz başlatılabilir.

Geçiş: `QUEUED → ANALYZING → GENERATING → GENERATED` (hata: `… → FAILED`). Ayrıntı: `data_dictionary.md`
bölüm 8.1–8.3 ve `database_schema.sql`.

## Kanonik dosyalarda güncellenen yerler

- `database_schema.sql`: üç `CHECK` kısıtı.
- `data_dictionary.md`: `analysis_runs.status`/`finished_at` alan açıklamaları, bölüm 8.1 (durum anlamı),
  8.2 (H6-01 geçiş notu), 8.3 (on değer), 7.1 (terminal kısıt açıklaması).

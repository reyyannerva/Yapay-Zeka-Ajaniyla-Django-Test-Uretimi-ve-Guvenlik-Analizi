# PDQ-REPORT — Analiz raporları (PDF/JSON, seçilebilir bölümler)

Deploy öncesi kalite çalışması kapsamında İST-09 (seçilebilir bölümlü PDF rapor) için uçtan uca uygulama.
H8–H10 planında bu ister için ayrı bir issue yoktu; `Report` modeli vardı ama servis, uç nokta ve gerçek arayüz yoktu
(rapor sekmesi yalnızca DEMO verisi gösteriyordu, kenar çubuğundaki "Raporlar" pasifti).

## Ne yapıldı

| Katman | Değişiklik |
|---|---|
| Backend servisi | `backend/core/reporting/`: bölüm toplayıcı (`sections.py`, anahtarlar `frontend/src/lib/report-sections.ts` ile aynı), JSON ve PDF işleyici (`pdf.py`, reportlab + depodaki DejaVu yazı tipleri, Türkçe karakter), saklama/silme (`service.py`, `signals.py`). |
| API | `GET/POST /api/analysis-runs/{id}/reports/`, `GET /api/reports/` (`?analysis_run=` süzgeci), `GET/DELETE /api/reports/{id}/`, `GET /api/reports/{id}/download/`. OpenAPI'de "Raporlar" etiketi. |
| Güvenlik | Sahiplik: başka kullanıcının analizi/raporu → 404, anonim → 401. Dosyalar URL ile sunulmayan özel kökte (`REPORT_STORAGE_ROOT`, dosya 0600 / dizin 0700); yanıtta sunucu yolu yok. İndirme `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`. Rapor ya da analiz silinince dosya silinir. Kullanıcı başına oluşturma hız sınırı (`report_create`, 30/saat). Analiz başına en çok 20 rapor ve 25 MiB dosya sınırı (ortam değişkenleriyle ayarlanır). |
| Kurallar | Yalnızca sonlanmış ya da üretimi tamamlanmış analiz raporlanır (COMPLETED, GENERATED, FAILED, CANCELLED; sürmekte olan analiz → 409). COMPLETED dışındaki durumlarda kapsam "kısmi" (PARTIAL) olur ve sınırlılık notu eklenir. Bağımsız etiketli değerlendirme verisi olmayan analizde "Değerlendirme metrikleri" bölümü seçilemez (F1/mutasyon uydurulmaz). |
| Frontend | Analizin "Rapor" sekmesi gerçek API'ye bağlandı (bölüm seçimi, PDF/JSON, oluştur, indir, analizin rapor listesi). "Raporlar" kenar çubuğu öğesi gerçek sayfaya (`/reports`) dönüştü: tüm raporlar, indirme, onaylı silme. İkili indirme `apiFetchBlob` ile mevcut JWT yenileme akışını paylaşır. |
| Dağıtım | Compose'ta `reports` volume'u, Dockerfile'da dizin ve izinler, `.env.example` girdileri. |

## Doğrulama

- Backend (Linux, Python 3.12, PostgreSQL): tam regresyon sonucu PR açıklamasında; rapor testleri `core/tests/test_pdq_reports.py`
  (bölüm seçimi, PDF metin çıkarımı ile Türkçe içerik, izolasyon, PARTIAL, 409/400/413, büyük sonuç kümesi, dosya silme,
  sorgu sayısı sınırı), OpenAPI sözleşme testleri.
- Frontend: vitest (rapor sekmesi, Raporlar sayfası, silme onayı, hata mesajları, `apiFetchBlob`), `tsc` + `vite build`.
- Gerçek tarayıcı E2E (Chromium + Vite + Compose yığını, API taklidi yok): `evidence/e2e-report.json` — **12/12 PASS**.
  Gerçek RULE_BASED analiz (Celery + Docker sandbox) → arayüzden PDF (4 bölüm) ve JSON (2 bölüm) oluşturma ve indirme →
  indirilen dosyaların içeriğinin API kayıtlarıyla karşılaştırılması → sahiplik ve başlıklar → onaylı silme ve dosyanın
  volume'dan kalkması. İndirilen dosyalar ve ekran görüntüleri `evidence/indirilenler/` altında.

E2E'yi yeniden koşmak için (yığın ayaktayken, Playwright paketi `NODE_PATH`'te):

```bash
python e2e/pdq-report/run.py --base http://127.0.0.1:18100 --front-port 5174 \
    --out docs/integration/pdq-report/evidence
```

## Lisanslar

- `reportlab` 5.1.0 — BSD; bağımlılıkları Pillow (HPND) ve charset-normalizer (MIT).
- DejaVu yazı tipleri — Bitstream Vera / Arev lisansı, `backend/core/reporting/fonts/LICENSE-DejaVu.txt`.
- `pypdf` — BSD-3, yalnızca testlerde (geliştirme bağımlılığı).

## Sınırlılıklar

- Raporlar API isteği sırasında eşzamanlı üretilir (Celery kullanılmaz). Çok büyük analizlerde istek süresi uzayabilir;
  dosya boyutu sınırı aşılırsa 413 döner.
- "Değerlendirme metrikleri" bölümü, bağımsız etiketli değerlendirme verisinin ürün içinde tutulduğu bir akış gelene kadar
  pasiftir.
- Rapor dosyaları yerel volume'dadır; yedekleme ve saklama süresi politikası dağıtım kararıdır (H8 dağıtım işleri).

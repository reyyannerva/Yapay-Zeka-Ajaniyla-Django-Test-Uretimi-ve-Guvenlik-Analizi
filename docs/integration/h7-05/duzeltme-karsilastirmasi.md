# H7-05 Düzeltme Öncesi / Sonrası Karşılaştırması (Issue #56)

Dondurulmuş H7-03 sürpriz girdi kümesi (v1.0, 90 senaryo; 89 değerlendirilebilir) H7-05 düzeltmelerinden sonra
**değiştirilmeden** yeniden çalıştırıldı. Beklentiler, fixture'lar, bağımsız referanslar ve puanlama betiği
(`experiments/h7_03_surprise_inputs/scripts/score.py`) aynıdır. Sonuçlar yalnızca bu klasöre yazıldı
(`H703_RAW` / `H703_OUTD`); H7-03 sonuç dosyaları değişmedi (`git status experiments/` temiz).

| Ölçüm | Commit | İş akışı | Kanıt |
|---|---|---|---|
| H7-03 v1.0 başlangıç | (H7-03) | H7-03 kaydı | `experiments/h7_03_surprise_inputs/evaluation/` |
| H7-05 ara ölçüm (r1) | `d9ec63d` | [47194078949](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47194078949) | [evidence/h703-post-r1/](evidence/h703-post-r1/) |
| **H7-05 son ölçüm** | `cec3124` | [47303947131](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47303947131) | [evidence/h703-post/](evidence/h703-post/) |

v1.1 (veri kümesi kurgu düzeltmesi) ve v1.2 (kontrollü sandbox ölçümü) H7-03 kayıtlarında ayrı tutulur. Bu
karşılaştırma **v1.0** beklentileriyle yapılmıştır.

## 1. Genel sonuç

| | H7-03 v1.0 | H7-05 r1 | **H7-05 son** |
|---|---|---|---|
| Başarılı / değerlendirilen | 60 / 89 | 80 / 89 | **83 / 89** |
| Başarı oranı | %67,42 | %89,89 | **%93,26** |
| Uygulanamaz | 1 (LLM-14) | 1 | 1 |
| Engellenen (BLOCKED) | 0 | 0 | 0 |

**Senaryo geçişleri (v1.0 → son):** 23 FAILURE→SUCCESS, **0 SUCCESS→FAILURE**, 6 FAILURE→FAILURE, 60 SUCCESS→SUCCESS.

FAILURE→SUCCESS: RDV-01, RDV-02, RDV-07, RDV-08, EKP-07, DST-04, ETK-08, GZC-01…07, BLK-01, AST-A, INV-12,
INV-13, RES-03, RES-04, SEC-01, SEC-07, OWN-01.

## 2. Ara ölçüm neden yeterli sayılmadı (r1 → son)

r1'de 80/89 başarıya rağmen **iki sahte VERIFIED güvenlik bulgusu** vardı (RDV-03-USER, RDV-04-USER; SEC-07
FP=2). Kök neden ve düzeltme: [kok-neden-analizi.md](kok-neden-analizi.md) R1-a. Son ölçümde:

- SEC-07: TP=3, **FP=0**, FN=0. Tüm VERIFIED davranışsal bulgular üç kontrollü kusura karşılık gelir:
  RDV-01 (API2), EKP-07 (API5), DST-04 (API1).
- RDV-03…06'daki `user`/`owner` vakaları sahiplik belirlenemediği için gerekçeli atlandı. Bu senaryolar
  FAILURE kalır; sahte sonuç üretmek yerine eksiklik dürüstçe raporlanır.
- INV-12 ve OWN-01 de r1'den sonraki düzeltmelerle (R1-b, R1-c) başarıya geçti.

## 3. Kalan başarısızlıklar (6)

| Senaryo | Gözlenen | Değerlendirme |
|---|---|---|
| RDV-03, RDV-04, RDV-05, RDV-06 | Anonim vakalar PASS; `user`/`owner` vakaları `MISSING_SCENARIO_DATA` ile atlandı | Ürün sınırlılığı: fonksiyon view'larında model statik çıkarılamıyor, bu yüzden sahiplik belirlenemiyor. Tahmin edilmez (devir A2). |
| AST-C | P=0,889, fazla `GET /api/` (DRF router kökü) | H7-03'ten beri değişmedi (devir A5). |
| INV-15 | 6 PASS, 1 FAIL; EKP-07-USER için VERIFIED bulgu | Bulgu yönlendirmeden değil gerçek kusurdan geliyor (`observed=200`, `ekipman_api` ile aynı). Donmuş beklenti D02 öncesi varsayıma dayanıyor; değiştirilmedi (devir A7). D03'ün amacı (yönlendirme kaynaklı FAIL olmaması, en az bir PASS) sağlandı. |

## 4. Yöntem karşılaştırması — eşleştirilmiş B+C alt kümesi (34 vaka)

| Yöntem | H7-03 v1.0 | H7-05 r1 | **H7-05 son** |
|---|---|---|---|
| RULE_BASED | 32 / 34 | 34 / 34 | **34 / 34** |
| DIRECT_LLM | 16 / 34 | 16 / 34 | **16 / 34** |
| HYBRID | 16 / 34 | 28 / 34 | **27 / 34** |

- **RULE_BASED +2:** EKP-07 (modelsiz uç desteği, D04).
- **HYBRID +11:** UNVERIFIABLE LLM adayları kural tabanlı eşdeğerle değiştirildi (D08). Değiştirilen adayın izi
  `generation_metadata.hybrid_replaced` alanında tutulur.
- **DIRECT_LLM değişmedi:** H7-05, LLM üretim kalitesini hedeflemez. Gerçek Ollama (`qwen2.5-coder:1.5b`,
  sürüm: [evidence/h703-post/ollama-version.json](evidence/h703-post/ollama-version.json)) kullanıldı.
- **r1 ile son ölçüm arasındaki HYBRID farkı (28 → 27)** kod değişikliğinden değil, LLM çıktısının koşudan koşuya
  değişmesinden kaynaklanır: DST-04-OWNER bu kez LLM ile VALID/PASS üretildi, DST-09-USER ise LLM testi ERROR
  verdi. Hibrit politika yürütme sonrası ERROR için ikame yapmaz (devir A4).

## 5. Diğer düzeltme öncesi / sonrası karşılaştırmaları

| Konu | Öncesi | Sonrası | Kanıt |
|---|---|---|---|
| H5-06 demo (sandbox) | 15 ERROR (fixture `created_at`) | Demo v2: 0 fixture hatası, `COMPLETED` | E2E `H702D-10` |
| JWT refresh yarışı | Tolerans 0: eski token 401, oturum düşer | 5 hızlı yenilemede oturum korunur | `test_jwt_*`, E2E `JWT-RACE` |
| Sonuç sayfası özeti | Başlık 1/3 iken özet 3/3 olabiliyordu | Aynı anlık görüntü | Vitest regresyonu |
| H6-02/06/07 betikleri | CI'da hiç çalışmıyordu | CI'da değiştirilmeden: 12/12, 15/16, 12/13 (yalnız 2 kasıtlı değişiklik) | [test-sonuclari.md](test-sonuclari.md) |

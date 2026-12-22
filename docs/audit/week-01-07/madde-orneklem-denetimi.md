# Madde Düzeyi Örneklem Denetimi (F-018)

968 maddenin ([issue-maddeleri.csv](issue-maddeleri.csv)) tamamı tek tek doğrulanmadı. Bunun yerine **tohumlu,
tabakalı rastgele örneklem** alındı ve her madde depo kanıtıyla tek tek doğrulandı. Tahmin, tüm maddeler için bir
güven aralığıdır; madde bazında tam doğrulamanın yerini tutmaz.

- Örneklem: `random.Random(20261216)`; Görev tabakasından 24 (594 madde), Kabul tabakasından 16 (374 madde).
- Durum: **K** depoda doğrudan kanıt var · **KS** kanıt kısmi (ör. yalnızca tasarım dosyası adı) · **KI** karşılanmadı.
- Kanıt: dosya/test adı; çalışma zamanında yeniden koşulmadı (CI kanıtı ayrı).

| # | Issue | Bölüm | Madde (özet) | Durum | Kanıt |
|---|---|---|---|---|---|
| 1 | #27 H3-01 | Görev | Fixture kaynakları, view türleri, modeller, roller | K | `benchmarks/drf_fixtures/sample_app` (ViewSet, APIView), `users.json`; H7-03 fixture'ları |
| 2 | #52 H7-01 | Görev | Test bazında durum, süre, çıktı, sayaç, ETA arayüzde | K | `PendingResultsPages.tsx` ("Tahmini kalan süre"), `LiveProgressPanel.tsx` |
| 3 | #37 H4-05 | Görev | AnalysisRun uçları ve durumları belgede | K | `docs/api/openapi.yaml` (durumlar 18 yerde) |
| 4 | #57 H7-06 | Görev | Bandit/check, OWASP, sınıflar, düzeltme önerisi demoda | K | `FindingsPage.tsx`, `lib/recommendations.ts`, `docs/integration/h7-06` |
| 5 | #56 H7-05 | Görev | Beş metotta yürütme/eşleme hatalarını gidermek | K | `test_h7_05_regressions.py` |
| 6 | #54 H7-03 | Görev | Sürpriz girdileri gerçek MVP'den geçirmek | K | `experiments/h7_03_surprise_inputs/evaluation/results.json` |
| 7 | #53 H7-02 | Görev | Belirsiz bulguları kaydetmek | K | `security_analysis.py` `UNCERTAIN` sınıfı |
| 8 | #34 H4-02 | Görev | 3 başarısız denemede 15 dk kilit | K | `settings.py` `AXES_FAILURE_LIMIT=3`, `AXES_COOLOFF_MINUTES=15`; `test_auth_lockout.py` |
| 9 | #40 H5-02 | Görev | Boş/yükleniyor/hata/kısmi/tamam/başarısız durumları | K | `AnalysisLayout.tsx`, `AnalysisScreens.test.tsx` |
| 10 | #25 H2-03 | Görev | Figma güvenlik bulguları ekranı | KS | `docs/mockup/ekranlar/09-guvenlik-bulgulari.png` var; görsel içeriği (sınıf gösterimi) bu denetimde incelenmedi |
| 11 | #23 H2-01 | Görev | React + Vite + TypeScript ile uyumlu tasarım | K | `frontend/package.json` (vite 6.4.6, typescript 5.9.3) |
| 12 | #53 H7-02 | Görev | İlerleme/ETA/log API'den erişilebilir | K | `core/progress.py`, `sandbox/eta.py`, `api/presenters.py` |
| 13 | #54 H7-03 | Görev | Canlı ilerleme/ETA tutarlılık kontrolü | K | `docs/integration/h7-03/test-sonuclari.md` |
| 14 | #44 H5-06 | Görev | Demo öncesi servis kontrolleri ve alternatif plan | K | `docs/demo/h5-06/dogrulama.md`; README "ayağa kalkmazsa: ekran görüntüleri" |
| 15 | #76 H6-07 | Görev | İçe aktarmadan statik analiz | K | `core/ast_analysis/__init__.py` (yalnızca `ast.parse`) |
| 16 | #50 H6-06 | Görev | ≤1 düzeltme, önce/sonra izlenebilir | K | `GeneratedTest.original_source_code`, `ck_generated_tests_repair_count_range` |
| 17 | #45 H6-01 | Görev | AST'de beş metot ortak yapıda | K | `operations` sözlüğü; `experiments/ast_accuracy` |
| 18 | #21 H1-05 | Görev | Referans uygunluk kontrolünü göstermek | K | `docs/diagrams/ai-pipeline/ai_pipeline_test_uretimi_akis.svg` |
| 19 | #52 H7-01 | Görev | Kural/LLM/hibrit seçimi arayüzde | K | `StartAnalysisCard.tsx` |
| 20 | #76 H6-07 | Görev | FBV/CBV/APIView/generic/ViewSet AST testleri | K | `test_h6_07_ast_engine.py`, `ast_projects/{django_lab,drf_lab}` |
| 21 | #52 H7-01 | Görev | Yedek (fallback) davranışını arayüzde göstermek | K | `GeneratedTestsLivePage.tsx`, `LiveAnalysis.test.tsx` |
| 22 | #32 H3-06 | Görev | Yöntem karşılaştırma tablosu (TP/FP/FN vb.) | K | `docs/evaluation/h3-06/methodology.md` |
| 23 | #46 H6-02 | Görev | Hatalı/tekrar isteklerde durum tutarlılığı | K | `test_h6_02_celery_state.py`, `test_h6_02_request_validation.py` |
| 24 | #32 H3-06 | Görev | Alt kümede metot temsilini kontrol edip eksikleri belirtmek | K | `methodology.md` "GET 1, POST 0, …" — eksik POST açıkça belirtilmiş |
| 25 | #30 H3-04 | Kabul | Kural tabanlı Pytest üretimi | K | `agent/test_generation/rule_based`; CI `h3-04-rule-based` |
| 26 | #46 H6-02 | Kabul | Sahiplik ve erişim kontrolleri | K | `test_h6_02_ownership.py` |
| 27 | #47 H6-03 | Kabul | Üretim, yürütme tamamlanmış gibi gösterilmez | K | `AnalysisRun.GENERATED` ayrı terminal durum |
| 28 | #32 H3-06 | Kabul | Sınırlılıklar belirtilmiş | K | `docs/evaluation/h3-06/limitations.md` |
| 29 | #50 H6-06 | Kabul | Geçersiz girdi, yetkisiz erişim, model hatası, fallback testleri | K | `test_h6_06_end_to_end.py` (invalid JSON, ikinci kullanıcı, bağlantı hatası, zaman aşımı, fallback) |
| 30 | #57 H7-06 | Kabul | Gerçek AST/doğrulama/yürütme/güvenlik gösterilebilir | K | `docs/integration/h7-06` |
| 31 | #76 H6-07 | Kabul | Beş metot fixture'lardan çıkarılabilir | K | `experiments/ast_accuracy` (işlem F1 1,000) |
| 32 | #52 H7-01 | Kabul | Beş metot ekranlarda destekli | K | `HttpMethodBadge.tsx`, `EndpointsPage.tsx` |
| 33 | #45 H6-01 | Kabul | Geçerli kod üretilir; geçersiz yürütülmez | K | `_map_validation`, `execution_ready` |
| 34 | #22 H1-06 | Kabul | Referans AST'ce doğru kabul edilmiş gösterilmez | K | `ReferenceRequirementsCard.tsx` "Kaynak koddan bağımsız beklenen davranışlar" |
| 35 | #27 H3-01 | Kabul | PyGoat ve fixture kaynakları ayrı | K | `benchmarks/pygoat/` ↔ `benchmarks/drf_fixtures/` (PyGoat çalıştırılmadı: bkz. [mutasyon-ve-pygoat-plani.md](mutasyon-ve-pygoat-plani.md)) |
| 36 | #27 H3-01 | Kabul | Güncelleme/silmede yetkili/yetkisiz senaryolar | K | Envanter: PUT 35, DELETE 36 rol düzeyi senaryo |
| 37 | #47 H6-03 | Kabul | Fallback/doğrulama/düzeltme/hata izlenebilir | K | `generation_metadata`, `validation_errors`, `LlmCall` |
| 38 | #34 H4-02 | Kabul | Kod, otomatik API testleri, örnek istekler | K | `test_auth_api.py`, `docs/api/postman_collection.json` |
| 39 | #53 H7-02 | Kabul | ETA gerçek veriden; yetersiz veride gösterilmez | K | `sandbox/eta.py` (`MIN_SAMPLES` altında `None`) |
| 40 | #34 H4-02 | Kabul | 3 hata → 15 dk kilit, süre sonunda giriş | K | `AXES_*`, `test_auth_lockout.py`, `test_h5_03_lockout_info.py` |

## Sonuç

- 40 maddenin 39'u **K**, 1'i **KS**, 0 **KI**.
- Tüm 968 madde için "doğrudan kanıtlı" oranının %95 Wilson aralığı: **0,871 – 0,996** (39/40).
- Sınır: örneklem madde metnindeki işin **varlığını** doğrular; işin kalitesi ve formdaki nicel hedefler ayrı
  ölçülür (bkz. [oneri-uyum-matrisi.md](oneri-uyum-matrisi.md) §0). Bu sonuç, issue düzeyinde bilinen sınırlılıkları
  ([issue-denetimi.md](issue-denetimi.md)) ortadan kaldırmaz.

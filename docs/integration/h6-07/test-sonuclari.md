# H6-07 — Testler, komutlar ve sonuçlar (Issue #76)

Tarih: 2026-12-02. Ortam: Python 3.13, Django 5.2, PostgreSQL 16, Redis, Celery 5. LLM çağrısı: **0**.

## 1. H6-07 testleri (108)

| Dosya | Test | Kapsam |
|---|---|---|
| `test_h6_07_ast_engine.py` | 54 | sample_app (5 uç, 5 metot, view türleri, router eylemleri, özel izin belirsizliği, kaynak/sahip/yazılabilir alan); DRF (DefaultRouter kökü, ModelViewSet, ReadOnlyModelViewSet + `lookup_field`, GenericViewSet + mixin, `@action`, action düzeyi izin, `as_view({...})`, `get_permissions`, bileşik izin, APIView + `authentication_classes`, 4 generic view, `http_method_names`, ayar varsayılanı, proje içi taban sınıf, `@api_view`, `re_path`, tuple namespace + göreli import); Django FBV/CBV (`require_*`, `login_required`, `permission_required`, `csrf_exempt`, `request.method`, varsayılan GET yok, mixin'ler, iç içe include, uuid); settings (bulgular, gizli değer yok, SECRET_KEY türleri, REST_FRAMEWORK, settings modülü) |
| `test_h6_07_ast_safety.py` | 36 | import/çalıştırma yok (nöbetçi dosya, `sys.modules`, yasaklı primitifler), kaynak değişmezliği, ZIP = dizin, üst klasörlü ZIP, traversal/mutlak/symlink girdileri, bozuk arşiv, kök dışı dizin, dizin symlink'i, dışlanan dizinler, sınırlar (sayı/toplam/dosya), ayarlardan sınır; sözdizimi/kodlama hatası, kök URLconf hatası → `AST_INVALID`, eksik include, dış view, döngüsel include, dinamik route, regex, gölgelenen route, dinamik ayar, belirsiz kök URLconf, boş proje, uç yok, fixture yok; determinizm, sayısal puan yok, sözleşme anahtarları, H3-04 şeması, etiket sızıntısı yok, `null`/`unknown`, desteklenmeyen uçlar, ground truth değişmezliği |
| `test_h6_07_ast_integration.py` | 18 | Görev → gerçek AST → `GENERATED` (5 metot), `ast_results`, 12 `Endpoint` satırı, `GeneratedTest.endpoint` bağı, üretim ≠ yürütme, yeniden teslimde çoğaltma yok, elle özetle birebir 38 test gövdesi, referans/kaynak hash'i, ZIP kaynağı, **API ile ZIP yükleme + eager Celery**, `AST_NOT_AVAILABLE` (arşiv yok / dizin kapalı), `AST_NO_ENDPOINTS`, `AST_INVALID`, `FIXTURE_DATA_MISSING`, `AST_PROJECT_MISMATCH` (servis + görev), açık kontrollü fixture modu |

Fixture'lar: `benchmarks/drf_fixtures/sample_app` (H3-01, değiştirilmedi), `backend/core/tests/ast_projects/drf_lab`
(DRF), `backend/core/tests/ast_projects/django_lab` (Django, bilerek güvensiz ayarlar; gizli değerler sahte).

## 2. Mevcut testlerde değişiklik

* `core/tests/conftest.py`: izinli dizin kökü test için `benchmarks/drf_fixtures`, varsayılan proje `sample_app`
  (önceden var olmayan `samples/shop`) — mevcut H6-01/02/03 görev testleri artık gerçek AST yolundan geçer.
* `test_h6_02_ast_reference.py`: (1) bozuk elle özet testi açıkça `controlled_fixture` modunda çalışır; (2) başarılı
  üretimin girdi kaynağı artık `ast_analysis` olarak doğrulanır (önceki beklenti `manual_fixture_metadata` idi).
  Hiçbir test atlanmadı veya zayıflatılmadı.

## 3. Nihai regresyon (tek kapsamlı koşu)

| Kontrol | Komut | Sonuç |
|---|---|---|
| Backend (tümü) | `cd backend && python -m pytest -q` | **847 passed, 3 skipped** (H6-07 öncesi 739 + 108) |
| H3-04 kural tabanlı paket (şema değişti) | `python -m pytest -q agent/test_generation/rule_based/tests` | 132 passed |
| LLM paketi | `python -m pytest -q agent/test_generation/llm/tests` | 26 passed |
| H6-04 doğrulama paketi | `python -m pytest -q agent/test_generation/validation/tests` | 35 passed |
| Django system check | `python manage.py check` | 0 sorun |
| Migration | `python manage.py makemigrations --check --dry-run` | Değişiklik yok (0006 dahil) |
| OpenAPI | `python manage.py spectacular --validate --fail-on-warn` | Geçerli (API yüzeyi değişmedi) |
| E2E (gerçek Redis + worker + PostgreSQL + Playwright) | `bash e2e/h5-03/run.sh` | **30/30 PASS** (E2E-23-25 gerçek AST ile `GENERATED`) |
| Frontend | — | Çalıştırılmadı: API sözleşmesi ve frontend kodu değişmedi |
| Gerçek entegrasyon provası | `python docs/integration/h6-07/scripts/real_integration.py` | **13/13 PASS**, LLM çağrısı 0 |

## 4. Gerçek entegrasyon kanıtı (`evidence/real_integration_results.json`)

| ID | Sonuç |
|---|---|
| A-00 | PostgreSQL + gerçek Redis + gerçek Celery worker; `GENERATION_INPUT_SOURCE=ast` |
| A-01–A-02 | sample_app ZIP'i API ile yüklendi (`VALID`), üretim isteği `QUEUED` |
| A-03 | Worker ANALYZING'de gerçek AST çalıştırdı: `complete`, 5 uç, 12 işlem; `source_kind=ast_analysis`; `GENERATED` |
| A-04 | `ast_results.context` = proje/çalıştırma kimliği, `ARCHIVE` |
| A-05 | 12 `Endpoint` satırı, beş metot |
| A-06 | 38 test (5 metot), 38 `VALID` (H6-04), 36'sı `Endpoint`'e bağlı (2'si 405 senaryosu) |
| A-07 | `TestExecution` yok — üretildi ≠ çalıştırıldı |
| A-08, A-12 | Rapor ve worker logunda gizli değer/parola yok |
| A-09 | HYBRID + anahtarsız → kural tabanlı fallback; girdi yine gerçek AST |
| A-10 | Test verisi olmayan gerçek proje (H5-06 demo): 3 uç çıkarıldı, üretim `FIXTURE_DATA_MISSING` (uydurma yok) |
| A-11 | `ground_truth.json`, `scenarios.json`, elle özet ve kaynak dosyalar değişmedi (SHA-256) |

Örnek AST çıktısı: `evidence/sample_app_ast_report.json` (çalıştırmaya özgü kimlikler `<project_id>` vb. ile sabitlendi).

## 5. H6-05 gerçek senaryo sayısı (varsayılmadı, raporundan okundu)

`experiments/h6_05_error_analysis/reports/degerlendirme-raporu.md` §1: H3-06 test seti **18** + H5-05 Katman A **20**
+ Katman B **17** = **55 benzersiz senaryo**; 147 senaryo×yöntem çifti (134 PASS / 13 FAIL). H6-02'de planlanan
103 hedefi henüz karşılanmadı (H6-06'ya devredildi).

## 6. Commit / PR

Dal `feature/h6-07-django-drf-ast-analysis`; PR başlığı "H6-07 | Django/DRF AST Analiz Motoru ve AI Servis
Entegrasyonu" (`Closes #76`). PR bağlantısı GitHub'daki PR açıklamasında ve issue #76'da yer alır.

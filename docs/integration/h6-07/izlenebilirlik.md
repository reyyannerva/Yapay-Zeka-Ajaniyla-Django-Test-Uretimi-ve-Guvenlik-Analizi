# H6-07 — İzlenebilirlik (Issue #76)

Test dosyaları `backend/core/tests/` altındadır: **E** = `test_h6_07_ast_engine.py`, **S** = `test_h6_07_ast_safety.py`,
**I** = `test_h6_07_ast_integration.py`. Kanıt: **R** = `evidence/real_integration_results.json` (A-00…A-12).

## Yapılacaklar (T01–T18)

| # | Görev | Uygulama | Doğrulama |
|---|---|---|---|
| T01 | Hafta 1–5 AST çalışmaları ve backend kodu incelendi | README §1 envanter | — |
| T02 | Mevcut kod örnek çıktı mı, gerçek analiz mi? | Gerçek motor yoktu; H6-01 elle özet kullanıyordu (README §1) | I `test_controlled_fixture_mode_is_explicit_and_labelled` |
| T03 | Yeterliyse yalnız eksikler | Yetersizdi → T04 | — |
| T04 | `ast` ile yeniden kullanılabilir analiz servisi | `core/ast_analysis/` (`analyze_files`, `analyze_project`) | E (54 test), S |
| T05 | `urls.py`, `path`, `re_path`, `include` → URL–view | `routes.py` (`walk`, `_route_call`, `_include`) | E `test_include_with_tuple_namespace…`, `test_nested_include…`, `test_re_path_named_group…`, S `test_missing_include_target…`, `test_circular_include…` |
| T06 | FBV, CBV, APIView, generic, ViewSet | `_function_route`, `_class_route`, `_viewset_routes`, `_router` | E FBV/CBV/DRF bölümleri |
| T07 | GET/POST/PUT/PATCH/DELETE; router/action; sınıf metotları | `_ACTION_METHOD`, `_DRF_GENERIC`, `_HTTP_HANDLERS`, `@action` | E `test_sample_app_extracts_all_five_methods…`, `test_drf_lab_covers_five_methods…`, `test_action_decorator…`, `test_generic_views_map_to_framework_methods` (×4) |
| T08 | Kimlik/izin/dekoratör; dinamik → belirsiz | `_drf_policy`, `_perm_term`, `_django_policy` | E `test_get_permissions_override_is_dynamic…`, `test_sample_app_custom_permission…`, `test_action_level_permission_override…`, `test_apiview_handlers_and_authentication_override` |
| T09 | settings.py; gizli değer yok | `settings_scan.py` | E `test_insecure_settings_…`, `test_secret_values_never_appear_in_report`, `test_secret_key_definition_kinds`; R A-08, A-12 |
| T10 | Ortak veri sözleşmesi (uç, metot, view, kimlik, izin, güvenilirlik) | `report.py` (schema 1.0.0, kanıt düzeyleri, sayısal puan yok) | S `test_report_contract_top_level_keys`, `test_report_contains_no_numeric_confidence_score`, `test_report_is_deterministic…` |
| T11 | H6-01/H6-02 uyumu; ground truth AST'den üretilmez | `summary.py`, `generation/ast_input.py`, şema genişletmesi | S `test_sample_app_summary_passes_h3_04_schema…`, `test_ground_truth_and_scenarios_are_not_touched…`; I `test_project_mismatch_*`; R A-11 |
| T12 | Bozuk dosya, çözümlenemeyen import/URL, dinamik route, desteklenmeyen yapı | `Issue`/`unresolved` kayıtları (README §5) | S `test_syntax_error_*`, `test_undecodable_file…`, `test_unresolved_third_party_view…`, `test_dynamic_route_loop…`, `test_unconvertible_regex_route…`, `test_ambiguous_root_urlconf…` |
| T13 | Import/çalıştırma yok; yalnız izinli dosyalar | `source.py` (bellekte ZIP, kök kısıtı, symlink yok, sınırlar) | S `test_target_code_is_never_imported_or_executed`, `test_engine_source_has_no_dynamic_execution_primitives`, `test_zip_traversal_and_symlink…`, `test_directory_outside_allowed_root…`, `test_directory_symlinks…`, `test_limits_*` |
| T14 | Project/AnalysisRun ile ilişkilendirme; yeni tablo yok | `ast_results`, `Endpoint`, `GeneratedTest.endpoint`; yalnız seçenek genişleten migration 0006 | I `test_ast_results_are_persisted…`, `test_endpoint_rows_created…`, `test_generated_tests_are_linked…`, `test_redelivery_does_not_duplicate…`; R A-04…A-06 |
| T15 | Fixture'larda FBV/CBV/APIView/generic/ViewSet testleri | `core/tests/ast_projects/{drf_lab,django_lab}` + `benchmarks/drf_fixtures/sample_app` | E |
| T16 | Beş metot; eksik route, belirsiz izin, bozuk dosya testleri | — | E, S |
| T17 | AST → H6-01 entegrasyon testi | `prepare_ast_input` → `generate_tests` | I `test_task_uses_real_ast_and_reaches_generated…`, `test_ast_generation_equals_manual_baseline_test_bodies`, `test_uploaded_zip_through_api…`; R A-03, A-09 |
| T18 | Kod, testler, örnek JSON, sınırlılıklar, commit/PR | Bu klasör; `evidence/sample_app_ast_report.json`; README §7 | PR bağlantısı `test-sonuclari.md` |

## Kabul kriterleri (AC01–AC11)

| AC | Kriter | Durum | Kanıt |
|---|---|---|---|
| AC01 | Mevcut kod incelendi, ihtiyaç belgelendi | Karşılandı | README §1 |
| AC02 | Kontrollü projede otomatik AST/endpoint analizi | Karşılandı | E sample_app testleri; R A-03 (`status=complete`, 5 uç, 12 işlem) |
| AC03 | FBV, CBV, APIView, generic, ViewSet test edildi | Karşılandı | E (drf_lab, django_lab, sample_app) |
| AC04 | Beş metot fixture'lardan çıkarılıyor | Karşılandı | E `test_sample_app_extracts_all_five_methods…`, `test_drf_lab_covers_five_methods…`; R A-05 |
| AC05 | URL–view ve kimlik/izin bilgisi çıktıda | Karşılandı | E; `evidence/sample_app_ast_report.json` |
| AC06 | Dinamik/çözümlenemeyen yapı kesin sunulmuyor | Karşılandı | `null`/`unknown`/`uncertainties`; S dinamik testleri; E `test_plain_function_view_never_defaults_to_get` |
| AC07 | Import/çalıştırma olmadan analiz | Karşılandı | S `test_target_code_is_never_imported_or_executed` (nöbetçi dosya + `sys.modules`) |
| AC08 | H6-01 ile uyumlu sözleşme | Karşılandı | `parse_endpoint_summary` geçer; I birebir 38 test gövdesi |
| AC09 | Referans/ground truth değişmiyor | Karşılandı | S/I hash testleri; R A-11 |
| AC10 | Temel çıkarım, beş metot ve hata senaryoları otomatik test | Karşılandı | 108 H6-07 testi (E 54, S 36, I 18) |
| AC11 | Kod, örnek çıktı, test sonuçları, commit/PR repoda | Karşılandı | Bu klasör; PR `Closes #76` |

## İlgili isterler

| İster | H6-07 katkısı |
|---|---|
| İST-02 | Yüklenen projenin (ZIP/izinli dizin) güvenli statik analizi (`source.py`) |
| İST-03 | URL/view/metot çıkarımı ve `Endpoint` kayıtları |
| İST-04 | Kimlik doğrulama/yetkilendirme çıkarımı, belirsizlik işaretleri |
| İST-06 | AST çıktısının H6-01 test üretim servisine aktarılması (`ast_input.py`) |
| İST-10 | `settings.py` güvenlik yapılandırması gözlemleri (gizli değer yazılmadan) |
| İST-14 | Analiz sonuçlarının PostgreSQL'de Project/AnalysisRun ile kalıcılığı |
| İST-16 | Hedef kodun import/çalıştırma olmadan, sınırlı ve izole biçimde işlenmesi |

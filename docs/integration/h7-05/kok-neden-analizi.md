# H7-05 Kök Neden Analizi ve Düzeltmeler (Issue #56)

Her madde için: yeniden üretim → doğrulanmış kök neden → düzeltme → regresyon testi. Regresyon testlerinin tamamı
`backend/core/tests/test_h7_05_regressions.py` içindedir ve her biri ilgili kusurun gözlenen davranışını doğrudan
sınar (CI kanıtı: [test-sonuclari.md](test-sonuclari.md)). Düzeltme öncesi davranış H7-03 kanıtında ve JWT için
tolerans 0 testinde yeniden üretilmiştir.

## D01 — Modelsiz uçları olan projede test üretimi düşer (Yüksek)

- **Yeniden üretim:** H7-03 `randevu_api` (yalnızca `@api_view`) ve `ekipman_fixturesiz` → `FAILED / FIXTURE_DATA_MISSING`.
- **Kök neden:** `backend/core/ast_analysis/summary.py::select_fixtures`, uçların modeliyle eşleşen bir kaynak
  fixture'ı bulunamazsa tüm özeti `FIXTURE_DATA_MISSING` ile reddediyordu. Model kümesi boş olan projelerde bu koşul
  hiçbir zaman sağlanamaz.
- **Düzeltme:**
  - `summary.py`: kullanıcı/kaynak fixture'ı yoksa özet reddedilmez; `fixture_files.users/resources` `null` olabilir
    (şema `["string","null"]`).
  - `generation/ast_input.py`: proje referansı yolunda eksik fixture boş kayıt listesi sayılır. Kaynak/kullanıcı
    gerektiren vakalar vaka düzeyinde `MISSING_SCENARIO_DATA` / `MISSING_FIXTURE_USER` ile **gerekçeli** atlanır;
    veri uydurulmaz. Benchmark (H3) yolu eski katı davranışını korur.
  - `planner.py`: `ep.model` `None` olabilir; model yoksa yan etki denetimi (kayıt sayımı) uydurulmaz (`none`).
- **Regresyon:** `test_d01_function_view_project_generates_instead_of_failing`,
  `test_d01_project_without_fixtures_generates_anonymous_and_skips_user_roles`,
  `test_d01_django_view_uses_session_login_for_authenticated_roles`; güncellenen
  `test_h6_06_end_to_end::test_case3_valid_reference_without_fixture_data_generates_only_fixture_free_cases`,
  `test_h6_07_ast_safety::test_django_views_are_supported_and_missing_resources_are_not_faked`.
- **Not (H6 test güncellemesi):** Bu iki H6 testi eski hatalı davranışı (özetin tamamen reddedilmesi) sabitliyordu.
  Yeni davranışta da **sahte veri üretilmediği** doğrulanır; değişikliğin gerekçesi test docstring'lerinde yazılıdır.

## D02 — Proje referansından davranışsal güvenlik bulgusu üretilmez (Yüksek)

- **Kök neden:** `backend/core/generation/engines.py` `is_security_test = bool(p.security_finding)` atıyordu;
  `security_finding` yalnızca H3 ground truth etiketlerinde dolu. Proje referansı yolunda alan hep `False`,
  davranışsal aday seçimi (`is_security_test=True`) boş kalıyordu.
- **Düzeltme:** `access_denial_expected(status, role, resource_exists, has_lookup)` — referansın **beklediği**
  durumdan türetilir: 401/403 her zaman erişim reddi; 404 yalnızca kimlikli `user` rolü ve var olan kaynak için
  (nesne gizleme). Hedef koddan veya gizli etiketten bilgi alınmaz. Kural tabanlı ve LLM yolunda aynı kural.
- **Güvenlik koruması:** Bulgu yalnızca gözlenen erişim (2xx) ile beklenen ret çeliştiğinde ve olay akışı
  güvenilirse üretilir; kurcalanmış akıştan VERIFIED bulgu çıkmaz.
- **Regresyon:** `test_d02_reference_denials_are_security_tests_but_functional_cases_are_not`,
  `test_d02_behavioural_finding_only_for_observed_bypass` (parametrik: API1 / API2 / API5),
  `test_d02_untrusted_event_stream_never_yields_verified_behavioural_finding`.

## D03 — `SECURE_SSL_REDIRECT=True` hedefte tüm testler 301 ile FAIL (Orta)

- **Kök neden:** Sandbox test istemcisi http isteği gönderiyor; hedefin `SecurityMiddleware`'i 301 döndürüyor.
  Ölçülen şey uç davranışı değil, taşıma katmanı yönlendirmesiydi.
- **Düzeltme:** `backend/core/test_execution.py::SANDBOX_HTTPS_CLIENT` — sandbox conftest'ine eklenen
  `_TkHttpsAwareClient(APIClient)`, `secure` verilmemişse hedefin `settings.SECURE_SSL_REDIRECT` değerini kullanır.
  Hedefin ayarları **değiştirilmez**; `check --deploy` gözlemi etkilenmez. Test açıkça `secure=` verirse ona uyulur.
- **Regresyon:** `test_d03_sandbox_client_uses_https_only_when_target_redirects`.

## D04 — Modelsiz APIView ve Django view'ları desteklenmez (Orta)

- **Kök neden:** `summary.py::_unsupported_reason` modeli çözülemeyen uçları ve Django view'larını
  "desteklenmiyor" sayıyordu; planlayıcı da yalnızca DRF view türlerini kabul ediyordu.
- **Düzeltme:**
  - `_unsupported_reason` artık yalnızca çerçevenin ürettiği kök uçları (`FRAMEWORK_GENERATED_ROOT`) dışlar.
  - `contracts.DJANGO_VIEW_TYPES`; planlayıcı Django view'larını **yalnızca AST'den türetilmiş özetlerde**
    (`ast_integration=true`, MVP yolu) kabul eder. Elle yazılmış H3-04 özeti donmuş davranışı korur
    (`EX-13 → UNSUPPORTED_VIEW`), böylece H3-04 baseline'ı yeniden üretilebilir kalır.
  - Django view'larında `force_authenticate` etkisiz olduğundan üretilen test `api_client.force_login(...)` kullanır
    (`TestPlan.session_login`).
- **Regresyon:** `test_d04_modelless_apiview_and_django_cbv_are_supported_in_summary`,
  `agent/.../test_planner.py::test_all_unsupported_examples_produce_expected_diagnostics` (H3-04 korunumu).

## D05 — Dekoratörsüz Django fonksiyon view'ı AST'de kaybolur (Düşük)

- **Kök neden:** `routes.py::_function_route` metot kanıtı (dekoratör, `request.method` dalı) bulamadığında ucu
  `HTTP_METHODS_UNRESOLVED` ile düşürüyordu.
- **Düzeltme:** Metot kanıtı olmayan düz Django view `GET` (`framework_rule`) ile raporlanır ve
  `PLAIN_VIEW_ACCEPTS_ANY_METHOD` belirsizliği eklenir — uç sessizce kaybolmaz, varsayım açıkça görünür.
- **Regresyon:** `test_d05_plain_django_function_view_is_discovered_with_uncertainty`.

## D06 — Fixture kurulum hatası `TEST_CODE`'a atfedilir (Düşük)

- **Kök neden:** `tk_pytest_plugin._origin` kökeni ileti metnindeki proje yolundan kestiriyordu; `loaddata`
  iletisi yol içermez.
- **Düzeltme:** Traceback çerçevesi `django/core/management/commands/loaddata.py` veya `django/core/serializers/`
  içindeyse köken `TARGET_APP` (hedefin fixture verisi).
- **Regresyon:** `test_d06_fixture_loading_failure_is_attributed_to_target_app`.

## D07 — Tüm vakalar atlandığında yanıltıcı `REFERENCE_INVALID` (Düşük)

- **Kök neden:** Boş plan her durumda `REFERENCE_INVALID` ile sonuçlanıyordu.
- **Düzeltme:** `ast_input.empty_plan_reason(entries)`: referans kodları → `REFERENCE_INVALID`; fixture kodları →
  `FIXTURE_DATA_MISSING`; diğerleri (ör. tüm uçlar desteklenmiyor) → yeni `NO_APPLICABLE_CASES`. Arayüzde ilgili
  ipucu (`liveModel.ts`).
- **Regresyon:** `test_d07_empty_plan_reports_the_real_reason` (parametrik).

## D08 — Hibritte UNVERIFIABLE LLM testleri ne yürütülür ne değiştirilir (Orta)

- **Kök neden:** `_apply_hybrid_policy` `execution_ready` bayrağına bakıyordu; yürütme uygunluğu ise DB
  `validation_status=VALID` istiyor. UNVERIFIABLE + `execution_ready=True` aday hibritte tutuluyor, yürütmede eleniyordu.
- **Düzeltme:** Hibrit politika H6-04 sonucuna göre karar verir: yalnızca `VALID`/`REPAIRED` LLM adayı tutulur;
  diğerleri (UNVERIFIABLE/INVALID) kural tabanlı eşdeğerle değiştirilir. Değiştirilen adayın izi kaybolmaz:
  `generation_metadata.hybrid_replaced = {engine, validation_outcome, code_sha256, reason}`.
- **Regresyon:** `test_d08_hybrid_replaces_unverifiable_llm_candidate_and_keeps_history`.

## D09 — `?project=` filtresi uygulanmaz (Düşük)

- **Kök neden:** `AnalysisRunViewSet` ve `ReferenceRequirementViewSet` `get_queryset` içinde filtre yoktu.
- **Düzeltme:** Liste uçlarında `?project=` uygulanır (sahiplik kapsamı korunur); geçersiz değer
  `int_query_param` ile 400 `validation_error`. `GeneratedTestViewSet` aynı yardımcıyı kullanır.
- **Regresyon:** `test_d09_project_and_run_list_filters_are_applied_and_owner_scoped`.

## H7-05 ara ölçümünde (r1) bulunan ve düzeltilen konular

İlk yeniden ölçüm (`d9ec63d`, [evidence/h703-post-r1](evidence/h703-post-r1/)) 80/89 başarı verdi; ancak ayrıntılar
incelendiğinde aşağıdaki sorunlar görüldü. Başarı sayısı yüksek olsa da sahte bulgu kabul edilemez.

### R1-a — Modelsiz nesne ucunda tahmin edilen aktör sahte VERIFIED bulgu üretti (Yüksek)

- **Gözlenen:** `randevu_api` RDV-03-USER ve RDV-04-USER için `AUTHZ_FUNCTION_ACCESS` VERIFIED bulgu (SEC-07: FP=2).
- **Kök neden:** D01/D04 sonrası `/api/randevular/{pk}/` gibi modeli bilinmeyen nesne uçlarında vakalar üretildi.
  Model bilinmediği için kaynağın sahibi fixture'dan belirlenemiyor; "sahip olmayan kullanıcı" olarak seçilen kişi
  aslında sahip olabiliyordu. Beklenen 403'e karşı 200 gözlendi ve bu bir kusur sanıldı.
- **Düzeltme:** `project_reference._unsatisfiable_precondition`: modelsiz nesne ucunda `user`/`owner` vakaları
  `MISSING_SCENARIO_DATA` ("sahiplik bilgisi tahmin edilmedi") ile atlanır. Anonim ve yönetici vakaları kalır.
- **Regresyon:** `test_modelless_object_endpoint_never_guesses_owner_or_non_owner`.
- **Sonuç:** RDV-03…06 senaryoları dondurulmuş beklentiye göre FAILURE kalır (vakalar üretilmez). Bu, sahte
  sonuç üretmekten daha doğru bir durumdur; devir notu A2.

### R1-b — Kullanıcı fixture'ı hiç yokken yanlış atlama nedeni (Düşük, H703-INV-12)

- **Kök neden:** Kaynak/gövde ön koşulu kullanıcı seçiminden önce denetleniyordu; temel eksik (kullanıcı fixture'ı
  yok) bazı vakalarda `MISSING_SCENARIO_DATA` olarak raporlanıyordu.
- **Düzeltme:** Projede kullanıcı kaydı yoksa kimlikli vakalar önce `MISSING_FIXTURE_USER` ile atlanır.
- **Regresyon:** `test_d01_project_without_fixtures_generates_anonymous_and_skips_user_roles` (güncellendi).

### R1-c — Başkasının kaydıyla liste filtresi 200 + boş liste (Düşük, H703-OWN-01)

- **Kök neden:** D09'da filtre uygulanmıştı ama yabancı kimlikle filtre boş liste döndürüyordu. Ayrıntı uçları
  ise 404 döndürüyor; iki davranış tutarsızdı.
- **Düzeltme:** `views.require_owned_filter`: yabancı veya olmayan proje/analiz kimliğiyle filtre 404 döner.
  İki durum ayırt edilemez.
- **Regresyon:** `test_d09_project_and_run_list_filters_are_applied_and_owner_scoped`; E2E MVP-15 ve H6-06
  sahiplik testi 404 bekleyecek biçimde sıkılaştırıldı.

### İlk CI turunda bulunan iki kural çakışması

- **Hafta 6 kuralı:** Yalnızca `MISSING_SCENARIO_DATA` ile boş kalan plan (ör. gövdesiz başarılı POST kuralı)
  `REFERENCE_INVALID` olarak kalır. `test_week06_final_audit` bunu doğruluyor; D07 eşlemesi buna göre düzeltildi.
- **Kaynak varlığı:** Modeli bilinen uçta kaynak fixture'da yoksa 2xx/403 beklentisi atlanır (Hafta 6). Modeli
  bilinmeyen uçta varlık "yok" değil "doğrulanamaz" sayılır; anonim/yönetici vakası referansın beklediği durumla
  üretilir (ör. RDV-07).

## Devir maddesi — JWT refresh rotasyon yarışı

- **Yeniden üretim:** Tolerans 0 iken: R1 ile yenile → R2; R1 tekrar → 401 (oturum düşer).
  `test_jwt_rotated_refresh_without_grace_reproduces_session_loss`.
- **Kök neden:** Rotasyon + kara liste; yanıt istemciye ulaşmadan sayfa yenilenirse istemcide yalnızca R1 kalır.
- **Düzeltme:** `backend/core/auth/refresh.py::GraceTokenRefreshSerializer`. Rotasyon/kara liste **kapatılmadı**.
  Başarılı rotasyonun çifti eski `jti` ile `JWT_REFRESH_REUSE_GRACE_SECONDS` (varsayılan 10 sn) önbellekte tutulur;
  aynı eski token bu sürede gelirse **aynı** çift döner (yeni zincir açılmaz). İmza/süre yine doğrulanır;
  dönecek refresh kara listedeyse (çıkış yapıldı) reddedilir.
- **Regresyon:** `test_jwt_rotated_refresh_replay_within_grace_returns_same_pair_and_logout_is_final`;
  tarayıcı E2E adımı `JWT-RACE` (`e2e/h7-01/run_e2e.cjs`).
- **Sınırlılık:** Önbellek süreç içi (locmem) ise tolerans süreç başınadır; çok süreçli dağıtımda paylaşılan
  önbellek (Redis) gerekir.

## Devir maddesi — Demo fixture `created_at`

- **Kök neden:** `Article.created_at` `auto_now_add` + NOT NULL; `loaddata` `auto_now_add` uygulamaz.
- **Düzeltme:** Demo verisi v2 (`docs/demo/h7-05/`); H5-06 verisi tarihsel kayıt olarak korunur.
- **Doğrulama:** E2E adımı `H702D-10` (gerçek Docker sandbox, `COMPLETED`).

## Devir maddesi — İlerleme/liste senkronu

- **Kök neden:** Başlık ilerlemesi `run.execution.counts`, sonuç sayfası özeti satır listesinden (ayrı sorgu)
  hesaplanıyordu; iki anlık görüntü kısa süre farklı olabiliyordu (ör. başlık 1/3, özet 3/3).
- **Düzeltme:** `PendingResultsPages.tsx` özet sayıları başlıkla aynı anlık görüntüden alır; anlık görüntü yoksa
  listeye düşer.
- **Regresyon:** `LiveAnalysis.test.tsx` — "H7-05: özet sayılar başlıkla aynı anlık görüntüden gelir…".

## Devir maddesi — Sandbox sonuç protokolünün güven sınırı (kısmi)

- **Durum:** Mimari çözüm (süreç dışı gözlemci) bu haftanın kapsamı dışında → takip: **#114** (Orta, Hafta 9 / H9-05).
- **Bu haftaki sıkılaştırma:** `protocol.check_exit_result_consistency` — pytest çıkış kodu ile bildirilen sonuçlar
  çelişirse (`exit 0` + başarısız sonuç; `exit 1` + başarısız sonuç/collect hatası yok) `EXIT_RESULT_MISMATCH`
  ile akış güvenilmez sayılır. Süreç içi kurcalamanın en basit biçimi (her şeyi PASS bildirip pytest'in gerçek
  çıkış kodunu değiştirmemek) böylece yakalanır.
- **Regresyon:** `test_trust_exit_code_must_match_reported_results` (parametrik).

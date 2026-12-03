# H7-02 İzlenebilirlik (Issue #53)

Durum değerleri:
- **KARŞILANDI**: kod ve test var; kanıt bu ortamda gerçekten üretildi.
- **KISMEN**: kod ve test var, ama kanıtın bir kısmı yalnızca mock runner ile üretildi.
- **ENGELLİ**: gerçek Docker gerekiyor; ortamda daemon yok. Kod hazır ama gerçek kanıt yok.

Test kısaltmaları:
- `X` = `backend/core/tests/test_h7_02_execution.py`, `A` = `…_api.py`, `W` = `…_workspace_runner.py`, `C` = `…_sandbox_config.py`, `P` = `…_protocol.py`, `G` = `…_plugin.py`, `S` = `…_security.py`, `D` = `…_real_docker.py`.
- E2E adımları: `H702-0x` = `e2e/h7-02`, `MVP-xx` = `e2e/h7-01`.

## 1. Docker sandbox ve güvenli test yürütme

| # | Madde | Uygulama | Test / kanıt | Durum |
|---|---|---|---|---|
| T01 | Mevcut altyapıyı incele, yeniden kullan | H6-03 `TestExecution`/`SecurityFinding` modelleri genişletildi (migration 0007). Repoda çalışan bir runner yoktu, yenisi yazıldı | `X`, migration | KARŞILANDI |
| T02 | Doğrulanmış testleri runner'a aktar | `test_execution.eligible_tests` (VALID + `execution_ready`) ve `sandbox/workspace.build_workspace` | `X::test_prepare_*`, `W::test_directory_workspace_layout_and_nodeids` | KARŞILANDI |
| T03 | Backend/worker içinde import veya çalıştırma yok | Worker yalnızca dosya kopyalar ve `docker run` çağırır. Proje kodu yalnızca container içinde import edilir | `W`, `C::test_argv_*` | KARŞILANDI (yapılandırma); gerçek koşu ENGELLİ |
| T04 | Bağımlılık hazırlığı, collection ve yürütme izole ortamda | Image bağımlılıkları sabit (`sandbox/requirements.txt`). Projeye özgü ek paketler kurulmaz (ağ kapalı), bu durumda collection hatası açıkça raporlanır | `G::test_collection_error_*`, `X::test_total_collection_failure_*` | KISMEN / gerçek ENGELLİ |
| T05 | CPU, RAM, PID, süre, ağ ve dosya sistemi kısıtları | `config.docker_run_argv` sabit argv kullanır; `HARD_CAPS` aşılamaz | `C::test_argv_applies_every_isolation_constraint`, `C::test_limits_*`, `D` | KISMEN (argv doğrulandı) / gerçek ENGELLİ |
| T06 | Ayrıcalıksız kullanıcı; yetki, socket, env ve anahtar erişimi yok | uid 10001, `--cap-drop ALL`, no-new-privileges, socket mount yok, env allowlist | `C::test_environment_is_a_fixed_allowlist_*`, `C::test_argv_contains_no_dangerous_option`, `D` | KISMEN / gerçek ENGELLİ |
| T07 | Çalışma başına çalışma alanı; her sonuçta temizlik | `tk-run-<id>-*` dizini `finally` içinde silinir; container her durumda `rm -f` edilir; `sandbox_cleanup` komutu var; global prune yok | `W::test_resource_limits_*`, `W::test_remove_workspace_only_deletes_sandbox_dirs`, `W::test_runner_removes_container_even_if_callback_raises` | KISMEN (container silme mock) |
| T08 | 5 HTTP metodu fixture üzerinde yürütülür | Üretim 5 metodu kapsıyor (MVP-09/10). Yürütme sandbox gerektirir | — | ENGELLİ |
| T09 | Kimlik doğrulama, yetkilendirme, durum kodu ve girdi senaryolarının gerçek sonuçları | `behavioural_candidates` güvenlik testlerinin FAIL çıktısını ayrıştırır | `X::test_behavioural_security_finding_from_real_failure_shape` (mock) | ENGELLİ |
| T10 | PASS/FAIL/ERROR/TIMEOUT/SKIPPED; FAIL ile teknik hata ayrımı | `tk_pytest_plugin.classify`: AssertionError → FAIL, diğer istisnalar → ERROR, xfail → SKIPPED, xpass(strict) → FAIL | `G::test_real_pytest_outcomes_are_classified` (gerçek pytest; güvenilir sentetik testler, host üzerinde) | KARŞILANDI (sınıflandırma) |
| T11 | Collection, bağımlılık, başlatma ve kaynak hatalarının yönetimi | `EXECUTION_FAILURE_MESSAGES` ve `WorkspaceError`; OOM/timeout/protokol ayrı kodlarla | `X::test_total_*`, `X::test_protocol_*`, `X::test_sandbox_unavailable_*`, `W::test_missing_manage_py_*` | KARŞILANDI (mock) |

## 2. Asenkron yürütme, canlı ilerleme ve ETA

| # | Madde | Uygulama | Test / kanıt | Durum |
|---|---|---|---|---|
| T12 | Celery + Redis | `run_test_execution` (`acks_late`) ve `maybe_start_execution` | `A::test_generation_auto_chains_*`; H702-01 (gerçek Celery, sandbox kapalı) | KISMEN (yürütme görevi mock runner ile) |
| T13 | EXECUTING / COMPLETED / FAILED | GENERATED→EXECUTING→SCANNING→COMPLETED; FAILED yalnızca teknik hata | `X::test_full_mock_execution_*` | KARŞILANDI (mock) |
| T14 | Test bazında olaylar (kimlik, zamanlar, süre, sonuç) | pytest hook'ları; stdout protokolü (nonce); canlı `_Recorder` | `G`, `P` | KARŞILANDI |
| T15 | Bekliyor/çalışıyor/…/atlandı takibi | PENDING→RUNNING→terminal | `X::test_full_mock_execution_*` | KARŞILANDI (mock) |
| T16 | Toplanan/tamamlanan/dağılım ile ilerleme | `presenters.execution_summary` (counts, percent) | `A::test_detail_exposes_*` | KARŞILANDI |
| T17 | Gerçek sürelerden ETA; belirsizse null | `sandbox/eta.py`: 3'ten az örnekte null | `X::test_eta_uses_real_durations_*` | KARŞILANDI |
| T18 | Collection hatası, timeout ve erken sonlanmada yanıltıcı ilerleme yok | ETA yalnızca EXECUTING+RUNNING iken hesaplanır; açık satırlar NOT_RUN veya TIMEOUT olarak kapanır | `X::test_total_timeout_*`, `X::test_stale_*` | KARŞILANDI |
| T19 | DRF API | `execute/`, `executions/`, `findings/` ve detail alanları | `A`; H702-02..07 | KARŞILANDI |
| T20 | H7-01 ile ortak sözleşme | Frontend tipleri, `useRunExecutions`/`useRunFindings`, polling | `LiveAnalysis.test.tsx` (H7-02 bloğu, 6 test); H702-05/06; MVP-11 | KARŞILANDI |

## 3. Bağımsız güvenlik analizi

| # | Madde | Uygulama | Test / kanıt | Durum |
|---|---|---|---|---|
| T21 | Bandit: tür, dosya, satır, önem, güven, kanıt | `run_bandit`: güvenilir yapılandırma, proje `.bandit`/`setup.cfg` yok sayılır, literaller maskelenir | `S::test_bandit_*` (gerçek Bandit 1.8.6); H702-02/03 | KARŞILANDI |
| T22 | `check --deploy` izole ortamda; çalışmayan durum ayrı raporlanır | `runner.run_command` ve `parse_check_deploy`; araç durumu `tools.check_deploy` | `X::test_check_deploy_*` (mock), `S::test_parse_check_deploy_*` | KISMEN / gerçek ENGELLİ |
| T23 | Django checklist (DEBUG, SECRET_KEY, ALLOWED_HOSTS, HTTPS, cookie, CSRF) | `checklist_candidates` (H6-07 settings gözlemleri); değerler yazılmaz | `S::test_checklist_*`; H702-03 (gerçek demo: DEBUG, SECRET_KEY `***`) | KARŞILANDI |
| T24 | LLM/üretimden bağımsız | Tarama `finally` içinde, üretimden önce çalışır | `S::test_static_scan_with_failed_ast_*`, `A::test_generation_end_to_end_*` | KARŞILANDI |
| T25 | AST destekleyici kanıt; tek başına kesin değil | AST adayları en fazla POSSIBLE olur | `S::test_ast_access_candidates_*` | KARŞILANDI |
| T26 | Statik ve davranışsal kanıt ilişkilendirmesi | Fingerprint anahtarı (endpoint/ayar) ortak: kanıtlar ve kaynaklar birleşir | `S::test_persist_deduplicates_*`, `X::test_check_deploy_output_*` | KISMEN (davranışsal taraf mock) |
| T27 | OWASP; eşleşme yoksa zorla atanmaz | `OWASP_MAP` (API Top 10 2023); B602 ve bilinmeyen kurallar → null | `S::test_owasp_mapping_*`; H702-03 | KARŞILANDI |
| T28 | Araçlar arası tekilleştirme | Aynı anahtarlı bulgular birleşir (checklist + check --deploy) | `S::test_persist_deduplicates_*` | KISMEN: Bandit B105 ile SECRET_KEY_HARDCODED aynı satırda ayrı kalıyor (devir-notlari §3) |

## 4. Sınıflandırma ve düzeltme önerileri

| # | Madde | Uygulama | Test / kanıt | Durum |
|---|---|---|---|---|
| T29 | VERIFIED/POSSIBLE/UNCERTAIN kuralları | [guvenlik-kurallari.md §2](guvenlik-kurallari.md) | `S`, `X` | KARŞILANDI |
| T30 | VERIFIED = güvenilir kanıt | Yalnızca `check --deploy` veya davranışsal FAIL | `X::test_check_deploy_output_becomes_verified_findings` | KARŞILANDI (kural); gerçek VERIFIED üretimi ENGELLİ |
| T31 | POSSIBLE | Statik gösterge (checklist, AST, Bandit güven HIGH/MEDIUM) | `S::test_checklist_*` | KARŞILANDI |
| T32 | UNCERTAIN | Çalışma ortamına bağlı ayarlar, düşük güven | `S::test_checklist_*` (DEBUG_RUNTIME_DEPENDENT) | KARŞILANDI |
| T33 | Önem ve doğrulanma ayrı | `severity`, `confidence` ve `classification` ayrı alanlar | `S`, `A::test_findings_list_*` | KARŞILANDI |
| T34 | Araç, tür, dosya/satır/endpoint, önem, durum, OWASP, kanıt | `SecurityFinding` alanları ve `details.evidence`/`sources` | `A::test_findings_list_*` | KARŞILANDI |
| T35 | Bulguya özel Django/DRF önerileri | `RECOMMENDATIONS` kataloğu | `S::test_recommendation_catalogue_*`; H702-06 ekranı | KARŞILANDI |
| T36 | Öneriler bilgi amaçlı; proje ve referans değişmez | Yalnızca kopya üzerinde çalışılır; özgün arşiv SHA ile korunur | `W::test_archive_unsafe_entries_*_original_upload_unchanged`; H6-06 E-15, H6-07 A-11 | KARŞILANDI |

## 5. Veritabanı, API ve MVP

| # | Madde | Uygulama | Test / kanıt | Durum |
|---|---|---|---|---|
| T37 | Sonuçlar Project/AnalysisRun ile ilişkili | `TestExecution(attempt_number)` ve `SecurityFinding(fingerprint)` | `X`, `A`; H702-01 DB sondası | KARŞILANDI |
| T38 | Üretim, doğrulama, yürütme ve güvenlik ayrı; sahte PASS/FAIL yok | `execution.state=UNAVAILABLE`; satır oluşmaz | H702-02/04/05; MVP-11 | KARŞILANDI |
| T39 | Test FAIL ≠ çalışma FAILED; kanıt korunur | FAIL satırı ve davranışsal bulgu; çalışma COMPLETED | `X::test_full_mock_execution_*` | KARŞILANDI (mock) |
| T40 | Rapor altyapısına yapılandırılmış veri | API ve `details` JSON (PDF/JSON raporu H7-03+ kapsamında) | `A` | KARŞILANDI |
| T41 | JWT, sahiplik, gizli bilgi | Başka kullanıcıya 404, anonime 401; redaksiyon ve literal maskeleme | `A::test_other_users_*`, `S::test_secret_like_*`; H702-07 | KARŞILANDI |
| T42 | Örnek API yanıtları | [evidence/api-ornekleri.json](evidence/api-ornekleri.json) (gerçek, sandbox kapalı); yürütme satırı şekli OpenAPI'de | H702 | KISMEN (gerçek yürütme yanıtı yok) |
| T43 | Fixture üzerinde gerçek pytest, Bandit, check, ilerleme, sınıflandırma | Bandit ve checklist gerçek; yürütme mock | — | ENGELLİ |
| T44 | Kısıt, timeout, collection, teknik hata ve analiz hatası testleri | 117 backend testi (+1 gerçek Docker, atlandı) | [test-sonuclari.md](test-sonuclari.md) | KARŞILANDI (mock) / gerçek ENGELLİ |
| T45 | Ek sorunları belgele; H7-05'e devret | [devir-notlari.md](devir-notlari.md) | — | KARŞILANDI |
| T46 | Yapılandırmalar, servisler, testler, kanıtlar ve sınırlılıklar repoda | `sandbox/`, `backend/core/sandbox/`, docs | PR | KISMEN (gerçek yürütme kanıtı yok) |

## Kabul kriterleri

| AC | Kriter (kısaltılmış) | Durum | Not |
|---|---|---|---|
| AC01 | Pytest izole Docker'da çalışır, backend'de çalışmaz | ENGELLİ | Kod hazır; Docker daemon yok |
| AC02 | CPU, RAM, PID, süre, ağ ve yetki kısıtları izolasyon testleriyle doğrulanmış | ENGELLİ | argv düzeyinde doğrulandı (`C`); `D` probları hazır ama atlandı |
| AC03 | Hassas veri ve yetkisiz kaynağa erişim yok | ENGELLİ | env allowlist, socket yok (`C`); gerçek prob atlandı |
| AC04 | Collection ve yürütme izole; kaynaklar temizlenir | KISMEN | Çalışma alanı temizliği gerçek; container silme mock |
| AC05 | 5 metot fixture testleri yürütülür | ENGELLİ | |
| AC06 | PASS/FAIL/ERROR/TIMEOUT/SKIPPED doğru ve kayıtla ilişkili | KISMEN | Sınıflandırma gerçek pytest ile; DB ilişkisi mock |
| AC07 | Celery + Redis asenkron; durumlar doğru | KISMEN | Zincir gerçek Celery; yürütme görevi mock runner |
| AC08 | Test bazında durum, sayım, ilerleme ve ETA API'de | KISMEN | API gerçek; veriler mock yürütmeden |
| AC09 | ETA gerçek sürelerden; belirsizse gösterilmez | KARŞILANDI | |
| AC10 | Bandit ve `check --deploy` | KISMEN | Bandit gerçek; `check --deploy` ENGELLİ |
| AC11 | Django checklist | KARŞILANDI | |
| AC12 | Statik analiz üretimden bağımsız | KARŞILANDI | |
| AC13 | OWASP eşleştirmesi; önem ve doğrulanma ayrı | KARŞILANDI | |
| AC14 | Kanıta dayalı VERIFIED/POSSIBLE/UNCERTAIN | KARŞILANDI | Gerçek VERIFIED üretimi sandbox gerektirir |
| AC15 | Öneriler var; proje ve ground truth değişmez | KARŞILANDI | |
| AC16 | DB'de saklanır; sahiplikle API'de | KARŞILANDI | |
| AC17 | H7-01 sözleşmesi ve örnekler | KARŞILANDI | |
| AC18 | Desteklenmeyen veya tamamlanamayan durumlar açıkça belirtilir | KARŞILANDI | UNAVAILABLE, TOOL_ERROR, NOT_AVAILABLE |
| AC19 | Fixture üzerinde gerçek yürütme ve güvenlik akışının kanıtı | ENGELLİ | Statik güvenlik akışı gerçek E2E ile kanıtlandı |
| AC20 | Yapılandırmalar, kod, testler, örnekler ve PR repoda | KISMEN | Gerçek yürütme örneği yok |

## İlgili isterler (bu issue'daki karşılıkları)

| İST | H7-02 karşılığı | Durum |
|---|---|---|
| İST-06 | Yalnızca statik doğrulamadan geçen testler yürütmeye aktarılır (`eligible_tests`) | KARŞILANDI |
| İST-07 | İzole yürütme ve test bazında sonuçlar | KISMEN / gerçek ENGELLİ |
| İST-08 | Güvenlik bulguları: sınıflandırma, önem, kanıt, öneri (ekran H702-06) | KARŞILANDI |
| İST-09 | Asenkron durum, ilerleme, ETA | KISMEN (mock yürütme) |
| İST-10 | Gizli değer sızıntısı yok: env aktarılmaz, literaller maskelenir, redaksiyon, host yolu yok | KARŞILANDI |
| İST-12 | Celery: yeniden teslim, bayat çalışma, kuyruk hatası, yetim kaynaklar | KARŞILANDI (mock) |
| İST-13 | Ekranlar gerçek API verisiyle; sahte sonuç yok | KARŞILANDI |
| İST-16 | Sandbox güvenliği ve kaynak sınırları | KISMEN / gerçek ENGELLİ |

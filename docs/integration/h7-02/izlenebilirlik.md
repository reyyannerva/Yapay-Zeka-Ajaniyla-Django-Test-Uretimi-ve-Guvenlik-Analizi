# H7-02 İzlenebilirlik (Issue #53)

Issue #53'te 46 madde (T01–T46) ve 20 kabul kriteri (AC01–AC20) var. Sayılar issue metninden doğrudan sayıldı:
1. bölüm 11, 2. bölüm 9, 3. bölüm 8, 4. bölüm 8, 5. bölüm 10 madde.

Gerçek altyapı kanıtı: GitHub Actions `mvp-integration` iş akışı, run **47130332432** (https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47130332432), commit
`77ed63e77d96558776f16efe51d4eed88e047d7b`. Ortam: Ubuntu 24.04, Docker 28, cgroup v2, PostgreSQL 16, Redis, Celery, Chromium.

Durum değerleri:
- **GERÇEK**: gerçek altyapıda (gerçek Docker + PostgreSQL + Redis + Celery + Chromium) doğrulandı.
- **KONTROLLÜ**: kontrollü otomatik testlerle doğrulandı. Gerçek kod çalışır; Docker çıktısı mock yürütücüden gelir veya statik bir kuraldır.
- **KISMEN**: bir bölümü doğrulandı; eksik kısım not sütununda yazılı.
- **ENGELLİ / TAMAMLANMADI**: yok.

Kısaltmalar:
- Testler: `D` = `backend/core/tests/test_h7_02_real_docker.py` (gerçek Docker, CI'da zorunlu), `X` = `…_execution.py`, `A` = `…_api.py`, `W` = `…_workspace_runner.py`, `C` = `…_sandbox_config.py`, `P` = `…_protocol.py`, `G` = `…_plugin.py`, `S` = `…_security.py`.
- E2E: `H702D-xx` = `e2e/h7-02/run_e2e_sandbox.cjs` (gerçek Docker), `H702-xx` = `e2e/h7-02/run_e2e.cjs` (sandbox kapalı).
- Kanıtlar: [evidence/gercek-docker/](evidence/gercek-docker/).

## 1. Docker sandbox ve güvenli test yürütme

| # | Madde | Uygulama | Kanıt | Durum |
|---|---|---|---|---|
| T01 | Mevcut altyapıyı incele, yeniden kullan | H6-03 modelleri genişletildi; runner yeni | `X`, migration 0007 | GERÇEK |
| T02 | Doğrulanmış testleri runner'a aktar | `eligible_tests` (VALID + `execution_ready`), `build_workspace` | H702D-01/06/06B: üretilen 15 + 12 + 38 testin tümü yürütmeye aktarıldı | GERÇEK |
| T03 | Backend/worker içinde import/çalıştırma yok | Worker yalnızca dosya kopyalar ve sabit argv ile `docker run` çağırır; Bandit yalnızca AST okur | `D::test_full_execution_path_*` (proje kodu container'da), `S::test_bandit_never_imports_or_executes_target_code` | GERÇEK |
| T04 | Bağımlılık hazırlığı, collection, yürütme izole | Sabit image bağımlılıkları; ağ kapalı; collection container'da | `D::test_real_result_categories_*` (toplama hatası), H702D-06/06B | GERÇEK (sabit bağımlılık kümesi; devir §3.4) |
| T05 | CPU, RAM, PID, süre, ağ, dosya sistemi | Sabit argv + `HARD_CAPS` | `D::test_real_sandbox_isolation_*` (cgroup `cpu.max`, `memory.max`, `pids.max`, ağ yok, salt okunur kök), `D::test_memory_limit_*` (gerçek OOM), `D::test_total_timeout_*` | GERÇEK |
| T06 | Ayrıcalıksız kullanıcı; yetki, socket, env, anahtar | uid 10001, cap-drop ALL, no-new-privileges, seccomp filtre modu, socket yok, env allowlist | `D::…isolation…` (CapEff/CapBnd=0, NoNewPrivs=1, Seccomp=2, env allowlist + host kanaryası yok, bind yalnızca `/sandbox/work` ro) | GERÇEK |
| T07 | Çalışma başına alan; her sonuçta temizlik | `tk-run-*` `finally` ile silinir, container `rm -f` | `D` (her testte yetim container yok), H702D-09, CI "Yetim sandbox container'ı yok" adımı | GERÇEK |
| T08 | 5 HTTP metodu fixture üzerinde yürütülür | — | H702D-06B: GET 10, POST 9, PUT 8, PATCH 4, DELETE 7 test hedefe ulaştı (sample_app); kutuphane_api'de 5 metot 12/12 PASS | GERÇEK |
| T09 | Kimlik doğrulama, yetkilendirme, durum kodu, girdi doğrulama sonuçları | Gerçek pytest; davranışsal bulgu | H702D-06B: 36 PASS + 2 gerçek FAIL (BOLA, beklenen 403, gözlenen 2xx) → VERIFIED API1:2023 | GERÇEK |
| T10 | PASS/FAIL/ERROR/TIMEOUT/SKIPPED; FAIL ↔ teknik hata | `tk_pytest_plugin.classify` | `D::test_real_result_categories_*`: PASS, FAIL, ERROR (call/setup/teardown), TIMEOUT, SKIPPED gerçek container'da | GERÇEK |
| T11 | Collection, bağımlılık, başlatma, kaynak hataları | Ayrı hata kodları; OOM cgroup v2 düzeltmesi | `D` (toplama hatası, OOM 137, toplam süre), H702D-03 (hedef fixture hatası → ERROR/FIXTURE/TARGET_APP), `X::test_sandbox_unavailable_*` | GERÇEK |

## 2. Asenkron yürütme, canlı ilerleme ve ETA

| # | Madde | Uygulama | Kanıt | Durum |
|---|---|---|---|---|
| T12 | Celery + Redis | `run_test_execution` (`acks_late`), `maybe_start_execution` | H702D-01/06/06B: gerçek worker, gerçek Redis broker | GERÇEK |
| T13 | EXECUTING / COMPLETED / FAILED | GENERATED→EXECUTING→SCANNING→COMPLETED; FAILED yalnızca teknik hata | H702D-01 gözlenen sıra `ANALYZING, EXECUTING, SCANNING, COMPLETED`; `X` (FAILED yolları) | GERÇEK |
| T14 | Test bazında olaylar | pytest hook'ları + doğrulanan protokol | `D`, H702D-03 (başlangıç/bitiş/süre PostgreSQL'de) | GERÇEK |
| T15 | Bekliyor/çalışıyor/… takibi | PENDING→RUNNING→uç durum | `evidence/gercek-docker/canli-ilerleme-anlik-goruntuleri.json`, `real-docker/live_progress.json` | GERÇEK |
| T16 | Toplanan/tamamlanan/dağılım ile ilerleme | `execution_summary` (`collected`, `counts`, `percent`) | Aynı anlık görüntüler | GERÇEK |
| T17 | Gerçek sürelerden ETA; belirsizse null | `sandbox/eta.py` (en az 3 örnek) | `D::test_full_execution_path_*`: tamamlanan < 3 iken null, sonra 4→1 sn; H702D-02 | GERÇEK |
| T18 | Collection/timeout/erken sonlanmada yanıltıcı ilerleme yok | ETA yalnızca EXECUTING+RUNNING; açık satırlar NOT_RUN/TIMEOUT/ERROR | `D` (zaman aşımı/OOM), `X::test_exit_137_*`, `X::test_total_timeout_*` | GERÇEK + KONTROLLÜ |
| T19 | DRF API | `execute/`, `executions/`, `findings/`, detay alanları | H702D-01..08, `api-ornekleri-gercek-docker.json` | GERÇEK |
| T20 | H7-01 ile ortak sözleşme | Frontend tipleri, polling (SCANNING aktif durum) | H702D-05/06B ekranları; `LiveAnalysis.test.tsx` | GERÇEK |

## 3. Bağımsız güvenlik analizi

| # | Madde | Uygulama | Kanıt | Durum |
|---|---|---|---|---|
| T21 | Bandit | Güvenilir yapılandırma, literal maskeleme | H702D-04 (Bandit 1.8.6, 11 dosya), `S` | GERÇEK |
| T22 | `check --deploy` izole; çalışmayan durum ayrı | Sandbox içinde `manage.py check --deploy`; TOOL_ERROR ayrı | `D::test_real_check_deploy_inside_sandbox` (ağsız), H702D-04/06/06B (`check_deploy: OK`) | GERÇEK |
| T23 | Django checklist | `checklist_candidates`; değerler yazılmaz | H702D-04, ekran 05 (`SECRET_KEY = ***`) | GERÇEK |
| T24 | Üretimden bağımsız | Tarama üretimden önce `finally` içinde | `S::test_static_scan_with_failed_ast_*`, `A::test_generation_end_to_end_*` | KONTROLLÜ |
| T25 | AST destekleyici; tek başına kesin değil | AST adayı en fazla POSSIBLE | `S::test_ast_access_candidates_*` | KONTROLLÜ |
| T26 | Statik ↔ davranışsal ilişkilendirme | Ortak fingerprint; davranışsal bulgu `test_execution` bağlantılı | H702D-04 (checklist + check --deploy birleşik VERIFIED), H702D-06B (AUTH_TEST ↔ FAIL satırı) | GERÇEK |
| T27 | OWASP; eşleşmeyen zorla atanmaz | OWASP API Security Top 10 2023 (proje taksonomisi) | H702D-06B (BOLA → API1:2023, referansla aynı), `S::test_owasp_mapping_*` | GERÇEK |
| T28 | Araçlar arası tekilleştirme | Ortak anahtarlar (guvenlik-kurallari §2) | H702D-04 (B105+SECRET_KEY tek kayıt, W003+MIDDLEWARE tek kayıt, mükerrer fingerprint 0), `S` | GERÇEK |

## 4. Sınıflandırma ve düzeltme önerileri

| # | Madde | Kanıt | Durum |
|---|---|---|---|
| T29 | VERIFIED/POSSIBLE/UNCERTAIN kuralları | [guvenlik-kurallari.md §2](guvenlik-kurallari.md); H702D-04 dağılımı (VERIFIED 7, POSSIBLE 3) | GERÇEK |
| T30 | VERIFIED = güvenilir kanıt | H702D-04: VERIFIED yalnızca CHECK_DEPLOY/AUTH_TEST kaynaklı; H702D-06B davranışsal | GERÇEK |
| T31 | POSSIBLE | H702D-04 (SECRET_KEY, DRF AllowAny) | GERÇEK |
| T32 | UNCERTAIN | `S::test_checklist_*` (DEBUG_RUNTIME_DEPENDENT) | KONTROLLÜ |
| T33 | Önem ve doğrulanma ayrı | Ekran 05 (VERIFIED + Düşük önem); W009 ayrı bulgu | GERÇEK |
| T34 | Araç, tür, dosya/satır/endpoint, önem, durum, OWASP, kanıt | `api-ornekleri-gercek-docker.json` | GERÇEK |
| T35 | Bulguya özel öneriler | Ekran 05/07; `S::test_recommendation_catalogue_*` | GERÇEK |
| T36 | Proje ve referans değişmez | Yalnızca kopya üzerinde çalışılır; demo fixture kusuru bile düzeltilmedi (devir §3.1) | GERÇEK |

## 5. Veritabanı, API ve MVP

| # | Madde | Kanıt | Durum |
|---|---|---|---|
| T37 | Sonuçlar Project/AnalysisRun ile ilişkili | `sandbox_probe.py` (PostgreSQL): başka çalışmaya bağlı bulgu 0, kod SHA'sı korunmuş | GERÇEK |
| T38 | Aşamalar ayrı; sahte PASS/FAIL yok | Demo: 15/15 ERROR (hedef fixture kusuru), PASS/FAIL uydurulmadı; sandbox kapalı E2E 8/8 | GERÇEK |
| T39 | Test FAIL ≠ çalışma FAILED | H702D-06B: 2 FAIL ile çalışma COMPLETED, kanıt korunur | GERÇEK |
| T40 | Rapor altyapısına yapılandırılmış veri | API + `details` JSON | GERÇEK |
| T41 | JWT, sahiplik, gizli bilgi | H702D-08 (B 404, anonim 401), `D` (ikinci kullanıcı 404), kanarya env yok, kanıt sır taraması | GERÇEK |
| T42 | Örnek API yanıtları | `evidence/gercek-docker/api-ornekleri-gercek-docker.json` | GERÇEK |
| T43 | Fixture üzerinde gerçek pytest, Bandit, check, ilerleme, sınıflandırma | H702D-01..09, `D` | GERÇEK |
| T44 | Kısıt, timeout, collection, teknik hata, analiz hatası testleri | `D` (6 gerçek), `X`, `S`, `P` | GERÇEK + KONTROLLÜ |
| T45 | Ek sorunlar; H7-05'e devir | [devir-notlari.md](devir-notlari.md) | GERÇEK |
| T46 | Yapılandırmalar, servisler, testler, kanıtlar repoda | `sandbox/`, `backend/core/sandbox/`, `.github/workflows/mvp-integration.yml`, `evidence/gercek-docker/` | GERÇEK |

## Kabul kriterleri

| AC | Kriter (kısaltılmış) | Durum | Kanıt |
|---|---|---|---|
| AC01 | Pytest izole Docker'da çalışır, backend'de çalışmaz | GERÇEK | `D::test_full_execution_path_*`, H702D-01/06/06B |
| AC02 | CPU, RAM, PID, süre, ağ ve yetki kısıtları izolasyon testleriyle doğrulanmış | GERÇEK | `D::…isolation…`, `…oom`, `…total_timeout` |
| AC03 | Hassas veri ve yetkisiz kaynağa erişim yok | GERÇEK | env allowlist + host kanaryası, socket yok, tek ro bind, ağ yok |
| AC04 | Collection ve yürütme izole; kaynaklar temizlenir | GERÇEK | H702D-09, `D`, CI temizlik adımı |
| AC05 | 5 metot fixture testleri yürütülür | GERÇEK | H702D-06B, H702D-06 |
| AC06 | PASS/FAIL/ERROR/TIMEOUT/SKIPPED doğru ve kayıtla ilişkili | GERÇEK | `D::test_real_result_categories_*`; PostgreSQL ilişkisi H702D-03/06B (PASS, FAIL, ERROR); TIMEOUT ve SKIPPED'in DB'ye yazılması `X` ile KONTROLLÜ |
| AC07 | Celery + Redis asenkron; durumlar doğru | GERÇEK | H702D-01 (durum sırası), H702D-07 (yeniden teslim idempotent) |
| AC08 | Test bazında durum, sayım, ilerleme ve ETA yürütme sırasında API'de | GERÇEK | Zaman damgalı anlık görüntüler |
| AC09 | ETA gerçek sürelerden; belirsizse gösterilmez | GERÇEK | `live_progress.json` (ilk 3 sonuçta null) |
| AC10 | Bandit ve `check --deploy` | GERÇEK | H702D-04, `D::test_real_check_deploy_*` |
| AC11 | Django checklist | GERÇEK | H702D-04 |
| AC12 | Statik analiz üretimden bağımsız | KONTROLLÜ | `S::test_static_scan_with_failed_ast_*`; gerçek akışta tarama üretimden önce çalışır |
| AC13 | OWASP; önem ve doğrulanma ayrı | GERÇEK | H702D-06B (API1:2023), ekran 05 |
| AC14 | Kanıta dayalı VERIFIED/POSSIBLE/UNCERTAIN | GERÇEK (UNCERTAIN: KONTROLLÜ) | H702D-04, `S` |
| AC15 | Öneriler; proje ve ground truth değişmez | GERÇEK | Ekran 05/07; referans ve hedef dosyalar diff dışı |
| AC16 | DB'de saklanır; sahiplikle API'de | GERÇEK | H702D-03/08, `D` |
| AC17 | H7-01 sözleşmesi ve örnekler | GERÇEK | API örnekleri, ekranlar |
| AC18 | Desteklenmeyen/tamamlanamayan durumlar açık | GERÇEK | Demo ERROR/FIXTURE/TARGET_APP; sandbox kapalı UNAVAILABLE (H702-02) |
| AC19 | Fixture üzerinde gerçek yürütme + güvenlik akışı kanıtı | GERÇEK | H702D-01..09 (3 proje) |
| AC20 | Yapılandırmalar, kod, testler, örnekler, PR repoda | GERÇEK | PR #110 |

## İlgili isterler

| İST | H7-02 karşılığı | Durum |
|---|---|---|
| İST-06 | Yalnızca statik doğrulamadan geçen testler yürütülür | GERÇEK |
| İST-07 | İzole yürütme ve test bazında sonuçlar | GERÇEK |
| İST-08 | Bulgular: sınıf, önem, kanıt, öneri | GERÇEK |
| İST-09 | Asenkron durum, ilerleme, ETA | GERÇEK |
| İST-10 | Gizli değer sızıntısı yok | GERÇEK |
| İST-12 | Celery: yeniden teslim, bayat çalışma, kuyruk hatası, yetim kaynak | GERÇEK (yeniden teslim) + KONTROLLÜ (bayatlık, kuyruk hatası) |
| İST-13 | Ekranlar gerçek API verisiyle | GERÇEK |
| İST-16 | Sandbox güvenliği ve kaynak sınırları | GERÇEK (güven sınırı: [guvenlik-kurallari.md](guvenlik-kurallari.md)) |

# H9-01 / #64 — Backend ve Veritabanı Birim Testleri: Doğrulama Raporu

## 1. Amaç ve kapsam

Django/DRF backend'inin modelleri, PostgreSQL kısıtları, serializer/API doğrulaması, kimlik doğrulama ve
oturum güvenliği, kullanıcı sahipliği, AnalysisRun durum makinesi, test üretimi metadata'sı, yürütme
sonuçları, güvenlik bulguları, ilerleme/ETA ve güvenli hata yönetimi için otomatik testlerin kapsamını
issue'nun yapılacakları ve 12 kabul kriteriyle karşılaştırmak; eksikleri tamamlamak ve sonuçları gerçek
çalıştırma çıktılarıyla raporlamak.

Kapsam dışı (ilgili issue'larda): frontend–backend–AI entegrasyon testleri (H9-02 / #65), stres ve performans
(H9-03 / #66), AI uç durumları ve prompt injection (H9-04 / #67), uygulama ve Docker runner güvenlik
kontrolleri (H9-05 / #68).

## 2. Başlangıç durumu

- Temel: `main` @ `af2a337` (H8-06 / #130 birleştirmesi). Hafta 8 çalışmalarının tamamı (#126–#130) dahildir.
- Son `main` CI koşusu [51226737665](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51226737665),
  backend işi: **1444 test, 0 FAIL, 0 ERROR, 14 SKIPPED** (PostgreSQL 16 servis konteyneri).
- Atlanan 14 testin nedenleri: 9 gerçek Docker testi (`TK_REAL_DOCKER`; aynı iş akışının `integration`
  işinde zorunlu koşar), 2 gerçek Redis testi (`TK_TEST_REDIS_URL` hiçbir CI işinde tanımlı değildi),
  3 canlı Groq çağrısı (`GROQ_API_KEY`; birim testleri sahte sağlayıcı kullanır).
- Kapsam (coverage) ölçümü yoktu: `pytest-cov` bağımlılıklarda ve CI'da bulunmuyordu.

## 3. Bu görevde yapılanlar

| Değişiklik | Dosya | Gerekçe |
|---|---|---|
| Satır + dal kapsamı ölçümü | `backend/requirements.txt` (`pytest-cov`), `backend/.coveragerc`, `.github/workflows/mvp-integration.yml` | Kabul kriteri 11; CI özetine ve `backend-junit` artefaktına (`coverage.xml`, `coverage.json`, pytest çıktısı) yazılır |
| Gerçek Redis testleri CI'da | `.github/workflows/mvp-integration.yml` (backend işine `redis:7-alpine` servisi, `TK_TEST_REDIS_URL`) | Paylaşılan önbellek ve JWT rotasyon kilidi (PDQ-AUTH, #120) gerçek Redis'te hiç koşmuyordu |
| Test edilmeyen 14 veritabanı kısıtı | `test_support_models.py`, `test_security_finding.py`, `test_project.py` | Bkz. §4.1 |
| Durum makinesinin tamamı | `test_h7_02_execution.py` | Bkz. §4.2 |
| Şifre sıfırlama sonrası eski/yeni parola | `test_auth_api.py` | Yalnızca `check_password` vardı; HTTP oturum davranışı doğrulanmıyordu |
| E-postadaki bağlantıyla uçtan uca sıfırlama | `test_auth_api.py::test_password_reset_link_from_email_resets_password_once` | Var olan test yalnızca alıcıyı doğruluyordu; mesajdaki bağlantının yapılandırılmış adresi ve çalışan uid/token'ı taşıdığı, parolanın mesajda bulunmadığı ve bağlantının tek kullanımlık olduğu doğrulanmıyordu |
| Yedeğe geçişte LLM etiketi | `test_h6_02_llm_errors.py` | Var olan test yalnızca kural tabanlı test bulunduğunu doğruluyordu; LLM etiketli test olmadığını doğrulamıyordu |

Yeni testler mevcut dosyalara, o dosyanın yardımcılarıyla eklendi; aynı davranışı yineleyen yeni dosya
oluşturulmadı. Var olan hiçbir test silinmedi, zayıflatılmadı veya atlanmadı.

## 4. Yeni testlerin ayrıntısı

### 4.1 Veritabanı kısıtları

`backend/core/models` içindeki 80 adlandırılmış kısıttan 14'ü hiçbir testte adıyla doğrulanmıyordu. Tamamı
için veritabanının işlemi reddettiği ve hatanın beklenen kısıt adını taşıdığı doğrulanır
(`conftest.assert_integrity`; `full_clean()` kullanılmaz, kısıt veritabanındadır):

- `Endpoint`: `ck_endpoints_path_not_blank`, `ck_endpoints_unsupported_reason_valid`
  (`test_support_models.py::test_endpoint_value_constraints`)
- `LlmCall`: sağlayıcı, boş model, amaç, durum, negatif token ve gecikme — 6 kısıt
  (`test_llm_call_value_constraints`); başarısız çağrının token'sız saklanması ve çalıştırmayla silinmesi
  (`test_failed_llm_call_is_stored_without_tokens_and_removed_with_run`)
- `Report`: biçim, kapsam, negatif boyut, göreli dosya yolu (`test_report_value_constraints`); çalıştırmayla
  birlikte silinme (`test_report_is_removed_with_its_run`)
- `SecurityFinding`: `ck_security_findings_confidence_valid`, `ck_security_findings_owasp_format`
  (OWASP API Security Top 10 — 2023 dışı değerler: `A01:2021`, `API11:2023`, `API1:2019`); aralığın iki ucu
  ve boş değer kabul edilir (`test_owasp_api_2023_categories_are_accepted`); uç nokta silinince bulgu
  korunur (`test_endpoint_delete_keeps_finding`)
- `Project`: `ck_projects_source_archive_relative` — mutlak yol ve `..`
  (`test_project.py::test_archive_path_must_be_relative_without_traversal`)

Sonuç: adlandırılmış 80 kısıtın tamamı en az bir testte adıyla doğrulanır.

### 4.2 AnalysisRun durum makinesi

Güncel uygulamadaki durumlar: `QUEUED → ANALYZING → GENERATING → GENERATED` (üretim terminali),
`GENERATED → EXECUTING → SCANNING → COMPLETED`; aktif durumlardan `FAILED`; kuyruğa alınamayan yürütmede
`EXECUTING → GENERATED`. `VALIDATING` ve `CANCELLED` şemada korunur. Issue metnindeki altı durum
(`test_analysis_run.py::test_issue_33_statuses_are_present_exactly`) bu makinenin alt kümesidir; durum makinesi
issue metnine göre geri alınmadı.

- `test_prepare_rejects_non_generated_runs` önceden 4 durumu deniyordu; artık `GENERATED` dışındaki **9
  durumun tamamında** yürütme reddedilir, satır oluşturulmaz ve durum değişmez.
- `test_failure_during_scanning_closes_open_rows_and_terminal_state_is_kept` (yeni): `SCANNING` aşamasında
  düşen çalıştırma `FAILED` olur; `RUNNING` satır altyapı kaynaklı `ERROR`, `PENDING` satır `NOT_RUN` olur,
  tamamlanmış `PASS` korunur, ikinci hata çağrısı terminal durumu ve hata kodunu değiştirmez. Bu yol önceden
  yalnızca gerçek Docker testlerinde dolaylı olarak geçiyordu.

## 5. İster ve kabul kriteri eşlemesi

Durum: **Karşılandı** / **Kısmen** / **Karşılanmadı**. Kanıt sütunundaki dosyalar `backend/core/tests/`
altındadır.

| # | Kabul kriteri | Durum | Kanıt |
|---|---|---|---|
| 1 | Modeller, ilişkiler, serializer doğrulamaları ve iş kuralları | Karşılandı | `test_project.py`, `test_analysis_run.py`, `test_requirement.py`, `test_generated_test.py`, `test_test_execution.py`, `test_security_finding.py`, `test_support_models.py` (80 adlandırılmış kısıtın tamamı, FK/CASCADE/SET_NULL davranışları); şema ve migration uyumu `test_schema.py` (`test_database_is_postgresql`, `test_no_pending_migrations`, `test_named_constraints_exist_in_database`, `test_core_migrations_roll_back_and_reapply_cleanly`); serializer: `test_requirement.py::test_serializer_*`, `test_h6_02_request_validation.py` |
| 2 | Proje CRUD, arşiv yükleme, JWT ve sahiplik | Karşılandı | `test_project_api.py` (56 test; yabancı proje 404, güncelleme/silme engeli), `test_project_archive.py` (40 test; bozuk, şifreli, CRC hatalı, zip bombası, yol aşımı, sembolik bağ, boyut/derinlik sınırları); JWT: `test_auth_api.py`, `test_project_api.py::test_expired_token_rejected`, `test_pdq_refresh_concurrency.py`, `test_h8_06_logout_rotation.py`, `test_h7_05_regressions.py::test_jwt_*`; sahiplik: `test_h6_02_ownership.py`, `test_h7_02_api.py::test_other_users_cannot_see_or_execute`, `test_pdq_reports.py::test_other_user_cannot_list_create_read_download_or_delete`, `test_generated_test_api.py::test_detail_of_other_users_test_is_404`, `test_h7_05_regressions.py::test_d09_project_and_run_list_filters_are_applied_and_owner_scoped` |
| 3 | Üç başarısız giriş → 15 dk kilit; şifre sıfırlama | Karşılandı | `test_auth_lockout.py` (sayaç, üçüncü hatada 15 dk, başarılı girişte sıfırlama, kullanıcı başına kilit), `test_h5_03_lockout_info.py` (kilitte doğru parola reddi, süre dolunca giriş — kilit bitiş zamanı veritabanında 15 dk + 1 sn geriye alınarak; gerçek bekleme yok); sıfırlama: `test_auth_api.py::test_password_reset_*` (geçerli, geçersiz, süresi dolmuş, yeniden kullanılan, bilinmeyen e-posta genel yanıt) ve yeni `test_password_reset_link_from_email_resets_password_once`, `test_after_password_reset_old_password_fails_and_new_password_logs_in` |
| 4 | Referans JSON ve beş HTTP metodu | Karşılandı | `test_requirement.py::test_supported_methods_are_exactly_the_five`, `test_all_five_methods_stored_and_read_back`, `test_db_rejects_invalid_method`; `test_requirement_api.py::test_all_five_http_methods_accepted`, `test_rejects_unsupported_http_method`, `test_rejects_invalid_specification_type`, `test_missing_required_field_400`, `test_duplicate_code_same_project_rejected`; `test_h6_02_ast_reference.py` (24 test) |
| 5 | Durum geçişleri, görev kimliği, kayıt bütünlüğü | Karşılandı | `test_analysis_run.py` (durumlar, zaman/durum tutarlılığı, `celery_task_id` benzersizliği, proje başına tek aktif çalıştırma); `test_h6_02_celery_state.py` (18 test: commit sonrası yayın, kuyruk hatasında 503, terminal koruma, yeniden teslimde çift kayıt yok, eşzamanlı istekte tek kayıt); `test_h7_02_execution.py` (yeni: 9 durumun tamamında yürütme reddi, SCANNING'de hata) |
| 6 | Üretim metadata'sı, fallback, yürütme sonuçları, bulgular | Karşılandı | `test_generation_persistence.py`, `test_h6_02_llm_errors.py` (fallback nedeni, `method_requested`/`method_used`; yeni: yedeğe geçişte LLM etiketli test yok), `test_h6_02_provider_model.py`, `test_f033_actor_relation.py`; `test_test_execution.py` (PASS/FAIL/ERROR/TIMEOUT/SKIPPED/NOT_RUN ayrı ve zaman kısıtlarıyla), `test_h7_02_execution.py::test_full_mock_execution_records_each_outcome_and_completes`, `test_missing_result_event_is_protocol_error_not_pass`; bulgular `test_security_finding.py`, `test_h7_02_security.py`, `test_h7_05_regressions.py::test_d02_*`; ilerleme/ETA `test_progress.py`, `test_h7_02_execution.py::test_eta_*` |
| 7 | HTTP durum kodları ve güvenli hata yanıtları | Karşılandı | `test_h6_02_error_format_leakage.py` (19 test: standart gövde, beklenmeyen hata 500 güvenli gövde + request_id, kanarya sırların yankılanmaması, ham istisna ifşası yok), `test_h6_02_request_validation.py` (hatalı JSON, 415, 413, bilinmeyen alan), `test_cache_outage_503.py`, `test_auth_api.py::test_sensitive_data_not_in_responses` |
| 8 | Gerçek veriden bağımsız, harici servise zorunlu bağlantı yok | Karşılandı | Geçici test veritabanı (pytest-django); sahte LLM istemcileri; `mailoutbox`; canlı Groq testleri anahtar yoksa SKIP (başarılı sayılmaz) |
| 9 | CI'da çalıştırılabilirlik | Karşılandı | `mvp-integration` → backend işi (PostgreSQL 16 + Redis 7 servisleri) |
| 10 | Kritik testler başarılı; atlananlar gerekçeli | Karşılandı | §6.1: 1484 PASS, 0 FAIL, 0 ERROR; 12 SKIPPED'in tamamı gerekçeli ve başka bir işte zorunlu koşar ya da canlı servis gerektirir |
| 11 | Kapsam ve sonuçlar gerçek çıktılarla | Karşılandı | §6.2: CI'da ölçülen satır ve dal kapsamı; ham çıktılar `backend-junit` artefaktında |
| 12 | Test dosyaları, regresyon testleri, yönergeler, commit/PR | Karşılandı | Bu belge, §6 komutları, PR #131 |

## 6. Sonuçlar

Ölçüm koşusu: [51309618018](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51309618018)
(commit `224103e`, ilk denemede dört işin dördü de başarılı; bu belgeyi güncelleyen son commit test ve kod değiştirmez). Ortam: GitHub Actions `ubuntu-24.04`,
Python 3.12, `postgres:16` ve `redis:7-alpine` servis konteynerleri. Ham çıktılar `backend-junit`
artefaktındadır (`backend-junit.xml`, `backend-pytest.txt`, `coverage.xml`, `coverage.json`).

### 6.1 Test sonuçları

| | `main` @ `af2a337` (koşu 51226737665) | Bu PR @ `224103e` (koşu 51309618018) |
|---|---|---|
| Toplanan test | 1444 | 1496 (+52) |
| PASS | 1430 | 1484 |
| FAIL | 0 | 0 |
| ERROR | 0 | 0 |
| SKIPPED | 14 | 12 |
| XFAIL / XPASS | 0 / 0 | 0 / 0 |
| Süre (pytest) | 245 sn | 313 sn (kapsam ölçümü dahil) |

+52 test: `test_support_models.py` 16, `test_security_finding.py` 8, `test_h7_02_execution.py` 6 (5 yeni
parametre + SCANNING testi), `test_project.py` 2, `test_auth_api.py` 2, `test_h9_01_e2e_eta_contract.py` 18 (§9). İki gerçek Redis testi artık SKIP değil,
gerçek Redis üzerinde PASS.

Atlanan 12 test ve gerekçesi:

- 9 gerçek Docker testi (`test_h7_02_real_docker.py` 6, `test_h7_03_surprise_controlled.py` 3): backend işinde
  Docker yürütücüsü yoktur. `test_h7_02_real_docker.py` aynı iş akışının `integration` işinde
  `TK_REAL_DOCKER=1` ile zorunlu çalışır (SKIP kabul edilmez); `test_h7_03_surprise_controlled.py` kendi iş
  akışında (`h7-03-surprise-evaluation.yml`) gerçek Docker ile koşar.
- 3 canlı Groq testi (`GROQ_API_KEY` yok): gerçek model çağrısı gerektirir. Aynı davranışlar sahte sağlayıcıyla
  birim testlerinde doğrulanır; canlı çağrılar H8-03 (#60) kapsamında `docs/deployment/h8-03/` altında belgelenmiştir.

Yerel geliştirme notu: Windows'ta yerel PostgreSQL 16.6 ile yapılan hedefli koşularda
`test_h7_02_execution.py`'nin 13 testi başarısız olur. Neden: sandbox çalışma alanı denetimi POSIX mutlak yol
(`/…`) bekler, Windows geçici dizini `C:\…` biçimindedir. Aynı 13 test yerelde `main`'de de birebir aynı
biçimde başarısızdır; Linux CI'da hem `main`'de hem bu PR'da 13'ü de PASS'tir. Ürün Linux konteynerlerinde
çalıştığı için bu bir regresyon veya ürün kusuru değildir.

### 6.2 Kapsam (coverage)

Ölçüm `pytest-cov` (coverage 7) ile, `backend/.coveragerc`'teki kaynakla yapılır: `core` ve `config`
paketleri; test dosyaları ve migration'lar hariç; 105 dosya. Önceden karşılaştırılabilir bir ölçüm yoktur.

| Ölçüt | Kapsanan / toplam | Oran |
|---|---|---|
| Satır | 7364 / 8119 | %90,70 |
| Dal | 1967 / 2364 | %83,21 |
| Birleşik (satır + dal) | — | %89,01 |

Kritik modüller (satır / dal):

| Modül | Satır | Dal |
|---|---|---|
| `core/models` | %97,5 | %75,0 (6/8) |
| `core/auth` | %95,8 | %82,9 |
| `core/api` | %97,6 | %90,3 |
| `core/projects` (CRUD, arşiv) | %97,1 | %91,7 |
| `core/tasks.py` (Celery üretim görevi) | %87,7 | %88,7 |
| `core/test_execution.py` | %89,1 | %75,8 |
| `core/security_analysis.py` | %94,1 | %89,8 |
| `core/progress.py` | %100 | dal yok |
| `core/generation` | %88,9 | %88,5 |
| `core/reporting` | %94,8 | %89,1 |
| `core/security` (maskeleme, günlük) | %93,6 | %88,2 |
| `core/sandbox` | %83,8 | %83,3 |
| `config` | %87,8 | %71,4 |

Düşük kapsamlı dosyaların nedeni:

- `core/sandbox/plugin/tk_pytest_plugin.py` (%41,6) sandbox konteynerinin içinde, ayrı bir süreçte çalışır; süreç
  içi ölçüme girmez. Davranışı `test_h7_02_plugin.py`, `test_h7_02_protocol.py` ve gerçek Docker testleriyle
  doğrulanır.
- `core/management/commands/sandbox_cleanup.py` ve `core/generation/examples/generate_query_samples.py` (%0)
  operasyon komutu ve örnek üretme betiğidir.

## 7. Kusurlar ve regresyon

Eklenen testler üretim kodunda kusur ortaya çıkarmadı; bu nedenle üretim kodu değiştirilmedi. Bulunan üç
eksiklik test altyapısındaydı ve giderildi:

1. Kapsam ölçümü yoktu (kabul kriteri 11): `pytest-cov`, `.coveragerc` ve CI adımı eklendi.
2. Gerçek Redis testleri hiçbir CI işinde koşmuyordu: backend işine Redis servisi eklendi; iki test artık PASS.
3. H8-06 Compose E2E'nin FLOW-04 kararı örnekleme zamanlamasına bağlıydı: deterministik ETA sözleşmesi denetimiyle
   değiştirildi ve regresyon testi eklendi (§9).

Merve'nin çalışmalarının korunması: `main`'deki testlerin tamamı aynı CI işinde koşar ve PASS'tir (§6.1).
Bu PR'da Merve'nin yazdığı üretim kodunda değişiklik yoktur. H8-06 E2E betiğinde (`e2e/h8-06/run.py`) yalnızca
FLOW-04 ve OUT-01'in ETA kararı değişti (§9); diğer adımlar, örnekleme ve kanıt biçimi aynıdır.


## 8. Çalıştırma

```bash
cd backend
python -m pip install -r requirements.txt
# PostgreSQL bağlantısı .env veya ortam değişkenleriyle (POSTGRES_DB/USER/PASSWORD/HOST/PORT)
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pytest -q -rfEs --cov --cov-report=term
# Gerçek Redis testleri (isteğe bağlı): TK_TEST_REDIS_URL=redis://127.0.0.1:6379/15
# Gerçek Docker testleri (isteğe bağlı): TK_REAL_DOCKER=1 (CI'da integration işinde zorunlu)
```

Testler pytest-django'nun oluşturduğu geçici test veritabanında (`test_<POSTGRES_DB>`) çalışır; uygulama
veritabanı kullanılmaz ve değiştirilmez. LLM sağlayıcıları sahte istemcilerle, e-posta pytest-django'nun bellek içi
test e-posta backend'iyle (`mailoutbox` fikstürü) çalışır; gerçek SMTP veya model servisine bağlanılmaz.

## 9. Docker Compose E2E (H8-06) FLOW-04 kararsızlığı: kök neden ve düzeltme

Bu bölüm H9-02 (#65) entegrasyon testleri için kayıttır; aynı inceleme orada yinelenmez.

**Gözlem.** PR koşularında `Docker Compose temiz kurulum + uçtan uca (H8-06)` işi iki kez FLOW-04 adımında FAIL
verdi (51302365309; 51304956163 1. deneme). Aynı commit'te yalnızca başarısız işin yeniden çalıştırılması
(51304956163 2. deneme) ve `main` üzerinde başlatılan kontrol koşusu (51307151198) PASS verdi. Bu PR'ın değiştirdiği
dosyalar bu işin derlediği imajlara ve çalıştırdığı koda girmez (imaj `requirements-runtime.lock.txt` ile kurulur).

**Kök neden.** Ürün ETA'yı yalnızca bu yürütmede ölçülmüş en az 3 test süresinden üretir (`core/sandbox/eta.py`,
`MIN_SAMPLES`); kalan test yoksa `0`, ölçüm yetersizse `null` döner. `destek_api`'nin 17 testi ~1,3 sn'de bittiği için
ETA'nın hesaplanabildiği pencere 1 sn'nin altındadır. E2E betiği durumu ~0,5 sn aralıkla ve yalnızca değişen
örnekleri kaydederek izler. Eski FLOW-04 koşulu "en az bir örnekte ETA dolu" olduğundan sonuç, örneklemenin bu
pencereye denk gelip gelmemesine bağlıydı. Kanıt dosyalarındaki örnekler:

| Koşu | FLOW-04 örnekleri (`counts` → `eta_seconds`) | Eski koşul |
|---|---|---|
| 51302365309 | `PENDING 17` → `null` | FAIL |
| 51304956163 (1. deneme) | `PENDING 17` → `null`; `PENDING 16, RUNNING 1` → `null` | FAIL |
| 51304956163 (2. deneme) | `PENDING 17` → `null`; `FAIL 1, PASS 16` → `0` | PASS |
| 51307151198 (`main` kontrol) | `PENDING 17` → `null`; `FAIL 1, PASS 15, PENDING 1` → `1` | PASS |

2. denemedeki tek ETA, testlerin tamamı bittikten sonra gösterilen `0`'dır. Yani eski koşul geçtiğinde de ileriye
dönük bir tahmini kanıtlamıyordu. `main` kontrol koşusunda örnekleme pencereye denk gelmiş ve 16/17 testte gerçek
`1` sn ETA görülmüştür; aynı ürün kodu, farklı örnekleme zamanı. Ürün davranışı sözleşmeye uygundur; ürün kusuru yoktur.

**Düzeltme** (`e2e/h8-06/run.py`):

- `eta_contract()`: gözlenen her örnek ürünün ETA sözleşmesine göre sınıflandırılır.
  - Uydurma ETA: ölçüm 3'ten azken ya da yürütme `RUNNING` değilken gösterilen değer.
  - Geçersiz ETA: tam sayı olmayan değer; kalan test varken `< 1`; kalan test yokken `0` dışı değer.
  - Hesaplanabilir pencere örnekleri ve gerçek (`>= 1`) ETA gözlemi ayrıca işaretlenir.
- FLOW-04: yürütme tamamlanmış, sonuçlar aktarılmış ve canlı örnek alınmış olmalıdır. Ayrıca hiçbir örnekte uydurma
  veya geçersiz ETA bulunmamalı, hesaplanabilir pencereden gelen her örnekte ETA dolu olmalıdır. Karar deterministiktir.
- OUT-01: gerçek ETA gözlemi zorunludur ve artık uydurma veya geçersiz ETA da kabul edilmez. Bu adımdaki kontrollü
  modülde zaman aşımına giden test, ETA penceresini en az `OVERRUN_GRACE_MS` (5 sn) açık tutar. Bu nedenle ileriye
  dönük ETA'nın gözlendiğinin pozitif kanıtı burada deterministik olarak aranır; incelenen dört koşunun dördünde de
  4 ölçüm ve 2 kalan testle `eta_seconds = 1` gözlenmiştir. Pencerede aşım sonrası `null` görülmesi ürün
  sözleşmesidir; bu yüzden FLOW-04'ün "pencerede ETA zorunlu" kuralı OUT-01'e uygulanmaz.

ETA doldurulmadı, örnek üretilmedi, kontrol kaldırılmadı veya atlanmadı.

**Regresyon testi.** `backend/core/tests/test_h9_01_e2e_eta_contract.py` (18 test) betiğin kararını dört CI
koşusunun kanıt dosyalarından birebir alınan örnek dizileriyle ve sözleşme ihlali senaryolarıyla doğrular:

- uydurma ETA;
- kalan test varken `0`;
- tam sayı olmayan veya bool değer;
- kuyruktaki örnekte ETA;
- pencerede ETA'sız örnek.

`ETA_MIN_SAMPLES` değerinin ürünün `MIN_SAMPLES` değeriyle eşitliği de denetlenir. Test backend CI işinde çalışır.

**Düzeltme sonrası doğrulama.** Son commit'in koşusunda (51309618018, ilk deneme) H8-06'nın 6 adımının 6'sı PASS
verdi. FLOW-04 örnekleri `PENDING 17` → `null` ve `FAIL 1, PASS 12, PENDING 3` → `1` idi. Sözleşme özeti: 0 uydurma,
0 geçersiz, 1 pencere örneği, gerçek ETA gözlendi. 18 regresyon testi backend işinde PASS verdi.

## 10. Sınırlılıklar ve bağlantılar

- Kapsam yalnızca backend uygulama kodunu (`core`, `config`) ölçer; `agent/` paketi bu işin test yoluna
  (`testpaths = core/tests`) dahil değildir.
- Canlı Groq/Gemini/Ollama çağrıları bu birim test paketinin parçası değildir (H8-03 / #60).
- PR: #131 · Issue: #64

# H6-02 / #46 — Nihai denetim, düzeltmeler ve regresyon (PR #102 sonrası)

Tarih: 2026-12-02. Temel: `main` @ `e2cd058` (PR #102 merge). Bu belgedeki bütün sonuçlar gerçekten çalıştırılmış komutların çıktısıdır.

## 1. Bulunan ve düzeltilen sorunlar

| # | Sorun | Etki | Düzeltme |
|---|---|---|---|
| 1 | Frontend `AnalysisRunStatus` türünde H6-01'in `GENERATED` durumu yoktu. `STATUS_META[status].label` tanımsız nesneye erişiyordu | Worker'ın tamamladığı her analizde durum rozeti ve aşama şeridi hata verirdi. Testler üretilmiş ama çalıştırılmamışken "tamamlandı" algısı riski | `GENERATED` = "Testler üretildi (çalıştırılmadı)", nötr ton (yeşil değil). Aşama şeridinde "Üretim" tamam, "Çalıştırma" ve sonrası bekliyor; hiçbir aşama "sürüyor" gösterilmez. Yoklama `GENERATED`'da durur; kısmi rapor hazırlanabilir |
| 2 | H5-03 E2E betiği broker başlatmıyordu. H6-01'den beri analiz oluşturma görevi Celery'ye yayınlıyor | E2E 27/30 (E2E-11-13, 19-22, 23-25) | `run.sh` ayrı portta (varsayılan 6390, kalıcılık kapalı) geçici Redis başlatıyor ve `PONG` ile hazır olmasını bekliyor; port doluysa başka Redis'e dokunmadan çıkıyor. `run_e2e.cjs` gerçek Celery worker'ı başlatıyor ve "ready." satırıyla hazır olmasını bekliyor |
| 3 | E2E, analizin sonlanmasını veritabanında `CANCELLED` yazarak **simüle ediyordu** (`db_probe.py finish-run`) | Gerçek kuyruk/worker akışı sınanmıyordu | Simülasyon kaldırıldı. Analiz gerçek worker tarafından işleniyor. E2E artık şunları doğruluyor: `QUEUED` + `celery_task_id` → 409 silme engeli → worker → `GENERATED`, fallback kaydı, `TestExecution` = 0 → arayüzde "Testler üretildi (çalıştırılmadı)" → CASCADE silme |
| 4 | `run.sh` temizliği yalnızca alt kabuğu öldürüyordu | `npx → vite` süreçleri betik bittikten sonra çalışmaya devam ediyordu (gözlendi) | Yardımcı süreçler `setsid` ile kendi süreç gruplarında başlatılıyor; temizlikte grup durduruluyor. Sonraki koşuda artık süreç kalmadığı doğrulandı |

E2E ortamında LLM anahtarları boş bırakılır: HYBRID istek kural tabanlı fallback ile üretilir (dış/ücretli çağrı yok, sonuç belirlenimci). Fallback'in uygulandığı kayıtta doğrulanır (`method_requested=HYBRID`, `method_used=RULE_BASED`, `fallback_applied=true`). Gerçek sağlayıcı ayrıca §4'te sınanır.

## 2. H6-02 testlerinin kalite denetimi (225 → 231)

Yöntem: 9 dosyadaki 122 test fonksiyonu AST ile tarandı (assert sayısı, `pytest.raises`, parametre sayısı, yalnızca durum kodu kontrol edenler, yan etki kontrolü). 0–1 assert içeren 45 fonksiyon tek tek okundu.

**Sonuç:**
- Bu fonksiyonların çoğu ortak doğrulayıcılar kullanıyor (`_rejected`, `assert_no_canary`). Bu doğrulayıcılar durum kodu, hata kodu, alan ayrıntısı, kayıt sayısı ve görev çağrısını birlikte denetliyor; yüzeysel değiller.
- Aynı adlı veya aynı davranışı tekrar eden test yok.
- Parametrize vakaların her biri farklı bir girdi koşulu.
- 5 test yalnızca durum koduna veya boş olabilecek bir karşılaştırmaya bakıyordu; güçlendirildi:

| Test | Eklenen doğrulama |
|---|---|
| `test_all_five_methods_are_accepted` | Kayıt PostgreSQL'e metot ve şartnameyle yazıldı |
| `test_conflict_filter_matches_codes_exactly_not_as_substrings` | Kayıt kümesi; gerçek çelişkinin hâlâ yakalanması (kapsam kaybı yok) ve yazılmaması |
| `test_legacy_reference_spec_change_uses_new_rules` | Reddedilen güncelleme kayda yazılmadı |
| `test_recent_active_run_still_blocks_with_409` | `active_run_exists` kodu, görev yayınlanmadı, taze kayıt `TASK_LOST` yapılmadı |
| `test_user_supplied_secret_is_not_echoed_back` | Alan hatası, kayıt ve görev oluşmadı |
| `test_redelivered_task_for_in_progress_run_does_not_duplicate_tests` | Boş kümeyle karşılaştırma (`count > 0`) engellendi; son durum `GENERATED` |

**Kapsam boşlukları için eklenen 6 test** (`test_h6_02_final_audit.py`):

| Test | Neden gerekliydi |
|---|---|
| Aynı görevin iki worker'a **eş zamanlı** teslimi (iki PostgreSQL bağlantısı) | Yalnızca sıralı yeniden teslim sınanıyordu. Eş zamanlı teslimde tekrar eden `GeneratedTest` satırı yok, sonuç `GENERATED`, özet sayısı satır sayısına eşit |
| Farklı projelere eş zamanlı iki istek → 201 + 201 | Kilidin proje satırına özgü olduğunu, küresel kilitlenme olmadığını doğrular |
| `GENERATED` kaydı yürütülmüş gibi gösterilmez | API: `progress.percent = null`, `total = 0`, `coverage_percent = null`, `TestExecution` yok |
| `QUEUE_ERROR` / `TASK_LOST` / `TASK_TIMEOUT` (3 vaka) | Katalog mesajı, `finished_at`, maskeli teknik ayrıntı, API'de teknik ayrıntı yok, proje yeni istek için serbest |

Denetimde yazılan bir test, mevcut bir testin (`test_mark_run_failed_does_not_override_terminal_state`) tekrarı olduğu için **eklenmedi**. Önceki hiçbir test silinmedi veya zayıflatılmadı.

**Gerçek PostgreSQL davranışı:**
- Eş zamanlılık ve commit-sonrası-yayın testleri `transaction=True` ile gerçek bağlantılarda çalışır.
- `select_for_update` kilidi, kısmi tekil kısıt (`uq_analysis_runs_one_active_per_project`) ve `ck_analysis_runs_failure_has_error_code` gibi kısıtlar gerçek veritabanında devrededir.

## 3. Celery ve AnalysisRun tutarlılığı

| Davranış | Kanıt | Sonuç |
|---|---|---|
| Aynı AnalysisRun için tekrar eden görev | Sıralı ve eş zamanlı yeniden teslim testleri; terminal kayıt atlanır; doğal anahtar (`run, modül, ad`) tekil kısıtı | Çoğalma yok |
| Eş zamanlı isteklerde görev çoğalması | Birim test (2 bağlantı) + gerçek Redis/worker R-07 | Tek kayıt, tek yayın, 201 + 409 |
| 409 politikası ve önceki sözleşme | Önceki davranış 400 + anlamsız "benzersiz set" mesajıydı (H4-04'te bilinen kusur). Frontend 409 gövdesindeki `detail`'ı gösterir (`errors.test.ts`). Gövde alanları geriye uyumlu | Kasıtlı ve belgelenmiş değişiklik (README "Davranış değişiklikleri") |
| Redis erişim hatası | Birim (3 hata türü) + gerçek R-10 | 0,65 sn'de 503 `queue_unavailable`, kayıt `FAILED`/`QUEUE_ERROR` |
| `QUEUE_ERROR` / `TASK_LOST` / `TASK_TIMEOUT` | Yeni parametrize test + mevcut testler | Tutarlı: her biri `FAILED`, katalog mesajı, `finished_at`, projeyi kilitlemez |
| Yayın ve transaction sıralaması | `test_task_is_published_only_after_the_run_is_committed` (başka bağlantıdan görünürlük) + `ATOMIC_REQUESTS` kapalı koruması | Güvenli |
| Geçersiz istekler | Her geçersiz vakada kayıt sayısı ve görev casusu | Kayıt/görev yok |
| Üretim ≠ yürütme | Backend testi + E2E (arayüz) + R-06 | `GENERATED` hiçbir yerde "tamamlandı/çalıştırıldı" gösterilmez |

H6-01 mimarisi değiştirilmedi. Yalnızca frontend'in eksik durum eşlemesi tamamlandı.

## 4. Nihai regresyon (bu branch, 2026-12-02)

| Kontrol | Referans (PR #102) | Sonuç | Fark |
|---|---|---|---|
| Backend (PostgreSQL) | 719 geçti, 3 atlandı | **725 geçti, 3 atlandı** | +6 yeni denetim testi |
| └ H6-02 testleri | 225 | **231** | +6 |
| Frontend (Vitest) | 260 | **261** | +1 (`GENERATED` aşama şeridi); rozet testi 10 duruma genişletildi |
| `tsc --noEmit` / `npm run build` | temiz / başarılı | temiz / başarılı | — |
| H5-03 tarayıcı E2E | 27/30 | **30/30**, konsol sorunu 0 (iki ayrı koşu) | Redis + gerçek worker eklendi |
| Gerçek entegrasyon (Redis + Celery worker + **gerçek Groq**) | 13/13 | **13/13** (yeniden koşuldu) | — |
| H6-04 doğrulama · H3-04 · H3-05 · H3-06 | 34 · 132 · 26 · 86 | 34 · 132 · 26 · 86 | — |
| H3-02 · H5-04 · H5-05 | 67 · 17 · 44 | 67 · 17 · 44 | — |
| `manage.py check` | temiz | temiz | — |
| `makemigrations --check` | değişiklik yok | değişiklik yok | Yeni migration yok |
| OpenAPI | — | `spectacular --validate` hatasız; dışa aktarılan şema güncel (fark yok) | — |

**Mock ve gerçek ayrımı:**
- Backend birim/entegrasyon testlerinde LLM sağlayıcısı mock'tur. Celery görevi `.apply()` veya casus ile çalışır. Veritabanı gerçek PostgreSQL'dir.
- E2E'de PostgreSQL, Redis, Celery worker, tarayıcı ve SMTP gerçektir; LLM çağrılmaz (fallback).
- `real_integration.py --groq`'ta PostgreSQL, Redis, worker ve Groq gerçektir.
- Atlanan 3 test H6-01'in canlı Groq testleridir; test ortamında anahtar tanımlı değildir.

## 5. H6-07 (#76) gerçek AST durumu

#76 **açık**. `main`'de projenin kaynak kodundan endpoint çıkaran bir AST motoru yok; üretim, elle hazırlanmış kontrollü fixture özetini (`manual_fixture_metadata`) kullanıyor.

Gerçekleştirilemeyen kontroller:
- Yüklenen projeye özgü AST çıktısının doğrulanması.
- `AST_PROJECT_MISMATCH`'in üretimde tetiklenmesi (yalnızca birim testle sınandı).
- `AnalysisRun.ast_results` ve `Endpoint` tablolarının doldurulması.

AC04 bu sınırlılıkla "karşılandı" olarak kalır: doğrulayıcı sözleşme düzeyinde hazır, gerçek AST girdisi yok. Bu çalışmada H6-07 geliştirilmedi.

## 6. GitHub teslim notları

- **PR #102 açıklamasındaki "Generated by Claude Code" satırı kaldırılamadı:**
  - REST (`PATCH /pulls/102`) ile gövde footer'sız gönderildi; platform satırı her güncellemede yeniden ekliyor.
  - GraphQL bu oturumda kapalı (HTTP 403).
  - GitHub web arayüzüne erişim yok.
  - Satır, GitHub'da "Edit" ile elle silinebilir.
- Commit mesajlarında ve repodaki dosyalarda promosyon footer'ı yok (taranarak doğrulandı).
- **Projects "Done" durumu bu oturumdan okunamıyor:** kullanıcı düzeyindeki Projects API yolu ve GraphQL engelli. Issue #46'nın `closed/completed` durumu REST ile doğrulandı.

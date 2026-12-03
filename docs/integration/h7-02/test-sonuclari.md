# H7-02 Test Sonuçları

## A. Gerçek Docker doğrulaması (GitHub Actions, nihai)

- İş akışı: [`.github/workflows/mvp-integration.yml`](../../../.github/workflows/mvp-integration.yml)
- Kanıt koşusu: run [47130332432](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47130332432), commit `77ed63e77d96558776f16efe51d4eed88e047d7b`, 2026-12-03.
- Ortam: Ubuntu 24.04, Docker 28.0.4 (cgroup v2, seccomp builtin, AppArmor), PostgreSQL 16, Redis, Celery 5 (solo), Python 3.12, Node 22, Playwright Chromium. LLM çağrısı yok (RULE_BASED).
- Sonraki commit'ler yalnızca belge ve kanıt dosyası ekler; nihai PR başı da aynı iş akışından geçer (PR açıklamasındaki bağlantı).
- Kanıt JSON'larındaki `commit` (`52dc7cf…`), `pull_request` olayının birleştirme commit'idir (PR başı + main).

| İş / paket | Sonuç |
|---|---|
| Backend: `check`, `makemigrations --check`, `migrate --check`, `spectacular --validate --fail-on-warn` | Hatasız |
| Backend test paketinin tamamı (PostgreSQL 16) | **1041 passed, 9 skipped**, 0 fail. Skip'ler: isteğe bağlı gerçek Docker (6; aşağıda zorunlu koşulur) ve 3 canlı Groq testi (CI'da `GROQ_API_KEY` yok; gerçek LLM çağrısı yapılmadı) |
| Sır taraması (izlenen dosyalar) | 0 bulgu (sentetik `CANARY` satırları hariç) |
| Frontend: Vitest | **40 dosya, 310 test passed** |
| Frontend: `tsc --noEmit`, `vite build` | Hatasız |
| **Gerçek Docker pytest** (`test_h7_02_real_docker.py`, `TK_REQUIRE_REAL_DOCKER=1`) | **6 passed, 0 skipped** |
| **E2E H7-02 gerçek Docker** (`run_e2e_sandbox.cjs`) | **12/12 PASS**, konsol sorunu 0 |
| E2E H7-02 sandbox kapalı (`run_e2e.cjs`) | 8/8 PASS |
| E2E H7-01 | 20/20 PASS |
| E2E H5-03 | 30/30 PASS |
| Yetim sandbox container'ı | 0 |

### A.1 Gerçek izolasyon (`real-docker/isolation.json`)

`docker inspect` ve container içi probların gözlemleri:
- `User 10001:10001`; `NetworkMode none` (yalnızca `lo`); `Privileged false`; `ReadonlyRootfs true`; `CapDrop [ALL]`, `CapAdd null`; CapEff/CapPrm/CapBnd/CapAmb = 0; `no-new-privileges`, NoNewPrivs=1; Seccomp=2 (filtre).
- `PidsLimit 64`, `pids.max=64`. Bellek 256 MiB = swap; `memory.max` aynı. `NanoCpus 1e9`, `cpu.max` = 1 CPU.
- Tek bind mount: `/sandbox/work` salt okunur. tmpfs: `/tmp` ve `/sandbox/home` (noexec). Docker socket yok.
- Ortam değişkenleri allowlist dışında yok. Host sürecindeki kanarya (`TK_HOST_CANARY_SECRET`) container'da yok.
- Kendi PID ad alanı var. 200 süreçlik deneme PID sınırında durdu.

Davranışsal sınır kanıtları:
- 600 MB ayırma → çıkış 137, OOM (`oom.json`).
- 120 sn uyku → host 10,1 sn'de öldürdü (`total_timeout.json`).
- Her testten sonra `testkalkan-run-*` container'ı ve `tk-run-*` dizini kalmadı.

### A.2 Sonuç kategorileri (`real-docker/result_categories.json`)

Gerçek container'da elde edilen sınıflandırmalar:

| Test | Sonuç |
|---|---|
| `assert True` | PASS |
| Doğrulama hatası | FAIL |
| `KeyError` | ERROR (call) |
| Bozuk fixture | ERROR/FIXTURE (setup) |
| Teardown hatası | ERROR (teardown) |
| 60 sn uyku | TIMEOUT |
| `pytest.skip` | SKIPPED (gerekçesiyle) |
| Sözdizimi hatalı modül | toplanmadı (collect_error), sonuç uydurulmadı |

Kurcalama probları:
- Sonuç kanalına yanlış nonce ile yazılan sahte PASS reddedildi (`BAD_NONCE`); hedef FAIL olarak kaldı.
- Nonce'u bellekten okuyup kendi sonucunu yazan test `conflicted` ve `tamper_suspected` olarak işaretlendi. Bu bir sınırlamadır; bkz. [guvenlik-kurallari.md](guvenlik-kurallari.md) "Güven sınırı".

### A.3 Canlı ilerleme ve ETA

Kontrollü yavaş testlerle üretim yolu (`execute_run`) gerçek Docker'da çalıştırıldı (`real-docker/live_progress.json`):
- 10 test, her biri 0,6 sn; API 250 ms aralıkla 33 anlık görüntü alındı.
- Sayımlar PENDING 10 → RUNNING → PASS 1…9 + FAIL 1 şeklinde ilerledi.
- ETA, tamamlanan test 3'ün altındayken `null`; sonra gerçek sürelerden 4 → 3 → 2 → 1 sn.
- Uçta `percent 100`, `eta null`. Akış COMPLETED oldu; SCANNING aşamasında gerçek `check --deploy` çalıştı.
- AUTH_TEST VERIFIED (API1:2023) üretildi. İkinci kullanıcı 404 aldı.

Gerçek demo E2E'sinde (`canli-ilerleme-anlik-goruntuleri.json`) 200 ms aralıklı API görüntüleri de ara durumları
yakaladı: 15 testte 1 → 3 → 5 → 6 …; ETA ilk iki sonuçta null, sonra 1 sn.

### A.4 Gerçek uçtan uca akış (`e2e-gercek-docker-sonuclari.json`)

| Proje | Üretilen/yürütülen | Sonuç | Güvenlik |
|---|---|---|---|
| Demo `ornek-proje` (arayüzden yüklendi) | 15/15 | **15 ERROR / FIXTURE / TARGET_APP**: demonun kendi `makaleler.json` fixture'ında NOT NULL `created_at` yok (devir §3.1); PASS/FAIL uydurulmadı | Bandit, checklist, AST, `check --deploy` OK. 10 bulgu: 7 VERIFIED (check --deploy + checklist birleşik), 3 POSSIBLE |
| `kutuphane_api` (H6-06) | 12/12 | **12 PASS**, 5 metot | `check --deploy` OK |
| Orijinal `sample_app` (H3, bilinen BOLA) | 38/38 | **36 PASS + 2 FAIL**. FAIL'ler SC-FLW-001 PUT / SC-FLW-002 DELETE: beklenen 403, gözlenen 2xx | 2 davranışsal **VERIFIED AUTHZ_OBJECT_ACCESS / API1:2023** (bağımsız referansla aynı) |

Diğer E2E adımları:
- Tamamlanmış analizin tekrar `execute/` isteği 409 döndü.
- Aynı yürütme görevi gerçek broker'a yeniden yayınlandı; gerçek worker kayıt, deneme veya bulgu çoğaltmadı.
- Kullanıcı B 404, anonim kullanıcı 401 aldı.
- Yetim container ve çalışma alanı kalmadı.

Ekran görüntüleri: [evidence/gercek-docker/ekran-goruntuleri/](evidence/gercek-docker/ekran-goruntuleri/).

### A.5 Bu turda düzeltilen kusurlar

Ayrıntı: [devir-notlari.md §2](devir-notlari.md).
- cgroup v2 OOM tespiti.
- Sonuç olayı kurcalama tespiti.
- Middleware ve SECRET_KEY tekilleştirmesi.
- W009 yanlış doğrulaması.
- VERIFIED bulgudaki statik ifade.
- Hedef fixture hatasının atfı.
- BOLA OWASP eşlemesi.

---

## B. Önceki sonuçlar (Docker yokken, tarihsel)

Aşağıdaki bölüm ilk teslimin (Docker daemon yokken) kaydıdır ve değiştirilmeden korunmuştur.


Tarih: 2026-12-03.

**Ortam:**
- Python 3.13, Django 5.2.19, DRF 3.18.3, pytest 9.2.0, Bandit 1.8.6.
- PostgreSQL 16 ve Redis (geçici).
- Node ve Vite; Playwright Chromium.

> **Docker: YOK.** `docker version` → `failed to connect to the docker API at unix:///var/run/docker.sock`.
> Daemon başlatma izni verilmedi. Bu yüzden gerçek sandbox testleri **çalıştırılmadı (SKIP)**.
> Aşağıda mock sonuçlar ile gerçek sonuçlar **ayrı** gösterilmiştir. Mock sonuçlar gerçek Docker kanıtı değildir.

## 1. Gerçek (mock içermeyen) sonuçlar

| Kapsam | Sonuç | Ne kanıtlar |
|---|---|---|
| Gerçek Bandit 1.8.6 (`test_h7_02_security.py`, 16 test) | 16 PASS | Güvenilir yapılandırma, proje ayarlarının yok sayılması, TOOL_ERROR/TIMEOUT ayrımı, literal maskeleme, checklist, OWASP, dedup, gerçek `sample_app` taraması |
| Gerçek pytest eklentisi (`test_h7_02_plugin.py`) | PASS | PASS/FAIL/ERROR/TIMEOUT/SKIPPED/xfail/xpass sınıflandırması, sahte stdout olayının reddi, collection hatası. **Not:** güvenilir sentetik testlerle host üzerinde çalışır; izolasyon kanıtı DEĞİLDİR |
| Protokol, yapılandırma, çalışma alanı (`protocol`, `sandbox_config`, `workspace_runner`) | PASS | Sabit Docker argv'si, env allowlist, limitler, güvenli kopyalama ve temizlik. Runner bölümünde `FakeExecutor` (mock) kullanılır |
| **Gerçek E2E `e2e/h7-02`** (PostgreSQL + Redis + Celery + Vite + Chromium, sandbox KAPALI) | **8 PASS / 0 FAIL**, konsol sorunu 0 | Statik güvenlik akışı uçtan uca gerçek; yürütme UNAVAILABLE ve sahte sonuç yok; 503 `sandbox_unavailable`; gövde parametresi 400; sahiplik 404, anonim 401; ekranlar |
| `test_h7_02_real_docker.py` (gerçek izolasyon probları) | **1 SKIPPED** | Gerçek Docker yok. ENGELLİ |

Gerçek E2E ayrıntısı: [evidence/e2e-sonuclari.json](evidence/e2e-sonuclari.json). Gerçek demo projesinde
(`ornek-proje.zip`) 9 bulgu çıktı:
- 8 Django checklist + 1 Bandit B105;
- tümü POSSIBLE;
- OWASP değerlerinin tümü `API8:2023`;
- SECRET_KEY değeri hiçbir yanıtta, kanıtta veya ekranda görünmüyor (`***`, `<maskelendi>`).

Ekranlar:
- [01-sonuclar-sandbox-yok.png](evidence/ekran-goruntuleri/01-sonuclar-sandbox-yok.png)
- [02-guvenlik-bulgulari.png](evidence/ekran-goruntuleri/02-guvenlik-bulgulari.png)

## 2. Mock runner ile (gerçek Docker DEĞİL)

`test_h7_02_execution.py` (23 test) ve `test_h7_02_api.py` (11 test) yürütme yolunu `FakeExecutor` ile sınar.
Container çıktısı betikle verilir; protokol, kayıt, durum makinesi ve API gerçek kodla çalışır. Tümü PASS.

Kapsanan senaryolar:
- tam akış;
- collection hatası;
- protokol ihlali;
- eksik sonuç;
- toplam zaman aşımı;
- yeniden teslim ve idempotency;
- bayat çalışma;
- kuyruk hatası;
- davranışsal bulgu;
- `check --deploy` → VERIFIED;
- `check --deploy` araç hatası;
- ETA.

## 3. Toplamlar

| Paket | Sonuç |
|---|---|
| H7-02 backend testleri (`core/tests/test_h7_02_*.py`) | **117 passed, 1 skipped** (gerçek Docker) |
| Tüm backend (`python -m pytest`, tek nihai koşu) | **1023 passed, 1 failed, 4 skipped**. 1 FAIL: H6-02 sözleşme testi yeni eklemeli alanları (`execution`, `security`) bilmiyordu. Test, H7-01'deki gibi açıkça güncellendi ve dosya yeniden koşturuldu (7 passed) |
| `makemigrations --check` | Değişiklik yok |
| Frontend vitest | **40 dosya, 310 test passed** (H7-02 bloğu: 6 test) |
| Frontend `tsc -b` + `vite build` | Hatasız |
| Ruff (H7-02 dosyaları, `--select F,E9`) | Temiz. Kalan 3 F811 önceden var olan H6-02 fixture kalıbı |

ESLint projede yapılandırılmamış (`npm run lint` betiği yok).

## 4. Tek nihai regresyon (gerçek)

| Paket | Sonuç | Kanıt |
|---|---|---|
| E2E H7-02 | 8/8 PASS | `evidence/e2e-sonuclari.json` |
| E2E H7-01 | 20/20 PASS (MVP-11 güncellendi: bulgular sekmesi artık "Araç durumları" gösterir) | `evidence/regresyon/h7-01-e2e-sonuclari.json` |
| E2E H5-03 | 30/30 PASS | `evidence/regresyon/h5-03-e2e-sonuclari.json` |
| H6-02 betiği (Groq yok) | 12/12 PASS | `evidence/regresyon/h6-02-*.json` |
| H6-06 betiği (Groq yok) | 16/16 PASS (ground truth ve kaynak SHA-256 değişmedi) | `evidence/regresyon/h6-06-*.json` |
| H6-07 betiği (Groq yok) | 13/13 PASS (referanslar değişmedi) | `evidence/regresyon/h6-07-*.json` |

Regresyon koşularının üzerine yazdığı H5-03, H6 ve H7-01 kanıt dosyaları `git checkout` ile özgün hâllerine
döndürüldü. Yeni çıktıların kopyaları `evidence/regresyon/` altında.

Gerçek Groq çağrısı yapılmadı (yeniden deneme yasak; gerek yok).

## 5. E2E sırasında bulunan ve düzeltilen sorun

- **Belirti:** İlk E2E koşusunda `/findings/` 500 döndü ve statik tarama "başarısız" kaydedildi.
- **Neden:** Geliştirme veritabanında `0007` migration'ı uygulanmamıştı (`column security_findings.confidence does not exist`). Kod hatası değil, ortam eksikliği.
- **Çözüm:** `migrate` çalıştırıldı.
- **Doğrulama:** Bu koşu, tarama çökmesinin "bulgu yok" gibi görünmediğini de gösterdi: araç durumu `static_scan: TOOL_ERROR` olarak kaydedildi.
- **Kalan eksik:** Sunucunun yanıtı 500 idi. Ayrıntı: [devir-notlari.md §3](devir-notlari.md).

# H7-02 — Güvenlik Analizi ve Test Yürütme MVP Akışının Entegrasyonu (Issue #53)

> **Durum: tamamlandı — gerçek Docker kanıtıyla.** İlk teslimde Docker daemon olmadığı için gerçek sandbox
> kanıtı ENGELLİ kalmıştı. Bu turda gerçek doğrulama GitHub tarafından barındırılan Linux runner'larında, zorunlu
> (SKIP = FAIL) gerçek Docker testleri ve gerçek Docker + Celery + PostgreSQL + Redis + Chromium E2E'siyle yapıldı:
> [`mvp-integration`](../../../.github/workflows/mvp-integration.yml), run
> [47130332432](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47130332432).
> Bilinen sınırlılıklar (sonuç protokolünün güven sınırı, demo fixture kusuru, sabit bağımlılık kümesi):
> [devir-notlari.md](devir-notlari.md) §3.

## Belgeler

| Belge | İçerik |
|---|---|
| [izlenebilirlik.md](izlenebilirlik.md) | Issue maddeleri (T01–T46), kabul kriterleri (AC01–AC20) ve İST → kod/test/kanıt |
| [test-sonuclari.md](test-sonuclari.md) | Otomatik testler, gerçek E2E, regresyon. Mock ve gerçek sonuçlar ayrı listelenir |
| [guvenlik-kurallari.md](guvenlik-kurallari.md) | Sandbox kısıtları, sınıflandırma, OWASP eşleştirme, gizlilik kuralları |
| [devir-notlari.md](devir-notlari.md) | Engelli kriterler, Docker ortamında doğrulama adımları, H7-05'e devredilen sorunlar |
| [evidence/gercek-docker/](evidence/gercek-docker/) | Gerçek Docker kanıtları (CI artifact'ından): izolasyon, sonuç kategorileri, OOM/zaman aşımı, canlı ilerleme, `check --deploy`, E2E, API örnekleri, ekranlar |
| [evidence/](evidence/) | İlk teslimin (sandbox kapalı) E2E sonuçları, API örnekleri, ekran görüntüleri, regresyon çıktıları |

## Mimari

```
POST /analysis-runs/            → Celery: generate_tests_for_analysis
   ANALYZING → AST (H6-07) ─┬─ statik güvenlik taraması (Bandit + Django checklist + AST erişim kanıtı)
                            │    • üretimden bağımsız; üretim başarısız olsa da çalışır (finally)
                            └─ test üretimi (H6-01/H6-04) → GENERATED
   SANDBOX.ENABLED=false → execution.state = UNAVAILABLE (sahte PASS/FAIL yok; çalışma GENERATED kalır)
   SANDBOX.ENABLED=true  → prepare_execution → Celery: run_test_execution (acks_late)

run_test_execution (worker; güvenilmeyen kodu IMPORT ETMEZ)
   EXECUTING ─ çalışma alanı (tk-run-<id>-*, yalnızca güvenli dosyalar, sembolik bağ yok, boyut sınırlı)
            ─ docker run (sabit argv: --network none, --read-only, tmpfs /tmp noexec, --cap-drop ALL,
              no-new-privileges, --user 10001, --pids-limit, --memory, --cpus, socket/env aktarımı yok)
            ─ pytest + tk_pytest_plugin → stdout protokolü "@@TK1 <nonce> <json>" (nonce stdin'den)
            ─ olaylar doğrulanır → TestExecution satırları canlı yazılır (PENDING→RUNNING→PASS/FAIL/…)
   SCANNING  ─ manage.py check --deploy (aynı sandbox) + davranışsal kanıt (güvenlik testlerinin FAIL'leri)
   COMPLETED (test FAIL'i çalışmayı FAILED yapmaz; FAILED yalnızca teknik hata)
```

## Yeni / değişen API'ler (H6-02 hata sözleşmesi korunur)

| Uç | Açıklama |
|---|---|
| `GET /api/analysis-runs/{id}/` | Eklemeli alanlar: `execution` (durum, sayımlar, yüzde, `eta_seconds`, güvenli mesaj, izolasyon kanıtı) ve `security` (araç durumları, sınıf/önem/kaynak dağılımı) |
| `POST /api/analysis-runs/{id}/execute/` | Gövde **kabul etmez** (400): image/komut/mount/env API'den verilemez. 202 / 409 `execution_not_allowed`, `active_run_exists`, `no_executable_tests` / 503 `sandbox_unavailable`, `queue_unavailable` |
| `GET /api/analysis-runs/{id}/executions/` | Test bazında satırlar; `?attempt=latest\|<n>`, `?status=` (doğrulanır) |
| `GET /api/analysis-runs/{id}/findings/` | Bulgular; `?classification=`, `?severity=`, `?source=` (doğrulanır), öneri ve kanıt dahil |

Başka kullanıcının çalışması için tüm uçlar **404**, anonim istek **401** döner. Gerçek istek/yanıt örnekleri:
[evidence/api-ornekleri.json](evidence/api-ornekleri.json) (gerçek E2E'den, token redakte). OpenAPI:
`docs/api/openapi.yaml`.

## Çalıştırma

```bash
# backend testleri (mock runner + gerçek Bandit + gerçek pytest eklenti testleri)
cd backend && python -m pytest core/tests/test_h7_02_*.py
# gerçek uçtan uca (PostgreSQL + Redis + Celery + Vite + Chromium; sandbox KAPALI)
bash e2e/h7-02/run.sh
# GERÇEK Docker izolasyon testleri (Docker bulunan ortamda; CI'da zorunlu)
docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
cd backend && TK_REAL_DOCKER=1 TK_REQUIRE_REAL_DOCKER=1 python -m pytest core/tests/test_h7_02_real_docker.py -v
# GERÇEK Docker uçtan uca (sandbox AÇIK; 3 kontrollü proje)
bash e2e/h7-02/run_sandbox.sh
```

Sandbox'ı etkinleştirme (yalnızca Docker'a yetkili, güvenilir bir worker hostunda): `SANDBOX_ENABLED=true`,
`SANDBOX_IMAGE=testkalkan-sandbox:h7-02`. Limitler ortam değişkeniyle **yalnızca sabit üst sınırların altında**
ayarlanabilir (`HARD_CAPS`); API'den hiçbir limit veya Docker seçeneği değiştirilemez.

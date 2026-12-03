# E2E — H7-02 (Issue #53)

```bash
bash e2e/h7-02/run.sh
```

Altyapı:
- Gerçek PostgreSQL ve geçici Redis (port 6392).
- Celery worker (solo), Django runserver, Vite, Playwright Chromium.
- H5-03 test kullanıcıları (A/B) ve PostgreSQL sondası yeniden kullanılır.
- LLM çağrısı yok (RULE_BASED).

**Sandbox KAPALI** (`SANDBOX_ENABLED=false`): bu E2E gerçek Docker yürütmesini kanıtlamaz. Doğruladıkları:

| Adım | Doğrulama |
|---|---|
| H702-01 | Demo ZIP + referans JSON → analiz GENERATED; TestExecution oluşmaz |
| H702-02 | `execution.state=UNAVAILABLE`, ETA ve sayım null; Bandit, checklist ve AST araçları OK |
| H702-03 | Bulgular: yalnızca OWASP API 2023 veya null; VERIFIED yok; sır veya host yolu yok; öneri var; filtreler; 400 `validation_error` |
| H702-04 | `execute/` 503 `sandbox_unavailable`; gövde 400; DB değişmez |
| H702-05/06 | Sonuçlar ve bulgular ekranları (ekran görüntüleri `docs/integration/h7-02/evidence/ekran-goruntuleri/`) |
| H702-07 | Kullanıcı B 404, anonim 401 |

Çıktılar `docs/integration/h7-02/evidence/` altına yazılır.

## Gerçek Docker E2E (sandbox AÇIK)

```bash
docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
bash e2e/h7-02/run_sandbox.sh
```

`run_e2e_sandbox.cjs` gerçek Docker daemon, Celery worker, PostgreSQL, Redis, Vite ve Chromium ile çalışır.
Yürütme üretimden sonra otomatik başlar (`SANDBOX_AUTO_EXECUTE`).

| Adım | Doğrulama |
|---|---|
| H702D-00 | Docker daemon, image, sandbox etkin, başlangıçta yetim container yok |
| H702D-01/02 | Demo ZIP + referans (arayüz) → ANALYZING → EXECUTING → SCANNING → COMPLETED; 200 ms API anlık görüntüleriyle canlı sayım ve ETA (yetersiz veride null) |
| H702D-03 | Her satır uç durumda; süreler PostgreSQL'de; ERROR satırlarında tür, kaynak ve özet; hedef dosyadan doğan hata TARGET_APP |
| H702D-04 | Bandit, checklist, AST, `check --deploy` OK; VERIFIED yalnızca yürütme kanıtıyla; tekilleştirme; sır yok |
| H702D-05 | Sonuç ve bulgu ekranları; yenilemede kalıcı |
| H702D-06 | `kutuphane_api` (H6-06): gerçek yürütme, PASS |
| H702D-06B | Orijinal `sample_app`: gerçek PASS + FAIL; davranışsal VERIFIED (BOLA, API1:2023); 5 metot hedefe ulaştı |
| H702D-07 | Tamamlanmış analiz yeniden yürütülemez (409); görevin gerçek yeniden teslimi kayıt çoğaltmaz |
| H702D-08 | Kullanıcı B 404, anonim 401 |
| H702D-09 | Yetim container/çalışma alanı yok |

DB sondası: `sandbox_probe.py` (salt okunur; `redeliver` yalnızca görevi yeniden yayınlar).

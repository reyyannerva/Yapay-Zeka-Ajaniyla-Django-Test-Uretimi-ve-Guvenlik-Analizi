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

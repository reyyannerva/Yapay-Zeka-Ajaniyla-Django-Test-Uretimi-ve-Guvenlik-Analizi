# H7-01 / #52 — Gerçek uçtan uca MVP testi

Bu test şu bileşenlerle çalışır: PostgreSQL, Django/DRF, geçici Redis, gerçek Celery worker, Vite ve Chromium (Playwright). API taklidi yoktur. H5-03 altyapısı yeniden kullanılır:

- `e2e/h5-03/create_test_users.py`: rastgele parolalar, `0600` izinli geçici dosyaya yazılır;
- `e2e/h5-03/db_probe.py`: PostgreSQL sondası.

```bash
bash e2e/h7-01/run.sh
```

İsteğe bağlı olarak tek bir sınırlı gerçek Groq koşusu eklenebilir. Anahtar ortam proxy'si tarafından enjekte edilir; betik anahtar okumaz veya yazmaz.

```bash
E2E_REAL_GROQ=1 bash e2e/h7-01/run.sh
```

**LLM ortamı (dış çağrı yok):**

- Groq ve Gemini anahtarsızdır, yani "yapılandırılmamış" görünür.
- Ollama kapalı bir yerel porta (`127.0.0.1:9`) yönlendirilir, yani "yapılandırılmış ama erişilemez" olur.

Bu sayede fallback ve FAILED yolları gerçek worker'da belirlenimci olarak oluşur.

**Çıktılar:**

- `docs/integration/h7-01/evidence/e2e-sonuclari.json`
- `docs/integration/h7-01/evidence/api-ornekleri.json`
- `docs/integration/h7-01/evidence/ekran-goruntuleri/`

Hata durumunda tanı ekran görüntüsü `E2E_WORK_DIR/fail-<adım>.png` yoluna yazılır.

Senaryolar ve sonuçlar: `docs/integration/h7-01/test-sonuclari.md`.

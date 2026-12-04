# MVP Çalıştırma Kılavuzu (H7-06)

Bu kılavuz MVP'nin **bugünkü çok servisli** kurulumunu anlatır. Docker Compose ile tek komutla kurulum henüz
yoktur (EK-10, Hafta 8: #58, #59, #62, #63). Komutlar depodaki betiklerden ve CI iş akışından
(`.github/workflows/mvp-integration.yml`) alınmıştır.

## 1. Ortam gereksinimleri

| Bileşen | Sürüm / not |
|---|---|
| İşletim sistemi | **Linux önerilir** (CI: GitHub `ubuntu-latest`). Windows'ta tam akış için Docker Desktop + WSL2 gerekir. |
| Python | 3.12 (`backend/requirements.txt`) |
| Node.js | 22 (`frontend/`, `npm ci`) |
| PostgreSQL | 16 |
| Redis | 7 (Celery broker) |
| Docker | Sandbox image'ı için erişilebilir daemon (yalnızca test yürütmesi için) |
| Tarayıcı | Güncel Chromium/Chrome/Firefox |
| LLM (isteğe bağlı) | Groq/Gemini anahtarı veya yerel Ollama; olmadan kural tabanlı yöntem tam çalışır |

**Sunum makinesi durumu:** Proje geliştirme bilgisayarında Docker ve WSL2 yoktur, sanallaştırma kapalıdır.
Bu nedenle tam akış (Docker yürütmesi dahil) o makinede **çalıştırılamaz**. Doğrulanmış yol GitHub Actions Linux
ortamıdır. Canlı demo için yukarıdaki gereksinimleri karşılayan bir Linux makinesi veya Docker Desktop kurulu bir
Windows makinesi gerekir (bkz. [alternatif-demo-akislari.md](alternatif-demo-akislari.md)).

## 2. Ortam değişkenleri

`backend/.env.example` → `backend/.env` olarak kopyalayın ve değerleri doldurun. **`.env` dosyasını repoya
eklemeyin.** Gizli değerler yalnızca yerel `.env` dosyasında veya CI gizli değişkenlerinde tutulur.

| Grup | Değişkenler |
|---|---|
| Django | `DJANGO_SECRET_KEY=<rastgele>`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` |
| PostgreSQL | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD=<yerel>`, `POSTGRES_HOST`, `POSTGRES_PORT` |
| Kimlik doğrulama | `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`, `AXES_FAILURE_LIMIT` (3), `AXES_COOLOFF_MINUTES` (15) |
| E-posta | `EMAIL_BACKEND` (varsayılan konsol), `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD=<yerel>`, `FRONTEND_PASSWORD_RESET_URL` |
| Celery | `CELERY_BROKER_URL=redis://127.0.0.1:6379/0`, `CELERY_RESULT_BACKEND` (aynı), `CELERY_TASK_ALWAYS_EAGER=false` |
| LLM | `LLM_DEFAULT_PROVIDER`, `LLM_REQUEST_TIMEOUT`, `GROQ_API_KEY=<isteğe bağlı>`, `GROQ_MODEL`, `GEMINI_API_KEY=<isteğe bağlı>`, `GEMINI_MODEL`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_ALLOWED_MODELS` |
| Sandbox | `SANDBOX_ENABLED=true`, `SANDBOX_AUTO_EXECUTE=true`, `SANDBOX_IMAGE=testkalkan-sandbox:h7-02`, `SANDBOX_WORK_ROOT=<yazılabilir dizin>`, `SANDBOX_TOTAL_TIMEOUT_S`, `SANDBOX_PER_TEST_TIMEOUT_S`, `SANDBOX_MEMORY_MB`, `SANDBOX_PIDS` |

Not: `CELERY_RESULT_BACKEND`, `*_ALLOWED_MODELS` ve `SANDBOX_*` değişkenleri `.env.example` dosyasında yer
almaz. Değerler CI iş akışında ve `e2e/h7-02/run_sandbox.sh` içinde görülebilir; `.env.example` güncellemesi Hafta
8 dağıtım görevine (#62) devredilmiştir.

`frontend/.env` için yalnızca `VITE_API_BASE_URL=http://localhost:8000` gerekir (gizli değer yazılmaz).

## 3. Kurulum

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py check

# Frontend
cd ../frontend && npm ci

# Sandbox image'ı (Docker gerekir)
cd .. && docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
```

## 4. Servisleri başlatma (ayrı terminaller)

```bash
redis-server --port 6379                                                   # 1) broker
cd backend && celery -A config worker --pool=solo --loglevel=INFO          # 2) Celery worker
cd backend && python manage.py runserver 127.0.0.1:8000                    # 3) API
cd frontend && VITE_API_BASE_URL=http://127.0.0.1:8000 npx vite --port 5173  # 4) arayüz
```

**Sağlık kontrolü:**
- `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/api/auth/me/` → `401` (API çalışıyor, kimlik doğrulama istiyor).
- `redis-cli ping` → `PONG`.
- Worker logunda `ready.` satırı.
- `docker image inspect testkalkan-sandbox:h7-02` başarılı.
- `http://localhost:5173/login` açılıyor.

## 5. Demo verisi ve hesaplar

```bash
# Kontrollü hesaplar: e2e_kullanici_a / _b / _c (example.test). Parolalar rastgele üretilir ve YALNIZCA
# verilen dosyaya yazılır; repoya veya loga yazılmaz. Kilit kayıtları sıfırlanır.
cd backend && python ../e2e/h5-03/create_test_users.py /tmp/demo-creds.json
```

- **Ana demo projesi:** `experiments/h7_03_surprise_inputs/fixtures/destek_api` klasörünü ZIP'leyin (kök klasör adı
  `destek_api/`). Referans: `experiments/h7_03_surprise_inputs/references/destek_api.json`. Bu dosyalar
  değiştirilmez.
- **Yedek demo projesi:** `docs/demo/h7-05/demo-verileri/ornek-proje.zip` + `referans-gereksinimler.json`.
- **Hesap kilidi gösterimi** için ayrı hesap (`e2e_kullanici_c`) kullanın; ana demo hesabını kilitlemeyin.
- **Şifre sıfırlama** için yerel SMTP yakalayıcı: `python e2e/h5-03/smtp_catcher.py --port 1025 --out /tmp/demo-mail`
  (e-postalar yalnızca `.eml` dosyası olarak yazılır, dışarı gönderilmez) ve `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`,
  `EMAIL_HOST=127.0.0.1`, `EMAIL_PORT=1025`, `EMAIL_USE_TLS=false`.

## 6. Analiz çalıştırma (arayüz)

1. `/login` → giriş.
2. `/projects/new` → proje adı + ZIP → **Projeyi yükle**.
3. Proje sayfası → **JSON yükle** → referans dosyası → **Doğrula ve kaydet**.
4. **Analiz başlat** formu → Yöntem (Kural tabanlı / LLM / Hibrit) → (LLM için) sağlayıcı ve model → fallback
   seçeneği → **Analiz başlat**.
5. `/analyses/<id>/summary` (**Özet**) → canlı durum, ilerleme ve ETA; sekmeler: **Kaynak kod analizi**,
   **Üretilen testler**, **Test sonuçları**, **Güvenlik bulguları**. Rapor sekmesi henüz rapor üretmez (EK-09).

## 7. Otomatik prova (doğrulanmış yol)

```bash
# Gerçek PostgreSQL + Redis + Celery + Docker + Chromium; LLM çağrısı yok.
bash e2e/h7-06/run.sh       # H7-06 demo provası (ana demo projesi)
bash e2e/h7-02/run_sandbox.sh  # H7-02 sandbox E2E
```

Ortam değişkenleri: `POSTGRES_*` (çalışan PostgreSQL), `DJANGO_SECRET_KEY`. CI'da her PR'da çalışır.

## 8. Kapatma ve temizlik

Terminalleri `Ctrl+C` ile kapatın. Artık sandbox container'ı kalmadığını doğrulayın:
`docker ps -a --filter label=testkalkan.role=sandbox` boş olmalıdır. Demo projeleri arayüzden veya API'den
silinebilir (`DELETE /api/projects/<id>/`).

## 9. Sık karşılaşılan sorunlar

| Belirti | Neden / çözüm |
|---|---|
| Analiz `QUEUED` durumunda kalıyor | Worker çalışmıyor veya `CELERY_BROKER_URL` yanlış. Worker logunu kontrol edin. |
| Testler "çalıştırılmadı" görünüyor | `SANDBOX_ENABLED`/`SANDBOX_AUTO_EXECUTE` kapalı veya Docker erişilemez. Sahte sonuç üretilmez. |
| Giriş "Çok fazla başarısız deneme" | Hesap 15 dk kilitli. `create_test_users.py` kilidi sıfırlar. |
| LLM analizi `FAILED` + sağlayıcı hata kodu | Anahtar yok, kota bitti veya Ollama yok. Fallback açıksa kural tabanlıya geçilir ve bu açıkça gösterilir. |
| Docker yok (Windows) | Tam yürütme yapılamaz; [alternatif-demo-akislari.md](alternatif-demo-akislari.md) Plan B/C. |

#!/usr/bin/env bash
# H5-03 / #41 gerçek uçtan uca entegrasyon testleri: PostgreSQL + Django/DRF + Redis + Celery worker + Vite +
# Chromium + SMTP yakalayıcı.
# Ön koşullar: backend/.env içinde PostgreSQL bağlantısı, backend bağımlılıkları (+ aiosmtpd), frontend
# bağımlılıkları ve Playwright (Chromium). Ayrıntı: e2e/h5-03/README.md
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
WORK="${E2E_WORK_DIR:-$(mktemp -d)}"
PIDS=()
# Her yardımcı süreç kendi süreç grubunda başlatılır (setsid); temizlikte grubun tamamı durdurulur
# (ör. npx → vite alt süreçleri geride kalmaz). Yalnızca bu betiğin başlattığı süreçler etkilenir.
cleanup() { for pid in "${PIDS[@]}"; do kill -TERM -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT

# H6-01 sonrası analiz oluşturma görevi Celery'ye yayınlar: testler gerçek broker ister.
# Ayrı portta, kalıcılığı kapalı, geçici bir Redis başlatılır (çalışan başka Redis'e dokunulmaz).
REDIS_PORT="${E2E_REDIS_PORT:-6390}"
if redis-cli -p "$REDIS_PORT" ping >/dev/null 2>&1; then
  echo "E2E Redis portu $REDIS_PORT kullanımda; E2E_REDIS_PORT ile boş bir port seçin." >&2
  exit 3
fi
mkdir -p "$WORK/redis"
setsid redis-server --port "$REDIS_PORT" --bind 127.0.0.1 --save "" --appendonly no --dir "$WORK/redis" \
  > "$WORK/redis.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 40); do redis-cli -p "$REDIS_PORT" ping 2>/dev/null | grep -q PONG && break; sleep 0.25; done
redis-cli -p "$REDIS_PORT" ping | grep -q PONG || { echo "E2E Redis başlamadı" >&2; exit 3; }

python "$HERE/make_fixtures.py" --out "$WORK/fixtures"
(cd "$ROOT/backend" && python "$HERE/create_test_users.py" "$WORK/creds.json")

setsid python "$HERE/smtp_catcher.py" --port 1025 --out "$WORK/mail" > "$WORK/smtp.log" 2>&1 &
PIDS+=($!)
setsid bash -c 'cd "$1/frontend" && VITE_API_BASE_URL=http://127.0.0.1:8000 exec npx vite --port 5173 --strictPort' _ "$ROOT" > "$WORK/vite.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 60); do curl -sf -o /dev/null http://localhost:5173/login && break; sleep 0.5; done

# Test ortamı ayarları (yalnızca bu süreç için; üretim varsayılanları değişmez):
# - E-posta gerçek SMTP ile yerel yakalayıcıya gider.
# - Access süresi 1 dk: token yenileme gerçek süre dolumuyla test edilir.
# - Giriş istek sınırı yükseltilir: tek IP'den çok sayıda test girişi yapılır (kilit politikası değişmez: 3/15 dk).
# - Broker yukarıdaki geçici Redis'tir; worker'ı run_e2e.cjs başlatır.
# - LLM anahtarları boşaltılır: HYBRID analiz kural tabanlı fallback ile üretilir (ücretli/dış çağrı yok,
#   sonuç belirlenimci). Fallback'in uygulandığı kayıtta doğrulanır.
BROKER="redis://127.0.0.1:${REDIS_PORT}/0"
export E2E_BACKEND_ENV='{"EMAIL_BACKEND":"django.core.mail.backends.smtp.EmailBackend","EMAIL_HOST":"127.0.0.1","EMAIL_PORT":"1025","EMAIL_USE_TLS":"false","JWT_ACCESS_MINUTES":"1","LOGIN_THROTTLE_RATE":"200/min","CELERY_BROKER_URL":"'"$BROKER"'","CELERY_RESULT_BACKEND":"'"$BROKER"'","CELERY_TASK_ALWAYS_EAGER":"false","GROQ_API_KEY":"","GEMINI_API_KEY":"","OLLAMA_BASE_URL":""}'
export E2E_WORK_DIR="$WORK" E2E_CREDS="$WORK/creds.json" E2E_FIXTURES="$WORK/fixtures" E2E_MAIL_DIR="$WORK/mail"
NODE_PATH="${NODE_PATH:-$(npm root -g)}" node "$HERE/run_e2e.cjs"

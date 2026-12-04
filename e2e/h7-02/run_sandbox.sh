#!/usr/bin/env bash
# H7-02 / #53 GERÇEK Docker sandbox E2E: PostgreSQL + Django/DRF + Redis + Celery worker + Docker + Vite + Chromium.
# Ön koşul: erişilebilir Docker daemon ve sandbox image'ı:
#   docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
# LLM çağrısı yok (RULE_BASED; anahtarlar boş). Ayrıntı: e2e/h7-02/README.md
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
H503="$ROOT/e2e/h5-03"
WORK="${E2E_WORK_DIR:-$(mktemp -d)}"
IMAGE="${SANDBOX_IMAGE:-testkalkan-sandbox:h7-02}"
PIDS=()
cleanup() { for pid in "${PIDS[@]}"; do kill -TERM -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT

docker version --format '{{.Server.Version}}' >/dev/null || { echo "Docker daemon erişilemez" >&2; exit 3; }
docker image inspect "$IMAGE" >/dev/null || { echo "Sandbox image yok: $IMAGE" >&2; exit 3; }

REDIS_PORT="${E2E_REDIS_PORT:-6394}"
if redis-cli -p "$REDIS_PORT" ping >/dev/null 2>&1; then
  echo "E2E Redis portu $REDIS_PORT kullanımda; E2E_REDIS_PORT ile boş bir port seçin." >&2
  exit 3
fi
mkdir -p "$WORK/redis" "$WORK/sandbox"
setsid redis-server --port "$REDIS_PORT" --bind 127.0.0.1 --save "" --appendonly no --dir "$WORK/redis" \
  > "$WORK/redis.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 40); do redis-cli -p "$REDIS_PORT" ping 2>/dev/null | grep -q PONG && break; sleep 0.25; done
redis-cli -p "$REDIS_PORT" ping | grep -q PONG || { echo "E2E Redis başlamadı" >&2; exit 3; }

(cd "$ROOT/backend" && python "$H503/create_test_users.py" "$WORK/creds.json")

setsid bash -c 'cd "$1/frontend" && VITE_API_BASE_URL=http://127.0.0.1:8000 exec npx vite --port 5173 --strictPort' _ "$ROOT" > "$WORK/vite.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 60); do curl -sf -o /dev/null http://localhost:5173/login && break; sleep 0.5; done

BROKER="redis://127.0.0.1:${REDIS_PORT}/0"
# Sandbox AÇIK: worker yalnızca sabit argv ile docker CLI'yi çağırır; container'a socket/env/sır aktarılmaz.
export E2E_BACKEND_ENV='{"LOGIN_THROTTLE_RATE":"200/min","CELERY_BROKER_URL":"'"$BROKER"'","CELERY_RESULT_BACKEND":"'"$BROKER"'","CELERY_TASK_ALWAYS_EAGER":"false","GROQ_API_KEY":"","GEMINI_API_KEY":"","OLLAMA_BASE_URL":"http://127.0.0.1:9","LLM_REQUEST_TIMEOUT":"10","SANDBOX_ENABLED":"true","SANDBOX_AUTO_EXECUTE":"true","SANDBOX_IMAGE":"'"$IMAGE"'","SANDBOX_WORK_ROOT":"'"$WORK/sandbox"'"}'
export E2E_WORK_DIR="$WORK" E2E_CREDS="$WORK/creds.json"
# E2E_SCRIPT: aynı gerçek altyapıyla başka bir senaryo çalıştırmak için (ör. H7-06 demo provası).
NODE_PATH="${NODE_PATH:-$(npm root -g)}" node "${E2E_SCRIPT:-$HERE/run_e2e_sandbox.cjs}"

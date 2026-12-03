#!/usr/bin/env bash
# H7-03 / #54 — gerçek MVP ile sürpriz girdi değerlendirmesi (GitHub Actions'ta çalıştırılır).
#   bash run_ci.sh deterministic|llm
# Ön koşul: PostgreSQL (POSTGRES_* ortamı), migrate edilmiş şema, Docker daemon + sandbox image, redis-server,
# backend/frontend bağımlılıkları; llm kipi için 127.0.0.1:11434'te gerçek Ollama.
set -euo pipefail
MODE="${1:-deterministic}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
WORK="${E2E_WORK_DIR:-$(mktemp -d)}"
IMAGE="${SANDBOX_IMAGE:-testkalkan-sandbox:h7-02}"
PIDS=()
cleanup() { for pid in "${PIDS[@]}"; do kill -TERM -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT

docker version --format '{{.Server.Version}}' >/dev/null || { echo "Docker daemon erişilemez" >&2; exit 3; }
docker image inspect "$IMAGE" >/dev/null || { echo "Sandbox image yok: $IMAGE" >&2; exit 3; }
REDIS_PORT="${E2E_REDIS_PORT:-6395}"
mkdir -p "$WORK/redis" "$WORK/sandbox"
setsid redis-server --port "$REDIS_PORT" --bind 127.0.0.1 --save "" --appendonly no --dir "$WORK/redis" > "$WORK/redis.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 40); do redis-cli -p "$REDIS_PORT" ping 2>/dev/null | grep -q PONG && break; sleep 0.25; done
(cd "$ROOT/backend" && python "$ROOT/e2e/h5-03/create_test_users.py" "$WORK/creds.json")
if [ "$MODE" = "deterministic" ]; then
  setsid bash -c 'cd "$1/frontend" && VITE_API_BASE_URL=http://127.0.0.1:8000 exec npx vite --port 5173 --strictPort' _ "$ROOT" > "$WORK/vite.log" 2>&1 &
  PIDS+=($!)
  for _ in $(seq 1 60); do curl -sf -o /dev/null http://localhost:5173/login && break; sleep 0.5; done
  OLLAMA_URL="http://127.0.0.1:9"     # erişilemez adres: yapılandırma/bağlantı hatası senaryoları
  MODEL="llama3"; ALLOWED="llama3"
else
  MODEL="${H703_OLLAMA_MODEL:-qwen2.5-coder:1.5b}"
  OLLAMA_URL="http://127.0.0.1:11434"
  ALLOWED="$MODEL,olmayan-model:0.5b"
fi
BROKER="redis://127.0.0.1:${REDIS_PORT}/0"
export E2E_BACKEND_ENV='{"LOGIN_THROTTLE_RATE":"500/min","CELERY_BROKER_URL":"'"$BROKER"'","CELERY_RESULT_BACKEND":"'"$BROKER"'","CELERY_TASK_ALWAYS_EAGER":"false","GROQ_API_KEY":"","GEMINI_API_KEY":"","OLLAMA_BASE_URL":"'"$OLLAMA_URL"'","OLLAMA_MODEL":"'"$MODEL"'","OLLAMA_ALLOWED_MODELS":"'"$ALLOWED"'","LLM_REQUEST_TIMEOUT":"600","JWT_ACCESS_MINUTES":"240","SANDBOX_ENABLED":"true","SANDBOX_AUTO_EXECUTE":"true","SANDBOX_IMAGE":"'"$IMAGE"'","SANDBOX_WORK_ROOT":"'"$WORK/sandbox"'"}'
export E2E_WORK_DIR="$WORK" E2E_CREDS="$WORK/creds.json"
NODE_PATH="${NODE_PATH:-$(npm root -g)}" node "$HERE/evaluate.cjs" "$MODE"

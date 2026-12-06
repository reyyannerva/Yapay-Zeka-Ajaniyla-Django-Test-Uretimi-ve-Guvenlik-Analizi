#!/usr/bin/env bash
# Kullanım (depo kökünden, Git Bash/Linux):
#   experiments/pdq_local_runner/run.sh <db_adı> <komut...>
# Örnek: experiments/pdq_local_runner/run.sh tk_lin_test python -m pytest -q
# Ortam: PG (host:55432), Ollama (host:11434). Sandbox çalışma dizini Docker ana makinesinde /tmp/tk-sandbox
# (koşucu ve sandbox konteynerleri aynı yolu görür). Ek ortam değişkenleri PDQ_ENV dosyasından okunur (isteğe bağlı).
set -euo pipefail
db="$1"; shift
repo="${PDQ_REPO:-$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)}"
extra=()
[ -n "${PDQ_ENV:-}" ] && extra=(--env-file "$PDQ_ENV")
# Sağlayıcı anahtarları varsayılan olarak boştur; PDQ_ENV anahtarı içeriyorsa -e ile ezilmez (docker'da -e önceliklidir).
keys=()
for k in GROQ_API_KEY GEMINI_API_KEY; do
  if [ -z "${PDQ_ENV:-}" ] || ! grep -q "^$k=" "$PDQ_ENV" 2>/dev/null; then keys+=(-e "$k="); fi
done
MSYS_NO_PATHCONV=1 docker run --rm \
  -v "$repo:/repo" -v /var/run/docker.sock:/var/run/docker.sock -v /tmp/tk-sandbox:/tmp/tk-sandbox \
  -v "${PDQ_OUT:-$repo/../pdq-out}:/out" \
  --add-host host.docker.internal:host-gateway \
  -e POSTGRES_DB="$db" -e POSTGRES_USER=testkalkan_ci -e POSTGRES_PASSWORD=ci-only-ephemeral-db-password \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=55432 \
  -e DJANGO_DEBUG=true -e DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,testserver \
  -e DJANGO_SECRET_KEY=local-linux-runner-only-not-a-secret-0123456789abcdef \
  "${keys[@]}" -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e SANDBOX_WORK_ROOT=/tmp/tk-sandbox -e SANDBOX_IMAGE=testkalkan-sandbox:h7-02 \
  "${extra[@]}" testkalkan-pdq-runner:local "$@"

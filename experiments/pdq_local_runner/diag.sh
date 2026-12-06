#!/usr/bin/env bash
# Tek tanı varyantını yerel Linux koşucusunda çalıştırır (audit_llm_diag/diagnose.py; gerçek ürün yolu + Docker sandbox).
# Kullanım: diag.sh <varyant> <yöntem> <istem|-> <referans_filtresi> <sağlayıcı> <model> <projeler> [tekrar_no]
# Örnek:    diag.sh direct-v6 DIRECT_LLM pytest_v6 true OLLAMA qwen2.5-coder:7b destek_api,ekipman_api,rota_api 1
# Çıktı: $PDQ_OUT/diag/<sağlayıcı_model>/<varyant>/r<tekrar>/diagnostic.json. GROQ anahtarı PDQ_SECRETS dosyasından
# (GROQ_API_KEY=...) okunur; değer yazdırılmaz ve kanıta girmez (diagnose.py sır deseni denetimi).
# Her koşu temiz bir veritabanında yapılır (varsa silinir, oluşturulur, migrate edilir): koşular birbirini etkilemez.
set -euo pipefail
variant="$1"; method="$2"; prompt="$3"; filter="$4"; provider="$5"; model="$6"; projects="$7"; rep="${8:-1}"
here="$(cd "$(dirname "$0")" && pwd)"
safe_model="${model//[:\/]/_}"
rel="diag/${provider,,}_${safe_model}/${variant}/r${rep}"
envf="$(mktemp)"; trap 'rm -f "$envf"' EXIT
{
  echo "CELERY_TASK_ALWAYS_EAGER=true"; echo "SANDBOX_ENABLED=true"; echo "SANDBOX_AUTO_EXECUTE=true"
  echo "LLM_REQUEST_TIMEOUT=600"; echo "DIAG_MODEL=$model"; echo "DIAG_PROVIDER=$provider"
  echo "DIAG_PROJECTS=$projects"; echo "DIAG_METHODS=$method"; echo "DIAG_VARIANT=$variant"
  if [ "$prompt" != "-" ]; then echo "LLM_PROMPT_VERSION=$prompt"; fi
  echo "GENERATION_DIRECT_LLM_REFERENCE_FILTER=$filter"
  # PDQ-4B: isteğe bağlı ek referans klasörü (konteyner yolu, ör. /repo/experiments/pdq_4b/references)
  if [ -n "${DIAG_EXTRA_REFERENCES:-}" ]; then echo "DIAG_EXTRA_REFERENCES=$DIAG_EXTRA_REFERENCES"; fi
  echo "OLLAMA_MODEL=$model"; echo "OLLAMA_ALLOWED_MODELS=$model"
  echo "GROQ_MODEL=$model"; echo "GROQ_ALLOWED_MODELS=$model"
  if [ "$provider" = "GROQ" ] && [ -n "${PDQ_SECRETS:-}" ]; then grep -E '^GROQ_API_KEY=' "$PDQ_SECRETS"; fi
} > "$envf"
db="tk_diag_$(echo "${safe_model}_${variant}_${rep}" | tr -c 'a-zA-Z0-9_\n' '_' | tr 'A-Z' 'a-z' | cut -c1-50)"
PDQ_ENV="$(cygpath -w "$envf" 2>/dev/null || echo "$envf")" "$here/run.sh" "$db" sh -c \
  "python ../experiments/pdq_local_runner/fresh_db.py && python manage.py migrate -v0 && python ../experiments/audit_llm_diag/diagnose.py /out/$rel"

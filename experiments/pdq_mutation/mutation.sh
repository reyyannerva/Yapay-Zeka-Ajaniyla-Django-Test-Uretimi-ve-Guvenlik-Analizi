#!/usr/bin/env bash
# PDQ-MUTATION: dondurulmuş mutantları dondurulmuş testlerle yerel Linux koşucusunda (ürünün Docker sandbox yolu) koşar.
# Kullanım: mutation.sh <çıktı_adı> [projeler] [test_manifestosu]   (ör. mutation.sh tam  veya  mutation.sh duman rota_api)
# test_manifestosu bu klasöre göreli; varsayılan frozen_tests.json.
# Çıktı: $PDQ_OUT/mutation/<çıktı_adı>/mutation_results.json. LLM çağrısı yapılmaz; her koşu temiz veritabanında.
set -euo pipefail
name="$1"; projects="${2:-}"; tests="${3:-frozen_tests.json}"
here="$(cd "$(dirname "$0")" && pwd)"
envf="$(mktemp)"; trap 'rm -f "$envf"' EXIT
{
  echo "CELERY_TASK_ALWAYS_EAGER=true"; echo "SANDBOX_ENABLED=true"; echo "SANDBOX_AUTO_EXECUTE=true"
} > "$envf"
db="tk_mut_$(echo "$name" | tr -c 'a-zA-Z0-9_\n' '_' | tr 'A-Z' 'a-z' | cut -c1-40)"
PDQ_ENV="$(cygpath -w "$envf" 2>/dev/null || echo "$envf")" "$here/../pdq_local_runner/run.sh" "$db" sh -c \
  "python ../experiments/pdq_local_runner/fresh_db.py && python manage.py migrate -v0 && \
   python ../experiments/pdq_mutation/run.py --inventory ../experiments/pdq_mutation/mutants.json \
     --tests ../experiments/pdq_mutation/$tests --out /out/mutation/$name --projects '$projects'"

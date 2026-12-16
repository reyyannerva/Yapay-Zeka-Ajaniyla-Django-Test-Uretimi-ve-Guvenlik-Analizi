#!/usr/bin/env bash
# Dağıtım öncesi doğrulama: desteklenen Docker Compose yapılandırması (H8-01) + mevcut doğrulama betikleri +
# sınırlı yük/eşzamanlılık ölçümü. Yalnızca yerel/CI yığını; dışarı açılmaz (backend yalnızca 127.0.0.1).
# Kullanım (depo kökü, .env hazır): bash e2e/predeploy/run.sh <çıktı_dizini>
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT="${1:?çıktı dizini}"
mkdir -p "$OUT"
PY="${PYTHON:-python}"

echo "=== 1) H8-01 Compose doğrulaması (temiz kurulum, E2E analiz, migration, kalıcılık, problar, SMTP)"
start=$(date +%s)
RC=0
# Bir adımın başarısızlığı sonraki ölçümleri engellemesin; her adımın çıkış kodu kaydedilir ve sonda toplu döner.
bash e2e/h8-01/run.sh --fresh 2>&1 | tee "$OUT/h8-01-run.log" | tail -40 || { echo "h8-01 çıkış kodu: $?" | tee -a "$OUT/timings.txt"; RC=1; }
echo "h8-01 süresi: $(( $(date +%s) - start )) sn" | tee -a "$OUT/timings.txt"
cp -r docs/deployment/h8-01/evidence "$OUT/h8-01-evidence"

echo "=== 2) Çok worker'lı refresh ve hız sınırı duman testi (PDQ-AUTH, değiştirilmeden)"
TK_U="smoke_$(openssl rand -hex 3)"; TK_P="$(openssl rand -base64 24 | tr -d '/+=')"
export TK_U TK_P
docker compose exec -T -e TK_U -e TK_P backend python manage.py shell -c \
  "import os; from django.contrib.auth import get_user_model; U=get_user_model(); u,_=U.objects.get_or_create(username=os.environ['TK_U']); u.set_password(os.environ['TK_P']); u.save()" >/dev/null
"$PY" e2e/pdq-auth/compose_smoke.py --base "http://127.0.0.1:${BACKEND_PORT:-8000}" --username "$TK_U" \
  --password "$TK_P" > "$OUT/compose-smoke.json" || { echo "compose_smoke çıkış kodu: $?" >> "$OUT/timings.txt"; RC=1; }
unset TK_P
echo "=== 3) Sınırlı yük ve eşzamanlılık"
sleep 65   # duman testinin giriş hız sınırı penceresi dolsun
start=$(date +%s)
"$PY" e2e/predeploy/load.py --base "http://127.0.0.1:${BACKEND_PORT:-8000}" --out "$OUT/load.json" || { echo "load çıkış kodu: $?" >> "$OUT/timings.txt"; RC=1; }
echo "yük süresi: $(( $(date +%s) - start )) sn" | tee -a "$OUT/timings.txt"
docker compose ps -a --format 'table {{.Service}}\t{{.State}}\t{{.Status}}' > "$OUT/compose-ps.txt"
exit "$RC"

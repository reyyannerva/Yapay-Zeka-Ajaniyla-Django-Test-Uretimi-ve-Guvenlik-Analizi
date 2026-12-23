#!/usr/bin/env bash
# H8-01 / #58 — Docker Compose dağıtımının uçtan uca doğrulaması ve kanıt üretimi.
#
# Depo kökünde, .env hazırken çalıştırın:   bash e2e/h8-01/run.sh [--fresh]
#   --fresh  Bu Compose projesinin (varsayılan "testkalkan"; COMPOSE_PROJECT_NAME ile değişir) VERİ volume'larını
#            siler: pgdata, redisdata, archives, reports, appcache. ollama_models korunur (model yeniden indirilmez).
#            Başka hiçbir volume/container'a dokunulmaz.
#
# Kanıtlar: docs/deployment/h8-01/evidence/  (gizli değer yazılmaz; çıktılar yazılmadan önce maskelenir)
set -euo pipefail
cd "$(dirname "$0")/../.."
EVID="docs/deployment/h8-01/evidence"
mkdir -p "$EVID"
PY="${PYTHON:-python}"
dc() { docker compose "$@"; }
log() { printf '\n=== %s\n' "$*"; }

# Kanıtlara girmeden önce .env'deki gizli değerleri maskeler (yalnızca değeri 8+ karakter olanlar).
mask() {
  "$PY" -c '
import re,sys
secrets=[]
for line in open(".env",encoding="utf-8"):
    m=re.match(r"^([A-Z_]*(KEY|PASSWORD|SECRET)[A-Z_]*)=(.+)$",line.strip())
    if m and len(m.group(3))>=8: secrets.append(m.group(3))
data=sys.stdin.read()
for s in secrets: data=data.replace(s,"***")
sys.stdout.write(data)'
}

[ -f .env ] || { echo ".env yok: cp .env.docker.example .env ve gizli değerleri doldurun" >&2; exit 2; }

if [ "${1:-}" = "--fresh" ]; then
  log "Temiz kurulum: yığın durduruluyor, veri volume'ları siliniyor"
  dc --profile mail --profile setup down --remove-orphans
  # Proje adı compose dosyasındaki "name" veya COMPOSE_PROJECT_NAME'dir; yalnızca bu projenin volume'ları silinir.
  project="$(dc config --format json | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["name"])')"
  for v in pgdata redisdata archives reports appcache; do docker volume rm -f "${project}_${v}" >/dev/null; done
fi

log "1) İmajlar oluşturuluyor ve yığın başlatılıyor"
start=$(date +%s)
dc build --quiet
dc up -d --wait --wait-timeout 300
echo "up --wait: $(( $(date +%s) - start )) sn"
dc run --rm ollama-init 2>&1 | tail -1   # kurulum adımı: model (volume'da varsa yalnızca doğrulanır)
{ echo "# docker compose ps -a ($(date -u +%FT%TZ))"; dc ps -a --format 'table {{.Service}}\t{{.Image}}\t{{.State}}\t{{.Status}}\t{{.Ports}}'
  echo; echo "# imajlar"; docker image ls --format '{{.Repository}}:{{.Tag}}  {{.ID}}  {{.Size}}' \
    | grep -E "^testkalkan-((backend|worker):${TK_IMAGE_TAG:-h8-01}|sandbox:)"
  echo; echo "# Celery: kayıtlı görevler"; dc exec -T worker celery -A config inspect registered --timeout 10 2>/dev/null \
    | grep -E 'core\.tasks|OK|worker@'; } | mask > "$EVID/services.txt"
dc logs --no-color migrate | sed 's/^migrate-[0-9]* *| //' | mask > "$EVID/migrate-clean-install.log"

log "2) Uçtan uca analiz (gerçek API, Celery, socket proxy üzerinden Docker sandbox)"
"$PY" e2e/h8-01/verify_compose.py analyze --out "$EVID/e2e-analyze.json"

log "3) Mevcut veritabanında migration (tekrar çalıştırma güvenli mi?)"
dc run --rm --no-deps migrate 2>&1 | mask > "$EVID/migrate-existing-db.log"
grep -q "No migrations to apply" "$EVID/migrate-existing-db.log"

log "4) Eş zamanlı iki migration (boş bir veritabanında; advisory lock)"
DB_RACE=testkalkan_migration_race
dc exec -T postgres sh -c "psql -q -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c 'DROP DATABASE IF EXISTS $DB_RACE' -c 'CREATE DATABASE $DB_RACE'"
( dc run --rm --no-deps -e POSTGRES_DB=$DB_RACE migrate > /tmp/tk-race-1.log 2>&1; echo "exit=$?" >> /tmp/tk-race-1.log ) &
( dc run --rm --no-deps -e POSTGRES_DB=$DB_RACE migrate > /tmp/tk-race-2.log 2>&1; echo "exit=$?" >> /tmp/tk-race-2.log ) &
wait
unapplied=$(dc run --rm --no-deps -e POSTGRES_DB=$DB_RACE migrate manage showmigrations --plan 2>/dev/null | grep -c '^\[ \]' || true)
{ echo "# Aynı anda başlatılan iki 'migrate' servisi (veritabanı: $DB_RACE)"; for i in 1 2; do echo; echo "## süreç $i"
    grep -E 'kilit|exit=|No migrations|Applying core.0001|Applying contenttypes.0001' /tmp/tk-race-$i.log; done
  echo; echo "# uygulanmamış migration sayısı (showmigrations --plan '[ ]'): $unapplied"; } | mask > "$EVID/migrate-concurrent.log"
dc exec -T postgres sh -c "psql -q -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c 'DROP DATABASE $DB_RACE'"
[ "$unapplied" = "0" ] && grep -q "exit=0" /tmp/tk-race-1.log && grep -q "exit=0" /tmp/tk-race-2.log

log "5) Yeniden başlatma sonrası kalıcılık (down + up; volume'lar silinmez)"
dc down
dc up -d --wait --wait-timeout 300
"$PY" e2e/h8-01/verify_compose.py persist --out "$EVID/e2e-persist.json"
# Container'lar ve IP'leri yeniden oluştu: kapı ve socket proxy erişim listeleri (allowfrom=worker / sandbox-gate) ve tüm akış yeniden denenir.
"$PY" e2e/h8-01/verify_compose.py analyze --out "$EVID/e2e-analyze-after-restart.json"

log "6) Güvenlik ve izolasyon probları"
"$PY" e2e/h8-01/probes.py --out "$EVID/security-probes.json"

log "7) Bağımlılık kesintisinde sağlık durumu (Redis durdurulur → ready 503 → yeniden başlatılır)"
"$PY" e2e/h8-01/probes.py --health-outage --out "$EVID/health-outage.json"

log "8) SMTP: Mailpit ile şifre sıfırlama e-postası"
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend dc --profile mail up -d --wait --wait-timeout 300
"$PY" e2e/h8-01/probes.py --smtp --out "$EVID/smtp-password-reset.json"
dc --profile mail up -d --wait --wait-timeout 300   # .env'deki e-posta ayarına geri dön
dc stop mailpit && dc rm -f mailpit

log "9) Zorunlu gizli değer eksikse Compose başlamaz"
{ echo "# DJANGO_SECRET_KEY boşken: docker compose config"; DJANGO_SECRET_KEY= dc config --quiet 2>&1 || true; } \
  > "$EVID/missing-secret.txt"
grep -q "DJANGO_SECRET_KEY" "$EVID/missing-secret.txt"

log "Bitti. Gizli değer taraması:"
"$PY" - "$EVID" <<'PYEOF'
import re, sys, pathlib
secrets = [m.group(3) for line in open(".env", encoding="utf-8")
           if (m := re.match(r"^([A-Z_]*(KEY|PASSWORD|SECRET)[A-Z_]*)=(.+)$", line.strip())) and len(m.group(3)) >= 8]
hits = [str(p) for p in pathlib.Path(sys.argv[1]).rglob("*") if p.is_file()
        and any(s in p.read_text(encoding="utf-8", errors="ignore") for s in secrets)]
print("kanıtlarda gizli değer:", hits or "YOK")
sys.exit(1 if hits else 0)
PYEOF

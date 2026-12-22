#!/bin/sh
# TestKalkan backend container giriş noktası — H8-01 / Issue #58.
#
# Roller (Compose'taki "command" ile seçilir):
#   web      gunicorn ile WSGI uygulaması (Django geliştirme sunucusu dağıtımda KULLANILMAZ)
#   worker   Celery worker (test üretimi, sandbox yürütmesi, güvenlik analizi)
#   migrate  advisory lock altında migration (tek seferlik servis; eş zamanlı çalıştırmaya karşı korumalı)
#   manage   python manage.py <argümanlar> (bakım komutları; ör. createsuperuser, check --deploy)
#   sandbox-gate  worker ile socket proxy arasındaki Docker API politika kapısı (H8-05)
#
# Gizli değerler yalnızca ortamdan gelir; bu betik gizli değer yazdırmaz (tanı için yalnızca çalışma alanı yolu).
set -eu

# Sandbox etkinse çalışma alanı kökü worker kullanıcısı için yazılabilir olana kadar bekler (sınırlı süre).
# Docker Desktop'ta kök, daemon yeniden başlayınca silinip root:root olarak yeniden oluşur ve daemon worker'ı
# Compose bağımlılıklarına bakmadan başlatır; kökü sandbox-workdir servisi yeniden hazırlar. Süre dolarsa 75
# (EX_TEMPFAIL) ile çıkılır, restart politikası worker'ı yeniden dener; böylece analiz WORKSPACE_ERROR ile düşmez.
wait_for_work_root() {
  enabled="$(printf '%s' "${SANDBOX_ENABLED:-false}" | tr '[:upper:]' '[:lower:]')"
  case "$enabled" in 1|true|yes|on|evet) ;; *) return 0 ;; esac
  work_root="${SANDBOX_WORK_ROOT:-}"
  [ -n "$work_root" ] || return 0
  limit="${SANDBOX_WORK_ROOT_WAIT_SECONDS:-60}"
  waited=0
  until [ -d "$work_root" ] && [ -w "$work_root" ] && [ -x "$work_root" ]; do
    if [ "$waited" -ge "$limit" ]; then
      echo "Sandbox çalışma alanı kökü ($work_root) worker kullanıcısı için yazılabilir değil (${limit} sn beklendi); sandbox-workdir servisini denetleyin." >&2
      exit 75
    fi
    sleep 1
    waited=$((waited + 1))
  done
}

role="${1:-web}"
[ "$#" -gt 0 ] && shift

case "$role" in
  web)
    exec gunicorn config.wsgi:application --config /app/backend/docker/gunicorn.conf.py "$@"
    ;;
  worker)
    wait_for_work_root
    exec celery -A config worker \
      --loglevel="${CELERY_LOG_LEVEL:-INFO}" \
      --concurrency="${CELERY_CONCURRENCY:-2}" \
      --hostname="worker@%h" \
      "$@"
    ;;
  migrate)
    exec python manage.py migrate_locked --wait-timeout "${MIGRATE_LOCK_TIMEOUT:-300}" "$@"
    ;;
  manage)
    exec python manage.py "$@"
    ;;
  sandbox-gate)
    # H8-05: Docker API politika kapısı (Django yüklenmez; yalnızca standart kütüphane).
    exec python -m core.sandbox.gate "$@"
    ;;
  *)
    echo "Bilinmeyen rol: $role (web | worker | migrate | manage | sandbox-gate)" >&2
    exit 64
    ;;
esac

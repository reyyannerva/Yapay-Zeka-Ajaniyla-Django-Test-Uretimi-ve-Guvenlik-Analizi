#!/bin/sh
# TestKalkan backend container giriş noktası — H8-01 / Issue #58.
#
# Roller (Compose'taki "command" ile seçilir):
#   web      gunicorn ile WSGI uygulaması (Django geliştirme sunucusu dağıtımda KULLANILMAZ)
#   worker   Celery worker (test üretimi, sandbox yürütmesi, güvenlik analizi)
#   migrate  advisory lock altında migration (tek seferlik servis; eş zamanlı çalıştırmaya karşı korumalı)
#   manage   python manage.py <argümanlar> (bakım komutları; ör. createsuperuser, check --deploy)
#
# Gizli değerler yalnızca ortamdan gelir; bu betik hiçbir ortam değişkenini yazdırmaz.
set -eu

role="${1:-web}"
[ "$#" -gt 0 ] && shift

case "$role" in
  web)
    exec gunicorn config.wsgi:application --config /app/backend/docker/gunicorn.conf.py "$@"
    ;;
  worker)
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
  *)
    echo "Bilinmeyen rol: $role (web | worker | migrate | manage)" >&2
    exit 64
    ;;
esac

# syntax=docker/dockerfile:1.7
# TestKalkan backend imajı — H8-01 / Issue #58.
#
# Derleme bağlamı DEPO KÖKÜDÜR (backend, depo kökündeki `agent/` paketini ve kontrollü fixture'ları çalışma
# zamanında kullanır). Bağlama giren dosyalar `backend/Dockerfile.dockerignore` ile izin listesine bağlıdır.
#
#   docker build -f backend/Dockerfile --target web    -t testkalkan-backend:h8-01 .
#   docker build -f backend/Dockerfile --target worker -t testkalkan-worker:h8-01  .
#
# Hedefler:
#   web     gunicorn + Django; Docker CLI İÇERMEZ (daemon'a hiçbir erişimi yoktur).
#   worker  Celery worker; sandbox container'larını başlatmak için yalnızca Docker CLI içerir. Daemon'a doğrudan
#           socket ile değil, Compose'taki erişimi kısıtlı socket proxy'si üzerinden bağlanır.
#
# Güvenlik: ayrıcalıksız kullanıcı (uid 10002), kod dosyaları root'a ait ve salt okunur, bağımlılıklar hash'lerle
# sabitlenmiş kilit dosyasından, gizli değer imaja girmez (yalnızca çalışma zamanında ortamdan gelir).

ARG PYTHON_IMAGE=python:3.12.16-slim-bookworm
# H8-05 / #62: 29.10.2 (Go stdlib güvenlik düzeltmeleri; daemon 29.x ile aynı ana sürüm). Değiştirilirse sandbox
# kapısının create gövdesi fixture'ı yeniden yakalanmalıdır (core/tests/fixtures/h8_05).
ARG DOCKER_CLI_IMAGE=docker:29.10.2-cli@sha256:cc8dfc3346c62e18fef4a763004e6a4a09edbe23c2796b5a531bc416fea27439

# ---------------------------------------------------------------- Docker CLI (yalnızca worker hedefine kopyalanır)
FROM ${DOCKER_CLI_IMAGE} AS dockercli

# ---------------------------------------------------------------- bağımlılıklar (sanal ortam)
FROM ${PYTHON_IMAGE} AS deps
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
COPY backend/requirements-runtime.lock.txt /tmp/requirements-runtime.lock.txt
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-deps --require-hashes -r /tmp/requirements-runtime.lock.txt \
    && find /opt/venv -name '__pycache__' -type d -prune -exec rm -rf {} +

# ---------------------------------------------------------------- ortak çalışma zamanı katmanı
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH \
    DJANGO_SETTINGS_MODULE=config.settings \
    DJANGO_SERVE_STATIC=true \
    PROJECT_ARCHIVE_ROOT=/var/lib/testkalkan/archives \
    REPORT_STORAGE_ROOT=/var/lib/testkalkan/reports \
    CUSTOM_TIKTOKEN_CACHE_DIR=/var/lib/testkalkan/cache/tiktoken \
    HOME=/home/app

RUN groupadd --gid 10002 app \
    && useradd --uid 10002 --gid 10002 --home-dir /home/app --create-home --shell /usr/sbin/nologin app \
    # Kalıcı veri kökleri: named volume ilk bağlandığında bu sahiplik ve izinleri devralır.
    && install -d -o app -g app -m 0700 /var/lib/testkalkan/archives /var/lib/testkalkan/reports \
       /var/lib/testkalkan/cache \
    && install -d -o app -g app -m 0700 /var/lib/testkalkan/cache/tiktoken
# setuid/setgid bitlerini kaldır (no-new-privileges ile birlikte ek savunma). Ayrı adımdır: önceki komutların
# hatası "|| true" ile maskelenmez; sonunda hiçbir setuid/setgid dosyası kalmadığı doğrulanır.
RUN find / -xdev -perm /6000 -type f -exec chmod a-s {} + 2>/dev/null; \
    test -z "$(find / -xdev -perm /6000 -type f 2>/dev/null)"

COPY --from=deps /opt/venv /opt/venv

# Uygulama kodu ve backend'in çalışma zamanında okuduğu depo içi girdiler (root'a ait, salt okunur).
WORKDIR /app/backend
COPY agent /app/agent
COPY benchmarks/drf_fixtures /app/benchmarks/drf_fixtures
COPY benchmarks/reference_cases /app/benchmarks/reference_cases
COPY experiments/h3_04_rule_based_baseline/endpoint_summary.json \
     /app/experiments/h3_04_rule_based_baseline/endpoint_summary.json
COPY backend /app/backend
COPY --chmod=0555 backend/docker/entrypoint.sh /app/backend/docker/entrypoint.sh

# Statik dosyalar imaj oluşturulurken toplanır. Buradaki değerler YALNIZCA bu adım içindir (gizli değil, imajın
# ortamına yazılmaz); collectstatic veritabanına bağlanmaz.
RUN DJANGO_SECRET_KEY=collectstatic-only-not-a-secret \
    POSTGRES_DB=unused POSTGRES_USER=unused POSTGRES_PASSWORD=unused \
    CUSTOM_TIKTOKEN_CACHE_DIR=/tmp/tiktoken \
    python manage.py collectstatic --noinput --verbosity 0 \
    && python -m compileall -q /app/backend /app/agent \
    && chmod -R a-w /app

# H10-03 / G-18 (İST-13): uygulama sürümü ve commit'i analiz kaydına yazılır. Önbelleği bozmamak için en sonda
# tanımlanır; verilmezse "dev" / boş (kayıtta commit null).
ARG APP_VERSION=dev
ARG APP_COMMIT=
ENV APP_VERSION=${APP_VERSION} \
    APP_COMMIT=${APP_COMMIT}

USER 10002:10002
ENTRYPOINT ["/app/backend/docker/entrypoint.sh"]

# ---------------------------------------------------------------- worker: Celery + yalnızca Docker CLI
FROM base AS worker
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
CMD ["worker"]

# ---------------------------------------------------------------- web: gunicorn (varsayılan hedef, en sonda)
FROM base AS web
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import sys,urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready/', timeout=4).status == 200 else 1)"]
CMD ["web"]

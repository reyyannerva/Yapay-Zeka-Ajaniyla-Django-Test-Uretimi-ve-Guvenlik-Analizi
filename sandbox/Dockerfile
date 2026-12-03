# TestKalkan test yürütme sandbox image'ı — H7-02 / Issue #53.
#
# Bu image yalnızca güvenilmeyen hedef projeyi ve üretilen Pytest testlerini çalıştırmak içindir. Backend kodu,
# sırlar, Docker CLI/socket veya ağ araçları İÇERMEZ. Çalışma zamanı kısıtları (ağ yok, salt okunur kök,
# cap-drop ALL, no-new-privileges, tmpfs, CPU/RAM/PID sınırı) image'da değil, backend'in sabit `docker run`
# argümanlarındadır (backend/core/sandbox/config.py).
#
# Oluşturma (ağ gerektirir, yalnızca bir kez):
#   docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
FROM python:3.13.5-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt \
    && groupadd --gid 10001 sandbox \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /sandbox/home --shell /usr/sbin/nologin sandbox \
    && mkdir -p /sandbox/work /sandbox/home \
    && chown 10001:10001 /sandbox/home \
    # setuid/setgid bitlerini kaldır (no-new-privileges ile birlikte ek savunma)
    && find / -xdev -perm /6000 -type f -exec chmod a-s {} + 2>/dev/null || true

USER 10001:10001
WORKDIR /sandbox/work
ENTRYPOINT ["python"]

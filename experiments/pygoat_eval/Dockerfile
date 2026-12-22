# YALNIZCA DENEY: PyGoat çalışma zamanı değerlendirmesi için türetilmiş sandbox image'ı.
# Ürün sandbox'ı (sandbox/Dockerfile, Django 5.2) DEĞİŞMEZ. PyGoat Django 4.2 + allauth + crispy-forms ister;
# bu image yalnızca o bağımlılıkları (PyGoat'ın kendi sabit sürümleri) ve test araçlarını ekler.
# Ağ yalnızca derleme anında kullanılır; çalışma anındaki kısıtlar (ağ yok, salt okunur kök, cap-drop ALL,
# no-new-privileges, CPU/RAM/PID sınırı) ürünün backend/core/sandbox/config.py argümanlarıyla AYNIDIR.
# Taban: PyGoat'ın kendi Dockerfile'ı ile aynı Python sürümü (3.11-slim-bookworm).
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY pygoat-runtime-requirements.txt /tmp/pygoat.txt
COPY test-requirements.txt /tmp/test.txt
RUN pip install --no-cache-dir -r /tmp/pygoat.txt -r /tmp/test.txt \
    && pip freeze > /opt/pip-freeze.txt \
    && rm -f /tmp/pygoat.txt /tmp/test.txt \
    && groupadd --gid 10001 sandbox \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /sandbox/home --shell /usr/sbin/nologin sandbox \
    && mkdir -p /sandbox/work /sandbox/home \
    && chown 10001:10001 /sandbox/home \
    && find / -xdev -perm /6000 -type f -exec chmod a-s {} + 2>/dev/null || true

USER 10001:10001
WORKDIR /sandbox/work
ENTRYPOINT ["python"]

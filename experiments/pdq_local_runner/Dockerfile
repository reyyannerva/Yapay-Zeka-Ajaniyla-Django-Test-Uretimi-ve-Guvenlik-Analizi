# Yerel Linux deney/regresyon koşucusu (deploy öncesi kalite çalışması, PDQ-AI).
# Amaç: Windows geliştirme makinesinde CI (ubuntu, Python 3.12) ile aynı koşulları sağlamak. Sandbox, POSIX mutlak
# workspace yolu ister ve Docker'a CLI ile bağlanır; bu imaj Docker CLI'yi içerir, soket çalışma zamanında bağlanır.
# Kaynak kod imaja KOPYALANMAZ; çalışma zamanında salt okunur bağlanır. Gizli değer içermez.
FROM docker:27-cli AS dockercli
FROM python:3.12-slim
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
COPY requirements*.txt /tmp/req/
RUN cd /tmp/req && pip install --no-cache-dir -q -r requirements.txt && rm -rf /tmp/req
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
WORKDIR /repo/backend

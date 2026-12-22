# YALNIZCA DENEY: hedef uygulama kod kapsamı ölçümü için sandbox image'ına coverage ekler.
# Taban, o koşuda kullanılan sandbox image'ıdır (ürün veya PyGoat türevi); çalışma anı kısıtları ürünün sabit
# `docker run` argümanlarıyla AYNIDIR (ağ yok, salt okunur kök, cap-drop ALL, no-new-privileges, sınırlar).
ARG BASE
FROM ${BASE}
USER root
RUN pip install --no-cache-dir coverage==7.6.10
USER 10001:10001

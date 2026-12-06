# PDQ-COVERAGE: yalnızca DENEY için sandbox imajının coverage.py eklenmiş türevi. Ürün imajı ve ayarları değişmez.
# Derleme: docker build -t testkalkan-sandbox:pdq-cov experiments/pdq_mutation/coverage
ARG BASE=testkalkan-sandbox:h7-02
FROM ${BASE}
USER 0:0
RUN pip install --no-cache-dir coverage==7.6.1
USER 10001:10001

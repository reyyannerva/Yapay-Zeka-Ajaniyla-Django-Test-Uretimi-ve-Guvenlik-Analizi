#!/usr/bin/env bash
# PyGoat'ın kendi sabit requirements.txt dosyasından çalışma zamanı alt kümesini üretir (sürümler DEĞİŞMEZ).
# Çıkarılanlar yalnızca geliştirme/sunum araçlarıdır: black, pre_commit (biçimlendirme), gunicorn (WSGI sunucusu).
set -euo pipefail
src="$1"; out="$2"
grep -viE '^(black|pre_commit|gunicorn)==' "$src/requirements.txt" > "$out"

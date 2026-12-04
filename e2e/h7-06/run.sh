#!/usr/bin/env bash
# H7-06 / #57 canlı demo provası: H7-02 gerçek Docker altyapısıyla (PostgreSQL + Redis + Celery + Docker + Vite +
# Chromium) demo senaryosunu uçtan uca çalıştırır. LLM çağrısı yok; Ollama adresi kasıtlı olarak erişilemezdir
# (kontrollü fallback gösterimi). Ön koşullar: e2e/h7-02/README.md
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
E2E_SCRIPT="$HERE/run_demo.cjs" exec bash "$HERE/../h7-02/run_sandbox.sh"

#!/usr/bin/env bash
# PDQ-4B — mutasyon yönlendirmeli ek geliştirme senaryolarıyla (references/) yöntem karşılaştırması.
# Temel referanslar değişmez; ek referanslar diagnose.py'ye DIAG_EXTRA_REFERENCES ile verilir.
# Kural tabanlı deterministik: 1 koşu. Yerel qwen2.5-coder:7b: dört LLM varyantı × 3 tekrar.
# Kullanım (depo kökünden): PDQ_OUT=<çıktı kökü> experiments/pdq_4b/run_4b.sh
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
D="$here/../pdq_local_runner/diag.sh"
P=destek_api,ekipman_api,rota_api,kurs_api,siparis_api
M=qwen2.5-coder:7b
export DIAG_EXTRA_REFERENCES=/repo/experiments/pdq_4b/references
run() { echo "== $(date +%H:%M:%S) $*"; "$D" "$@" 2>&1 | grep -vE "^\s*$" | tail -2; }
run rule-based RULE_BASED - true OLLAMA "$M" "$P" 1
for rep in 1 2 3; do
  run direct-v6 DIRECT_LLM pytest_v6 true OLLAMA "$M" "$P" "$rep"
  run direct-v6-scientific DIRECT_LLM pytest_v6 false OLLAMA "$M" "$P" "$rep"
  run scaffold-v5 DIRECT_LLM pytest_v5_scaffold true OLLAMA "$M" "$P" "$rep"
  run hybrid-v6 HYBRID pytest_v6 true OLLAMA "$M" "$P" "$rep"
done
echo "== bitti $(date +%H:%M:%S)"

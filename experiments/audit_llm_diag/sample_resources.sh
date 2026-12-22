#!/usr/bin/env bash
# Kaynak örnekleyici (yalnızca CI deneyi): 3 sn arayla ana makine yükü/belleği ve container başına docker stats.
# Kullanım: sample_resources.sh <çıktı_dizini> &
out="$1"
{ nproc; grep -m1 "model name" /proc/cpuinfo; free -m; } > "$out/host.txt"
while true; do
  t=$(date +%s)
  load=$(cut -d" " -f1 /proc/loadavg)
  mem=$(free -m | awk '/Mem:/{print $3}')
  printf '{"t":%s,"load1":%s,"mem_used_mb":%s}\n' "$t" "$load" "$mem" >> "$out/host-samples.jsonl"
  docker stats --no-stream --format '{{json .}}' 2>/dev/null | sed "s/^/{\"t\":$t,\"s\":/; s/\$/}/" >> "$out/docker-samples.jsonl"
  sleep 3
done

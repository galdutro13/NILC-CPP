source tools/env.sh
while true; do
  now=$(date +%s)
  start=$(cat "$D/state/start")
  elapsed=$((now-start))
  rows=$(tail -1 "$D/state/validation.progress" | cut -d' ' -f2)
  native=$(awk '$1=="progress"{n=$2}END{print n+0}' "$D/state/full.log")
  printf '%s\t%s\t%s\t%s\n' "$now" "$elapsed" "${rows:-0}" "$native" >> "$D/state/heartbeat"
  nvidia-smi --query-gpu=timestamp,index,memory.free,utilization.gpu --format=csv,noheader >> "$D/state/gpu.csv" || true
  if [[ -f "$D/data/validation.ref" ]] || ((elapsed>=172800)); then break; fi
  sleep 60
done

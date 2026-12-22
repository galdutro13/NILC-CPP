source tools/env.sh
elapsed=$(($(date +%s)-$(cat "$D/state/start")))
printf 'elapsed_seconds %s remaining_seconds %s\n' "$elapsed" "$((172800-elapsed))"
for f in "$D/data/"*.ref{,.tmp};do
 test -f "$f" || continue
 printf '%s %s\n' "$(basename "$f")" "$(wc -l < "$f")"
done
tail -4 "$D/state/full.log" || :
docker ps --filter name=nilccpp --format '{{.Names}} {{.Status}}'
nvidia-smi --query-gpu=index,memory.free,utilization.gpu --format=csv

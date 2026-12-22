source tools/env.sh
elapsed=$(($(date +%s)-$(cat "$D/state/start")))
printf 'elapsed_seconds %s remaining_seconds %s\n' "$elapsed" "$((172800-elapsed))"
for f in "$D/data/"*.ref{,.tmp};do
 test -f "$f" || continue
 printf '%s %s\n' "$(basename "$f")" "$(wc -l < "$f")"
done
latest="$D/state/full.log"
for file in "$D/state"/full*.log;do
 if [[ "$file" -nt "$latest" ]];then latest=$file;fi
done
if [[ -e "$latest" ]];then tail -4 "$latest";fi
docker ps --filter name=nilccpp --format '{{.Names}} {{.Status}}'
nvidia-smi --query-gpu=index,memory.free,utilization.gpu --format=csv

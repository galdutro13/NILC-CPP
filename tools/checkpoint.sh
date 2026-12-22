source tools/env.sh
# Charge active wall time once even when experiments run concurrently.
start=$(cat "$D/state/start")
now=$(date +%s)
used=$((now-start))
printf '%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$used" "$(git rev-parse --short HEAD)" "$*" >> "$D/state/journal"
cp "$D/state/journal" reports/progress.tsv
test "$used" -lt 172800

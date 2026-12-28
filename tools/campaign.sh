set -eo pipefail
source tools/env.sh
# Name the oracle to track memory of the whole cgroup, including JVMs.
tag=$1
[[ $tag =~ ^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$ ]]
fold=$2
workers=$3
export RUNNAME=nilccpp-$tag
out=$D/state/$tag
[[ ! -e "$D/data/$tag.ref" && ! -e "$D/data/$tag.ref.tmp" ]]
mkdir "$out.campaign"
set -C
date +%s > "$out.start"
bash tools/oracle.sh "$fold" full "$workers" "$tag" &
pid=$!
while kill -0 "$pid" 2>/dev/null; do
 now=$(date +%s)
 rows=$(wc -l 2>/dev/null < "$D/data/$tag.ref.tmp" || echo 0)
 printf '%s %s\n' "$now" "$rows" >> "$out.progress"
 if (( now-$(cat "$D/state/start") >= 172500 )); then docker stop "$RUNNAME"; break;fi
 docker exec "$RUNNAME" sh -c 'cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/cpu.stat /sys/fs/cgroup/memory/memory.max_usage_in_bytes 2>/dev/null' >> "$out.usage" 2>/dev/null || true
 sleep 15
done
wait "$pid"
stat -c %Y "$D/data/$tag.ref" > "$out.end"

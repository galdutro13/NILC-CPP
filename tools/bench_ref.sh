set -eo pipefail
source tools/env.sh
f=$1
workers=$2
tag=$(benchmark_tag "$f" full "$workers")
/usr/bin/time -f '%e %M %U %S' -o "$D/state/$tag.time" bash tools/oracle.sh "$f" full "$workers" "$tag"
printf '%s %s %s %s\n' "$tag" "$workers" "$(wc -l < "$D/data/$tag.ref")" "$(cat "$D/state/$tag.time")" | append_record reports/reference.txt

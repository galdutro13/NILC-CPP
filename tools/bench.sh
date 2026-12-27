set -eo pipefail
source tools/env.sh
f=$1
profile=$2
threads=$3
tag=$(benchmark_tag "$f" "$profile" "$threads")
set -C
file="$D/data/$tag.out"
[[ ! -e "$file" && ! -L "$file" ]]
exe=${NILC_CLI:-$D/build/nilc-cpp}
revision=$(git rev-parse --short HEAD)
sha256sum "$exe" > "$D/state/$tag.sha256"
/usr/bin/time -f '%e %M %U %S' -o "$D/state/$tag.time" taskset -c 2-29 "$exe" extract --input "$D/data/$f.parquet" --output "$file" --models "$D/models" --threads "$threads" --profile "$profile" "${@:4}" > "$D/state/$tag.cli"
printf '%s %s %s %s %s %s %s\n' "$tag" "$revision" "$threads" "$(cat "$D/state/$tag.cli")" "$(cat "$D/state/$tag.time")" "$(stat -c %s "$file")" "${*:4}" | sed "s/ *$//" | append_record reports/benchmarks.txt
echo "$file"

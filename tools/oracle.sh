set -eo pipefail
source tools/env.sh
NET=nilccppnet
tmp="$D/data/${4:-$1}.ref.tmp"
if [[ -z ${NILC_REF_DONE:-} ]]; then : > "$tmp"; fi
"$PY" tools/phase2/reference_input.py "$D/data/$1.parquet" | \
  ref /code/oracle.py "${2:-full}" "${3:-6}" >> "$tmp"
mv "$tmp" "$D/data/${4:-$1}.ref"

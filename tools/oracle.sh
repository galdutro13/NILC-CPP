set -eo pipefail
source tools/env.sh
NET=nilccppnet
label=${4:-$1}
[[ $label =~ ^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$ && $1 =~ ^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$ ]]
target="$D/data/$label.ref"
tmp="$target.tmp"
[[ ! -e $target && ! -L $target && ! -L $tmp ]]
if [[ -z ${NILC_REF_DONE:-} ]]; then
  (set -C; : > "$tmp")
else
  [[ -f $tmp && -f $NILC_REF_DONE ]]
fi
"$PY" tools/phase2/reference_input.py "$D/data/$1.parquet" | \
  ref /code/oracle.py "${2:-full}" "${3:-6}" >> "$tmp"
ln "$tmp" "$target"
rm "$tmp"

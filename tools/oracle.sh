set -eo pipefail
source tools/env.sh
NET=nilccppnet
label=${4:-$1}
[[ $label =~ ^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$ && $1 =~ ^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$ ]]
target="$D/data/$label.ref"
"$PY" tools/phase2/provenance.py "$D/data/$1.parquet" "$target" "${2:-full}" "${3:-6}"

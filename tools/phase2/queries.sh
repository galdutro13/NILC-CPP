#!/usr/bin/env bash
set -eo pipefail
source tools/env.sh
label=${1:?supply an evidence name and one or more input folds}
shift
[[ "$label" =~ ^[a-zA-Z0-9_-]+$ && $# -gt 0 ]]
dest="$D/data/$label.queries"
[[ ! -e "$dest" && ! -e "$dest.tmp" ]]
for fold in "$@"; do
    [[ $fold =~ ^[a-zA-Z0-9_-]+$ ]]
    "$PY" tools/phase2/reference_input.py "$D/data/$fold.parquet"
done | NET=nilccppnet ref /code/phase2/query_errors.py "$(cat tools/core)" > "$dest.tmp"
mv "$dest.tmp" "$dest"

#!/usr/bin/env bash
# One fold, a fresh output label. All document-level files stay in scratch.
# Benchmark the initial and current executables with the same input / models.
set -eo pipefail
source tools/env.sh
export Q=${Q:-$D/phase2}
label=${1:?provide a new label}
fold=${2:?provide an input fold in D/data}
threads=${3:?provide a number of CPU workers}
cpus=${4:?provide a taskset list}
devices=${5:-}
oracle=${6:-}
proof=${7:-}
[[ $label =~ ^[a-zA-Z0-9_-]+$ && $fold =~ ^[a-zA-Z0-9_-]+$ ]]
[[ $threads =~ ^[1-9][0-9]*$ && $cpus =~ ^[0-9,-]+$ ]]
[[ -z $devices || $devices =~ ^[0-9]+(,[0-9]+)*$ ]]
[[ -z $oracle || $oracle =~ ^[a-zA-Z0-9_-]+$ ]]
[[ -z $proof || ( -n $oracle && $proof =~ ^[a-zA-Z0-9_-]+$ ) ]]
exe=${CLI:-$Q/build/nilc-cpp}
base=${BASELINE:-$Q/bin/baseline}
models=${MODELS:-$D/models}
index=${INDEX:-$Q/models/core.idx}
[[ -x "$exe" && -x "$base" && -r "$D/data/$fold.parquet" ]] || {
    echo "Missing input or executable. See tools/phase2/build.sh and baseline.sh" >&2
    exit 1
}
mkdir -p "$Q"/{out,state} "$D/data/phase2" "$(dirname "$index")" reports/phase2
if [[ ! -e $index ]]; then
    taskset -c "$cpus" "$exe" index --models "$models" --output "$index"
fi
trial() {
    "$PY" tools/phase2/trial.py "$1" "$fold" --threads "$threads" \
      --cpus "$cpus" --batch 8192 --prefetch 1 --models "$models" "${@:2}"
}
trial "$label-old" --exe "$base" --freeze --against "$label-old"
trial "$label-cpu" --exe "$exe" --freeze --against "$label-cpu" --index "$index"
# Report changes from the historical binary independently of correctness
# against the pinned original. Fixes in the current CLI may affect cells.
"$PY" - "$label" "$fold" "$oracle" <<'PY'
import sys
sys.path.insert(0, "tools/phase2")
from trial import D, Q, compare
label,fold,oracle=sys.argv[1:]
n, diff = compare(D/f"data/{fold}.parquet", Q/f"out/{label}-old-{fold}",
                  Q/f"out/{label}-cpu-{fold}",label+"-comparison")
print("baseline vs candidate", n, diff)
if diff and not oracle:
    sys.exit("Changes require a matching Python reference")
PY
if [[ -n $oracle ]]; then
    options=()
    if [[ -n $proof ]]; then options+=(--query-errors "$proof"); fi
    "$PY" tools/phase2/signoff.py "$label" "$label-cpu" "$fold=$oracle" "${options[@]}"
fi
if [[ -n $devices ]]; then
    trial "$label-cuda" --exe "$exe" --against "$label-cpu" --index "$index" \
        --devices "$devices" --gpu-limit "${GPU_LIMIT:-4300}" --repeat "${REPEAT:-3}"
fi
"$PY" tools/phase2/archive.py --prefix "$label"

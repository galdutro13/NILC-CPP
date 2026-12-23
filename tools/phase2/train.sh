#!/usr/bin/env bash
# GCC profile-guided build. A private, separate build directory for each
# experiment prevents an older profile from contaminating a new run.
source tools/env.sh
export Q=${Q:-$D/phase2}
tag=${1:?supply a new build identifier}
[[ $tag =~ ^[a-zA-Z0-9_-]+$ ]]
dest="$Q/training/$tag"
mkdir -p "$Q/training" "$Q/bin"
mkdir "$dest"
export OMP_NUM_THREADS=1
cpus=${NILC_TRAIN_CPUS:-8-11}
threads=${NILC_TRAIN_THREADS:-4}
shift
compile(){
    local mode=$1
    shift
    Q="$dest" taskset -c "$cpus" bash tools/phase2/build.sh -DBUILD_TESTING=OFF -DNILC_PGO="$mode" "$@"
}
compile generate "$@"
function run_training_pass(){
    local label=$1
    shift
    local output="$dest/$label.pq"
    taskset -c "$cpus" "$dest/build/nilc-cpp" extract --input "$D/data/p2tune.parquet" \
        --models "$D/models" --profile core --index "$Q/models/core.idx" \
        --output "$output" --batch-size 8192 --threads "$threads" --prefetch 1 "$@"
    "$PY" - "$output" <<'PY'
import pathlib,sys
sys.path.insert(0,"tools/phase2")
from trial import D,Q,compare
src=D/'data/p2tune.parquet'
n,diff=compare(src, Q/'out/gold-p2tune',pathlib.Path(sys.argv[1]))
if diff: raise RuntimeError(diff)
print("training checks",n)
PY
}
run_training_pass cpu
if [[ -n ${NILC_TRAIN_GPU:-} ]]; then
    "$PY" -c 'import sys
sys.path.insert(0,"tools/phase2")
from trial import accelerators
s=accelerators()
if any(s[d][0] > 512 or s[d][1] > 0 for d in sys.argv[1].split(",")): raise SystemExit("GPU busy")' "$NILC_TRAIN_GPU"
    NILC_CUDA_FLOAT=1 NILC_CUDA_PAIRS=64 run_training_pass gpu --devices "$NILC_TRAIN_GPU"
fi
compile use "$@"
cp "$dest/build/nilc-cpp" "$Q/bin/$tag"
sha256sum "$Q/bin/$tag"

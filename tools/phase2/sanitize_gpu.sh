#!/usr/bin/env bash
# Run on an idle card. Require a functional CUDA build and frozen edge fold.
source tools/env.sh
export Q=${Q:-$D/phase2}
exe=${1:-$Q/build/nilc-cpp}
card=${2:-0}
fold=${3:-edge}
tool=${4:-memcheck}
script='import sys, time
sys.path.insert(0,"tools/phase2")
from trial import accelerators
for i in range(8):
    used,busy,*_=accelerators()[sys.argv[1]]
    if used>512: raise SystemExit("GPU busy")
    if not busy: break
    time.sleep(0.25)
else:
    raise SystemExit("GPU busy")'
"$PY" -c "$script" "$card"
label="san-${tool}-${fold}-$(date +%s%N)"
out="$Q/out/$label"
log="$Q/state/$label.log"
flags=()
if [[ $tool == memcheck ]];then flags+=(--leak-check full);fi
if ! NILC_CUDA_STATS=1 taskset -c "${NILC_TEST_CPUS:-10-13}" compute-sanitizer --tool "$tool" \
  --error-exitcode=51 "${flags[@]}" "$exe" extract --input "$D/data/$fold.parquet" \
  --models "$D/models" --output "$out" --threads 4 --batch-size 512 --profile core \
  --index "$Q/models/core.idx" --devices "$card" >"$log" 2>&1; then
    head -12 "$log" | cut -c1-180
    tail -2 "$log"
    exit 1
fi
tail -6 "$log"
"$PY" - "$fold" "$out" <<'PY'
import sys,pathlib
sys.path.insert(0,'tools/phase2')
from trial import D,Q,compare
fold=sys.argv[1]
out=pathlib.Path(sys.argv[2])
control=Q/f'out/checked-{fold}'
if not control.exists():
    control=Q/f'out/fixed-{fold}'
n,diff=compare(D/f'data/{fold}.parquet',control,out)
print(n,diff)
if diff: raise SystemExit(1)
out.unlink()
PY

# Wait without modifying the live reference. Return control on a GPU becoming
# available or if the writer stops before publishing its output.
source tools/env.sh
target=$1
while ! test -s "$D/data/validation.ref"; do
  if [[ -f "$D/data/validation.ref.tmp" ]] && (( $(wc -l < "$D/data/validation.ref.tmp") >= target ));then break;fi
  if ! docker inspect -f '{{.State.Running}}' nilccpp-validation 2>/dev/null |grep -qx true;then
    sleep 5
    test -s "$D/data/validation.ref" && break
    echo 'reference interrupted'
    exit 1
  fi
  if nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits |awk -F, '$1<512&&$2==0{ready=1}END{exit !ready}';then echo 'GPU free';exit 77;fi
  if (( $(date +%s)-$(cat "$D/state/start") >= 172500 ));then exit 124;fi
  sleep 60
done
out=$(cat "$D/state/${NATIVE_RUN:-full6}.out")
tag="at$target"
"$PY" tools/snapshot.py "$out" "$tag" || test -s "$D/data/$tag.diff"
"$PY" tools/audit.py "$tag.out" "$tag"
"$PY" tools/diff_cases.py "$tag" "new$target" "${@:2}"
if [[ -f "$D/data/new$target.parquet" ]];then
  bash tools/trees.sh "new$target" 2>"$D/state/new$target.err"
  "$PY" tools/compare_trees.py "new$target" >"$D/state/new$target.summary"
  tail -2 "$D/state/new$target.summary"
fi

source tools/env.sh
digest=90908341c7732bef5512ce9315bf6dcd214f3f787054e22d118ea3615a5b3b9e
export NILC_CLI="$D/build/nilc-locked"
if [[ ! -f "$NILC_CLI" ]];then NILC_CLI="$D/build/nilc-cpp";fi
echo "$digest  $NILC_CLI" | sha256sum --check -
if [[ ! -e "$D/data/holdout.parquet" ]];then
  "$PY" tools/sample.py --holdout > "$D/state/holdout.sha"
fi
if ! grep -q '^holdout ' reports/folds.txt; then cat "$D/state/holdout.sha" >> reports/folds.txt;fi
awk '/^holdout /{print $3 "  holdout.parquet"}' reports/folds.txt | (cd "$D/data";sha256sum --check -)
(cd "$D/models";sha256sum --check -) < reports/models.sha256
if [[ ! -s "$D/state/holdout.out" ]];then
  NILC_TIMING=1 bash tools/bench.sh holdout full 28 --audit 1 > "$D/state/holdout.out" 2>"$D/state/holdout.timing"
fi
if [[ ! -s "$D/data/holdout.ref" ]];then
  test ! -e "$D/data/holdout.ref.tmp"
  bash tools/db.sh > "$D/state/holdout.db.log" 2>&1
  bash tools/campaign.sh holdout holdout 12
  docker stop nilccppdb
fi
out=$(cat "$D/state/holdout.out")
"$PY" tools/metrics.py holdout.ref "$(basename "$out")" holdout || test -s "$D/data/holdout.diff"
"$PY" tools/audit.py "$out" holdout

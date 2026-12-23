source tools/env.sh
for r in 1 2 3;do
  for profile in core full;do
    t=8;table=scaleCore
    if test "$profile" = full;then t=12;table=longFull;fi
    out=$(NILC_TIMING=1 bash tools/bench.sh "$table" "$profile" "$t" --batch-size 2048 --prefetch 0 2>"$D/state/control-$profile-$r.log")
    "$PY" tools/backend_check.py "$out" "$table"
    echo "$profile $r $(basename "$out" .out)" >> reports/concurrent.txt
  done
done

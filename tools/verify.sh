source tools/env.sh
git -C "$N" rev-parse HEAD |grep -Fx 5416e430747530e0054a45259329a306d37c8b69
awk '{print $3 "  " $1 ".parquet"}' reports/folds.txt | (cd "$D/data"; sha256sum --check -)
(cd "$D/models";sha256sum --check -) < reports/models.sha256
"$PY" tests/integration.py

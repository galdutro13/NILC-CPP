source tools/env.sh
git -C "$N" rev-parse HEAD |grep -Fx a0d1f264e12a2d1ae668ac39283bf40702597a84
awk '{print $3 "  " $1 ".parquet"}' reports/folds.txt | (cd "$D/data"; sha256sum --check -)
(cd "$D/models";sha256sum --check -) < reports/validation/models-B.sha256
"$PY" tests/integration.py

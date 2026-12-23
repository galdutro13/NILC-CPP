source tools/env.sh
profile=$1
devices=$2
threads=8
table=scaleCore
if test "$profile" = full; then threads=12;table=longFull;fi
file=$(bash tools/bench.sh "$table" "$profile" "$threads" --batch-size 2048 --prefetch 0 --devices "$devices")
echo "$file"
"$PY" tools/backend_check.py "$file" "$table"

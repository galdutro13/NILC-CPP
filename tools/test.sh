source tools/env.sh
for f in "$@"; do
 p="$D/data/$f.$$.out"
 "$D/build/nilc-cpp" extract --input "$D/data/$f.parquet" --output "$p" --models "$D/models" --threads 16
 "$PY" tools/check.py "$f" "$p" || echo divergence
done

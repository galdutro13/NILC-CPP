source tools/env.sh
bash tools/build.sh > "$D/state/compile" 2>&1 || { tail -8 "$D/state/compile";exit 1; }
f="${1:-official}"
p="$D/data/$f.$$.out"
NILC_LX=1 "$D/build/nilc-cpp" extract --input "$D/data/$f.parquet" --models "$D/models" --threads 1 --output "$p" 2>"$D/data/$f.lx"
"$PY" tools/check.py "$f" "$p"

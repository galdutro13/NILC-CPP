source tools/env.sh
NILC_TRACE=1 "$D/build/nilc-cpp" extract --models "$D/models" --input "$D/data/dev.parquet" --output "$D/data/trace.$$.out" --threads 1 2>"$D/data/trace"
"$PY" tools/tracecheck.py

set -eo pipefail
source tools/env.sh
NET=nilccppnet
"$PY" -c 'import pyarrow.parquet as pq,json,sys
for b in pq.ParquetFile(sys.argv[1]).iter_batches(128,use_threads=False):
 for row in b.to_pylist():print(json.dumps([row["document_id"],row["text"]]))' "$D/data/$1.parquet" | ref /code/oracle.py "${2:-full}" "${3:-6}" > "$D/data/${4:-$1}.ref.tmp"
mv "$D/data/${4:-$1}.ref.tmp" "$D/data/${4:-$1}.ref"

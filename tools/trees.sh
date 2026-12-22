source tools/env.sh
"$PY" -c 'import pyarrow.parquet as pq,json,sys
for b in pq.ParquetFile(sys.argv[1]).iter_batches(128,use_threads=False):
 for r in b.to_pylist():print(json.dumps([r["document_id"],r["text"]]))' "$D/data/$1.parquet" | ref /code/trees.py > "$D/data/$1.trees"

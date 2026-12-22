set -o pipefail
source tools/env.sh
label=$1
"$PY" - "$label" <<'PY' | ref /code/heap_control.py > "$D/data/$label.large"
import json,os,sys,pyarrow.parquet as pq
for r in pq.read_table(os.environ['D']+'/data/'+sys.argv[1]+'-bad.parquet').to_pylist():
 print(json.dumps([r['document_id'],r['text']]))
PY
"$PY" - "$label" <<'PY'
import sys,pathlib,json,os,pyarrow.parquet as pq,collections
d=pathlib.Path(os.environ['D'])/'data'
tag=sys.argv[1]
cases={k for k,v in map(json.loads,(d/(tag+'.diff')).open())}
rows={r['document_id']:r for r in pq.read_table(d/(tag+'.out')).to_pylist() if r['document_id'] in cases}
for i,r in enumerate(map(json.loads,(d/(tag+'.large')).open())):
 native=rows.pop(r['id'])
 diff=[k for k,v in r['values'].items() if native[k]!=v]
 print(tag,i,r['sentences'],r['trees'],native['lx_trees'],len(diff),*diff)
assert not rows
PY

source tools/env.sh
fold=$1
export fold
if test -f "$D/data/$fold.ref.tmp"; then ext=.ref.tmp;else ext=.ref;fi
"$PY" tools/merge.py "$fold" "$ext"
"$PY" - "$2" <<'PY'
from pathlib import Path
import os,sys,pyarrow.parquet as pq,json,pyarrow.compute as pc,pyarrow as pa
d=Path(os.environ['D'])/'data'
fold=os.environ['fold']
t=pq.read_table(sys.argv[1])
ids=pa.array([json.loads(x)['id'] for x in (d/(fold+'.joint.ref')).open()])
pq.write_table(t.filter(pc.is_in(t['document_id'],value_set=ids)),d/(fold+'.joint.out'))
PY
"$PY" tools/check.py "$fold.joint" "$D/data/$fold.joint.out"

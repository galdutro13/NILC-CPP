import math
def equal(a,b):
    return a==b or (a=="ValueError" and b is None) or (isinstance(a,float) and isinstance(b,float) and math.isnan(a) and math.isnan(b))
import json,sys,pathlib,os,collections
import pyarrow.parquet as pq
d=pathlib.Path(os.environ['D'])/'data'
name=sys.argv[1]
ref=[json.loads(line) for line in (d/(name+'.ref')).open()]
got=pq.read_table(sys.argv[2])
assert len(ref)==len(got)
counts=collections.Counter()
by_id={r["id"]:r for r in ref}
assert len(by_id)==len(ref)
for i,a in enumerate(got.to_pylist()):
    row=by_id.pop(a["document_id"])
    assert row['id']==a.pop('document_id')
    if 'values' not in row: counts['ref_errors']+=1;continue
    diff={k:(row['values'].get(k),v) for k,v in a.items() if k not in row['values'] or not equal(row['values'][k],v)}
    if diff:
        if counts['failed']<4:print(i,list(diff.items())[:4])
        counts['failed']+=1
        counts.update(diff.keys())
print(name,len(ref),counts)
sys.exit(bool(counts))

import json,os,sys,pathlib,pyarrow as pa,pyarrow.compute as pc,pyarrow.parquet as pq
d=pathlib.Path(os.environ['D'])/'data'
tag=sys.argv[1]
n=int(sys.argv[2])
ref=d/'validation.ref.tmp'
if not ref.exists():ref=d/'validation.ref'
with ref.open() as f:rows=[json.loads(next(f)) for i in range(n)]
ids=pa.array([r['id'] for r in rows])
data=pq.read_table(d/'reserve.parquet')
sample=data.filter(pc.is_in(data['document_id'],value_set=ids))
assert len(sample)==n
pq.write_table(sample,d/(tag+'.parquet'),compression='zstd',row_group_size=32)
with (d/(tag+'.ref')).open('w') as f:
 for row in rows:print(json.dumps(row),file=f)

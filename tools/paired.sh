# Match the 256-document native full scaling workload and orchestration budget.
source tools/env.sh
"$PY" - <<'PY'
import os,pathlib,pyarrow.parquet as pq
d=pathlib.Path(os.environ['D'])/'data'
src=pq.read_table(d/'reserve.parquet').slice(0,256)
dest=d/'scaleFull.parquet'
if not dest.exists():pq.write_table(src,dest,compression="zstd",row_group_size=512)
assert src.equals(pq.read_table(dest))
PY
if ! test -e "$D/data/paired.ref";then
  test ! -e "$D/data/paired.ref.tmp"
  bash tools/campaign.sh paired scaleFull 12
fi
"$PY" - <<'PY'
import os,pathlib,json
d=pathlib.Path(os.environ['D'])
state=d/'state'
def read(label):
 rows=[json.loads(x) for x in (d/'data'/(label+'.ref')).open()]
 result={r['id']:json.dumps(r.get('values',r.get('error')),sort_keys=True) for r in rows}
 assert len(result)==len(rows)
 return result
base=read('validation')
sample=read('paired')
assert len(sample)==256
diff=sum(base[k]!=v for k,v in sample.items())
s=int((state/'paired.end').read_text())-int((state/'paired.start').read_text())
stats={'count':len(sample),'duration_s':s,'docs_s':len(sample)/s,'changed_vs_validation':diff}
pathlib.Path('reports/reference-paired.json').write_text(json.dumps(stats,indent=2)+'\n')
print(stats)
PY

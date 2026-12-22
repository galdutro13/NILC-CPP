"""Recover an interrupted original-reference run from its complete JSON lines."""
import json,os,sys,hashlib,pathlib,subprocess,shutil
import pyarrow.parquet as pq
import pyarrow.compute as pc
import pyarrow as pa
fold,tag,workers=sys.argv[1:]
root=pathlib.Path(os.environ['D'])/'data'
def read(path):
 with path.open() as f:
  for line in f:
   if line.endswith('\n'):yield json.loads(line)
def filepath(k):return root/(k+'.ref')
src=root/(fold+'.parquet')
digest=next(l.split()[2] for l in open('reports/folds.txt') if l.split()[0]==fold)
assert hashlib.file_digest(src.open('rb'),'sha256').hexdigest()==digest
assert not filepath(tag).exists()
assert not subprocess.check_output(['docker','ps','--filter','name=^/nilccpp-'+tag+'$','-q']).strip()
if subprocess.check_output(['docker','ps','--filter','name=^/nilccppdb$','-q']).strip()==b'':
 subprocess.run(['bash','tools/db.sh'],check=True)
data=pq.read_table(src)
ids=data['document_id'].to_pylist()
assert len(set(ids))==len(ids)
rows={}
for path in [root/(tag+'.ref.tmp'),*sorted(root.glob(tag+'.part-*.ref*'))]:
 if not path.is_file():continue
 for row in read(path):
  assert row['id'] not in rows
  rows[row['id']]=row
assert set(rows)<=set(ids)
if len(rows)<len(ids):
 part=tag+'.part-'+str(len(rows))+'-'+str(os.getpid())
 ids_done=pa.array(list(rows),type=pa.string())
 pending=data.filter(pc.invert(pc.is_in(data['document_id'],value_set=ids_done)))
 pq.write_table(pending,root/(part+'.parquet'),compression='zstd')
 subprocess.run(['bash','tools/campaign.sh',part,part,workers],check=True)
 for row in read(filepath(part)):
  assert row['id'] not in rows
  rows[row['id']]=row
assert set(rows)==set(ids)
final=root/(tag+'.merged')
with final.open('w') as f:
 for key in ids:print(json.dumps(rows[key]),file=f)
final.replace(filepath(tag))

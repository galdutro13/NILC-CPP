"""Merge complementary independent metric profiles offline, preserving IDs."""
import json,os,pathlib,sys
d=pathlib.Path(os.environ['D'])/'data'
fold=sys.argv[1]
lm={x['id']:x['values'] for x in map(json.loads,(d/(fold+'.lm.ref')).open())}
rows=list(map(json.loads,(d/(fold+sys.argv[2])).open()))
with (d/(fold+'.joint.ref')).open('w') as f:
 for row in rows:
  row['values'].update(lm.pop(row['id']))
  del row['seconds']
  print(json.dumps(row),file=f)

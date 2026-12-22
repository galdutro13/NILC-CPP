import sys,json,os,text_metrics as tm
from text_metrics.resource_pool import rp
for line in sys.stdin:
 key,raw=json.loads(line)
 rp._unpinned_cache.clear()
 t=tm.Text(raw)
 print(json.dumps([key,rp.tokens(t),[tr.pformat(margin=10**7) for tr in rp.parse_trees(t)]]),flush=True)

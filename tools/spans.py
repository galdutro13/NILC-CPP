import text_metrics as tm,sys,json,os
from text_metrics.resource_pool import rp
for line in sys.stdin:
 t=tm.Text(json.loads(line))
 print(json.dumps(list(rp.lsa_spans(t))),flush=True)

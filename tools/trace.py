import text_metrics as tm,json,sys
from text_metrics.resource_pool import rp
for line in sys.stdin:
    rp._unpinned_cache.clear()
    doc=tm.Text(json.loads(line))
    print(json.dumps(rp.tagged_sentences(doc)),flush=True)

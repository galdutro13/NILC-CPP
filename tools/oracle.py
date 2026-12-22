"""Run in pinned image, one document per call, without adapting the formulas."""
import sys,json,time,os,contextlib,multiprocessing as mp
import text_metrics as tm
from text_metrics.resource_pool import rp
def compute(line):
    key,raw=json.loads(line)
    t0=time.monotonic()
    rp._unpinned_cache.clear()
    rp.lsa_space()._vector_cache.clear()
    with open(os.devnull,'w') as sink,contextlib.redirect_stdout(sink):
        try:
            doc=tm.Text(raw)
            if sys.argv[1]=='full':
                out=tm.no_palavras_metrics.values_for_text(doc).as_flat_dict()
            else:
                out={}
                for c in tm.no_palavras_metrics.categories:
                    for m in c.metrics:
                        if m.column_name in subset:
                            try:out[m.column_name]=round(m.value_for_text(doc),5)
                            except ZeroDivisionError:out[m.column_name]=0
                            except Exception as exc:out[m.column_name]=type(exc).__name__
            return dict(id=key,values=out,seconds=time.monotonic()-t0)
        except Exception as e:return dict(id=key,error=type(e).__name__,seconds=time.monotonic()-t0)
subset=set(sys.argv[1].split(','))
rp.lsa_space()
rp.pos_tagger().load_tagger()
if "freq_brwac" in subset:rp.brwac_frequencies();rp.brasileiro_frequencies()
with mp.get_context('fork').Pool(int(sys.argv[2])) as pool:
    for result in pool.imap_unordered(compute,sys.stdin):print(json.dumps(result,default=float),flush=True)

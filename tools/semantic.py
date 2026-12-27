import os,json,numpy as np
import text_metrics as tm
from text_metrics.resource_pool import rp
from text_metrics.tools import syllable_separator
from text_metrics.metrics.anaphoras import AnaphoricReferencesBase
from text_metrics.metrics.guten import AdjacentDemonstrativePronounAnaphoricReferences,AdjacentPersonalPronounAnaphoricReferences
os.chdir('/work/models')
refs = [dict(x.referents) for x in (AnaphoricReferencesBase, AdjacentDemonstrativePronounAnaphoricReferences, AdjacentPersonalPronounAnaphoricReferences)]
for form, old, new in (('naquilo', 'sm', 'ms'), ('tal', 'sm', 'as'), ('tais', 'sp', 'ap')):
    pattern = '^' + form + '$'
    if refs[1].get(pattern) == old:
        refs[1][pattern] = new
with open('rules.json','w') as f:
 json.dump(dict(table=syllable_separator.tab_ceci,refs=refs),f,ensure_ascii=False)
model=rp.lsa_space()._lsa_model
print(len(model),np.asarray(next(iter(model.values()))).dtype)
with open('lsa.words','w') as f,open('lsa.vec','wb') as out:
 for k,v in model.items():
  assert '\n' not in k and len(v)==300
  print(k,file=f)
  np.asarray(v,dtype='<f8').tofile(out)

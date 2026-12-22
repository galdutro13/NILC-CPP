import ast,json,inspect,re,os,numpy as np
from nltk.tokenize import NLTKWordTokenizer
from nltk.tokenize.punkt import PunktTokenizer
import text_metrics as tm
from text_metrics.resource_pool import rp
from nlpnet.attributes import Affix
os.chdir('/work/models')
p=rp.pos_tagger()
p.load_tagger()
t=p._tagger
d=t.reader.word_dict
net=np.load('/opt/text_metrics/tools/nlpnet/pos-network.npz',allow_pickle=True,encoding='latin1')
with open('weights','wb') as f:
    sizes=[]
    for v in net['feature_tables']:
        sizes.append(v.shape)
        np.asarray(v,dtype='<f8').tofile(f)
    for name in ['hidden_weights','hidden_bias','output_weights','output_bias','transitions']:
        np.asarray(net[name],dtype='<f8').tofile(f)
w=NLTKWordTokenizer()
rules=w.STARTING_QUOTES+w.PUNCTUATION+[w.PARENS_BRACKETS,w.DOUBLE_DASHES,None]+w.ENDING_QUOTES+[(r,r' \1 \2 ') for r in w.CONTRACTIONS2+w.CONTRACTIONS3]
def pattern(r):
    return ('(?x)' if r.flags & re.X else '')+('(?i)' if r.flags & re.I else '')+r.pattern.replace(r'\u2012-\u2015','‒-―')
def punkt(lang):
    p=PunktTokenizer(lang)
    return dict(ab=list(p._params.abbrev_types),start=list(p._params.sent_starters),coll=[a+' '+b for a,b in p._params.collocations],ortho=p._params.ortho_context)
l=PunktTokenizer('portuguese')._lang_vars
repls=next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(inspect.getsource(tm.Text))) if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='replace_list')
cfg=dict(sizes=sizes,words=dict(d),rare=d.index_rare,suffix=Affix.suffix_codes,tags=[t.itd[i] for i in range(26)],left=net['padding_left'].tolist(),right=net['padding_right'].tolist(),pt=punkt('portuguese'),en=punkt('english'),repls=repls,word=pattern(l._word_tokenizer_re()),end=pattern(l.period_context_re()),rules=[([pattern(z[0]),re.sub(r'\\([0-9])',r'$\1',z[1].replace(r'\g<0>','$0'))] if z else ['','']) for z in rules])
print(sizes,cfg['left'],cfg['end'])
with open('config.json','w') as f:json.dump(cfg,f,ensure_ascii=False)
with open('psy.tsv','w') as f:
    for word,d in rp.psicolinguistico().items():
        print(word,*[d[k] for k in ['concretude','imageabilidade','familiaridade','idade_aquisicao']],sep='\t',file=f)

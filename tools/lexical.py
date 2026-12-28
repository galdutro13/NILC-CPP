import text_metrics as tm,json,os
from text_metrics.resource_pool import rp
from text_metrics.metrics import connectives as c,guten,tokens
from brwac import HEADER, brwac_frequencies
os.chdir('/work/models')
for name,values in [('brwac',brwac_frequencies(tm.config['FREQUENCIES_BRWAC'])),('bra',rp.brasileiro_frequencies())]:
    with open(name+'.tsv','w') as f:
        if name == 'brwac':
            print(HEADER, file=f)
        for k,v in values.items():print(k,v,sep='\t',file=f)
tag=rp.pos_tagger().tagset
# Normalize the one legacy "nenhum" rule without mutating the tagger.
operators = [
    [('nenhum', ('PROADJ', 'PROSUB'))]
    if row == [('nenhum', ('PROAJD', 'PROSUB'))] else row
    for row in tag.LOGIC_OPERATORS
]
patterns={'logic_operators':operators,'negation_ratio':tag.NEGATIONS,'and_ratio':[tag.AND],'if_ratio':[tag.IF],'or_ratio':[tag.OR]}
for key in ['all','add_pos','add_neg','tmp_pos','tmp_neg','cau_pos','cau_neg','log_pos','log_neg']:
    patterns[('' if key=='all' else key+'_')+'conn_ratio']=getattr(c,'get_'+key+'_conn')(rp)
def inventory(rows):
    phrases = (' '.join(s.strip().lstrip('\ufeff').lower().split()) for s in rows)
    return list(dict.fromkeys(s for s in phrases if s))

with open('patterns.json','w') as f:
    json.dump(dict(simple=list(rp.simple_words()),indef=list(rp.pronomes_indefinidos()),personal=tokens.PersonalPronounsRatio.personal_pronouns,easy=inventory(rp.conjuncoes_fund1()),hard=inventory(rp.conjuncoes_fund2()),patterns=patterns,positive=rp.positive_words(),negative=rp.negative_words()),f,ensure_ascii=False)

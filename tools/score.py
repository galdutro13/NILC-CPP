import os,pathlib,re,json
d=pathlib.Path(os.environ['D'])
s=(d/'state/lxverbose').read_text().split('Parsing [sent. ')[1:]
trees=[t for k,tokens,ts in map(json.loads,(d/'data/official.trees').open()) for t in ts]
for i,(row,c,t) in enumerate(zip(s,(d/'data/official.lx').read_text().splitlines(),trees)):
 expected=re.sub(r' [^() ]+\)',')',t).replace(' ','')
 if expected==c[c.index('('):]:continue
 m=re.search(r'Comb iScore ([\d\-.]+)',row)
 print(i+1,m.group(1)[:9] if m else 'PCFG',c[:11],row.splitlines()[0][:82])

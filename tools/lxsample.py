import json,os,re,pathlib
root=pathlib.Path(os.environ['D'])
raw=(root/'data/ptb.lx').read_text().splitlines()
i=0
with (root/'state/subset').open('w') as f:
 for k,w,t in map(json.loads,(root/'data/pilot.trees').open()):
  for j,s in enumerate(t):
   if i>=len(raw):break
   a=raw[i]
   if len(w)==len(t) and re.sub(r' [^() ]+\)',')',s).replace(' ','')!=a[a.index('('):] and 'Mostrar' not in s:
    print(*w[j],file=f)
    print(i,len(w[j]),a[:14])
   i+=1

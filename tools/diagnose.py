import json,os,pathlib,re,sys,difflib,collections
d=pathlib.Path(os.environ['D'])/'data'
def shapes(t):return re.sub(r' [^() ]+\)',')',t).replace(' ','')
gold=[];words=[];docs=[]
for i,(key,w,t) in enumerate(map(json.loads,(d/'pilot.trees').open())):
 gold.extend(map(shapes,t))
 docs.extend([i]*len(t))
 words.extend(re.findall(r' ([^() ]+)\)',x) for x in t)
raw=(d/'ptb.lx').read_text().splitlines()
got=[t[t.index('('):] for t in raw]
diff=collections.Counter()
for op,a,b,c,e in difflib.SequenceMatcher(None,gold,got,autojunk=False).get_opcodes():
 if op=='equal':continue
 if op=='insert' and a==len(gold):continue
 diff[op]+=max(b-a,e-c)
 if a<len(gold) and c<len(got):
  print(docs[a],op,b-a,e-c,a,c,raw[c][:13],str(words[a])[:100])
print(len(gold),len(got),diff)

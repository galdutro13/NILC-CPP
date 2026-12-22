import os,json,pathlib
p=pathlib.Path(os.environ['D'])/'data'
diff=0
for i,(a,b) in enumerate(zip((p/'dev.trace').open(),(p/'trace').read_text().split('DOC\n')[1:])):
 a=json.loads(a); b=[[l.rsplit(' ',1) for l in x.splitlines()] for x in ('\n'+b).split('\nS\n')[1:]]
 if a==b:continue
 diff+=1
 if diff<15:
    for s,t in zip(a,b):
        if s!=t:
            j=next((i for i,(u,v) in enumerate(zip(s,t)) if u!=v),min(len(s),len(t)))
            print(i,len(a),len(b),str(s[max(j-1,0):j+3])[:100],str(t[max(j-1,0):j+3])[:100]);break
print('diff',diff)

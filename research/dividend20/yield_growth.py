import sys; sys.path.insert(0,'research/dividend20'); from total_return import *; import numpy as np
W=dict(POL=4,APL=3,BAFL=3,INDU=2,**{s:14/9 for s in('EFERT','FFC','PAKT','OGDC','MCB','DCR','MTL','FCCL','GHNI')}); B5=pd.Timestamp('2021-12-24'); tot=0; rows=[]
for s in W:
    x=r[(r.sym==s)&(r['div'].fillna(0)>0)].copy(); x['date']=pd.to_datetime(x['date']); x=x[x.date>'2025-10-15']; print(s,[(str(d)[:10],l,round(v,1)) for d,l,v in zip(x.date,x.label,x['div'])],'face',FACE.get(s,10),'px',PX[s][0])
for s in W:
    for lab,a in (('10y',A),('5y',B5)):
        n=nav(s,.15,a); g=nav(s,1.,a); y=(B-a).days/365.25; print(s,lab,f"total {(n.iloc[-1]/n.iloc[0])**(1/y)-1:.1%} price only {(g.iloc[-1]/g.iloc[0])**(1/y)-1:.1%}",end=' | ')
    print()

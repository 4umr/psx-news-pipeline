import sys,json,pickle; sys.path.insert(0,'.')
import pandas as pd,numpy as np
from concurrent.futures import ThreadPoolExecutor
D='/tmp/claude-0/s/835112288022/scratchpad/div/'
h=pd.read_csv('data/history_2010.csv.gz'); print(h.columns.tolist(),h.date.max()); h['val']=h.c*h.v
L=h[h.date>=sorted(h.date.unique())[-60]].groupby('sym').val.median(); 
r=pd.read_csv('data/results.csv.gz',parse_dates=['date']); r['kind']=r.kind.fillna('')
a=r[r.kind.isin(['FY','CY'])&(r.date>='2016-06-01')]
g=pd.read_csv('data/results.csv.gz',parse_dates=['date']); g['cy']=g.date.dt.year; g=g[(g.date>='2016-07-01')]; g['pay']=g['div'].fillna(0)>0
yrs=g[g.pay].groupby('sym').cy.nunique()
liq=[s for s in L.index if L[s]>=2e6]; print('listed',len(L),'liquid 2m',len(liq),'5m',int((L>=5e6).sum()))
cand=[s for s in liq if yrs.get(s,0)>=8]; print('first cut',len(cand),cand)
from pipeline.sources import khi
khi.GAP=min(getattr(khi,'GAP',.8),.8)
o={}
def one(s):
    for _ in range(2):
        try:
            x=khi.dividends(s)
            if x: return s,x
        except Exception as e: pass
    return s,None
with ThreadPoolExecutor(3) as ex:
    for s,x in ex.map(one,cand): o[s]=x
pickle.dump((o,L,cand),open(D+'s1.pkl','wb')); print('no khi:',[s for s in cand if not o[s]])
ok=[]
for s in cand:
    if not o[s]: continue
    y={d['year']:d['cash_pct'] or 0 for d in o[s]}; last=max(y); w=[y.get(k) for k in range(2016,2027)]
    m=[k for k in range(2017,2026) if not y.get(k)]
    print(s,round(L[s]/1e6,1),last,w,'GAPS' if m else '',m or '')

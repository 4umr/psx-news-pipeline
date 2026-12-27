"""Which 5-year periods of the final six lost to inflation, and why: starting yield, P/E, profit growth, inflation."""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; import numpy as np
from multiprocessing import Pool; import old_companies as OC; from all_phases import dd,TB; from pipeline import earnings
F=dict(POL=7,BAFL=7,HUBC=6,APL=6,FFC=5,OLPL=5); H0=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); H0=H0[H0.sym.isin(F)].sort_values(['sym','date']); A0=pd.Timestamp('2010-01-04')
import time
def comp(s):
    for k in range(4):
        c=earnings.company(s)
        if c is not None: return c
        time.sleep(3)
EPS={s:comp(s) for s in F} if __name__=='__main__' else {}
def one(s):
    TR.h=H0[H0.sym==s]; n=nav(s,.075 if s=='HUBC' else .15,A0); g=nav(s,1.,A0); f=lambda x:x[~x.index.duplicated()].reindex(dd).ffill()
    c=EPS[s].dropna(subset=['ttm']); e=pd.Series(c.ttm.values,index=pd.to_datetime(c.date)); e=e[~e.index.duplicated(keep='last')].sort_index().reindex(dd,method='ffill'); return s,f(n),f(g),e
if __name__=='__main__':
    with Pool(4) as p: Q={s:(n,g,e) for s,n,g,e in p.map(one,F,chunksize=1)}
    C=OC.C.reindex(dd).ffill().bfill(); d5=1826; W=[]
    for i in range(366,len(dd)-d5,21):
        a,b=dd[i],dd[i+d5]; t=sum(w*Q[s][0][b]/Q[s][0][a] for s,w in F.items())/36; pr=sum(w*Q[s][1][b]/Q[s][1][a] for s,w in F.items())/36
        y=sum(w*((Q[s][0][a]/Q[s][0][dd[i-365]])/(Q[s][1][a]/Q[s][1][dd[i-365]])-1) for s,w in F.items())/36
        # P/E relative to today: price index over ttm (both in today's shares)
        W.append((a,b,t,pr,y,C[b]/C[a],TB[b]/TB[a]))
    W=pd.DataFrame(W,columns='a b tot price y cpi tb'.split()); W['ok']=W.tot>W.cpi; print('shares only: beat CPI',round(W.ok.mean(),2),'beat TB',round((W.tot>W.tb).mean(),2),len(W))
    g=W.groupby(W.a.dt.year).agg(n=('ok','size'),beat=('ok','mean'),tot=('tot',lambda x:x.median()**.2-1),cpi=('cpi',lambda x:x.median()**.2-1),y=('y','median'),price=('price',lambda x:x.median()**.2-1)); print(g.round(3).to_string())
    for lo,hi in ((0,.06),(.06,.075),(.075,.09),(.09,.2)):
        q=W[(W.y>=lo)&(W.y<hi)]; print(f'start yield {lo:.1%}-{hi:.1%} n {len(q)} beat CPI {q.ok.mean():.0%} beat TB {(q.tot>q.tb).mean():.0%} median {q.tot.median()**.2-1:.1%} worst {q.tot.min()**.2-1:.1%}', q.a.dt.year.value_counts().sort_index().to_dict())
    for t in ('2017-05-24','2019-08-16','2021-06-14','2023-01-17','2026-12-24'):
        o={}
        for s in F:
            e=Q[s][2][t]; g_=Q[s][1]; px=PX[s][0]*g_[t]/g_.iloc[-1]; o[s]=(round(px,1),round(e,1),round(px/e,1) if e>0 else None)
        print(t,o,'basket P/E',round(36/sum(w/o[s][2] for s,w in F.items()),1) if all(v[2] for v in o.values()) else None)

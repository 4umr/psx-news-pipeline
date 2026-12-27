"""The plan as it would be run: each quarter end buy any stock passing the four checks (max 20% each), hold until a sell rule fires, the rest in T-bills. 0.4% cost a trade side, dividends after 15% tax."""
import sys,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']; import pandas as pd,numpy as np; import old_companies as OC; from all_phases import dd,TB
from pipeline.pf.data import index_series; from datetime import datetime
D='/tmp/claude-0/s/835112288022/scratchpad/div/'; X=pd.read_pickle(D+'second.pkl'); N=pd.read_pickle(D+'secnav.pkl'); C=OC.C.reindex(dd).ffill().bfill(); K=index_series(datetime(2026,12,27)); K.index=pd.to_datetime(K.index); K=K.reindex(dd).ffill()
X['net']=X.dps*.85/X.c; X['pay']=X.dps/X.ttm; X['ok']=(X.net>=.09)&(X.prev>0)&(X.q>=X.qly)&(X.age<=200)&(X.pay>0)&(X.pay<.8)
G={d:g.set_index('sym') for d,g in X.groupby('date')}; ds=sorted(G)
def run(cap=.2,sell=True,drop=(),gate='ok',maxn=99):
    v=1.;H={};cash=1.;out=[];tr=0;down={}
    for i,d in enumerate(ds):
        g=G[d]; 
        if i:
            p=ds[i-1]; cash*=TB[d]/TB[p]
            for s in list(H):
                a,b=N[s].get(p),N[s].get(d); H[s]*=b/a if a==a and b==b and a else 1.
        for s in list(H):
            if s in g.index:
                z=g.loc[s]; down[s]=down.get(s,0)+1 if z.q<z.qly else 0
                if sell and (z.dps==0 or z.ttm<0 or down[s]>=2): cash+=H.pop(s)*.996; tr+=1; down.pop(s,None)
        v=cash+sum(H.values()); f=g[g[gate]].sort_values('net',ascending=False)
        for s in f.index:
            if s in H or s in drop or N.get(s) is None or cash<v*.02 or len(H)>=maxn: continue
            w=min(cap*v,cash); H[s]=w*.996; cash-=w; tr+=1; down[s]=0
        v=cash+sum(H.values()); out.append((d,v,len(H),1-cash/v))
    e=dd[-1]; p=ds[-1]; v=cash*TB[e]/TB[p]+sum(x*(N[s].get(e)/N[s].get(p) if N[s].get(e)==N[s].get(e) else 1) for s,x in H.items()); out.append((e,v,len(H),0)); return pd.DataFrame(out,columns='d v n inv'.split()).set_index('d'),tr
def line(nm,s):
    def c(a,b): z=s[(s.index>=a)&(s.index<=b)]; return (z.iloc[-1]/z.iloc[0])**(365.25/(z.index[-1]-z.index[0]).days)-1
    w=[(s.iloc[i+20]/s.iloc[i],C[s.index[i+20]]/C[s.index[i]],TB[s.index[i+20]]/TB[s.index[i]]) for i in range(len(s)-20)]; print(f"{nm:30s} all {c('2012','2027'):+.1%} | 2012-16 {c('2012','2016-12-31'):+.1%} | 2017-19 {c('2016-12-31','2019-12-31'):+.1%} | 2020-26 {c('2019-12-31','2027'):+.1%} | worst quarter-end fall {(s/s.cummax()-1).min():.0%} | 5y beat CPI {np.mean([a>b for a,b,_ in w]):.0%} TB {np.mean([a>t for a,_,t in w]):.0%} worst {min(a for a,*_ in w):.2f}x mid {np.median([a for a,*_ in w]):.2f}x")
if __name__=='__main__':
    six=('POL','BAFL','HUBC','APL','OLPL','FFC')
    for nm,k in (('PLAN rules, max 20%',{}),('without our names',dict(drop=six)),('max 10% each',dict(cap=.1)),('never sell',dict(sell=False))):
        o,tr=run(**k); line(nm,o.v); print(f"   avg names {o.n.mean():.1f}, invested {o.inv[:-1].mean():.0%}, trades {tr}")
    ix=pd.DatetimeIndex(ds+[dd[-1]]); line('KSE-100',K[ix]); line('T-bills after tax',TB[ix]); line('inflation',C[ix])
    o,_=run(); print({str(y):round(float(o.v[o.index.year==y].iloc[-1]/o.v[o.index.year==y-1].iloc[-1]-1),2) for y in range(2013,2027)})

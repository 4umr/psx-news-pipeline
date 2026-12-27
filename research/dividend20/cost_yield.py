"""Dividends alone since 24 Dec 2021 as a yearly share of the price paid then, all liquid stocks; and today's yield with the profit trend."""
import sys; sys.path.insert(0,'research/dividend20'); from total_return import *; import numpy as np; from pipeline import engines as E, earnings; from pipeline.core20 import _sectors
B5=pd.Timestamp('2021-12-24'); df=pd.read_csv('state/prices.csv.gz',parse_dates=['date']); sess=df.date.max(); from pipeline import prices; df=prices.adjust(df); sec=_sectors(); res=earnings.classify(pd.read_csv('data/results.csv.gz')); inc=E.div_table(df,res,sess,sec)
v=df[df.date>'2026-06-15'].assign(val=lambda x:x.c*x.v).groupby('sym').val.median(); L=[s for s in v[v>1e7].index if s in PX]; lr=res.dropna(subset=['eps_q']).sort_values('date'); out=[]
for s in L:
    try:
        n=nav(s,.15,B5); g=nav(s,1.,B5); u=n/g/(n.iloc[0]/g.iloc[0]); y=(B-B5).days/365.25
        x=h[(h.sym==s)&(h.date>=B5)&(h.c>0)]
        un=(u.diff().fillna(0)/u.shift(1).fillna(1)); cash=(un*(g/g.iloc[0])).sum()  # dividend cash on the starting price, not reinvested
        q=lr[lr.sym==s].tail(3); up=[(a>=b) for a,b in zip(q.eps_q,q.eps_q_ly)]; t=inc.loc[s] if s in inc.index else None; tx=.075 if s in('HUBC','NPL','NCPL','KAPCO','SPWL','LPL','PKGP','EPQL') else .15
        out.append(dict(s=s,sec=(sec.get(s) or '')[:16],cash=cash/y,total=(n.iloc[-1]/n.iloc[0])**(1/y)-1,price=(g.iloc[-1]/g.iloc[0])**(1/y)-1,net=(t.dps12*(1-tx)/PX[s][0]) if t is not None else 0,prev=(t.dps12/t.prev-1) if t is not None and t.prev else np.nan,q=''.join('U' if a else 'd' for a in up),g=round(q.eps_q.iloc[-1]/q.eps_q_ly.iloc[-1]-1,2) if len(q) and q.eps_q_ly.iloc[-1]>0 else np.nan,val=v[s]/1e6))
    except Exception as e: pass
Z=pd.DataFrame(out); Z.to_pickle(D+'cost.pkl'); pd.set_option('display.width',250); 
print('inflation',(400.5*np.exp(.021)*1.10/ (219.1*1.075))**.2-1); print(len(Z)); print(Z.sort_values('cash',ascending=False).head(24).round(3).to_string()); print(Z[Z.net>=.065].sort_values('net',ascending=False).round(3).to_string())

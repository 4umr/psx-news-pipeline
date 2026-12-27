"""The locked plan (POL 7, BAFL 7, HUBC 6, MCB 6, APL 5, FFC 5, gold 4) bought at the start of every phase: dividends alone, price alone, together, inflation."""
import sys,warnings,io,contextlib; warnings.filterwarnings('ignore'); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; import numpy as np
from multiprocessing import Pool; import old_companies as OC; from all_phases import PH,TB,k,dd
F=dict(POL=7,BAFL=7,HUBC=6,MCB=6,APL=5,FFC=5); TX={'HUBC':.075}
def one(s):
    TR.h=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']).query('sym==@s').sort_values('date'); A0=pd.Timestamp('2010-01-04'); n=nav(s,TX.get(s,.15),A0); g=nav(s,1.,A0); return s,n[~n.index.duplicated()].reindex(dd).ffill(),g[~g.index.duplicated()].reindex(dd).ffill()
if __name__=='__main__':
    with Pool(4) as p: Q={s:(n,g) for s,n,g in p.map(one,F)}
    exec(open('research/dividend20/beat_inflation.py').read().split("W={2007")[0].split("g=yf")[1].join(['g=yf','']) if False else '')
    import yfinance as yf; y=yf.download(['GC=F','PKR=X'],start='2009-12-01',progress=False,auto_adjust=True)['Close'].ffill(); G=(y['GC=F']*y['PKR=X']).reindex(dd.union(y.index)).ffill().reindex(dd).bfill(); C=OC.C.reindex(dd).ffill().bfill()
    EXT=[('six lost years 17-23',pd.Timestamp('2017-05-24'),pd.Timestamp('2023-06-23')),('all 2010-26',dd[0],dd[-1]),('last 10y',pd.Timestamp('2016-12-24'),dd[-1]),('last 5y',pd.Timestamp('2021-12-24'),dd[-1])]
    for nm,a,b in PH+EXT:
        t=(b-a).days/365.25; cash=price=tot=0
        for s,w in F.items():
            n,g=Q[s]; u=(n/n[a])/(g/g[a]); z=u[a:b]; q=(z.diff()/z.shift(1)).fillna(0)*(g[a:b]/g[a]); cash+=w*q.sum(); price+=w*g[b]/g[a]; tot+=w*n[b]/n[a]
        cp=C[b]/C[a]; gl=G[b]/G[a]; T=(tot+4*gl)/40; an=lambda x:x**(1/t)-1
        print(f"{nm:22s} {t:4.1f}y | divs alone {cash/36/t:5.1%}/yr of cost | shares price {price/36-1:+5.0%} ({an(price/36):+.1%}/yr) shares total {tot/36-1:+5.0%} ({an(tot/36):+.1%}/yr) | whole plan {T-1:+5.0%} ({an(T):+.1%}/yr) | inflation {cp-1:+4.0%} ({an(cp):.1%}/yr) | tb {TB[b]/TB[a]-1:+.0%} | KSE {k[:b].iloc[-1]/k[a:].iloc[0]-1:+.0%} | 40-> {40*T:.0f}")
    M=sum(w*Q[s][0]/Q[s][0].iloc[0]*0 for s,w in F.items()); W5=[]
    for i in range(0,len(dd)-1826,21):
        a,b=dd[i],dd[i+1826]; T=(sum(w*Q[s][0][b]/Q[s][0][a] for s,w in F.items())+4*G[b]/G[a])/40; W5.append((T,C[b]/C[a]))
    W5=np.array(W5); print('5y windows',len(W5),'beat CPI',(W5[:,0]>W5[:,1]).mean(),'worst',40*W5[:,0].min(),'median',40*np.median(W5[:,0]),'1in10',40*np.quantile(W5[:,0],.1),'worst vs CPI',(W5[:,0]/W5[:,1]).min()-1)

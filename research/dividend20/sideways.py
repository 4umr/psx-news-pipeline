"""Which of the six drag the plan down, and what do OLPL, DCR, EFERT... add? Rs 36 lakh shares + 4 gold, bought at each start, same windows for all."""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; import numpy as np
from multiprocessing import Pool; import old_companies as OC; from all_phases import dd
H0=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); H0=H0[H0.date>='2015-09-01'].sort_values(['sym','date']); A0=pd.Timestamp('2016-06-10'); D2=dd[dd>=A0]
def one(s):
    TR.h=H0[H0.sym==s]; n=nav(s,.075 if s=='HUBC' else .15,A0); return s,n[~n.index.duplicated()].reindex(D2).ffill().bfill()
if __name__=='__main__':
    S='POL BAFL HUBC MCB APL FFC OLPL DCR EFERT FABL HMB PAKT MTL'.split()
    with Pool(4) as p: Q=dict(p.map(one,S,chunksize=1))
    y=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/assets/yf.pkl')[['GC=F','PKR=X']].ffill(); G=(y['GC=F']*y['PKR=X']).reindex(D2.union(y.index)).ffill().reindex(D2).bfill(); C=OC.C.reindex(D2).ffill()
    P_=[('bust','2017-05-24','2019-08-16'),('slide','2021-06-14','2023-01-17'),('lost6','2017-05-24','2023-06-23'),('fall26','2026-01-23','2026-12-24'),('bull','2023-01-17','2026-01-23'),('y4','2022-12-23','2026-12-24'),('y5','2021-12-24','2026-12-24'),('y10','2016-12-24','2026-12-24')]
    N=dict(POL=.121,BAFL=.0875,HUBC=.089,MCB=.079,APL=.0905,FFC=.074,OLPL=.112,DCR=.058,EFERT=.050,FABL=.061,HMB=.10,PAKT=.084,MTL=.06)
    print('inflation',{n:f'{(C[b]/C[a])**(365.25/(pd.Timestamp(b)-pd.Timestamp(a)).days)-1:.1%}' for n,a,b in P_})
    def ev(nm,F):
        t=sum(F.values()); F={s:w*36/t for s,w in F.items()}; o=[]
        for n,a,b in P_: yv=(pd.Timestamp(b)-pd.Timestamp(a)).days/365.25; x=(sum(w*Q[s][b]/Q[s][a] for s,w in F.items())+4*G[b]/G[a])/40; o.append(f'{n} {x**(1/yv)-1:+.1%}')
        W=[]; V=sum(w*Q[s] for s,w in F.items())
        for i in range(0,len(D2)-1826,21): a,b=D2[i],D2[i+1826]; W.append(((sum(w*Q[s][b]/Q[s][a] for s,w in F.items())+4*G[b]/G[a])/40,C[b]/C[a]))
        W=np.array(W); print(f"{nm:34s} yield {sum(F[s]*N[s] for s in F)/36:.1%} | {' '.join(o)} | 5y beat CPI {(W[:,0]>W[:,1]).mean():.0%} worst {40*W[:,0].min():.0f} mid {40*np.median(W[:,0]):.0f}")
    V={'FINAL 8.9%':dict(POL=7,BAFL=7,DCR=7,FFC=6,APL=5,OLPL=4),'TILT':dict(POL=8,BAFL=8,DCR=4,FFC=5,APL=6,OLPL=5),'HIGH 10.5%':dict(POL=12,BAFL=8,APL=8,OLPL=8),'POL OLPL only':dict(POL=22,OLPL=14)}
    from all_phases import TB
    F=V['FINAL 8.9%']
    for nm,a,b in (('lost six years','2017-05-24','2023-06-23'),('flat stretch','2021-06-14','2023-06-23'),('2018-2022','2017-12-29','2022-12-30')):
        t=(pd.Timestamp(b)-pd.Timestamp(a)).days/365.25; W=sum(w*Q[x][b]/Q[x][a] for x,w in F.items())/36; A=(36*W+4*G[b]/G[a])/40; print(nm,round(t,1),'shares only',f'{W-1:+.0%} {W**(1/t)-1:.1%}','plan',f'{A-1:+.0%} {A**(1/t)-1:.1%}','tbill',f'{TB[b]/TB[a]-1:+.0%} {(TB[b]/TB[a])**(1/t)-1:.1%}','cpi',f'{C[b]/C[a]-1:+.0%}',{x:f'{(Q[x][b]/Q[x][a])**(1/t)-1:.0%}' for x in F})

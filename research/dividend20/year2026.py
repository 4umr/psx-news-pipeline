import sys,warnings; warnings.filterwarnings('ignore'); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; from datetime import datetime
from pipeline import earnings; from pipeline.pf.data import index_series
H0=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); H0=H0[H0.date>='2025-12-01'].sort_values(['sym','date']); F=dict(POL=7,BAFL=7,DCR=7,FFC=6,APL=5,OLPL=4)
k=index_series(datetime(2026,12,27)); k.index=pd.to_datetime(k.index); y=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/assets/yf.pkl')[['GC=F','PKR=X']].ffill(); G=y['GC=F']*y['PKR=X']
for a in ('2025-12-31','2025-12-24'):
    a=pd.Timestamp(a); T=P=C=0
    print('=====',a.date(),'KSE',f"{k.iloc[-1]/k[:a].iloc[-1]-1:.1%}",k.index[-1].date(),'peak',k['2026'].max(),k['2026'].idxmax().date(),'gold',f'{G[:"2026-12-24"].iloc[-1]/G[:a].iloc[-1]-1:.1%}')
    for s,w in F.items():
        TR.h=H0[(H0.sym==s)]; n=nav(s,.15,a); g=nav(s,1.,a); x=H0[(H0.sym==s)&(H0.date>=a)&(H0.c>0)]; p0=x.c.iloc[0]; pr=g.iloc[-1]/g.iloc[0]-1; tr=n.iloc[-1]/n.iloc[0]-1
        ev=x.assign(p=x.c.shift(1)); ev=ev[(ev.ref/ev.p<.9985)][['date','p','ref']]; u=(n/n.iloc[0])/(g/g.iloc[0]); cash=((u.diff()/u.shift(1)).fillna(0)*(g/g.iloc[0])).sum()
        T+=w*(1+tr); P+=w*pr; C+=w*cash; print(f"{s:5} start {x.date.iloc[0].date()} {p0} end {PX[s][0]} price {pr:+.1%} cash {cash:.1%} total {tr:+.1%} Rs lac: price {w*pr:+.2f} div {w*cash:.2f}",[(str(d)[5:10],round(q-z,2)) for d,q,z in zip(ev.date,ev.p,ev.ref)])
    gl=G[:'2026-12-24'].iloc[-1]/G[:a].iloc[-1]; print('shares',f'price {P/36:+.1%} cash {C/36:.1%} total {T/36-1:+.1%}','| lac price',round(P,2),'div',round(C,2),'gold',round(4*(gl-1),2),'| plan end',round(T+4*gl,2),f'{(T+4*gl)/40-1:+.1%}')
for s in F:
    c=earnings.company(s).dropna(subset=['eps_q']); z=c.dropna(subset=['ttm']); print(s,'ttm now',z.ttm.iloc[-1],'yr ago',z.ttm.iloc[-5],f'{z.ttm.iloc[-1]/z.ttm.iloc[-5]-1:+.0%}')

"""What happens after a PSX share jumps? Every share that DOUBLED within 60 sessions, 2010-2026: a buyer at that close, later.
Prices adjusted for the reference price on ex-dates (dividends, bonus and rights count). One event per share per 250 sessions.
Rs traded = median of the 60 sessions BEFORE the jump window. Shares since removed from PSX are missing: real results were worse."""
import warnings; warnings.filterwarnings('ignore')
import pandas as pd, numpy as np
d=pd.read_csv('data/history_2010.csv.gz'); d.columns=[c.lower() for c in d.columns]; print(d.columns.tolist(),len(d))
s='symbol' if 'symbol' in d else 'sym'; c='close' if 'close' in d else 'c'; v='volume' if 'volume' in d else 'v'
d['date']=pd.to_datetime(d['date']); d=d.sort_values([s,'date'])
ref=next((x for x in('ldcp','ref','prev') if x in d),None); print('ref',ref)
E=[];B=[]
for sym,g in d.groupby(s):
    g=g[g[c]>0].drop_duplicates('date'); 
    if len(g)<400: continue
    p=g[c].values.astype(float); r=np.ones(len(p))
    pr=g[ref].values.astype(float) if ref else np.r_[p[0],p[:-1]]
    ok=pr>0; r[1:]=np.where(ok[1:],p[1:]/np.where(ok[1:],pr[1:],1),p[1:]/p[:-1]); r=np.clip(r,.5,1.6); q=np.cumprod(r)
    val=pd.Series(p*g[v].values.astype(float)); dt=g['date'].values; last=-999
    for i in range(120,len(q)):
        lo=q[i-60:i+1].min()
        base=val.iloc[i-120:i-60].median()
        if i%60==0 and i+250<len(q) and base>0: B.append((base,q[i+250]/q[i]-1,q[i+1:i+251].min()/q[i]-1))
        if q[i]/q[i-60]>=2 and i-last>250 and base>0 and p[i]>=1:
            last=i; f=q[i+1:i+251]
            if len(f)<250: continue
            pk=np.maximum.accumulate(np.r_[q[i],f]); 
            k=int(np.argmax(np.r_[q[i],f])); E.append((sym,pd.Timestamp(dt[i]).date(),base,q[i+60]/q[i]-1,q[i+125]/q[i]-1,f[-1]/q[i]-1,(np.r_[q[i],f]/pk-1).min(),f.min()/q[i]-1,k))
e=pd.DataFrame(E,columns='sym date base r3 r6 r12 fall low k'.split()); b=pd.DataFrame(B,columns=['base','r12','low'])
def show(n,x): print(f"{n:34s} n {len(x):4d} shares {x.sym.nunique():3d} | 12m: lower {(x.r12<0).mean():.0%} median {x.r12.median():+.0%} mean {x.r12.mean():+.0%} | 3m lower {(x.r3<0).mean():.0%} med {x.r3.median():+.0%} 6m lower {(x.r6<0).mean():.0%} med {x.r6.median():+.0%} | fell 40% from peak {(x.fall<=-.4).mean():.0%} | buyer down 40% at some point {(x.low<=-.4).mean():.0%} 30% {(x.low<=-.3).mean():.0%} | median peak day {x.k.median():.0f}")
show('all doubled in 60 sessions',e); t=1e6
for n,m in (('thin (<Rs 1m a day before)',e.base<1e6),('Rs 1-20m',(e.base>=1e6)&(e.base<2e7)),('big (Rs 20m+ a day)',e.base>=2e7)): show(n,e[m])
e['y']=[x.year for x in e.date]
for a,z in((2010,2016),(2017,2020),(2021,2026)): show(f'{a}-{z}',e[e.y.between(a,z)])
for a,z in((2010,2016),(2017,2020),(2021,2026)): show(f'thin {a}-{z}',e[e.y.between(a,z)&(e.base<1e6)])
print('any share any day: 12m lower',f"{(b.r12<0).mean():.0%} median {b.r12.median():+.0%} down 40% {(b.low<=-.4).mean():.0%}  thin lower {(b[b.base<1e6].r12<0).mean():.0%} median {b[b.base<1e6].r12.median():+.0%} down 40% {(b[b.base<1e6].low<=-.4).mean():.0%} n {len(b)}")
print(e.groupby('y').r12.agg(['size','median',lambda x:(x<0).mean()]).round(2).to_string())

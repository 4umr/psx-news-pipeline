"""What analysts say about the index, tested on the KSE-100 (total return index) daily since May 2002 and T-bills (3-month
PKRV) since January 2006: support and resistance, the 200-day average, falls, big red days, months, holding periods,
monthly investing, and the four phases (trend x direction of T-bill yields).
Run from the repo root; the index comes from scstrade, the yields from Karachi Stocks (cached PKRV file)."""
import sys,pickle,logging,warnings; sys.path.insert(0,'.'); logging.disable(50); warnings.filterwarnings('ignore')
import numpy as np,pandas as pd,re
from pathlib import Path
C=Path('data/kse_ohlc.pkl')
if C.exists(): K=pd.read_pickle(C)
else:
    from pipeline.sources import scs
    r=[x for x in scs.index_history(9000) if x.get('kse_index_close')]
    K=pd.DataFrame([dict(d=pd.Timestamp(int(re.search(r'\d+',x['kse_index_date']).group())+18000000,unit='ms').normalize(),h=x['kse_index_high'],l=x['kse_index_low'],c=x['kse_index_close']) for x in r]).drop_duplicates('d').set_index('d').sort_index(); K.to_pickle(C)
K=K.drop(pd.Timestamp('2024-01-07'),errors='ignore'); c=K.c.astype(float); r1=c.pct_change();   # 7 Jan 2024 is a Sunday with a wrong close (78,824)
print('KSE-100',c.index[0].date(),c.index[-1].date(),len(c),'max one-day move',round(r1.abs().max()*100,1), 'gaps>10d',int((pd.Series(c.index).diff().dt.days>10).sum()))
tb=pd.read_pickle(sys.argv[1])['3m'].dropna()/100; tb=tb.reindex(c.index).ffill()
bill=(1+tb.fillna(0)/365).pow(pd.Series(c.index,index=c.index).diff().dt.days.fillna(0)).cumprod()
f=lambda n:c.shift(-n)/c-1
N={'3m':62,'6m':124,'12m':248}
def eff(mask,n):   # non-overlapping cases
    i=-10**9;k=0
    for j,b in enumerate(mask.to_numpy()):
        if b and j-i>=n: k+=1;i=j
    return k
def row(nm,m,ns=('3m','12m')):
    m=m.fillna(False).astype(bool); o=[f'{nm:44s} days {m.sum():5d}']
    for k in ns:
        x=f(N[k])[m].dropna(); o.append(f'{k}: middle {x.median():+6.1%} up {(x>0).mean():4.0%} worst tenth {x.quantile(.1):+6.1%} cases {eff(m&f(N[k]).notna(),N[k]):2d}')
    print(' | '.join(o))
print('\n== 200-day average'); m2=c.rolling(200).mean(); A=c>m2; A[m2.isna()]=False; B=(c<m2)
for h,(a,b) in {'all':('2003','2026'),'2003-2014':('2003','2014'),'2015-2026':('2015','2026')}.items():
    s=pd.Series(c.index,index=c.index).between(a+'-01-01',b+'-12-31'); print(h); row(' above',A&s); row(' below',B&s)
dn=pd.Series([c.iloc[i:i+62].min()/c.iloc[i]-1 for i in range(len(c))],index=c.index); print('worst fall in the next 3 months, middle: above',round(dn[A].median()*100,1),'below',round(dn[B].median()*100,1),'| fell 15%+: above',round((dn[A]<-.15).mean()*100),'% below',round((dn[B]<-.15).mean()*100),'%')
Z=c.index>='2006-01-03'; w=A.shift(1).fillna(False); ret=np.where(w,r1,bill.pct_change()); sw=(w!=w.shift()).astype(int)*.003; tm=(1+pd.Series(ret,index=c.index)-sw)[Z]
def st(x): x=x.cumprod(); y=(x.index[-1]-x.index[0]).days/365.25; return f'{x.iloc[-1]**(1/y)-1:.1%} a year, worst fall {(x/x.cummax()-1).min():.0%}'
print('since 2006: index',st(1+r1[Z]),'| in shares above the average, T-bills below',st(tm),'switches',int((w!=w.shift())[Z].sum()),'| T-bills',st(1+bill.pct_change()[Z]))
for a,b in (('2006','2013'),('2014','2019'),('2020','2026')): print('  ',a,b,'index',st(1+r1[a:b]),'| rule',st(tm[a:b]))
print('\n== support and resistance (old turning points of the last 250 sessions; +-4% whichever comes first, 60 sessions)')
hi,lo=c.rolling(41,center=True).max(),c.rolling(41,center=True).min(); v=c.to_numpy()
ph=[i for i in range(20,len(c)-20) if v[i]==hi.iloc[i]]; pl=[i for i in range(20,len(c)-20) if v[i]==lo.iloc[i]]; piv=sorted(ph+pl)
def first(i,g=.04,n=60):
    for j in range(i+1,min(len(v),i+n+1)):
        x=v[j]/v[i]-1
        if x>=g: return 1
        if x<=-g: return 0
    return None
def touches(side,extra=None):
    out=[];last=-99
    for i in range(300,len(v)-60):
        if i-last<10: continue
        L=[v[p] for p in piv if i-250<=p<=i-25] if extra is None else extra(i)
        w10=v[i-10:i]
        for x in L:
            g=v[i]/x-1
            if (side=='S' and 0<=g<=.01 and w10.max()>=x*1.03) or (side=='R' and -.01<=g<=0 and w10.min()<=x*.97): out.append(i);last=i;break
    return out
def tell(nm,I): 
    q=[first(i) for i in I]; q=[x for x in q if x is not None]; h=[np.mean([x for i in I if a<=c.index[i].year<=b and (x:=first(i)) is not None]) for a,b in((2003,2014),(2015,2026))]; print(f'{nm:46s} cases {len(q):3d} went up 4% first {np.mean(q):.0%} (2003-14 {h[0]:.0%}, 2015-26 {h[1]:.0%})')
rnd=lambda i:[k for k in (np.floor(v[i]/s)*s for s in (5000 if v[i]>40000 else 1000,)) ]+[np.ceil(v[i]/(5000 if v[i]>40000 else 1000))*(5000 if v[i]>40000 else 1000)]
S=touches('S'); R=touches('R'); allI=list(range(300,len(v)-60,5)); tell('any day',allI)
D=[i for i in range(300,len(v)-60) if v[i-10:i].max()/v[i]-1>=.02 and v[i]<v[i-1]]; Dn=[i for k,i in enumerate(D) if min([abs(i-s) for s in S] or [99])>3][::4]; tell('after a 2%+ dip, not at a support',Dn); tell('at an old support',S)
U=[i for i in range(300,len(v)-60) if 1-v[i-10:i].min()/v[i]>=.02 and v[i]>v[i-1]]; Un=[i for i in U if min([abs(i-s) for s in R] or [99])>3][::4]; tell('after a 2%+ rise, not at a resistance',Un); tell('at an old resistance',R)
tell('at a round number from above',touches('S',rnd)); tell('at a round number from below',touches('R',rnd)); m2v=m2.to_numpy(); tell('200-day average touched from above',touches('S',lambda i:[m2v[i]]))
newhi=(c>=c.rolling(250).max()); row('close at a new 1-year high',newhi)
bk=[i for i in range(301,len(v)-60) if v[i]>v[max(0,i-250):i].max() and v[i-60:i].max()<=v[max(0,i-250):i].max() and np.argmax(v[i-250:i])<190]; tell('breakout: first new 1-year high in 60+ sessions',bk)
print('\n== falls from the 1-year high'); dd=c/c.rolling(250,min_periods=200).max()-1
for a,b in ((-.05,.01),(-.1,-.05),(-.2,-.1),(-.3,-.2),(-1,-.3)): row(f' {b:+.0%} to {a:+.0%}',(dd>a)&(dd<=b),('3m','12m'))
row(' 10-20% under AND above the 200-day',(dd>-.2)&(dd<=-.1)&A); row(' 10-20% under AND below the 200-day',(dd>-.2)&(dd<=-.1)&B)
print('\n== big red days'); row(' one day -4% or worse',r1<=-.04); row(' five days -8% or worse',c.pct_change(5)<=-.08)
print('\n== how long you hold (every month-start)'); mm=c.groupby(c.index.to_period('M')).first(); bb=bill.groupby(c.index.to_period('M')).first()
for y in (1,2,3,5,7,10):
    q=(mm.shift(-12*y)/mm).dropna(); z=(bb.shift(-12*y)/bb)['2006-01':].dropna(); j=q.reindex(z.index).dropna(); print(f' {y:2d} years: lost money {(q<1).mean():4.0%} of {len(q)} | middle {q.median()**(1/y)-1:+.1%} a year | worst {q.min()**(1/y)-1:+.1%} | beat T-bills {(j>z.reindex(j.index)).mean():4.0%} of {len(j)}')
print('\n== missing the best days since 2006'); x=r1[Z].dropna(); 
for n in (0,10,20,40): y=x.drop(x.nlargest(n).index); print(' without the best',n,f'{(1+y).prod()**(365.25/(x.index[-1]-x.index[0]).days)-1:.1%} a year', '' if not n else f'| of these days below the 200-day average: {B.reindex(x.nlargest(n).index).mean():.0%}')
print('\n== months'); mr=c.groupby(c.index.to_period('M')).last().pct_change().dropna(); 
for k,g in mr.groupby(mr.index.month): print(' ',k,f'{g.median():+.1%} up {(g>0).mean():.0%} of {len(g)} | first half up {(g[:len(g)//2]>0).mean():.0%}, second {(g[len(g)//2:]>0).mean():.0%}')
wd=r1.groupby(r1.index.dayofweek).agg(['mean','count',lambda q:q.mean()/q.std()*len(q)**.5]); print(wd.round(4).to_string())
print('\n== phases: trend x T-bill yield against six months earlier (0.5 point or more down = falling)'); dr=(tb-tb.shift(124)).round(8); fall,rise=dr<=-.005,dr>=.005; E=pd.Series(Z,index=c.index)
for nm,m in ((' up-trend, yields falling',A&fall&E),(' up-trend, yields flat',A&~fall&~rise&E&dr.notna()),(' up-trend, yields rising',A&rise&E),(' down-trend, yields falling',B&fall&E),(' down-trend, yields flat',B&~fall&~rise&E&dr.notna()),(' down-trend, yields rising',B&rise&E)): row(nm,m,('6m','12m'))
print(' yield change over six months now',round(dr.iloc[-1]*100,2),'| index',c.iloc[-1],'200-day',round(m2.iloc[-1]),'| from 1-year high',f'{dd.iloc[-1]:.1%}')
print('\n== Rs 10,000 a month since 2006: at once each month, or wait in T-bills for a 10% dip'); d0=mm['2006-01':]; b0=bb['2006-01':]; a=sum(10000/d0)*c.iloc[-1]; cash=0;un=0;pb=None; ddm=(c/c.rolling(250,min_periods=1).max()-1).groupby(c.index.to_period('M')).first()
for p in d0.index:
    cash=cash*(b0[p]/pb if pb else 1)+10000; pb=b0[p]
    if ddm[p]<=-.10: un+=cash/d0[p]; cash=0
print(' every month',round(a/1e5,1),'lakh | wait for dips',round((un*c.iloc[-1]+cash)/1e5,1),'lakh | paid in',len(d0)*.1,'lakh')

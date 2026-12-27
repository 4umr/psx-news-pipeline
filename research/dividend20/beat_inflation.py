"""Rs 40 lac: which mix beat Pakistani inflation in every phase? Monthly, rebalanced yearly, income taxed 15%. KSE-100 is total return (gross of dividend tax: 0.9% a year taken off)."""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path.insert(0,'.')
import pandas as pd,numpy as np,yfinance as yf; from datetime import datetime; from pipeline.pf.data import index_series,POLICY
D='/tmp/claude-0/s/835112288022/scratchpad/div/'
k=index_series(datetime(2026,12,27)); k.index=pd.to_datetime(k.index); K=k.resample('M').last(); K=K['2007-12':]; rk=K.pct_change().dropna()-.009/12
P=pd.Series({pd.Timestamp(a):v for a,v in POLICY}).sort_index(); dd=pd.date_range('2007-06-01','2026-12-31'); P=P.reindex(dd.union(P.index)).ffill().reindex(dd).resample('M').mean(); tb=(P*.85/1200).reindex(rk.index)
g=yf.download(['GC=F','PKR=X'],start='2007-11-01',progress=False,auto_adjust=True)['Close'].ffill(); G=(g['GC=F']*g['PKR=X']).resample('M').last().pct_change().reindex(rk.index)
W={2007:64.8,2008:77.9,2009:88.5,2010:100,2011:111.9,2012:122.8,2013:132.2,2014:141.7,2015:145.3,2016:150.8,2017:156.9,2018:164.9,2019:182.3,2020:200.1,2021:219.1,2022:262.6,2023:343.4,2024:386.8,2025:400.5}
c=pd.Series({pd.Timestamp(y,6,30):np.log(v) for y,v in W.items()}); c[pd.Timestamp('2025-11-30')]=np.log(400.5)+.05*5/12; c[pd.Timestamp('2026-11-30')]=c[pd.Timestamp('2025-11-30')]+np.log(1.097); c[pd.Timestamp('2026-12-31')]=c[pd.Timestamp('2026-11-30')]+.006
i=c.sort_index().resample('M').last().interpolate(); CPI=np.exp(i); ci=CPI.pct_change().reindex(rk.index)
s=pd.read_pickle(D+'ser.pkl'); f=lambda x:(x.set_axis(pd.PeriodIndex(x.index,freq='M').to_timestamp('M').normalize())-.05*.15/12); full,inc=f(s['full']),f(s['inc'])
def mix(w,a,b=None):
    R=dict(kse=rk,tb=tb,gold=G,rule=full,inc=inc); ix=rk.index[(rk.index>=a)&(rk.index<=(b or rk.index[-1]))]; v={q:x for q,x in w.items()}; o=[]
    for n,t in enumerate(ix):
        o.append(sum(v.values())); v={q:x*(1+R[q].get(t,0)) for q,x in v.items()}
        o[-1]=sum(v.values())/o[-1]-1
        if n%12==11: T=sum(v.values()); v={q:T*x for q,x in w.items()}
    return pd.Series(o,index=ix)
def show(nm,r,yrs=(3,5)):
    n=(1+r).cumprod(); I=(1+ci.reindex(r.index)); y=len(r)/12; o=f"{nm:34s} {n.iloc[-1]**(1/y)-1:6.1%} real {(n.iloc[-1]/I.prod())**(1/y)-1:+5.1%} fall {(n/n.cummax()-1).min():5.0%}"
    for q in yrs:
        a=(1+r).rolling(12*q).apply(np.prod,raw=True).dropna(); b=I.rolling(12*q).apply(np.prod,raw=True).dropna(); e=(a/b)**(1/q)-1; tx=40*(1+.93*(a-1)); o+=f" | {q}y beat CPI {(e>0).mean():4.0%} worst real {e.min():+5.1%} median nominal {a.median()**(1/q)-1:5.1%} worst {a.min()**(1/q)-1:5.1%} 40->{40*a.min():.0f}/{40*a.quantile(.1):.0f}/{40*a.median():.0f}/{40*a.quantile(.9):.0f}"
    print(o); return r
M={'T-bills only':dict(tb=1),'KSE-100 only':dict(kse=1),'gold only':dict(gold=1),'20 sh/70 tb/10 g':dict(kse=.2,tb=.7,gold=.1),'30/60/10':dict(kse=.3,tb=.6,gold=.1),'40/45/15':dict(kse=.4,tb=.45,gold=.15),'40/50/10':dict(kse=.4,tb=.5,gold=.1),'50/35/15':dict(kse=.5,tb=.35,gold=.15),'62/25/13 (old plan)':dict(kse=.625,tb=.25,gold=.125)}
print('since 2008, shares = KSE-100, inflation',round(((1+ci).prod())**(12/len(ci))-1,4)); [show(n,mix(w,'2008-01-31')) for n,w in M.items()]
print('\nsince Feb 2015, shares picked by our rules'); a='2015-02-28'; b='2026-11-30'
Z={'T-bills':dict(tb=1),'KSE-100':dict(kse=1),'dividend shares only (rule)':dict(inc=1),'all rules shares':dict(rule=1),'40 div/50/10':dict(inc=.4,tb=.5,gold=.1),'40 div/45/15':dict(inc=.4,tb=.45,gold=.15),'50 div/40/10':dict(inc=.5,tb=.4,gold=.1),'40 KSE/45/15':dict(kse=.4,tb=.45,gold=.15)}; [show(n,mix(w,a,b)) for n,w in Z.items()]
PH=[('2008 crash','2008-04-30','2009-01-31'),('flat 10-11','2009-12-31','2011-12-31'),('bull 12-17','2011-12-31','2017-05-31'),('bust 17-19','2017-05-31','2019-08-31'),('lost 6 years 17-23','2017-05-31','2023-06-30'),('high inflation 21-23','2021-06-30','2023-06-30'),('bull 23-26','2023-06-30','2026-01-31'),('fall 2026','2026-01-31','2026-11-30')]
print('\nphases: inflation, tbill, kse, gold, dividend shares, 40/45/15 kse, 40/45/15 div, 25/10/5 kse')
for n,p,q in PH:
    z=lambda r:(1+r[(r.index>p)&(r.index<=q)]).prod()-1; e=[z(ci),z(tb),z(rk),z(G),z(inc) if p>='2015' else np.nan]+[z(mix(w,pd.Timestamp(p)+pd.Timedelta(days=1),pd.Timestamp(q))) if not('inc' in w and p<'2015') else np.nan for w in (dict(kse=.4,tb=.45,gold=.15),dict(inc=.4,tb=.45,gold=.15),dict(kse=.625,tb=.25,gold=.125))]; print(f'{n:22s}',[f'{x:+.0%}' for x in e])

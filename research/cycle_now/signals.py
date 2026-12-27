"""Do valuation and the end of a hiking cycle say anything about the next 12 and 24 months? And three scenarios for the KSE-100 to December 2028."""
import sys,pickle,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import pandas as pd,numpy as np
D='/tmp/claude-0/s/835112288022/scratchpad/div/long/'; K=pickle.load(open(D+'idx.pkl','rb')); K.index=pd.to_datetime(K.index); K=K[~K.index.duplicated()].sort_index().dropna()[:'2026-12-24']
at=lambda d: K.asof(pd.Timestamp(d)); E=K.index[-1]
def fwd(d,m): e=pd.Timestamp(d)+pd.DateOffset(months=m); return at(e)/at(d)-1 if e<=E else np.nan
print('LAST HIKE of a cycle -> next 12 / 24 months'); 
for d in ('2008-11-12','2010-11-29','2013-11-15','2019-07-16','2023-06-26'): print(d,f"{fwd(d,12):+.0%} {fwd(d,24):+.0%}")
print('FIRST CUT -> next 12 / 24 months')
for d in ('2009-04-20','2011-07-30','2014-11-15','2020-03-17','2024-06-10'): print(d,f"{fwd(d,12):+.0%} {fwd(d,24):+.0%}")
print('FIRST HIKE -> next 12 / 24 months')
for d in ('2008-01-31','2010-07-31','2013-09-13','2018-01-26','2021-09-20','2026-04-27'): print(d,f"{fwd(d,12):+.0%} {fwd(d,24):+.0%}", f"so far {at(E)/at(d)-1:+.0%}")
pe=pickle.load(open(D+'pe.pkl','rb')); print({k:(type(v).__name__,getattr(v,'shape',None)) for k,v in pe.items()} if isinstance(pe,dict) else '')
for k,v in pe.items():
    try: print(k,str(v)[:400])
    except Exception: pass
from pipeline.sources import khi
r=pd.Series({pd.Timestamp(d):p for d,_,p in khi.index_pe('Brindex100','2010-01-01')}).sort_index(); r=r.groupby(pd.Grouper(freq='M')).last().dropna(); g=pd.DataFrame(dict(pe=r,f=[fwd(d,12) for d in r.index])).dropna(); print('BRIndex P/E months',len(g),'rank link with next 12 months',round(g.corr('spearman').iloc[0,1],2)); print(g.groupby(pd.cut(g.pe,[0,5,6,7.5,10,16])).f.agg(['size','mean','min','max']).round(2).to_string())
k0=K.iloc[-1]; pe0=6.9; y=.072; e0=k0/pe0
print('\nSCENARIOS (index counts dividends)')
for nm,g1,g2,p1,p2 in (('slump',-.05,.0,4.7,5.0),('sideways',.05,.05,6.0,6.2),('base',.09,.09,7.0,7.2),('bull',.12,.13,8.5,9.5)):
    a=e0*(1+g1)*p1; b=e0*(1+g1)*(1+g2)*p2; i1=k0*(a/k0+y); i2=i1*(b/a+y*pe0/p1); print(f"{nm:9s} Dec 2027 {i1:,.0f} ({i1/k0-1:+.0%}) Dec 2028 {i2:,.0f} ({i2/k0-1:+.0%}, {(i2/k0)**.5-1:+.1%} a year)")
print('rolling 12m since 2008: share below -10%, -10..+10, +10..+35, above', [round(float(x),2) for x in (lambda q:((q<-.1).mean(),q.between(-.1,.1).mean(),q.between(.1,.35).mean(),(q>.35).mean()))(pd.Series([fwd(d,12) for d in pd.date_range('2008-01-31','2025-12-31',freq='M')]).dropna())])
print('rolling 24m: below -10, -10..+15, +15..+60, above', [round(float(x),2) for x in (lambda q:((q<-.1).mean(),q.between(-.1,.15).mean(),q.between(.15,.6).mean(),(q>.6).mean()))(pd.Series([fwd(d,24) for d in pd.date_range('2008-01-31','2024-12-31',freq='M')]).dropna())])
z=K['2026-03-09':]; print('highest since March low',z.idxmax().date(),round(z.max()),f"{z.max()/K.max()-1:+.1%}", '200-day',round(K.tail(200).mean()),'50-day',round(K.tail(50).mean()))

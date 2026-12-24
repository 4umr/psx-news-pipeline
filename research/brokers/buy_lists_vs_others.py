"""Were the brokers' Buy lists better than other liquid stocks over the same days? (24 Dec 2026)"""
import sys; sys.path.insert(0,'.')
import pandas as pd, numpy as np
from pipeline import brokercalls as B
d,C=B.scored()
raw=pd.read_csv(B.ROOT/'state/prices.csv.gz'); raw['date']=pd.to_datetime(raw.date); raw['val']=raw.c*raw.v
end=raw.date.max(); alls=set(raw.sym)
P=B._frames(raw,alls)
for (b,dd),g in d[(d.kind=='target')&(d.call=='buy')&d.ret.notna()&d.b.isin(['AHL','IGI'])].groupby(['b','d']):
    t=pd.Timestamp(dd); e=min(end,g.end.max()); v=raw[(raw.date<=t)&(raw.date>t-pd.Timedelta(days=90))].groupby('sym').val.median().nlargest(100).index
    r=[]; lst=set(g.s)
    for s in v:
        p=P[s]
        if p.index[0]<=t and len(p.loc[:t]) and (t-p.loc[:t].index[-1]).days<8: a=p.loc[:t].iloc[-1]; z=p.loc[:e].iloc[-1]; r.append((s,z.c/(a.c*z.cum/a.cum)-1))
    r=pd.DataFrame(r,columns=['s','r']).set_index('s').r; o=r[~r.index.isin(lst)]; bm=C.asof(e)/C.asof(t)-1; bm0=o.mean()
    print(b,dd,'to',e.date(),'| buys',len(g),'%.1f%%'%(100*g.ret.mean()),'med %.1f%%'%(100*g.ret.median()),'| other liquid',len(o),'%.1f%% med %.1f%%'%(100*o.mean(),100*o.median()),'| KSE %.1f%%'%(100*bm),'| beat idx: buys %.0f%% others %.0f%%'%(100*(g.ret>bm).mean(),100*(o>bm).mean()))

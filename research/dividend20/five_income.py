import sys; sys.path.insert(0,'research/dividend20'); import total_return as TR; from total_return import *; import numpy as np; from pipeline.sources import khi
TR.h=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']).sort_values(['sym','date']); F=dict(POL=6,APL=5,BAFL=6,MCB=5,FFC=4)
for a,b in (('2017-05-24','2023-06-23'),('2021-06-14','2023-06-12'),('2020-01-13','2022-01-12')):
    a=pd.Timestamp(a); b=pd.Timestamp(b); tot={}; v0=v1=0
    for s,w in F.items():
        g=nav(s,1.,a); n=nav(s,.15,a); u=(n/n.iloc[0])/(g/g.iloc[0]); c=(u.diff()/u.shift(1)).fillna(0)*(g/g.iloc[0])*w
        yrs=((c.index-a).days//365)
        for y,z in c[c.index<=b].groupby(yrs[c.index<=b]): tot[y]=tot.get(y,0)+z.sum()
        v0+=w; v1+=w*g[g.index<=b].iloc[-1]/g.iloc[0]
    print(a.date(),b.date(),'price value 26 ->',round(v1,1),'net cash per year (lac)',{k:round(v,2) for k,v in tot.items()},'as % of 26',{k:f'{v/26:.1%}' for k,v in tot.items()})
for s in F:
    k={d['year']:(d['cash_pct'],d['bonus_pct']) for d in khi.dividends(s)}; print(s,{y:k.get(y) for y in range(2006,2012)})

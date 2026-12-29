"""Does the live code (pipeline/rightprice.py) give the value that was tested? Every past case, plus Value Watch's checks done by the live code."""
import sys; sys.path[:0]=['.','research/fair_value']
import numpy as np,pandas as pd,pickle,zones as Q,one_model as O,model as M
from pipeline import rightprice as R
Z=Q.Z.copy(); Z['pay3']=M.pay3.reindex(Z.index); n=lambda x:None if x!=x else float(x)
def live(t,e): 
    v=R.of(t.sector,1.0,n(t.bp),e,n(t.y) or 0,n(t.roe5)/ROE if n(t.roe5) is not None else None,n(t.pay3)); return v.get('fair') or v.get('guide') or np.nan
ROE=100 if Z.roe5.abs().median()>1 else 1
Z['live']=[live(t,n(t.ep)) for t in Z.itertuples()]; d=(Z.live/Z.v-1).abs()
print(len(Z),'cases; same within 1%:',f'{(d<.01).mean():.1%}','within 5%:',f'{(d<.05).mean():.1%}','no live value:',int(Z.live.isna().sum()))
x=Z[(d>=.05)]; print(x[['sym','m','sector','ep','bp','y','roe5','pay3','v','live']].head(12).round(3).to_string()); print('gap explained by dividend above profit:',f'{(x.y>x.ep).mean():.0%}' if len(x) else '-')
L=Z[Z.live.notna()].dropna(subset=['r12']); L=L[L.g.map({k:v['grade'] for k,v in R.MODEL['sectors'].items()})!='C']; f=O.f
for nm,a,b in (('at or below 0.85',0,.85),('0.70-0.85',.7,.85),('below 0.70',0,.7),('0.85-1',.85,1),('1-1.5',1,1.5),('above 1.5',1.5,99)):
    c=1/L.live; t=L[(c>a)&(c<=b)]; print('live values',nm,f(t[t.m<'2019']),'|',f(t[t.m>='2019']),'| all',f(t))
print('any share in these sectors',f(L),'| all shares',f(O.A.dropna(subset=['r12'])))

"""Has a share always been this cheap? Value/price by year, and what buying it when 25%+ below value gave."""
import pickle; import pandas as pd,numpy as np
A=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/fv.pkl'); A['v']=(A.v_fade+A.v_ddm)/2; A=A[A.bp.gt(0)&A.ep.notna()]; A['yr']=A.date.dt.year; A['m12']=A.groupby('m').r12.transform('median')
for s in ('NML','ATRL','PRL','NRL','CNERGY','NBP','APL'):
    x=A[A.sym==s]; 
    if not len(x): print(s,'none'); continue
    c=x[x.v>=1.2].dropna(subset=['r12']); b=c.dropna(subset=['r36']); print(s,'value/price by year',x.groupby('yr').v.mean().round(2).to_dict(),'| bought 17%+ below value: n',len(c),'12m mid',f"{c.r12.median():+.0%}" if len(c) else '','beat middle',f"{(c.r12>c.m12).mean():.0%}" if len(c) else '','36m a year',f"{(1+b.r36.median())**(1/3)-1:+.0%}" if len(b) else '')

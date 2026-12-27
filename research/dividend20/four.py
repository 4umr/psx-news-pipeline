import sys; sys.path.insert(0,'/tmp/claude-0/s/835112288022/scratchpad/div'); from calc import *; import numpy as np
from pipeline import earnings
from pipeline.sources import khi
for s in ('POL','APL','INDU','BAFL','HMB'):
    print('=====',s,'price',PX.get(s))
    try:
        d=calc(s); print('years',list(d['Y'])); print('dps',[round(float(x),2) for x in d['dps']]); print('eps',[round(float(x),1) if x==x else None for x in d['eps']]); print('payout',[f'{p:.0%}' if p==p else None for p in d['po']]); print('cuts',d['cy'],'c5',round(d['c5'],3),'c9',round(d['c9'],3),'cov5',d['cov5'],'ttm',d['ttm'],'net',round(d['ny'],4),'N',round(d['N'],2),'max',round(d['max'],1))
    except Exception as e: print('calc',repr(e)[:150])
    x=r[(r.sym==s)].sort_values('date'); x=x[x.date>='2015-06-01']; print(' | '.join(f"{str(a)[:10]} {l} {v if v==v else 0:g}%" for a,l,v in zip(x.date,x.label,x['div'].fillna(0))))
    try:
        c=earnings.company(s); print(c[['date','label','eps_q','eps_q_ly','ttm']].tail(6).to_string())
    except Exception as e: print(repr(e)[:100])
    try: k=khi.dividends(s); print('khi',k[:14] if isinstance(k,list) else k)
    except Exception as e: print(repr(e)[:100])

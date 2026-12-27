"""Audit before locking: price (PSX file, scstrade), last-12-month dividends (announcements against ex-date drops), profit (announcements against Karachi Stocks), cover, stress."""
import sys,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']; from total_return import *; import numpy as np
from pipeline import earnings; from pipeline.sources import scs_deep,khi
s=sys.argv[1]; H=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); x=H[(H.sym==s)&(H.date>='2025-12-20')].sort_values('date'); x['p']=x.c.shift(1); e=x[x.ref/x.p<.9985]; last=x.c.iloc[-1]
v=scs_deep.snapshot(s); vv=v['values']; an=r[(r.sym==s)&(r['div'].fillna(0)>0)].copy(); an['date']=pd.to_datetime(an.date); an=an[an.date>'2025-11-25']
c=earnings.company(s).dropna(subset=['eps_q']); z=c.dropna(subset=['ttm'])
print(f"{s} price PSX {PX[s][0]} scs {vv.get('price')} hist {last} | face snapshot {vv.get('face') or vv.get('par')} used {FACE.get(s,10)} | announced",[(str(d)[:10],l,q) for d,l,q in zip(an.date,an.label,an['div'])],'| ex drops',[(str(d)[5:10],round(a-b,2)) for d,a,b in zip(e.date,e.p,e.ref)],f"| ttm EPS {z.ttm.iloc[-1]:.2f} (was {z.ttm.iloc[-5]:.2f}, 2y {z.ttm.iloc[-9]:.2f}) quarters",[(l,round(a,2),round(b,2)) for l,a,b in zip(c.label,c.eps_q,c.eps_q_ly)][-4:])
try:
    f=khi.financials(s); ys=f.get('years') if isinstance(f,dict) else None; 
    print('  KHI',ys[-4:] if ys else type(f)); 
    for k in (f.get('rows') or f): 
        w=(f.get('rows') or f)[k]
        if any(t in str(k).lower() for t in ('eps','earning per','equity','operating act','capital exp','profit after','finance cost','long term','short term','fixed capital')): print('   ',str(k)[:44],w[-4:] if isinstance(w,list) else w)
except Exception as ex: print('  khi',repr(ex)[:90])

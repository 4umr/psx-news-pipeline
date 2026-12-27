"""Full checks on named shares: quarters checked against announcements, one-off quarters at their normal level, profit direction, trend."""
import sys; NAMES=sys.argv[1]
from five import *
import pandas as pd
from pipeline import lab
S=NAMES.split(','); F=longplan.fetch(S,cfg,sbp,date(2026,12,27))
for s in S:
    f=F.get(s)
    if not f: print(s,'NO DATA'); continue
    try:
        sn=scs_deep.snapshot(s); roe5=fairvalue._norm_roe(sn.get('eps_annual') or {},scs_deep.book_values(s)); p,bv,ttm,eps,d=f['c'],f['bv'],f['ttm'],f['eps'],f['dps']
        c=earnings.company(s).sort_values('date').tail(6); q=[(l,round(a,2),None if pd.isna(b) else round(b,2)) for l,a,b in zip(c.label,c.eps_q,c.eps_q_ly)]
        try:
            h=lab._history(s); cl=pd.Series([float(x['c'] if isinstance(x,dict) else x) for x in (h['c'] if hasattr(h,'columns') else h)]); tr=f"200d {cl.tail(200).mean():.1f} {'ABOVE' if cl.iloc[-1]>cl.tail(200).mean() else 'below'} 12m {cl.iloc[-1]/cl.iloc[-248]-1:+.0%}"
        except Exception as e: tr=repr(e)[:80]
        a=value(bv,eps,d,roe5,.17) if eps and eps>0 else (0,0,0,0,0); w=value(bv,ttm,d,roe5,.17) if ttm and ttm>0 else (0,0,0); n5=value(bv,max(roe5,0.001)*bv,d,roe5,.17) if roe5 and roe5>0 else (0,0,0)
        print(f"\n{s} {sn.get('sector')} price {p} FAIR {a[2]:.1f} ({a[2]/p:.2f}) A {a[0]:.0f} B {a[1]:.0f} | raw {w[2]/p:.2f} | on 5y normal profit {n5[2]/p:.2f} | bv {bv:.1f} ttm {ttm} normal {eps} dps {d} prev {f['dps_prev']} roe5 {roe5 and round(roe5,3)} probs {f['probs']}\n   quarters {q}\n   EPS years {sn.get('eps_annual')}\n   {tr}")
    except Exception as e: print(s,repr(e)[:160])

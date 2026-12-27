"""The tested formula on named shares: fair value = average of (A) profit value with returns fading over 10 years and (B) dividends growing 5 years at the fundable rate, then 5%."""
import sys,logging,json,subprocess; sys.path[:0]=['.']; logging.disable(50)
from datetime import date
import pandas as pd
from pipeline import common,longplan,fairvalue,earnings
from pipeline.sources import scs_deep
cfg=common.load_config() if hasattr(common,'load_config') else __import__('yaml').safe_load(open('config.yaml'))
S=sys.argv[1].split(','); sbp=json.loads(subprocess.run(['git','show','origin/state:state.json'],capture_output=True,text=True).stdout); sbp=(sbp.get('data',sbp))['snap'].get('sbp')
def value(bv,eps,dps,roe5,r):
    roe=eps/bv; pay=min(dps/eps,1); nroe=(roe+(roe5 if roe5 is not None else roe))/2
    g=min(max(roe*(1-pay),0),.08,r-.04); x=roe*(1+g); v=b=bv
    for t in range(1,11): v+=(x+(r-x)*(t-1)/10-r)*b/(1+r)**t; b*=1+g
    gn=min(max(nroe*(1-pay),0),.08,r-.04); D=dps; w=0
    for t in range(1,6): D*=1+gn; w+=D/(1+r)**t
    w+=D*1.05/(r-.05)/(1+r)**5
    return v,w,(v+w)/2,g,gn
if __name__=='__main__':
    F=longplan.fetch(S,cfg,sbp,date(2026,12,27)); pol=float(sbp['policy_rate'])/100; r=min(max(pol,.09),.16)+.05; print('required return',r,'10y PIB +5',fairvalue.coe(cfg,fairvalue.risk_free(sbp)))
    for s in S:
        f=F.get(s)
        if not f: print(s,'no data'); continue
        sn=scs_deep.snapshot(s); roe5=fairvalue._norm_roe(sn.get('eps_annual') or {},scs_deep.book_values(s)); p,bv,ttm,eps,d=f['c'],f['bv'],f['ttm'],f['eps'],f['dps']
        o=[]
        for nm,e,rr,dd in (('main',eps,r,d),('raw profit',ttm,r,d),('10y rate',eps,.178,d),('profit & dividend -20%',eps*.8,r,d*.8),('required 20%',eps,.20,d)): a=value(bv,e,dd,roe5,rr); o.append((nm,[round(q,1) for q in a[:3]]))
        a=value(bv,eps,d,roe5,r); fv=a[2]; print(f"\n{s} price {p} bv {bv:.1f} ttm {ttm} normal eps {eps:.2f} dps {d} roe5 {roe5} g {a[3]:.3f}/{a[4]:.3f} | FAIR {fv:.0f} (A {a[0]:.0f}, B {a[1]:.0f}) price/value {p/fv:.2f} below by {1-p/fv:+.0%} BUY AT 25% OFF {fv*.75:.0f}",o)
        c=earnings.company(s); c['y']=pd.to_datetime(c.date).dt.year; print('   dividends % by year',c.groupby('y')['div'].sum().tail(12).to_dict())

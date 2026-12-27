"""Outside review of the plan: smaller caps, a sector-group cap, tax on gains at every sale, payout limit; same engine as plan_as_run.py. Second part: who passes the four checks on the last close."""
import sys,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']; import pandas as pd,numpy as np
import plan_as_run as PR; from plan_as_run import X,N,C,TB,K,dd,ds,G; from pipeline.core20 import _sectors
SEC=_sectors(); 
def grp(s):
    t=str(SEC.get(s,'?')).upper()
    return 'OIL' if any(k in t for k in ('OIL','REFINER')) else 'FIN' if any(k in t for k in ('BANK','INSUR','LEASING','INV.','MODARABA')) else 'POWER' if 'POWER' in t else t
def run(cap=.2,gcap=1.,cgt=0.,pay=.8,yl=.09,trim=False):
    H={};B={};cash=1.;out=[];down={}
    for i,d in enumerate(ds):
        g=G[d]
        if i:
            p=ds[i-1]; cash*=TB[d]/TB[p]
            for s in H:
                a,b=N[s].get(p),N[s].get(d); H[s]*=b/a if a==a and b==b and a else 1.
        def sell(s,x):
            nonlocal cash
            f=x/H[s]; gain=max(0,x-B[s]*f); cash+=x*.996-gain*cgt; B[s]*=1-f; H[s]-=x
        for s in list(H):
            if s in g.index:
                z=g.loc[s]; down[s]=down.get(s,0)+1 if z.q<z.qly else 0
                if z.dps==0 or z.ttm<0 or down[s]>=2: sell(s,H[s]); H.pop(s); B.pop(s); down.pop(s,None)
        v=cash+sum(H.values())
        if trim:
            for s in list(H):
                if H[s]>1.5*cap*v: sell(s,H[s]-cap*v)
        f=g[(g.net>=yl)&(g.prev>0)&(g.q>=g.qly)&(g.age<=200)&(g.pay>0)&(g.pay<pay)].sort_values('net',ascending=False)
        for s in f.index:
            if s in H or N.get(s) is None: continue
            v=cash+sum(H.values()); room=gcap*v-sum(x for k,x in H.items() if grp(k)==grp(s)); w=min(cap*v,cash,room)
            if w<v*.02: continue
            H[s]=w*.996; B[s]=w; cash-=w; down[s]=0
        v=cash+sum(H.values()); out.append((d,v,len(H),1-cash/v))
    e=dd[-1]; p=ds[-1]; v=cash*TB[e]/TB[p]+sum(x*(N[s].get(e)/N[s].get(p) if N[s].get(e)==N[s].get(e) else 1) for s,x in H.items()); out.append((e,v,len(H),0)); return pd.DataFrame(out,columns='d v n inv'.split()).set_index('d')
if __name__=='__main__':
    for nm,k in (('20% (as sent)',{}),('20% + 15% tax on gains',dict(cgt=.15)),('15%',dict(cap=.15)),('15%, group 35%',dict(cap=.15,gcap=.35)),('15%, group 30%, tax',dict(cap=.15,gcap=.3,cgt=.15)),('20%, group 30%',dict(gcap=.3)),('20%, group 40%',dict(gcap=.4)),('10%',dict(cap=.1)),('10%, group 30%',dict(cap=.1,gcap=.3)),('10%, tax',dict(cap=.1,cgt=.15)),('15%, trim at 1.5x',dict(cap=.15,trim=True)),('15%, group 35, trim',dict(cap=.15,gcap=.35,trim=True)),('15%, yield 8%, group 35',dict(cap=.15,gcap=.35,yl=.08)),('15%, payout 90, group 35',dict(cap=.15,gcap=.35,pay=.9))):
        o=run(**k); PR.line(nm,o.v); print(f"      shares {o.n.mean():.1f}, invested {o.inv[:-1].mean():.0%}")

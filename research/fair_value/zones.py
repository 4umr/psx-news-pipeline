"""Grades by sector for the one rule (half profit, half dividends; fertilizer: dividends), luck check, year by year, and accumulation zones."""
import sys; sys.path[:0]=['.','research/fair_value']
import numpy as np,pandas as pd,pickle,model as M,one_model as O
A=O.A.copy(); G=dict(M.G); v=O.C['half and half'].copy(); fert=A.sector=='FERTILIZER'; d=O.D
A['half']=v; v=v.where(~fert,d); keep=(A.ep>0)&v.gt(.03)&v.lt(30); A['v']=v.where(keep); A['c']=1/A.v; Z=A[A.v.notna()].copy(); names={s:k for k,l in G.items() for s in l}; Z['g']=Z.sector.map(names).fillna('Other')
f=O.f
def link(t): return t.v.rank().corr(t.r12.rank()) if len(t)>=60 else np.nan
if __name__=='__main__':
    print('GRADE A = pass mark met in both halves; B = right direction in both halves but too few cases for the pass mark; C = failed or too thin')
    for k,t in Z.groupby('g'):
        t=t.dropna(subset=['r12']); o=[]; hs=[t[t.m<'2019'],t[t.m>='2019']]; full=right=True
        for h in hs:
            a,b=h[h.c<=.85],h[h.c>1.15]; l=link(h); w=lambda q:(q.r12>0).mean(); full&=bool(l>.05 and len(a)>=20 and len(b)>=20 and w(a)>w(b)); right&=bool(l>0 and (len(a)<10 or w(a)>w(b)))
        full&=t[t.c<=.85].sym.nunique()>=3; al=t[t.c<=.85]; right&=len(al)>=25 and al.sym.nunique()>=3
        print(f"{k:40s} {'A' if full else 'B' if right else 'C'} | typical price/value {t.c.median():4.2f} | link {link(hs[0]):+.2f} {link(hs[1]):+.2f} | at or below 0.85: {f(hs[0][hs[0].c<=.85])} / {f(hs[1][hs[1].c<=.85])} | above 1.15: {f(hs[0][hs[0].c>1.15])} / {f(hs[1][hs[1].c>1.15])}")
    q=Z.dropna(subset=['r12']); y=q.m.str[:4]; print('\nZONES, all sectors'); 
    for nm,a,b in (('below 0.70 (deep zone)',0,.7),('0.70 to 0.85 (accumulation zone)',.7,.85),('0.85 to 1.00 (fair, wait)',.85,1),('1.00 to 1.50',1,1.5),('above 1.50',1.5,99)):
        t=q[(q.c>a)&(q.c<=b)]; print(f"{nm:34s} 12-18 {f(t[t.m<'2019'])} | 19-26 {f(t[t.m>='2019'])} | 36 months: made money {(t.r36.dropna()>0).mean():.0%}, middle a year {(1+t.r36.median())**(1/3)-1:+.0%}")
    t=q[q.c<=.85]; print('buys at or below 0.85 by year:',{k:f"{(x.r12>0).mean():.0%} ({len(x)}) all shares {(q[y==k].r12>0).mean():.0%}" for k,x in t.groupby(y)}); one=t.sort_values('date').assign(yr=y.loc[t.index]).drop_duplicates(['sym','yr']); print('one case per company and year:',f(one))
    # luck: give each company another company's price/value record of the same months, 500 times, and compare 'beat the others' of cheap minus dear
    q=q.copy(); mi=pd.factorize(q.m,sort=True)[0]; si,S=pd.factorize(q.sym); C=np.full((mi.max()+1,len(S)),np.nan); C[mi,si]=q.c; x=q.x12.values; rng=np.random.default_rng(1); gap=lambda c:(x[c<=.85]>0).mean()-(x[c>1.15]>0).mean(); real=gap(q.c.values); fake=np.array([gap(C[mi,rng.permutation(len(S))[si]]) for _ in range(500)])
    print(f"cheap minus dear, share that beat the others: real {real:+.1%}, by luck middle {np.median(fake):+.1%}, 95% below {np.quantile(fake,.95):+.1%}, luck did as well in {(fake>=real).mean():.1%} of 500 tries")
    # buying: all at the first month at or below 0.85, or a third at 0.85, a third at 0.775, a third at 0.70 (cash until then earns nothing), judged 12 months after the first buy
    h=pickle.load(open('data/kse_cache.pkl','rb'))['h'][['date','sym','tri','adj_c']]; h['date']=pd.to_datetime(h.date); H={s:(k.date.values,k.tri.values,k.adj_c.values) for s,k in h.sort_values('date').groupby('sym')}; res=[]
    for s,k in Z.sort_values('date').groupby('sym'):
        last=None
        for dt,c,val in zip(k.date,k.c,k.v*k.px):
            if c>.85 or (last is not None and (dt-last).days<365): continue
            D,T,P=H[s]; i=np.searchsorted(D,np.datetime64(dt)); j=i+248
            if j>=len(D): continue
            last=dt; allin=T[j]/T[i]-1; third=0; n=0; paid=[]
            for lv in (.85,.775,.70):
                w=np.where(P[i:j]<=lv*val*1.0001)[0]
                if len(w): n+=1; third+=(T[j]/T[i+w[0]]-1)/3; paid.append(T[j]/T[i+w[0]]-1)
            low=T[i:j+1].min()/T[i]-1; res.append((dt.year,allin,third,n,np.mean(paid) if paid else np.nan,low))
    R=pd.DataFrame(res,columns=['y','all','third','n','inv','low']); print('\nBUYING,',len(R),'separate entries'); print(f"all at once: made money {(R['all']>0).mean():.0%}, middle {R['all'].median():+.0%}, average {R['all'].mean():+.0%}, worst tenth {R['all'].quantile(.1):+.0%}")
    print(f"in thirds: made money {(R.third>0).mean():.0%}, middle {R.third.median():+.0%}, average {R.third.mean():+.0%}, worst tenth {R.third.quantile(.1):+.0%}; on the money actually invested: average {R.inv.mean():+.0%}, worst tenth {R.inv.quantile(.1):+.0%}; all three steps filled in {(R.n==3).mean():.0%}, only one in {(R.n==1).mean():.0%}")
    print(f"after the first buy the share fell further, middle {R.low.median():+.0%}, one in four by {R.low.quantile(.25):+.0%} or more")

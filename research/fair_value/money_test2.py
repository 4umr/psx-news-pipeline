"""money_test.py made realistic: at most 10% in one share, the rest in a KSE-100 fund; a held share missing from the table for up to 6 months is kept.
Then: start month, value against plain dividend yield, and price bands with a different start month each time."""
import sys; sys.path[:0]=['.','research/fair_value']
from money_test import *
idx=pd.Series(1.,index=['x'])
def run2(buy,sell,top=.10,cost=.005,first=0):
    w={}; miss={}; out=[]; n=[]; to=0
    for i in range(first,len(ms)):
        t=W[ms[i]]; b=buy(t); keep=[]
        for s in w:
            if s in t.index and t.v[s]==t.v[s]: miss[s]=0; keep+= [] if sell(t,s) else [s]
            elif miss.get(s,0)<6: miss[s]=miss.get(s,0)+1; keep.append(s)
        s=[x for x in dict.fromkeys(keep+b) if x in ret[i].index and ret[i][x]==ret[i][x]]; u=min(top,1/len(s)) if s else 0; new={x:u for x in s}; k=1-u*len(s)
        t_=sum(abs(new.get(x,0)-w.get(x,0)) for x in set(new)|set(w)); to+=t_; r=sum(u*ret[i][x] for x in s)+k*kr[i]; out.append((1+r)*(1-cost*t_)-1); n.append(len(s)); w={x:u*(1+ret[i][x])/(1+r) for x in s}
    run2.n,run2.to=n,to/2/len(out)*12; return np.array(out)
ours=lambda t:list(t.index[t.ab&(t.c<=.85)]); dear=lambda t,s:t.c[s]>1
yl=lambda q:(lambda t:list(t.index[t.ab&(t.y>=q)&(t.ep>0)]))
if __name__=='__main__':
    print('KSE-100',"%.1f%% a year, worst fall %.0f%%"%(st(kr)[0]*100,st(kr)[1]*100)); base=None
    ae=lambda m:m<'2019'; e=np.array([ae(m) for m in ms])
    for nm,b,s,kw in (('ours, max 10% a share',ours,dear,{}),('ours, max 20% a share',ours,dear,dict(top=.2)),('ours, cost 1% each way',ours,dear,dict(cost=.01)),('zone only 70-85%',lambda t:list(t.index[t.ab&t.c.between(.7,.85)]),dear,{}),('deep only below 70%',lambda t:list(t.index[t.ab&(t.c<=.7)]),dear,{}),
        ('yield 10%+, sold below 7%',yl(.10),lambda t,s:t.y[s]<.07,{}),('yield 10%+ AND ours',lambda t:[x for x in yl(.10)(t) if t.c[x]<=.85],dear,{}),('yield 10%+ but NOT ours',lambda t:[x for x in yl(.10)(t) if not t.c[x]<=.85],lambda t,s:t.y[s]<.07 or t.c[s]<=.85,{}),('ours, yield below 8%',lambda t:[x for x in ours(t) if t.y[x]<.08],dear,{})):
        r=run2(b,s,**kw); a,d,x=st(r); f=r-kr; yy=pd.Series(1+r,[str(z)[:4] for z in nxt[1:]]).groupby(level=0).prod(); ky=pd.Series(1+kr,[str(z)[:4] for z in nxt[1:]]).groupby(level=0).prod()
        dl=np.log1p(r)-np.log1p(kr); rg=np.random.default_rng(2); L=len(dl); bb=[dl[((rg.integers(0,L,L//12+1)[:,None]+np.arange(12)).ravel()[:L])%L].mean()*12 for _ in range(3000)]
        print(f"{nm:26} {a:6.1%} | 12-18 {st(r[e])[0]:6.1%} (KSE {st(kr[e])[0]:.1%}) 19-26 {st(r[~e])[0]:6.1%} (KSE {st(kr[~e])[0]:.1%}) | fall {d:4.0%} | shares {np.mean(run2.n):4.1f} turnover {run2.to:.0%} | beat KSE {int((yy>ky).sum())} of {len(yy)} years | chance real edge {np.mean(np.array(bb)>0):.0%}")
    r=run2(ours,dear); w5=[(np.prod(1+r[i:i+60])**.2-np.prod(1+kr[i:i+60])**.2,np.prod(1+r[i:i+60])**.2-1) for i in range(len(r)-59)]; w3=[(np.prod(1+r[i:i+36])>np.prod(1+kr[i:i+36])) for i in range(len(r)-35)]
    print(f"3-year holders ahead of KSE-100 {np.mean(w3):.0%}; 5-year holders ahead {np.mean([a>0 for a,_ in w5]):.0%}, worst 5 years {min(b for _,b in w5):.1%} a year, middle {np.median([b for _,b in w5]):.1%}")
    L=A[A.ab&A.v.notna()&(A.adtv>=5e6)&(A.m>='2012-01')].dropna(subset=['r12']).copy(); L['x']=L.r12-L.m.map({m:np.prod(1+kr[i:i+12])-1 for i,m in enumerate(ms) if i+12<=len(ms)}); L=L.dropna(subset=['x'])
    print('all months, price as part of value: made money | beat KSE-100 | middle return'); 
    for a,b in ((0,.7),(.7,.85),(.85,1),(1,1.5),(1.5,99)): t=L[(L.c>a)&(L.c<=b)]; sm=[(t[t.m.str[5:]==f'{k:02d}'].r12>0).mean() for k in range(1,13)]; print(f"  {a}-{b}: {(t.r12>0).mean():.0%} | {(t.x>0).mean():.0%} | {t.r12.median():+.0%} (cases {len(t)}, companies {t.sym.nunique()}); by start month made money {min(sm):.0%} to {max(sm):.0%}")

"""How much more return for more shares? Same engine as beat_inflation.py, 5 and 7-year windows, and years to recover."""
src=open('research/dividend20/beat_inflation.py').read().split("M={'T-bills only'")[0]; exec(src)
def line(nm,r):
    n=(1+r).cumprod(); y=len(r)/12; dd_=n/n.cummax()-1; und=(n<n.cummax()).astype(int); longest=max((sum(1 for _ in g) for v,g in __import__('itertools').groupby(und) if v),default=0); o=f"{nm:26s} {n.iloc[-1]**(1/y)-1:6.1%} fall {dd_.min():5.0%} longest under water {longest/12:.1f}y worst 12m {((1+r).rolling(12).apply(np.prod,raw=True)-1).min():+.0%}"
    for q in (5,7):
        a=(1+r).rolling(12*q).apply(np.prod,raw=True).dropna(); b=(1+ci.reindex(r.index)).rolling(12*q).apply(np.prod,raw=True).dropna(); t=(1+tb.reindex(r.index)).rolling(12*q).apply(np.prod,raw=True).dropna()
        if len(a)<6: continue
        o+=f" | {q}y 40-> worst {40*a.min():.0f} 1in10 {40*a.quantile(.1):.0f} mid {40*a.median():.0f} ({a.median()**(1/q)-1:.0%}/yr) best10 {40*a.quantile(.9):.0f} beatCPI {(a>b).mean():.0%} beatTB {(a>t).mean():.0%} crore {(40*a>=100).mean():.0%}"
    print(o)
mm=[(.4,.45,.15),(.6,.25,.15),(.7,.15,.15),(.8,.10,.10),(.9,0,.10),(1,0,0)]
print('KSE-100 shares since 2008'); [line(f'{a:.0%}/{b:.0%}/{c_:.0%}',mix(dict(kse=a,tb=b,gold=c_),'2008-01-31')) for a,b,c_ in mm]
print('KSE-100 shares since 2015'); [line(f'{a:.0%}/{b:.0%}/{c_:.0%}',mix(dict(kse=a,tb=b,gold=c_),'2015-02-28','2026-11-30')) for a,b,c_ in mm]
print('rule shares (income + growth) since 2015'); [line(f'{a:.0%}/{b:.0%}/{c_:.0%}',mix(dict(rule=a,tb=b,gold=c_),'2015-02-28','2026-11-30')) for a,b,c_ in mm]
x=mix(dict(rule=.8,tb=.1,gold=.1),'2015-02-28','2026-11-30'); print('80/10/10 rule by year',{y:f'{(1+g).prod()-1:+.0%}' for y,g in x.groupby(x.index.year)}); z=x[:'2022-12-31']; print('2015-22 only',f'{(1+z).prod()**(12/len(z))-1:.1%}','cpi',f"{(1+ci.reindex(z.index)).prod()**(12/len(z))-1:.1%}",'kse',f"{(1+rk.reindex(z.index)).prod()**(12/len(z))-1:.1%}")
for r_ in (.12,.16,.18,.20): print(r_,[round(40*(1+r_)**y) for y in (5,7,10)],'plus 25k/month',[round(40*(1+r_)**y+sum(.25*(1+r_)**(m/12) for m in range(12*y))) for y in (5,7,10)])

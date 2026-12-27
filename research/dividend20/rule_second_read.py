import sys,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']; import pandas as pd,numpy as np; import old_companies as OC; from all_phases import dd,TB
D='/tmp/claude-0/s/835112288022/scratchpad/div/'; X=pd.read_pickle(D+'second.pkl'); N=pd.read_pickle(D+'secnav.pkl'); C=OC.C.reindex(dd).ffill().bfill()
X['net']=X.dps*.85/X.c; X['pay']=X.dps/X.ttm; X['yr']=X.date.dt.year
for n in (3,5):
    o=[]
    for s,d in zip(X.sym,X.date):
        e=d+pd.Timedelta(days=int(365.25*n)); v=N.get(s); ok=v is not None and e<=dd[-1]; a=v.get(d) if ok else np.nan; b=v.get(e) if ok else np.nan; o.append((b/a if ok and a==a and b==b else np.nan,C[e]/C[d] if e<=dd[-1] else np.nan,TB[e]/TB[d] if e<=dd[-1] else np.nan))
    X[[f't{n}',f'c{n}',f'b{n}']]=o
both=X.prev>0; up=(X.q>=X.qly)&(X.age<=200); R=(X.net>=.09)&both&up&(X.pay>0)&(X.pay<.8); X['rule']=R; six={'POL','BAFL','HUBC','APL','OLPL','FFC'}
def rt(nm,k):
    o=f'{nm:34s}'
    for n in (3,5):
        z=X[k].dropna(subset=[f't{n}']); 
        if not len(z): o+=f' | {n}y none'; continue
        t=z[f't{n}']; o+=f" | {n}y n {len(z):4d}/{z.sym.nunique():3d} CPI {(t>z[f'c{n}']).mean():.0%} TB {(t>z[f'b{n}']).mean():.0%} lost {(t<1).mean():.0%} med {t.median()**(1/n)-1:+.1%}"
    print(o)
pay=X.dps>0
if __name__=='__main__':
    rt('all payers',pay); rt('RULE',R); rt('rule without our six',R&~X.sym.isin(six)); rt('yield 9%+ only',X.net>=.09); rt('9%+, profit down',(X.net>=.09)&~up); rt('9%+, payout>100%',(X.net>=.09)&(X.pay>1)); rt('yield <6%',pay&(X.net<.06))
    for a,b in ((2012,2014),(2015,2018),(2019,2021),(2022,2023)): k=X.yr.between(a,b); rt(f'  {a}-{b} rule',R&k); rt(f'  {a}-{b} all payers',pay&k)
    f=X[R].sort_values('date'); keep=[];last={}
    for i,s,d in zip(f.index,f.sym,f.date):
        if s not in last or (d-last[s]).days>=1826: keep.append(i); last[s]=d
    rt('first signal per stock per 5y',X.index.isin(keep))
    # equal-weight portfolio of all passing stocks, re-chosen each quarter
    ds=sorted(X.date.unique()); v=a=1.; p=[];
    for i,d in enumerate(ds):
        e=ds[i+1] if i+1<len(ds) else None
        if e is None: break
        z=X[(X.date==d)&R]; r_=[N[s][e]/N[s][d]-1 for s in z.sym if N.get(s) is not None and N[s][d]==N[s][d] and N[s][e]==N[s][e]]; al=X[(X.date==d)&pay]; ra=[N[s][e]/N[s][d]-1 for s in al.sym if N.get(s) is not None and N[s][d]==N[s][d] and N[s][e]==N[s][e]]; tb=TB[e]/TB[d]-1; w=min(1,len(r_)*.2); q=w*np.mean(r_)+(1-w)*tb if r_ else tb; p.append((d,len(r_),q-.004,np.mean(ra),tb,C[e]/C[d]-1))
    p=pd.DataFrame(p,columns='d n rule all tb cpi'.split()); y=len(p)/4; print('portfolio, quarterly',{k:f'{(1+p[k]).prod()**(1/y)-1:.1%}' for k in ('rule','all','tb','cpi')},'names avg',p.n.mean(),'quarters with none',(p.n==0).mean()); print(p.groupby(p.d.dt.year).agg(n=('n','mean'),rule=('rule',lambda x:(1+x).prod()-1),all=('all',lambda x:(1+x).prod()-1),cpi=('cpi',lambda x:(1+x).prod()-1)).round(2).to_string())
    print(X[R].groupby('yr').agg(n=('sym','size'),names=('sym',lambda x:' '.join(sorted(set(x))))).to_string())

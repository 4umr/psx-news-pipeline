"""Among shares 25%+ below the formula's value: what separated those that recovered? Gap closed = price reached that day's fair value within 12 / 24 / 36 months (price without dividends)."""
import pickle; import pandas as pd,numpy as np
A=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/fv.pkl'); M=pickle.load(open('data/model2_v2.pkl','rb'))['A']
for c in ('eg','sue','good','above200','mom','mom3','rev','fscore','loss_any','vol','raised','cons','hi','sec3','size','roe_sd'): A[c]=M[c].values
A['v']=(A.v_fade+A.v_ddm)/2; A['pay']=(A.y/A.ep).clip(0,2); x=A[A.bp.gt(0)&A.ep.notna()].copy(); x['m12']=x.groupby('m').r12.transform('median'); x['yr']=x.date.dt.year
h=pickle.load(open('data/kse_cache.pkl','rb'))['h']; P=h.pivot_table(index='date',columns='sym',values='adj_c',aggfunc='last'); P.index=pd.to_datetime(P.index); P=P.sort_index().ffill(limit=30)
c=x[x.v>=1.333].copy(); idx=P.index
def hit(r,n):
    i=idx.searchsorted(r.date); 
    if i+n>=len(idx): return np.nan
    w=P[r.sym].values[i:i+n+1]; return float(np.nanmax(w)>=w[0]*r.v) if w[0]==w[0] else np.nan
for n,l in ((248,'g12'),(496,'g24'),(744,'g36')): c[l]=[hit(r,n) for r in c.itertuples()]
print('cases',len(c),'names',c.sym.nunique(),'| reached that fair value within 12 / 24 / 36 months',[f"{c[g].mean():.0%}" for g in ('g12','g24','g36')])
def show(n,q):
    a=c[q].dropna(subset=['r12']); yy=a.groupby('yr').r12.median()-a.groupby('yr').m12.median(); b=a.dropna(subset=['r36']); d,t=a[a.yr<=2018],a[a.yr>=2019]
    print(f"{n:44s} n {len(a):3d} names {a.sym.nunique():2d} | 12m mid {a.r12.median():+.0%} (to 2018 {d.r12.median():+.0%}, after {t.r12.median():+.0%}) made money {(a.r12>0).mean():.0%} beat middle {(a.r12>a.m12).mean():.0%} yrs {(yy>0).sum()}/{len(yy)} | gap closed 12m {a.g12.mean():.0%} 24m {a.g24.mean():.0%} 36m {a.g36.mean():.0%} | 36m lost {(b.r36<0).mean():.0%}")
show('all 25%+ below',c.v>0)
for n,q in (('latest profit up on a year ago',c.eg>0),('latest profit down',c.eg<=0),('above 200-day average',c.above200==1),('below 200-day average',c.above200==0),('profit up AND above 200-day',(c.eg>0)&(c.above200==1)),('profit down AND below 200-day',(c.eg<=0)&(c.above200==0)),
    ('dividend 6%+ yield',c.y>=.06),('dividend under 2%',c.y<.02),('pays under 60% of profit',c.pay.between(.01,.6)),('5y ROE 12%+',c.roe5>=12),('5y ROE under 12%',c.roe5<12),('no loss in 5 years',c.loss_any.eq(False)),('a loss in 5 years',c.loss_any.eq(True)),('rose over 12 months',c.mom>0),('fell over 12 months',c.mom<=0),('dividend 6%+, profit up, above 200-day',(c.y>=.06)&(c.eg>0)&(c.above200==1)),('sector top (3m)',c.sec3>c.groupby('m').sec3.transform('median'))): show(n,q)
print(c.eg.isna().mean(), c.sector.value_counts().head(8).to_dict())

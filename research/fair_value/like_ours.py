"""Shares like ours: 0 to 25% below the formula's value AND 10%+ dividend yield paid in both years. Plus other thresholds."""
import pickle,sys; sys.path[:0]=['.']
import pandas as pd,numpy as np
A=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/fv.pkl'); M=pickle.load(open('data/model2_v2.pkl','rb'))['A']; A['v2']=M.v2.values; A['cons']=M.cons.values; assert (A.sym.values==M.sym.values).all()
A['v']=(A.v_fade+A.v_ddm)/2; x=A[A.bp.gt(0)&A.ep.notna()].copy(); x['m12']=x.groupby('m').r12.transform('median'); x['m36']=x.groupby('m').r36.transform('median'); x['tb12']=x.pol*.85; x['yr']=x.date.dt.year
def show(n,q):
    a=x[q].dropna(subset=['r12']); b=x[q].dropna(subset=['r36']); yy=a.groupby('yr').apply(lambda k:k.r12.median()-k.m12.median()); eq=a.groupby('m').r12.mean().mean()
    print(f"{n:50s} n {len(a):4d} names {a.sym.nunique():3d} | 12m mid {a.r12.median():+.0%} avg {eq:+.0%} made money {(a.r12>0).mean():.0%} beat T-bill {(a.r12>a.tb12).mean():.0%} beat middle {(a.r12>a.m12).mean():.0%} yrs {(yy>0).sum()}/{len(yy)} | 36m a year {(1+b.r36.median())**(1/3)-1:+.0%} lost {(b.r36<0).mean():.0%} beat middle {(b.r36>b.m36).mean():.0%} (names {b.sym.nunique()})")
hi=(x.y>=.10)&x.cons.astype(bool)
for per,p in (('ALL',x.yr>0),('2011-18',x.yr<=2018),('2019-25',x.yr>=2019)):
    print('\n',per)
    for lo,up in ((1.5,99),(1.333,99),(1.2,99),(1.0,1.333),(1.0,1.2),(.77,1.0),(0,.77)): show(f'value/price {lo} to {up}',p&x.v.between(lo,up))
    show('yield 10%+ both years',p&hi); show('yield 10%+ and 0-25% below value (ours)',p&hi&x.v.between(1,1.333)); show('yield 10%+ and 25%+ below value',p&hi&(x.v>=1.333)); show('yield 10%+ and above value',p&hi&(x.v<1))
z=x[x.date>=x.date.max()-pd.Timedelta(days=40)]; print('latest months with book values',sorted(z.m.unique()),len(z)); print('share of members 25%+ below value by year',x.groupby('yr').v.apply(lambda k:round((k>=1.333).mean(),2)).to_dict())

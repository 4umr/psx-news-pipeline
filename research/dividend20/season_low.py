import sys,warnings; warnings.filterwarnings('ignore'); sys.path[:0]=['.','research/dividend20']; import pandas as pd,numpy as np; from datetime import datetime; from pipeline.pf.data import index_series
h=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']).sort_values(['sym','date']); h['p']=h.groupby('sym').c.shift(1); h['rr']=(h.c/h.ref).where((h.ref/h.p).between(.05,1.05),h.c/h.p); h=h[(h.rr>.5)&(h.rr<2)]; N='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
def st(nm,x):
    x=x['2011':'2026-12-15']; m=x.resample('M').last().pct_change().dropna(); a=m.groupby(m.index.month).agg(['mean',lambda z:(z>0).mean()]); lo=[x[str(y)].idxmin().month for y in range(2011,2027)]; hi=[x[str(y)].idxmax().month for y in range(2011,2027)]
    dt=x/x.rolling(250,min_periods=100).max()-1
    print(nm,'avg',{N[i-1]:f'{a.iloc[i-1,0]:+.1%}/{a.iloc[i-1,1]:.0%}' for i in range(1,13)}); print('   low of the year in',{N[i-1]:lo.count(i) for i in range(1,13) if lo.count(i)}); 
    for (p,q) in ((2011,2018),(2019,2026)): z=m[(m.index.year>=p)&(m.index.year<=q)]; print('   ',p,q,{N[i-1]:f'{v:+.1%}' for i,v in z.groupby(z.index.month).mean().items()})
k=index_series(datetime(2026,12,27)); k.index=pd.to_datetime(k.index); st('KSE',k); B=[]
for s in 'POL BAFL HUBC APL FFC OLPL UBL'.split():
    x=h[h.sym==s].set_index('date').rr.cumprod(); x=x[~x.index.duplicated()]; B.append(x) if s!='UBL' else None; 
b=pd.concat([x.pct_change() for x in B],axis=1).mean(axis=1).add(1).cumprod(); st('six',b)
# drops inside a year: how far below the January-to-date high does the basket trade at some point each year?
print('deepest dip from the running 1-year high, each year',{y:f"{(b/b.rolling(250,min_periods=60).max()-1)[str(y)].min():.0%}" for y in range(2012,2027)}); d=(b/b.rolling(250,min_periods=60).max()-1)
f=b.shift(-250)/b-1
for lo,hi in ((-.03,.01),(-.07,-.03),(-.12,-.07),(-.2,-.12),(-.6,-.2)): z=f[(d>=lo)&(d<hi)].dropna(); print(f'basket {lo:.0%}..{hi:.0%} below high: next 12m {z.mean():+.1%} median {z.median():+.1%} up {(z>0).mean():.0%} n {len(z)}')

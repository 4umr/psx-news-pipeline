"""24 May 2017 -> 16 Aug 2019: every liquid share and sector, dividends in; and the conditions then and now."""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; import numpy as np; from multiprocessing import Pool; from pipeline.core20 import _sectors
H0=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); H0=H0[(H0.date>='2017-05-15')&(H0.date<='2019-08-20')].sort_values(['sym','date']); a,b=pd.Timestamp('2017-05-24'),pd.Timestamp('2019-08-16')
def one(s):
    try:
        TR.h=H0[H0.sym==s]; x=TR.h
        # no closing-price override: end inside the window
        n=nav(s,.15,a); n=n[:-1] if len(n)>1 else n; return s,n[:b].iloc[-1]/n.iloc[0]-1
    except Exception: return s,np.nan
if __name__=='__main__':
    v=H0[H0.date<'2017-09-01'].assign(z=lambda x:x.c*x.v).groupby('sym').z.median(); L=[s for s in v[v>1e7].index if s in PX]
    with Pool(4) as p: Q=dict(p.map(one,L,chunksize=2))
    sec=_sectors(); Z=pd.DataFrame({'r':Q}); Z['sec']=[sec.get(s,'?') for s in Z.index]; Z=Z.dropna().sort_values('r',ascending=False); print(len(Z),'positive',(Z.r>0).sum(),'median',round(Z.r.median(),2)); print(Z.head(16).round(2).to_string()); print(Z.tail(10).round(2).to_string()); g=Z.groupby('sec').r.agg(['median','count']); print(g[g['count']>=3].sort_values('median',ascending=False).round(2).to_string())

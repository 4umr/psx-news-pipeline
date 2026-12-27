"""Second, independent test of the entry rule: quarterly dates 2012-2023, dividends rebuilt from PSX ex-date drops, all liquid stocks still listed, total return after 15% dividend tax."""
import sys,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; import numpy as np
from multiprocessing import Pool; from pipeline import engines as E,earnings,prices; import old_companies as OC; from all_phases import dd,TB; from pipeline.core20 import _sectors
RAW=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); df=prices.adjust(RAW); res=earnings.classify(pd.read_csv('data/results.csv.gz')); res['date']=pd.to_datetime(res.date); SEC=_sectors()
T=[f'{y}-{m}' for y in range(2012,2027) for m in ('03-31','06-30','09-30','12-31')]; T=[t for t in T if t<='2026-12-20']
def tab(t):
    t=pd.Timestamp(t); d=df[(df.date<=t)&(df.date>t-pd.Timedelta(days=1000))]; s=d.date.max(); v=d[d.date>s-pd.Timedelta(days=120)].assign(z=lambda x:x.c*x.v).groupby('sym').z.median(); L=v[v>=5e6].index; d=d[d.sym.isin(L)]; r_=res[(res.date<=s)&res.sym.isin(L)]
    x=E.div_table(d,r_,s,SEC); c=d[d.date==s].set_index('sym').c; q=r_[r_.eps_q.notna()].sort_values('date').groupby('sym'); la=q.tail(1).set_index('sym'); tt=q.tail(4).groupby('sym').eps_q.agg(['sum','size']); out=[]
    for m in x.index:
        if m not in c or m not in la.index: continue
        k=la.loc[m]; age=(s-k.date).days; out.append((m,s,c[m],x.dps12[m],x.prev[m],k.eps_q,k.eps_q_ly,tt['sum'][m] if tt['size'][m]==4 else np.nan,age))
    return out
def ret(s):
    try: TR.h=RAW[RAW.sym==s].sort_values('date'); n=nav(s,.15,pd.Timestamp('2010-01-04')); n=n[~n.index.duplicated()]; return s,(None if (n.pct_change().abs()>.5).sum()>2 else n.reindex(dd).ffill(limit=30))
    except Exception: return s,None
if __name__=='__main__':
    with Pool(4) as p:
        X=pd.DataFrame([r for o in p.imap_unordered(tab,T,chunksize=2) for r in o],columns='sym date c dps prev q qly ttm age'.split()); X.to_pickle(D+'second.pkl'); print(len(X),X.sym.nunique(),flush=True); N=dict(p.map(ret,sorted(X.sym.unique()),chunksize=4)); pd.to_pickle(N,D+'secnav.pkl')

"""Every share trading Rs 1.5m+ a day with a net yield of 6%+: record, cover, profit trend, returns in slumps. Plus what each of the six did to the plan."""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; import numpy as np
from multiprocessing import Pool; from pipeline import engines as E,earnings,prices; from pipeline.core20 import _sectors
H0=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); H0=H0[H0.date>='2016-11-15'].sort_values(['sym','date']); TAX75={'HUBC','NPL','NCPL','KAPCO','SPWL','LPL','PKGP','EPQL'}
P_=[('bust','2017-05-24','2019-08-16'),('lost6','2017-05-24','2023-06-23'),('slide','2021-06-14','2023-01-17'),('fall26','2026-01-23','2026-12-24'),('y5','2021-12-24','2026-12-24'),('y10','2016-12-24','2026-12-24')]
def one(s):
    try:
        TR.h=H0[H0.sym==s]; n=nav(s,.075 if s in TAX75 else .15,pd.Timestamp('2016-12-20')); n=n[~n.index.duplicated()]; o={}
        for nm,a,b in P_:
            a,b=pd.Timestamp(a),pd.Timestamp(b); t=(b-a).days/365.25; x=n[:a]; o[nm]=(n[:b].iloc[-1]/x.iloc[-1])**(1/t)-1 if len(x) else np.nan
        q=r[(r.sym==s)&(r['div'].fillna(0)>0)]; yrs=pd.to_datetime(q.date).dt.year; o['paid']=yrs[(yrs>=2017)].nunique(); c=earnings.company(s); c=c.dropna(subset=['ttm']) if 'ttm' in c else c
        o['ttm']=c.ttm.iloc[-1] if len(c) else np.nan; o['ttm1']=c.ttm.iloc[-5] if len(c)>5 else np.nan; z=c.dropna(subset=['eps_q','eps_q_ly']).tail(3); o['q']=''.join('U' if a>=b else 'd' for a,b in zip(z.eps_q,z.eps_q_ly)); return s,o
    except Exception as e: return s,{'err':repr(e)[:60]}
if __name__=='__main__':
    df=prices.adjust(pd.read_csv('state/prices.csv.gz',parse_dates=['date'])); sess=df.date.max(); sec=_sectors(); res=earnings.classify(pd.read_csv('data/results.csv.gz')); inc=E.div_table(df,res,sess,sec); v=df[df.date>'2026-06-15'].assign(val=lambda x:x.c*x.v).groupby('sym').val.median()/1e6
    y={s:inc.dps12[s]*(.925 if s in TAX75 else .85)/PX[s][0] for s in inc.index if s in PX and PX[s][0]>0}; L=[s for s in y if y[s]>=.06 and v.get(s,0)>=1.5]; L=sorted(set(L)|{'OLPL','DCR','PAKT','EFERT','GRR','FABL'}); print(len(L)); 
    with Pool(4) as p: Q=dict(p.map(one,L,chunksize=1))
    Z=pd.DataFrame(Q).T; Z['net']=[y.get(s,np.nan) for s in Z.index]; Z['dchg']=[(inc.dps12[s]/inc.prev[s]-1) if s in inc.index and inc.prev[s] else np.nan for s in Z.index]; Z['pay']=[inc.dps12[s]/Z.ttm[s] if s in inc.index and Z.ttm[s] and Z.ttm[s]>0 else np.nan for s in Z.index]; Z['pt']=Z.ttm/Z.ttm1-1; Z['val']=[v.get(s,0) for s in Z.index]; Z['sec']=[(sec.get(s) or '')[:14] for s in Z.index]
    pd.set_option('display.width',260,'display.max_columns',40); num=[c for c in Z if c not in('q','sec','err')]; Z[num]=Z[num].astype(float).round(3); print(Z.sort_values('net',ascending=False)[['sec','net','dchg','paid','pay','pt','q','val']+[a[0] for a in P_]].to_string())

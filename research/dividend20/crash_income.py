"""Do high-dividend shares keep paying in a crash? Each date: stocks yielding 10%+ (paid both years, Rs 5m+/day) -> the cash they paid in the NEXT 12 months against the 12 before."""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path.insert(0,'.'); sys.path.insert(0,'/tmp/claude-0/s/835112288022/scratchpad/div')
import pandas as pd,numpy as np; from multiprocessing import Pool; from pipeline import engines as E,earnings,prices; from pipeline.core20 import _sectors
df=prices.adjust(pd.read_csv('data/history_2010.csv.gz',parse_dates=['date'])); res=earnings.classify(pd.read_csv('data/results.csv.gz')); SEC=_sectors(); T=[f'{y}-05-31' for y in range(2012,2027)]
def tab(t):
    s=df[df.date<=t].date.max(); x=E.div_table(df[df.date<=s],res[pd.to_datetime(res.date)<=s],s,SEC); d=df[(df.date<=s)&(df.date>s-pd.Timedelta(days=90))]; x['c']=d[d.date==s].set_index('sym').c.reindex(x.index); x['val']=d.assign(z=d.c*d.v).groupby('sym').z.median().reindex(x.index); return t,x[['dps12','prev','c','val','v2']]
if __name__=='__main__':
    with Pool(4) as p: Q=dict(p.map(tab,T))
    for a,b in zip(T,T[1:]):
        x=Q[a]; y=Q[b]; m=x[(x.dps12/x.c>=.10)&(x.prev>0)&(x.val>5e6)]; k=y.reindex(m.index); q=k.dps12.fillna(0)/k.prev.where(k.prev>0); q=q.dropna()
        w=(m.dps12/m.c).reindex(q.index); inc=(w*q.clip(upper=5)).sum()/w.sum()-1
        print(f"{a[:7]} -> {b[:7]} payers {len(q):2d}: income {inc:+.0%} | skipped {(q==0).mean():.0%} cut 20%+ {(q<.8).mean():.0%} same or more {(q>=.98).mean():.0%} | first yield {w.mean():.1%}")
    print(Q['2026-05-31'].reindex(['POL','APL','BAFL','MCB','FFC']))

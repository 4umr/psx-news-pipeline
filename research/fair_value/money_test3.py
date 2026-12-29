"""Trying to break money_test2.py: signals used a month late, best shares removed, tax on dividends and gains, last-minute check of recent calls."""
import sys; sys.path[:0]=['.','research/fair_value']
import money_test2 as B
from money_test2 import *
def show(nm,r): a,d,x=st(r); print(f"{nm:38} {a:.1%} a year, worst fall {d:.0%}, ahead of KSE-100 {a-st(kr)[0]:+.1%}")
if __name__=='__main__':
    r=run2(ours,dear); show('base',r)
    W0=dict(W)
    for k in range(len(ms)-1,0,-1): W[ms[k]]=W0[ms[k-1]]
    show('one month late',run2(ours,dear)); W.update(W0)
    con={}
    for s in A[A.ab&(A.c<=.85)&(A.adtv>=5e6)].sym.unique(): con[s]=st(run2(lambda t:[x for x in ours(t) if x!=s],dear))[0]
    best=sorted(con,key=con.get)[:3]; print('shares that helped most:',{s:f"{con[s]-st(r)[0]:+.1%}" for s in best},'of',len(con))
    show('without the best 3',run2(lambda t:[x for x in ours(t) if x not in best],dear))
    pay=A[A.adtv>=5e6].set_index(['m','sym']).y; hold=np.mean([W[m].y[W[m].ab&(W[m].c<=.85)].mean() for m in ms if (W[m].ab&(W[m].c<=.85)).any()]); print(f"average yield of the shares bought {hold:.1%}: 15% dividend tax costs about {hold*.15:.1%} a year; 15% gains tax on what is sold about {.15*(st(r)[0]-hold)*min(1,.89):.1%} a year")
    q=A[A.ab&(A.c<=.85)&(A.adtv>=5e6)&(A.m>='2025-12')].sort_values('date').drop_duplicates('sym'); print('first signal since December 2025, result to',T.index[-1].date()); o=[]
    for t in q.itertuples():
        j=T.index.searchsorted(t.date,side='right')
        if j<len(T): x=T[t.sym].iloc[-1]/T[t.sym].iloc[j]-1; o.append(x); print(f"  {t.sym} {t.date.date()} price {t.c:.0%} of value: {x:+.0%} (KSE-100 {K.iloc[-1]/K.iloc[j]-1:+.0%})")
    print(f"  up {np.mean(np.array(o)>0):.0%} of {len(o)}, average {np.nanmean(o):+.0%}")

"""What the phases did to (1) our swing calls exactly as called today (limit, near target, -20% exit, 8 slots) and (2) other assets."""
import sys,warnings; warnings.filterwarnings('ignore'); LONG,PK=sys.argv[1],sys.argv[2]
import numpy as np,pandas as pd,pickle
K=pd.read_pickle('data/kse_ohlc.pkl').drop(pd.Timestamp('2024-01-07'),errors='ignore'); c=K.c.astype(float); Y=pd.read_pickle(PK).reindex(c.index).ffill()/100; tb=Y['3m']; m=c.rolling(200).mean(); d=(tb-tb.shift(124)).round(8)
P=pd.Series('3 mixed',index=c.index); P[d<=-.005]='1 yields falling'; P[(d>-.005)&(d<.005)&(c>m)]='2 steady, trend up'; P[(d>=.005)&(c<m)]='4 trend down, yields up'; P[d.isna()|m.isna()]=None
print(P.value_counts(normalize=True).round(2).to_dict())
gc=pd.read_pickle(LONG+'/GC.pkl'); fx=pd.read_pickle(LONG+'/PK.pkl'); fx=fx[(fx/fx.rolling(41,center=True,min_periods=10).median()-1).abs()<.02]; g=(gc.reindex(c.index).ffill()*fx.reindex(c.index).ffill())['2008-01-01':]; fxs=fx.reindex(c.index).ffill()['2008-01-01':]; print('gold rupee end',round(g.iloc[-1]),'dollar end',round(fxs.iloc[-1],1))
bill=(1+tb.fillna(0)/365).pow(pd.Series(c.index,index=c.index).diff().dt.days.fillna(0)).cumprod()
def bond(y,n=10):   # constant 10-year par bond: carry plus price change
    y=y.dropna(); dt=pd.Series(y.index,index=y.index).diff().dt.days.fillna(0)/365.25; dur=(1-(1+y/2)**(-2*n))/y; return (1+y.shift()*dt-dur*y.diff()+.5*(dur**2)*y.diff()**2).fillna(1).cumprod().reindex(c.index).ffill()
A={'KSE-100':c,'gold in rupees':g.reindex(c.index),'T-bills':bill,'10-year bonds':bond(Y['10y']),'dollar':fxs.reindex(c.index)}
def nc(q,n=124):
    i=-10**9;k=0
    for j,b in enumerate(q.to_numpy()):
        if b and j-i>=n: k+=1;i=j
    return k
S=c.index>='2008-01-01'
for n,lab in ((124,'next 6 months'),(248,'next 12 months')):
    print('\n'+lab,'since 2008: middle (share up)'); 
    for p in sorted(P.dropna().unique()): print(f'  {p:24s}',' | '.join(f'{k} {x[q].median():+.0%} ({(x[q].dropna()>0).mean():.0%})' for k,v in A.items() for x in [v.shift(-n)/v-1] for q in [(P==p)&S]),'cases',nc((P==p)&S&c.shift(-n).notna(),n))
PHASE=P.copy(); PHASE.index=[str(x.date()) for x in PHASE.index]
import os; os.chdir('research/full_method'); src=open('final.py').read(); src=src[:src.index('if __name__')].replace('__file__',"'final.py'"); exec(src)
t,_,op_,nv=public(BASE,NEAR,.20); print('\nLIVE SWING RULE',say(t),'\naccount',f'{c_(nv):+.1%} fall {dd(nv):.0%}'); ph=PHASE; prev=ph.shift(1); t['p']=t.d.map(prev)
for p,x in t.groupby('p'): print(f'  {p:24s}',say(x))
for a,b in (('2012','2019'),('2020','2026')):
    for p,x in t[(t.d>=a)&(t.d<b+'-99')].groupby('p'): print('   ',a,b,p,len(x),f'won {(x.r>0).mean():.0%} avg {x.r.mean():+.1%}')
bad=np.array([ph.get(q)=='4 trend down, yields up' for q in D]); t2,_,_,n2=public(BASE&~bad[:,None],NEAR,.20); print('no new calls in phase 4:',say(t2),f'account {c_(n2):+.1%} fall {dd(n2):.0%}')
good=np.array([ph.get(q)=='1 yields falling' for q in D]); print('days in phase 4 since 2012',round(bad[np.searchsorted(DA,"2012-01-01"):].mean(),2),'phase 1',round(good[np.searchsorted(DA,"2012-01-01"):].mean(),2))

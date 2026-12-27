"""Where the KSE-100 is in its cycle (27 Dec 2026): bull and bear legs since 2007, and what followed when price, trend, rates and valuation looked like today."""
import sys,pickle,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import pandas as pd,numpy as np
from pipeline.pf import data
D='/tmp/claude-0/s/835112288022/scratchpad/div/long/'; K=pickle.load(open(D+'idx.pkl','rb')); K.index=pd.to_datetime(K.index); K=K[~K.index.duplicated()].sort_index().dropna(); K=K[:'2026-12-24']
print('index from',K.index[0].date(),K.iloc[0],'to',K.index[-1].date(),K.iloc[-1])
def legs(k,x=.20):
    out=[];up=True;hi=lo=k.iloc[0];hd=ld=start=k.index[0]
    for d,v in k.items():
        if up:
            if v>hi: hi,hd=v,d
            elif v<=hi*(1-x): out.append(('up',start,hd,k[start],hi)); up=False;start=hd;lo,ld=v,d
        else:
            if v<lo: lo,ld=v,d
            elif v>=lo*(1+x): out.append(('down',start,ld,k[start],lo)); up=True;start=ld;hi,hd=v,d
    out.append(('up' if up else 'down',start,k.index[-1],k[start],k.iloc[-1])); return out
for a,s,e,x,y in legs(K): print(f"{a:5s}{s.date()} {x:9,.0f} -> {e.date()} {y:9,.0f} {y/x-1:+6.0%} {(e-s).days/30.4:5.1f} months")
z=K['2025-12':]; print('2026 path',[(str(d.date()),round(v)) for d,v in z.groupby(pd.Grouper(freq='M')).last().items()],'low',z['2026':].idxmin().date(),round(z['2026':].min()),f"{z['2026':].min()/z.max()-1:.1%}",'high',z.idxmax().date())
m=K.groupby(pd.Grouper(freq='M')).last(); pol=pd.Series({pd.Timestamp(d):r for d,r in data.POLICY}).sort_index().reindex(pd.date_range('2007-08-01','2026-12-31'),method='ffill'); p=pol.reindex(m.index,method='ffill')
F=pd.DataFrame(dict(k=m,dd=m/K.cummax().reindex(m.index,method='ffill')-1,ma=m/m.rolling(10).mean()-1,r12=m/m.shift(12)-1,r36=m/m.shift(36)-1,rate=p,drate=p-p.shift(12),f6=m.shift(-6)/m-1,f12=m.shift(-12)/m-1,f24=m.shift(-24)/m-1))
F['off']=[ (d-K[:d].idxmax()).days/30.4 for d in F.index]; F=F['2008':]
n=F.iloc[-1]; print('\nnow',n.round(3).to_dict())
def show(nm,q):
    x=F[q]; a=x.f12.dropna(); b=x.f24.dropna(); ep=(x.index.to_series().diff().dt.days>100).sum()+1
    print(f"{nm:62s} months {len(x):3d} episodes {ep:2d} | 12m avg {a.mean():+.0%} mid {a.median():+.0%} up {(a>0).mean():.0%} worst {a.min():+.0%} best {a.max():+.0%} | 24m avg {b.mean():+.0%} up {(b>0).mean():.0%}")
show('every month',F.k>0); show('10 to 20% under the high',F.dd.between(-.2,-.1)); show('10 to 20% under the high, first time (high within 14 months)',F.dd.between(-.2,-.1)&(F.off<14))
show('under the 10-month average',F.ma<0); show('rate higher than a year ago',F.drate>0); show('rate up over the year and index 5 to 25% under the high',(F.drate>0)&F.dd.between(-.25,-.05))
show('rate lower than a year ago',F.drate<0); show('up 100%+ in 3 years',F.r36>1.); show('3 years up 100%+, now under the 10-month average',(F.r36>1.)&(F.ma<0)); show('last 12 months down 0 to 15%',F.r12.between(-.15,0))
print('months with rate up and index 5-25% under high:',[f"{d:%Y-%m}:{x:+.0%}" if x==x else f"{d:%Y-%m}" for d,x in F[(F.drate>0)&F.dd.between(-.25,-.05)].f12.items()])
# valuation: smallest honest use = P/E of the market median from scstrade history
try:
    pe=pickle.load(open(D+'pe.pkl','rb')); print(type(pe),getattr(pe,'shape',len(pe))); print(pd.Series(pe).describe().round(1).to_dict() if not hasattr(pe,'columns') else pe.tail(3).to_string())
except Exception as e: print('pe',repr(e)[:100])
# closest months to today on 5 standardised features, past only, no overlap
c=['dd','ma','r12','r36','drate','rate']; Z=(F[c]-F[c].mean())/F[c].std(); d=((Z-Z.iloc[-1])**2).mean(axis=1).pow(.5); d=d[F.f12.notna()].sort_values(); take=[]
for t in d.index:
    if all(abs((t-u).days)>180 for u in take): take.append(t)
    if len(take)==8: break
print('closest months',[(f"{t:%Y-%m}",round(d[t],2),f"12m {F.f12[t]:+.0%}",f"24m {F.f24[t]:+.0%}" if F.f24[t]==F.f24[t] else '') for t in take],'avg12',f"{F.f12[take].mean():+.0%}")
# does this kind of matching predict at all? leave-one-episode-out
e=[]; G=F[F.f12.notna()&F.r36.notna()]
for t in G.index:
    o=G[abs((G.index-t).days)>400]; q=((Z.loc[o.index]-Z.loc[t])**2).mean(axis=1).nsmallest(15).index; e.append((G.f12[q].mean(),G.f12[t],o.f12.mean()))
e=pd.DataFrame(e,columns='pred real base'.split()); print('matching test: rank link',round(e.pred.corr(e.real,method='spearman'),2),'error of match',round((e.pred-e.real).abs().mean(),3),'error of plain average',round((e.base-e.real).abs().mean(),3),'n',len(e))
F.to_pickle(S if (S:='/tmp/claude-0/s/835112288022/scratchpad/cmp/F.pkl') else '')

"""What followed the day a share first closed inside its accumulation zone, as the live alert will see it.
Event: daily close at or below 85% of the value known that day, after 20+ closes above it; next event only after a close 5% above the line and 60 sessions.
Entry = NEXT day's close (an alert cannot buy the same second). Sectors graded A or B only."""
import sys; sys.path[:0]=['.','research/fair_value']
import numpy as np,pandas as pd,pickle,zones as Q,model as M
from pipeline import rightprice as R
Z=Q.Z.copy(); Z['pay3']=M.pay3.reindex(Z.index); K=100 if Z.roe5.abs().median()>1 else 1; n=lambda x:None if x!=x else float(x)
old=pickle.load(open('data/model2_v2.pkl','rb'))['A'][['sym','m','eg']].drop_duplicates(['sym','m']); Z=Z.merge(old,on=['sym','m'],how='left')
Z=Z[Z.g.map({k:v['grade'] for k,v in R.MODEL['sectors'].items()})!='C'].sort_values('date')
Z['val']=[(R.of(t.sector,1.0,n(t.bp),n(t.ep),n(t.y) or 0,None if t.roe5!=t.roe5 else t.roe5/K,n(t.pay3)).get('fair') or np.nan)*t.px for t in Z.itertuples()]
Z['usual']=[(R.of(t.sector,1.0,n(t.bp),t.roe5/K*t.bp,n(t.y) or 0,t.roe5/K,n(t.pay3)).get('fair') or 0)*t.px if t.roe5==t.roe5 else np.nan for t in Z.itertuples()]
h=pickle.load(open('data/kse_cache.pkl','rb'))['h'][['date','sym','tri','adj_c']]; h['date']=pd.to_datetime(h.date); h=h.sort_values(['sym','date'])
P=h.pivot_table(index='date',columns='sym',values='tri'); yr=P.shift(-248)/P-1; mid=yr.median(axis=1); E=[]
for s,k in Z.dropna(subset=['val']).groupby('sym'):
    q=h[h.sym==s]; D,T,C=q.date.values,q.tri.values,q.adj_c.values; ma=pd.Series(C).rolling(200,min_periods=150).mean().values
    kd=k.date.values.astype('datetime64[ns]'); i=np.searchsorted(kd,D,side='right')-1; v=np.where(i>=0,k.val.values[np.maximum(i,0)],np.nan); age=np.where(i>=0,(D-kd[np.maximum(i,0)])/np.timedelta64(1,'D'),999); v[age>45]=np.nan
    above=0; armed=False; last=-999
    for j in range(len(D)-1):
        if np.isnan(v[j]): continue
        r=C[j]/v[j]
        if r>.85: 
            above+=1; armed=armed or (above>=20 and (last<0 or (r>.8925 and j-last>=60)))
            continue
        above=0
        if not armed: continue
        armed=False; last=j; e=j+1; row=k.iloc[i[j]]; f=lambda m:(T[e+m]/T[e]-1) if e+m<len(D) else np.nan
        lv=[.775,.70]; w=[np.where(C[e:e+248]<=x*v[j])[0] for x in lv]; third=[T[e+248]/T[e]-1]+[(T[e+248]/T[e+a[0]]-1) if len(a) else np.nan for a in w] if e+248<len(D) else [np.nan]*3
        E.append(dict(sym=s,d=pd.Timestamp(D[j]),r=r,m1=f(21),m3=f(62),m6=f(124),y=f(248),x=f(248)-mid.get(pd.Timestamp(D[e]),np.nan),low=T[e:e+249].min()/T[e]-1 if e+248<len(D) else np.nan,s2=len(w[0])>0,s3=len(w[1])>0,back=(C[e:e+249]>=v[j]).any() if e+248<len(D) else np.nan,
          up=row.eg>0,trend=C[j]>ma[j] if ma[j]==ma[j] else False,usual=not(row.usual<C[j]),cover=row.y<=row.ep,third=np.nansum(third)/3,inv=np.nanmean(third) if e+248<len(D) else np.nan))
E=pd.DataFrame(E); G=E.dropna(subset=['y']); f=lambda t:f"n {len(t):3d} ({t.sym.nunique():2d} co) made money 1m {(t.m1>0).mean():.0%} 3m {(t.m3>0).mean():.0%} 6m {(t.m6>0).mean():.0%} 12m {(t.y>0).mean():.0%} | middle 3m {t.m3.median():+.0%} 12m {t.y.median():+.0%}, beat middle share {(t.x>0).mean():.0%} | lost 20%+ {(t.y<-.2).mean():.0%} | low middle {t.low.median():+.0%} worst quarter {t.low.quantile(.25):+.0%} | reached value {t.back.astype(float).mean():.0%}"
if __name__=='__main__':
    print('all',f(G)); print('12-18',f(G[G.d<'2019'])); print('19-26',f(G[G.d>='2019']))
    for c in ('up','trend','usual','cover'): print(c,'yes',f(G[G[c]])); print(c,'no ',f(G[~G[c].astype(bool)]))
    s=G.up.astype(int)+G.usual.astype(int)+G.cover.astype(int); 
    for k in (0,1,2,3): print('company checks passed',k,f(G[s==k])) if (s==k).any() else None
    a=s==3
    for nm,q in (('12-18',G.d<'2019'),('19-26',G.d>='2019')): print('all 3',nm,f(G[a&q])); print('not  ',nm,f(G[~a&q]))
    print('by year',{y:f"{(t.y>0).mean():.0%} of {len(t)}" for y,t in G.groupby(G.d.dt.year)})
    print(f"steps: second filled {G.s2.mean():.0%}, third {G.s3.mean():.0%}; a third each (idle cash 0%): middle {G.third.median():+.0%} worst tenth {G.third.quantile(.1):+.0%}; all at once middle {G.y.median():+.0%} worst tenth {G.y.quantile(.1):+.0%}; on invested money middle {G.inv.median():+.0%}")
    print('events a year',{y:len(t) for y,t in E.groupby(E.d.dt.year)}); print('busiest days',E.groupby('d').size().nlargest(6).to_dict())
    import json
    p=lambda x:round(float(x)*100); J=json.load(open('pipeline/fairmodel.json'))
    J['alert']=dict(cases=len(G),companies=int(G.sym.nunique()),won=p((G.y>0).mean()),won_early=p((G[G.d<'2019'].y>0).mean()),won_late=p((G[G.d>='2019'].y>0).mean()),middle=p(G.y.median()),lost20=p((G.y<-.2).mean()),dip=p(G.low.median()),dip_quarter=p(G.low.quantile(.25)),reached=p(G.back.astype(float).mean()),step2=p(G.s2.mean()),step3=p(G.s3.mean()),bad=[int((G[G.d.dt.year.isin([2017,2018])].y>0).sum()),int(G.d.dt.year.isin([2017,2018]).sum())])
    json.dump(J,open('pipeline/fairmodel.json','w'),indent=1); print(J['alert'])

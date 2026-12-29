"""Banks: which fair value method worked? (a) without book value, 2012 on; (b) with book value per share (5 years on scstrade), 2022 on."""
import sys,os,pickle,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import numpy as np,pandas as pd
from concurrent.futures import ThreadPoolExecutor as T
from pipeline.pf import data
from pipeline.sources import scs_deep
A=pickle.load(open('data/model2_v2.pkl','rb'))['A'].copy(); A['date']=pd.to_datetime(A.date); A=A.sort_values(['sym','date']).reset_index(drop=True); A[['r12','r36','px']]=pickle.load(open(os.environ['FWD'],'rb'))
B=A[(A.sector=='COMMERCIAL BANKS')].copy(); pol=pd.Series({pd.Timestamp(d):r for d,r in data.POLICY}).sort_index().reindex(pd.date_range('2008-01-01','2026-12-31'),method='ffill'); B['pol']=pol.reindex(B.date).values/100
F=os.environ['FWD'].replace('fwd','bankbv')
if not os.path.exists(F): s=sorted(B.sym.unique()); pickle.dump(dict(zip(s,T(4).map(scs_deep.book_values,s))),open(F,'wb'))
bv=pickle.load(open(F,'rb')); print('book values for',sum(bool(v) for v in bv.values()),'of',len(bv),'banks')
raw=pickle.load(open('data/kse_cache.pkl','rb'))['h'][['date','sym','c']]; raw['date']=pd.to_datetime(raw.date); B=B.merge(raw,on=['date','sym'],how='left')
def bp(s,d,c):                                   # year-end book known from April of the next year
    y=str(d.year-1 if d.month>=4 else d.year-2); v=(bv.get(s) or {}).get(y); return v/c if v and c else np.nan
B['bp']=[bp(s,d,c) for s,d,c in zip(B.sym,B.date,B.c)]
pay=(B.y/B.ep).where(B.ep>.01).clip(0,1); g=((B.roe5/100).clip(0,.4)*(1-pay)).clip(0,.08); V={}
def ddm(r,gl,D=B.y):
    v=0
    for t in range(1,6): D=D*(1+g); v=v+D/(1+r)**t
    return v+D*(1+gl)/(r-gl)/(1+r)**5
rn=B.pol.clip(.09,.16)+.05; V['dividends, today rate']=ddm(rn,.05); V['dividends, 16% / 6%']=ddm(pd.Series(.16,B.index),.06); V['profit / today rate']=B.ep/rn; V['profit / 16%']=B.ep/.16
med=lambda s:s.groupby(B.sym).transform(lambda x:x.shift(1).rolling(60,min_periods=30).median())
V['own 5y P/E']=med(1/B.ep.where(B.ep>.02))*B.ep; V['own 5y yield']=B.y/med(B.y.where(B.y>.01)); V['bank median P/E']=(1/B.ep.where(B.ep>.02)).groupby(B.m).transform('median')*B.ep
roe=B.ep/B.bp; q=(roe.clip(0,.5)+(B.roe5/100).clip(0,.5))/2; V['book x (ROE-6%)/(16%-6%)']=B.bp*(q-.06)/.10; gg=(q*(1-pay)).clip(0,.08)
for nm,r in (('profit fades, today rate',rn),('profit fades, 16%',pd.Series(.16,B.index))):
    v=B.bp.copy(); b=B.bp.copy(); x=q*(1+gg)
    for t in range(1,11): v+=(x+(r-x)*(t-1)/10-r)*b/(1+r)**t; b=b*(1+gg)
    V[nm]=v
B['x12']=B.r12-A.groupby('m').r12.median().reindex(B.m).values
def sp(a,b): z=pd.concat([a,b],axis=1).dropna(); return z.iloc[:,0].rank().corr(z.iloc[:,1].rank()) if len(z)>40 else np.nan
f=lambda t:f"{(t.r12>0).mean():.0%} {t.r12.median():+.0%} ({len(t)})" if len(t)>=15 else f"few ({len(t)})"
print('method | n banks | value/price, miss | link to 2018, 2019-21, 2022 on | against others | cheap 15%+ | dear 15%+')
for k,v in V.items():
    B[k]=v.where((v>.05)&(v<20)); z=B.dropna(subset=[k]); e=lambda a,b:sp(z[(z.m>=a)&(z.m<b)][k],z[(z.m>=a)&(z.m<b)].r12)
    print(f"{k:27s} {len(z):5d} {z.sym.nunique():2d} | {z[k].median():.2f} {np.exp(np.log(z[k]).abs().median())-1:4.0%} | {e('2000','2019'):+.2f} {e('2019','2022'):+.2f} {e('2022','2030'):+.2f} | {sp(z[k],z.x12):+.2f} | {f(z[z[k]>1.15])} | {f(z[z[k]<.85])}")

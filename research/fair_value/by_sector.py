"""Which fair value method works for which kind of company? Point in time, month by month, KSE-100 members (proxy).
Three questions: how close to the price (middle miss), does the gap close, and what did cheap / dear shares do in the next 12 months."""
import sys,pickle,warnings,logging,os; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import numpy as np,pandas as pd
from pipeline.pf import data
A=pickle.load(open('data/model2_v2.pkl','rb'))['A'].copy(); A['date']=pd.to_datetime(A.date); A=A.sort_values(['sym','date']).reset_index(drop=True)
pol=pd.Series({pd.Timestamp(d):r for d,r in data.POLICY}).sort_index().reindex(pd.date_range('2008-01-01','2026-12-31'),method='ffill'); A['pol']=pol.reindex(A.date).values/100
F=os.environ['FWD']
if os.path.exists(F): A[['r12','r36','px']]=pickle.load(open(F,'rb'))
else:
    h=pickle.load(open('data/kse_cache.pkl','rb'))['h'][['date','sym','tri','adj_c']]
    out={}
    for c in ('tri','adj_c'): P=h.pivot_table(index='date',columns='sym',values=c,aggfunc='last'); P.index=pd.to_datetime(P.index); out[c]=P.sort_index().ffill(limit=30)
    T=out['tri']; i=T.index.searchsorted(A.date); j=T.columns.get_indexer(A.sym); M=T.values
    def fw(n): k=i+n; ok=(k<len(M))&(j>=0); r=np.full(len(A),np.nan); r[ok]=M[k[ok],j[ok]]/M[i[ok],j[ok]]-1; return r
    A['r12'],A['r36']=fw(248),fw(744); A['px']=out['adj_c'].values[np.minimum(i,len(M)-1),j]; pickle.dump(A[['r12','r36','px']],open(F,'wb'))
r=A.pol.clip(.09,.16)+.05; roe=(A.ep/A.bp).where(A.bp>0); pay=(A.y/A.ep).where(A.ep>0).clip(0,1); n5=(A.roe5/100).where(A.roe5.notna(),roe); nroe=(roe.clip(-.2,.6)+n5.clip(-.2,.6))/2
def ri(q,years=10):
    g=np.minimum(np.minimum((q*(1-pay)).clip(0),.08),r-.04); v=A.bp.copy(); b=A.bp.copy(); x=q*(1+g)
    for t in range(1,years+1): v+=(x+(r-x)*(t-1)/years-r)*b/(1+r)**t; b=b*(1+g)
    return v,g
V={}
V['A profit fades'],_=ri(roe); _,gn=ri(nroe)
def ddm(rr,gl):
    D=A.y.copy(); s=0
    for t in range(1,6): D=D*(1+gn); s=s+D/(1+rr)**t
    return s+D*(1+gl)/(rr-gl)/(1+rr)**5
V['B dividends (DDM)']=ddm(r,.05); V['ours now (A+B)/2']=(V['A profit fades']+V['B dividends (DDM)'])/2
V['DDM long rate']=ddm(pd.Series(.155,A.index),.07)          # one through-the-cycle rate instead of today's policy rate
V['profit / r']=A.ep/r
g=A.groupby('sym')
def med(s): return s.groupby(A.sym).transform(lambda x:x.shift(1).rolling(60,min_periods=30).median())
pe,pb,yl=1/A.ep.where(A.ep>.01),1/A.bp.where(A.bp>.02),A.y.where(A.y>.01)
V['own 5y P/E']=med(pe)*A.ep; V['own 5y P/B']=med(pb)*A.bp; V['own 5y yield']=A.y/med(yl)
sm=lambda s:s.groupby([A.sector,A.m]).transform(lambda x:x.median() if x.notna().sum()>=3 else np.nan)
V['sector P/E']=sm(pe)*A.ep; V['sector P/B']=sm(pb)*A.bp
V['own P/E + yield']=(V['own 5y P/E']+V['own 5y yield'])/2
for k,v in V.items(): A[k]=np.log(v.where((v>.05)&(v<20)))
A=A[A.ep.notna()&(A.ep>0)&A.bp.notna()&(A.bp>0)].copy()
G={'Fertilizer':['FERTILIZER'],'Banks':['COMMERCIAL BANKS'],'Oil and gas producers':['OIL & GAS EXPLORATION COMPANIES'],'Power':['POWER GENERATION & DISTRIBUTION'],'Fuel sellers':['OIL & GAS MARKETING COMPANIES'],
'Cement':['CEMENT'],'Autos':['AUTOMOBILE ASSEMBLER','AUTOMOBILE PARTS & ACCESSORIES'],'Food, pharma':['FOOD & PERSONAL CARE PRODUCTS','PHARMACEUTICALS'],'Textile':['TEXTILE COMPOSITE','TEXTILE SPINNING'],'Tech, chemical':['TECHNOLOGY & COMMUNICATION','CHEMICAL'],'ALL':list(A.sector.dropna().unique())}
A['x12']=A.r12-A.groupby('m').r12.transform('median')
def sp(a,b): z=pd.concat([a,b],axis=1).dropna(); return z.iloc[:,0].rank().corr(z.iloc[:,1].rank()) if len(z)>60 else np.nan
print(A.m.min(),A.m.max(),len(A),'cases',A.sym.nunique(),'companies')
for nme,s in G.items():
    x=A[A.sector.isin(s)]; print(f"\n{nme}: {x.sym.nunique()} companies"); print(f"{'':20s} n | value/price | miss | link next12m 2011-18, 2019-25 | against others | 15%+ cheap: made money, middle | 15%+ dear: made money, middle | gap closed in 12m")
    for k in V:
        q=x[x[k].notna()]; c=q[(q[k]>.14)&q.r12.notna()]; d=q[(q[k]<-.163)&q.r12.notna()]
        nx=q.groupby('sym')[k].shift(-12); z=pd.concat([q[k],nx],axis=1).dropna(); z=z-0; b=np.polyfit(z.iloc[:,0],z.iloc[:,1]-z.iloc[:,0],1)[0] if len(z)>60 else np.nan
        f=lambda t:f"{(t.r12>0).mean():4.0%} {t.r12.median():+4.0%} ({len(t)})" if len(t)>=25 else f"few ({len(t)})"
        print(f"{k:20s} {len(q):5d} | {np.exp(q[k].median()):4.2f} | {np.exp(q[k].abs().median())-1:4.0%} | {sp(q[q.m<'2019'][k],q[q.m<'2019'].r12):+.2f} {sp(q[q.m>='2019'][k],q[q.m>='2019'].r12):+.2f} | {sp(q[k],q.x12):+.2f} | {f(c)} | {f(d)} | {-b:3.0%}")
A.to_pickle(F.replace('fwd','panel'))

"""How far below fair value is the right price to buy? Best method per sector (by_sector.py, banks.py), month by month, point in time.
Fair value is fixed at 16% required return where dividends are used, today's rate + 5 points where profit fades."""
import sys,os,pickle,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import numpy as np,pandas as pd
from pipeline.pf import data
A=pickle.load(open('data/model2_v2.pkl','rb'))['A'].copy(); A['date']=pd.to_datetime(A.date); A=A.sort_values(['sym','date']).reset_index(drop=True); A[['r12','r36','px']]=pickle.load(open(os.environ['FWD'],'rb'))
pol=pd.Series({pd.Timestamp(d):r for d,r in data.POLICY}).sort_index().reindex(pd.date_range('2008-01-01','2026-12-31'),method='ffill'); A['pol']=pol.reindex(A.date).values/100; A['tb12']=A.pol
r=A.pol.clip(.09,.16)+.05; roe=(A.ep/A.bp).where(A.bp>0); n5=(A.roe5/100).where(A.roe5.notna(),roe); q=((roe.clip(-.2,.6)+n5.clip(-.2,.6))/2).where(roe.notna(),n5.clip(-.2,.6)); pay=(A.y/A.ep).where(A.ep>0).clip(0,1); g=(q*(1-pay)).clip(0,.08)
def ddm(r,gl,g=g):
    D=A.y; v=0
    for t in range(1,6): D=D*(1+g); v=v+D/(1+r)**t
    return v+D*(1+gl)/(r-gl)/(1+r)**5
def fade(q,r):
    gg=np.minimum((q*(1-pay)).clip(0,.08),r-.04); v=A.bp.copy(); b=A.bp.copy(); x=q*(1+gg)
    for t in range(1,11): v+=(x+(r-x)*(t-1)/10-r)*b/(1+r)**t; b=b*(1+gg)
    return v
R=pd.Series(.16,A.index); D6=ddm(R,.06); D3=ddm(R,.03,g.clip(0,.03)); FA=fade(roe,r); OLD=(FA+ddm(r,.05))/2
sec=A.sector; v=pd.Series(np.nan,A.index); name=pd.Series('',A.index)
for k,s,x in (('Fertilizer','FERTILIZER',D6),('Banks','COMMERCIAL BANKS',D6),('Power','POWER GENERATION & DISTRIBUTION',OLD),('Oil and gas producers','OIL & GAS EXPLORATION COMPANIES',D3),('Fuel sellers','OIL & GAS MARKETING COMPANIES',FA),('Cement','CEMENT',FA)):
    m=sec==s; v[m]=x[m]; name[m]=k
A['v']=v.where((A.y>.01)|name.isin(['Fuel sellers','Cement','Power'])); A['g']=name; A['old']=OLD
Z=A[(A.g!='')&A.v.gt(.02)&A.ep.gt(0)].copy(); Z['c']=1/Z.v      # price / value
def line(t):
    a=t.dropna(subset=['r12']); b=t.dropna(subset=['r36'])
    return f"n {len(a):4d} co {a.sym.nunique():2d} | 12m made money {(a.r12>0).mean():4.0%} middle {a.r12.median():+4.0%} lost 20%+ {(a.r12<-.2).mean():4.0%} beat T-bills {(a.r12>a.tb12).mean():4.0%} | 36m a year {((1+b.r36.median())**(1/3)-1) if len(b) else np.nan:+4.0%} lost {(b.r36<0).mean():4.0%}" if len(a)>=20 else f"few ({len(a)})"
B=((0,.7),(.7,.85),(.85,1),(1,1.15),(1.15,1.5),(1.5,99))
for k,t in [('ALL SIX SECTORS',Z)]+list(Z.groupby('g')):
    print('\n'+k)
    for a,b in B: print(f"  price {a:.2f} to {b if b<9 else 'up':>4} of value | {line(t[(t.c>=a)&(t.c<b)])}")
print('\nBy half, all six'); 
for h,t in (('2012-18',Z[Z.m<'2019']),('2019-26',Z[Z.m>='2019'])):
    for a,b in B: print(f"  {h} {a:.2f}-{b if b<9 else 'up'} | {line(t[(t.c>=a)&(t.c<b)])}")
O=A[(A.g!='')&A.old.gt(.02)&A.ep.gt(0)&A.bp.notna()].copy(); O['c']=1/O.old; print('\nSame shares, the formula used until now'); 
for a,b in B: print(f"  {a:.2f}-{b if b<9 else 'up'} | {line(O[(O.c>=a)&(O.c<b)])}")
print('\n\nTHE BUY PRICE RULE: at or below k x value (k = 0.85 fertilizer, banks, oil and gas producers; 0.70 power, fuel sellers, cement)')
K={'Fertilizer':.85,'Banks':.85,'Oil and gas producers':.85,'Power':.70,'Fuel sellers':.70,'Cement':.70}; Z['k']=Z.g.map(K); lowpay=(Z.y/Z.ep<.25)&Z.g.isin(['Fertilizer','Banks','Oil and gas producers'])
print('left out, payout under 25% where dividends are the method:',int(lowpay.sum()),line(Z[lowpay])); Q=Z[~lowpay]
H=(('all',Q),('2012-18',Q[Q.m<'2019']),('2019-26',Q[Q.m>='2019']))
for g in ['ALL']+list(K):
    for n,t in H:
        t=t if g=='ALL' else t[t.g==g]; print(f"{g:22s} {n:8s} buy | {line(t[t.c<=t.k])}"); 
    t=Q if g=='ALL' else Q[Q.g==g]; print(f"{g:22s} {'':8s} between buy price and value | {line(t[(t.c>t.k)&(t.c<=1)])}"); print(f"{g:22s} {'':8s} above value | {line(t[t.c>1])}"); print(f"{g:22s} {'':8s} above 1.5 x value | {line(t[t.c>1.5])}")
one=Q[Q.c<=Q.k].dropna(subset=['r12']).copy(); one['yr']=one.m.str[:4]; f=one.groupby(['sym','yr']).first(); print('one case per company and year (first month):',len(f),f"made money {(f.r12>0).mean():.0%}, middle {f.r12.median():+.0%}")
print('by year, buy cases: ',{y:f"{(t.r12>0).mean():.0%} ({len(t)})" for y,t in one.groupby('yr')})
# Value Watch: 25%+ below value, then with every check
W=Q.copy(); W['above200']=W.above200.astype(float); n5r=(W.roe5/100); W['norm_ok']=n5r.isna()|(n5r*W.bp>=W.ep*W.c*.999)|((n5r/(W.ep/W.bp))*W.v>=1)
w=W[W.c<=.75]; print('\nVALUE WATCH 25%+ below:',line(w)); a=w[(w.eg>0)&(w.above200>0)&(w.y<=w.ep)&w.norm_ok]; print('every check:',line(a)); print('failing a check:',line(w.drop(a.index)))
# banks: dividends alone against the average of dividends and book x (ROE-6%)/10%, 2022 on, same months
B=A[A.sector=='COMMERCIAL BANKS'].copy(); bv=pickle.load(open(os.environ['FWD'].replace('fwd','bankbv'),'rb')); raw=pickle.load(open('data/kse_cache.pkl','rb'))['h'][['date','sym','c']]; raw['date']=pd.to_datetime(raw.date); B=B.merge(raw,on=['date','sym'],how='left')
B['bk']=[((bv.get(s) or {}).get(str(d.year-1 if d.month>=4 else d.year-2)) or np.nan)/c for s,d,c in zip(B.sym,B.date,B.c)]; roe=B.ep/B.bk; q=(roe.clip(0,.5)+(B.roe5/100).clip(0,.5))/2; B['pb']=(B.bk*(q-.06)/.10).clip(lower=0); B['mix']=(B.v+B.pb)/2; B=B[B.v.notna()&B.bk.notna()&(B.y/B.ep>=.25)]
print('\nBanks 2022 on, same months')
for n in ('v','pb','mix'): t=B.copy(); t['c']=1/t[n]; print(f"  {n:4s} typical price/value {t.c.median():.2f} link {t[[n,'r12']].dropna().rank().corr().iloc[0,1]:+.2f} | <=0.85: {line(t[t.c<=.85])}\n       above 1: {line(t[t.c>1])}")

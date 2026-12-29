"""A stored fair value model for every sector: which method predicts AND stays steady? Point in time, monthly, 2012 to April 2026.
PASS MARK, fixed before looking at any result: in 2012-18 AND in 2019-26 (1) rank link of value/price with the next 12 months
above +0.05, (2) shares 15%+ below value made money more often than shares 15%+ above it, with 20+ cases on each side;
and over both, 3+ companies among the cheap cases. 'steady' = middle change of the value per share from one quarter to the next."""
import sys,os,pickle,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import numpy as np,pandas as pd
from pipeline.pf import data
A=pd.read_pickle('data/fair_panel.pkl')                        # panel.py: announced profits, yearly book values, real prices
ok=A.basis.between(.75,1.33)|A.basis.isna(); A['bv']=A.bv.where(ok); A['roe5']=A.roe5*100     # book and profit must be the same company (parent or group)
A['ep'],A['bp']=A.eps/A.px,A.bv/A.px; A['y']=A.dps/A.px
pol=pd.Series({pd.Timestamp(d):r for d,r in data.POLICY}).sort_index().reindex(pd.date_range('2008-01-01','2026-12-31'),method='ffill'); rn=(pol.reindex(A.date).values/100).clip(.09,.16)+.05
rn=pd.Series(rn,A.index); RL=pd.Series(.16,A.index); by=A.groupby('sym')
roll=lambda s,n,mn,f='mean':s.groupby(A.sym).transform(lambda x:getattr(x.rolling(n,min_periods=mn),f)())
bp=A.bp.where(A.bp>0); roe=A.ep/bp; n5=(A.roe5/100).where(A.roe5.notna(),roe); q=(roe.clip(-.2,.6)+n5.clip(-.2,.6))/2
eps=A.eps; e3=roll(eps,36,12); usual=(q*bp).where(bp.notna(),(eps+e3)/2/A.px)       # usual profit per rupee of price
pay=(A.y/A.ep).where(A.ep>.005).clip(0,1); pay3=roll(pay,36,6); d3=(roll(A.y*A.px,36,12)/A.px); g=(q.fillna(n5)*(1-pay3.fillna(0))).clip(0,.08)
def fade(qq,r):
    gg=np.minimum((qq*(1-pay3.fillna(0))).clip(0,.08),r-.04); v=bp.copy(); b=bp.copy(); x=qq*(1+gg)
    for t in range(1,11): v+=(x+(r-x)*(t-1)/10-r)*b/(1+r)**t; b=b*(1+gg)
    return v
def ddm(D,r,gl,cap=.08):
    G=g.clip(upper=cap); s=0; D=D.where(D>.005)
    for t in range(1,6): D=D*(1+G); s=s+D/(1+r)**t
    return s+D*(1+gl)/(r-gl)/(1+r)**5
own=lambda ratio:ratio.groupby(A.sym).transform(lambda x:x.shift(1).rolling(60,min_periods=30).median())   # price / anchor, usual level
geo=lambda *v:np.exp(sum(np.log(x.where(x>0)) for x in v)/len(v))
V={}
V['fade, today']=fade(roe,rn); V['fade, steady']=fade(q,RL)
V['dividend 6%']=ddm(A.y,RL,.06); V['dividend 3%']=ddm(A.y,RL,.03,.03); V['dividend, 3y average']=ddm((A.y+d3)/2,RL,.06)
V['usual profit / 16%']=usual/.16
V['fade + dividend, steady']=(V['fade, steady']+V['dividend 6%'].fillna(0))/2
V['own P/E x usual profit']=own(1/usual.where(usual>.01))*usual
V['own P/B']=own(1/bp)*bp
V['own premium x fade']=own(1/V['fade, steady'].where(V['fade, steady']>.02))*V['fade, steady']
V['half premium x fade']=np.sqrt(own(1/V['fade, steady'].where(V['fade, steady']>.02)))*V['fade, steady']
V['fade + own P/E']=geo(V['fade, steady'],V['own P/E x usual profit']); V['dividend + own P/E']=geo(V['dividend 6%'],V['own P/E x usual profit'])
V['own P/E + own P/B']=geo(V['own P/E x usual profit'],V['own P/B'])
for k in V: A[k]=V[k].where((V[k]>.03)&(V[k]<30)&(A.ep>0))
G={'Fertilizer':['FERTILIZER'],'Banks':['COMMERCIAL BANKS'],'Oil and gas producers':['OIL & GAS EXPLORATION COMPANIES'],'Power':['POWER GENERATION & DISTRIBUTION'],'Fuel and gas sellers':['OIL & GAS MARKETING COMPANIES'],'Cement':['CEMENT'],
 'Cars':['AUTOMOBILE ASSEMBLER','AUTOMOBILE PARTS & ACCESSORIES'],'Food':['FOOD & PERSONAL CARE PRODUCTS'],'Pharma':['PHARMACEUTICALS'],'Textile':['TEXTILE COMPOSITE','TEXTILE SPINNING','TEXTILE WEAVING','SYNTHETIC & RAYON'],'Technology':['TECHNOLOGY & COMMUNICATION'],
 'Chemicals':['CHEMICAL'],'Refineries':['REFINERY'],'Investment and insurance':['INV. BANKS / INV. COS. / SECURITIES COS.','INSURANCE'],
 'Factories (steel, glass, paper, cables)':['ENGINEERING','GLASS & CERAMICS','PAPER, BOARD & PACKAGING','CABLE & ELECTRICAL GOODS','LEATHER & TANNERIES']}
def sp(z,k): z=z[[k,'r12']].dropna(); return z[k].rank().corr(z.r12.rank()) if len(z)>=60 else np.nan
if __name__=='__main__':
    tot={}
    for nm,ss in list(G.items())+[('All other sectors together',None)]:
        x=A[A.sector.isin(ss)] if ss else A[~A.sector.isin(sum(G.values(),[]))]; base=x.dropna(subset=['r12'])
        print(f"\n{nm}: {x.sym.nunique()} companies, any month: made money {(base.r12>0).mean():.0%}"); print(f"{'':26s}cases | price/value | steady | link 12-18, 19-26 | cheap made money: 12-18, 19-26 | dear: 12-18, 19-26 | cheap companies | pass")
        for k in V:
            z=x.dropna(subset=[k]); s=(z[k]*z.px).groupby(z.sym).transform(lambda t:(t/t.shift(3)-1).abs()).median(); o=[]; ok=True; H=(z[z.m<'2019'],z[z.m>='2019'])
            for h in H:
                c=h[(h[k]>1/.85)&h.r12.notna()]; d=h[(h[k]<1/1.15)&h.r12.notna()]; l=sp(h,k); o.append((l,c,d)); ok&=bool(l>.05 and len(c)>=20 and len(d)>=20 and (c.r12>0).mean()>(d.r12>0).mean())
            f=lambda t:f"{(t.r12>0).mean():4.0%} ({len(t):3d})" if len(t)>=10 else f" few ({len(t):2d})"; n=pd.concat([o[0][1],o[1][1]]).sym.nunique(); ok&=n>=3; tot.setdefault(k,[]).append(ok)
            print(f"{k:26s}{len(z):5d} | {1/z[k].median() if len(z) else np.nan:5.2f} | {s:4.0%} | {o[0][0]:+.2f} {o[1][0]:+.2f} | {f(o[0][1])} {f(o[1][1])} | {f(o[0][2])} {f(o[1][2])} | {n:2d} | {'PASS' if ok else ''}")
    print('\nsectors passed, out of',len(G)+1,':',{k:sum(v) for k,v in tot.items()})

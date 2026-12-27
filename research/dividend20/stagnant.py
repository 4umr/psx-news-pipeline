"""Never-skipped payers in the lost years (24 May 2017 -> 30 June 2023): dividends alone after tax against T-bills after tax, and today's yield."""
import sys; sys.path.insert(0,'research/dividend20'); from total_return import *
from pipeline.pf.data import index_series,POLICY; from datetime import datetime
a,b=pd.Timestamp('2017-05-24'),pd.Timestamp('2023-06-30'); yrs=(b-a).days/365.25
k=index_series(datetime(2026,12,27)); k.index=pd.to_datetime(k.index); print('KSE',round(k[:b].iloc[-1]/k[:a].iloc[-1]-1,3))
dd=pd.date_range(a,b); P=pd.Series({pd.Timestamp(d):v for d,v in POLICY}).sort_index().reindex(dd.union([pd.Timestamp(d) for d,_ in POLICY])).ffill().reindex(dd)
print('safe rate avg gross',round(P.mean(),2),'net 15%',round(P.mean()*.85,2)); SAFE=P.mean()*.85/100; NOW=.12899*.85
rows=[]
for s in R:
    if s=='SINDM': continue
    try:
        d=calc(s); x=h[h.sym==s].set_index('date').c; x=x[x>0]; p0=x[:a].iloc[-1]; p1=x[:b].iloc[-1]; f=FACE.get(s,10)
        def sh(t): # one share today-basis factor: price then in today's shares
            g=1.
            for q,bb in bon(s):
                if q>=t: g*=1+bb
            for z,(dt,m) in {'NATF':('2026-12-14',5),'UBL':('2025-06-23',2),'SYS':('2025-06-02',5),'LCI':('2025-07-21',5),'MTL':('2026-06-22',2),'SRVI':('2026-08-24',10),'SPEL':('2021-11-22',2)}.items():
                if s==z and t<pd.Timestamp(dt): g*=m
            return g
        q0=p0/sh(a); q1=p1/sh(b); cy=fye(s)=='CY'; A_=dict(zip(d['Y'],d['dps'])); ys=[2017,2018,2019,2020,2021,2022] if cy else [2018,2019,2020,2021,2022,2023]
        v=[A_[y] for y in ys]; T=d['tax']; y0=sum(v)*(1-T)/q0/6; n=nav(s,T,a); tr=n[:b].iloc[-1]/n.iloc[0]
        ann=[(1-T)*q/q0 for q in v]; rows.append((s,d['tier'],y0,min(ann),q1/q0-1,tr**(1/yrs)-1,d['ny'],min(v)/max(A_[ys[0]-1] if ys[0]-1 in A_ else v[0],1e-9)-1,d['px'],d['ttm']*(1-T)/NOW,(nav(s).iloc[-1]/nav(s).iloc[0])**.1-1,d['ttm'],d['te'] if 'te' in d else np.nan,ann))
    except Exception as e: print(s,repr(e)[:80])
rows.sort(key=lambda z:-z[2])
for z in rows: print(f"{z[0]:6} {z[1]} divs only {z[2]:5.1%}/yr of cost, worst yr {z[3]:5.1%}, price {z[4]:+.0%}, total {z[5]:+.1%}/yr | worst DPS vs before {z[7]:+.0%} | now net {z[6]:.1%}, price {z[8]}, price to beat safe {z[9]:.0f} | 10y {z[10]:.0%}", [f'{q:.0%}' for q in z[13]])
print('SAFE then',round(SAFE,4),'NOW',round(NOW,4))

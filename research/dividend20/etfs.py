"""Every PSX ETF from its first trading day against the dividend plan, the KSE-100, T-bills and inflation, whole life and phase by phase.
Dividends after tax (15%; 25% for the treasury ETF) and reinvested. Plan 'rules' = the four checks run every quarter end over all liquid shares (15% cap, 0.4% a trade), day by day.
Plan 'five' = the five shares chosen in December 2026 in today's mix (26 shares / 10 T-bills / 4 gold): chosen with hindsight."""
import sys,json,pickle,logging,warnings; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']
import pandas as pd,numpy as np
from concurrent.futures import ThreadPoolExecutor
from pipeline.sources import khi
D='/tmp/claude-0/s/835112288022/scratchpad/div/'; E=pd.Timestamp('2026-12-24')
ETF=('UBLPETF','NITGETF','MZNPETF','NBPGETF','JSMFETF','ACIETF','HBLTETF','JSGBETF','MIIETF','JSKSE100ETF')
def load(s):
    r=[]
    for _ in range(3):
        try: r=khi.prices(s,'2019-06-01','2026-12-27')
        except Exception: r=[]
        if len(r)>5: break
    a=pd.DataFrame(r); a['date']=pd.to_datetime(a.date); return s,a.drop_duplicates('date').set_index('date').sort_index()
def nav(s,a,tax=None):
    """Daily change with the dividend = last close less the exchange's adjusted reference price. Three repairs, each checked by eye on 27 Dec 2026:
    the same reference on two days = one dividend (the second day is the ex-date); a one-day price 35%+ off that is reversed next day = typing error; units merged 10 into 1 (HBL)."""
    tax=(.25 if s=='HBLTETF' else .15) if tax is None else tax
    c=a.c.copy(); bad=[d for k,d in enumerate(a.index[1:-1],1) if abs(c.iloc[k]/c.iloc[k-1]-1)>.35 and abs(c.iloc[k+1]/c.iloc[k-1]-1)<.1]; a=a.drop(bad)
    rows=list(zip(a.index,a.c,a.ref)); out=[rows[0][1]/rows[0][2]]; ev=[]; pend=None
    for k in range(1,len(rows)):
        d,c,ref=rows[k]; prev=rows[k-1][1]; g=1-ref/prev; x=0.
        if abs(g)<.008 or bad and rows[k-1][0]<bad[0]<d: out.append(c/prev); continue
        if g<-5: ev.append((str(d.date()),'units merged')); out.append(c/ref); continue
        if g<0: out.append(c/prev); continue
        if any(abs(rows[j][2]-ref)<1e-9 and abs(rows[j-1][1]/ref-1)>.005 for j in range(k+1,min(k+3,len(rows)))):   # not when the price simply closed at the reference
            pend=prev-ref; out.append(c/prev); continue
        x=pend if pend else prev-ref; pend=None; ev.append((str(d.date()),round(x,2))); out.append((c+x*(1-tax))/prev)
    return pd.Series(out,index=a.index).cumprod(),ev
def rules(P,cap=.15):
    X=P.X; H={}; cash=1.; down={}; path={}; tr=0; hold={}
    for i,d in enumerate(P.ds):
        g=P.G[d]
        for s in list(H):
            if s in g.index:
                z=g.loc[s]; down[s]=down.get(s,0)+1 if z.q<z.qly else 0
                if z.dps==0 or z.ttm<0 or down[s]>=2: cash+=H.pop(s)*.996; down.pop(s,None); tr+=1
        v=cash+sum(H.values()); f=g[g.ok].sort_values('net',ascending=False)
        for s in f.index:
            if s in H or P.N.get(s) is None or cash<v*.02: continue
            w=min(cap*v,cash); H[s]=w*.996; cash-=w; down[s]=0; tr+=1
        e=P.ds[i+1] if i+1<len(P.ds) else E; days=pd.date_range(d,e); hold[d]=dict(H); parts=pd.Series(cash,index=days)*(P.TB.reindex(days)/P.TB[d])
        for s in list(H):
            n=P.N[s].reindex(days).ffill(); n=n/n.iloc[0] if n.iloc[0]==n.iloc[0] and n.iloc[0] else pd.Series(1.,index=days); parts=parts+H[s]*n.fillna(1.); H[s]*=n.iloc[-1]
        cash*=P.TB[e]/P.TB[d]; path.update(parts.to_dict())
    return pd.Series(path).sort_index(),hold
PUB=dict(UBLPETF=(2,87,227),NITGETF=(None,63,196),NBPGETF=(None,61,180),JSMFETF=(None,4,164),ACIETF=(None,13,73))   # funds' own returns to 23 Dec 2026, %
PH=(('Recovery after COVID','2020-03-31','2021-06-14'),('Slide and dollar crisis','2021-06-14','2023-01-17'),('Bull run','2023-01-17','2026-01-23'),('2026 fall','2026-01-23','2026-12-24'))
def main():
    import plan_as_run as P
    with ThreadPoolExecutor(3) as ex: raw=dict(ex.map(load,ETF))
    out,TR,PR=pickle.load(open(D+'long/val.pkl','rb')); i=TR['POL'].index
    g_,u=(pd.read_pickle(D+'long/'+x) for x in('GC.pkl','PK.pkl')); u[u.index>='2026-12-19']=276.11; gold=g_.reindex(i).ffill()*u.reindex(i).ffill()
    K=P.K.reindex(i).ffill(); TB=P.TB.reindex(i).ffill(); C=P.C.reindex(i).ffill(); R,hold=rules(P); R=R.reindex(i).ffill()
    W=dict(POL=6,BAFL=6,HUBC=6,APL=5,OLPL=3)
    def five(a,b): return (sum(w*TR[s][b]/TR[s][a] for s,w in W.items())+10*TB[b]/TB[a]+4*gold[b]/gold[a])/40
    def only(a,b): return sum(w*TR[s][b]/TR[s][a] for s,w in W.items())/26
    N={}; 
    for s,a in raw.items():
        N[s],ev=nav(s,a); print(s,a.index[0].date(),'traded value Rs m a day',round(float((a.c*a.v).tail(60).mean()/1e6),1),'dividends',ev)
        m,_=nav(s,a,0.); z=pd.Timestamp('2026-12-23'); q=[f"{m.asof(z)/m.asof(z-pd.DateOffset(years=y))-1:+.0%}" if a.index[0]<=z-pd.DateOffset(years=y) else None for y in (1,2,3)]; print('     before tax 1/2/3 years',q,'published',PUB.get(s))
    full={s:n.reindex(i).ffill() for s,n in N.items()}
    print('\nWHOLE LIFE (a year)'); 
    for s,n in N.items():
        a,b=n.index[0],E; y=(b-a).days/365.25; f=lambda x: x**(1/y)-1 if y>1 else x-1; e=n.iloc[-1]/1.; dd=(n/n.cummax()-1).min(); r=R[a:b]; k=K[a:b]
        print(f"{s:12s} {a.date()} {y:4.1f}y ETF {e-1:+.0%} {f(e):.1%} | rules {f(R[b]/R[a]):.1%} | five {f(five(a,b)):.1%} shares {f(only(a,b)):.1%} | KSE {f(K[b]/K[a]):.1%} | TB {f(TB[b]/TB[a]):.1%} CPI {f(C[b]/C[a]):.1%} | worst fall ETF {dd:.0%} rules {(r/r.cummax()-1).min():.0%} KSE {(k/k.cummax()-1).min():.0%}")
    print('\nPHASES')
    for nm,a,b in PH:
        a,b=pd.Timestamp(a),pd.Timestamp(b); print(f"{nm:25s}",{s:f"{full[s][b]/full[s][a]-1:+.0%}" for s in ETF if N[s].index[0]<=a+pd.Timedelta(days=3)},f"| rules {R[b]/R[a]-1:+.0%} five {five(a,b)-1:+.0%} shares {only(a,b)-1:+.0%} KSE {K[b]/K[a]-1:+.0%} TB {TB[b]/TB[a]-1:+.0%} gold {gold[b]/gold[a]-1:+.0%} CPI {C[b]/C[a]-1:+.0%}")
    print('\nYEARS')
    for y in range(2020,2027):
        a=max(pd.Timestamp(f'{y-1}-12-31'),pd.Timestamp('2020-03-31')); b=min(pd.Timestamp(f'{y}-12-31'),E)
        print(y,{s[:-3]:f"{full[s][b]/full[s][a]-1:+.0%}" for s in ETF if N[s].index[0]<=a},f"| rules {R[b]/R[a]-1:+.0%} five {five(a,b)-1:+.0%} KSE {K[b]/K[a]-1:+.0%} TB {TB[b]/TB[a]-1:+.0%} CPI {C[b]/C[a]-1:+.0%}")
    print('\nRULES vs KSE before ETFs existed')
    for nm,a,b in (('2012-17 bull','2012-03-31','2017-05-24'),('2017-19 bust','2017-05-24','2019-08-16'),('2019 rebound','2019-08-16','2020-01-13'),('COVID crash','2020-01-13','2020-03-25'),('all 2012-26','2012-03-31','2026-12-24')):
        a,b=pd.Timestamp(a),pd.Timestamp(b); y=(b-a).days/365.25; print(f"{nm:14s} rules {R[b]/R[a]-1:+.0%} KSE {K[b]/K[a]-1:+.0%} five {five(a,b)-1:+.0%} TB {TB[b]/TB[a]-1:+.0%} CPI {C[b]/C[a]-1:+.0%} | a year {(R[b]/R[a])**(1/y)-1:.1%} {(K[b]/K[a])**(1/y)-1:.1%}")
    print('\nHELD 3 YEARS, every month since April 2020 (beat inflation, beat T-bills, worst, middle)')
    mix=lambda x,y: (x.pct_change().fillna(0)*.5+y.pct_change().fillna(0)*.5+1).cumprod()
    J={'rules':R,'KSE-100':K,'UBLPETF':full['UBLPETF'],'NITGETF':full['NITGETF'],'half rules half NIT ETF':mix(R,full['NITGETF'])}
    for nm,x in J.items():
        w=[(x[a+pd.DateOffset(years=3)]/x[a],C[a+pd.DateOffset(years=3)]/C[a],TB[a+pd.DateOffset(years=3)]/TB[a],R[a+pd.DateOffset(years=3)]/R[a]) for a in pd.date_range('2020-04-01','2023-12-01',freq='MS')]; w=np.array(w); z=x['2020-04-01':]
        print(f"{nm:24s} n {len(w)} beat CPI {(w[:,0]>w[:,1]).mean():.0%} T-bills {(w[:,0]>w[:,2]).mean():.0%} worst {w[:,0].min()-1:+.0%} middle {np.median(w[:,0])-1:+.0%} | rules ahead {(w[:,3]>w[:,0]).mean():.0%} | since Apr 2020 {(z.iloc[-1]/z.iloc[0])**(365.25/len(z))-1:.1%} a year, worst fall {(z/z.cummax()-1).min():.0%}")
    big={d:sum(h.values()) for d,h in hold.items()}; print('share of money in stocks under the rules, 2020-26:',round(float(np.mean([v/R[d] for d,v in big.items() if d>=pd.Timestamp('2020-03-31') and d in R.index])),2))
    print('names held by the rules',{str(d.date()):sorted(h) for d,h in list(hold.items())[-24::3]})
    pickle.dump((N,R,K,TB,C,gold),open(D+'etf_cmp.pkl','wb'))
if __name__=='__main__': main()

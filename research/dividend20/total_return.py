"""Ten-year total return of the 20: dividends after 15% tax reinvested on the ex-date. Dec 2016 -> 24 Dec 2026."""
import sys; sys.path.insert(0,'/tmp/claude-0/s/835112288022/scratchpad/div'); from calc import *
h=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); h=h[h.date>='2016-11-01'].sort_values(['sym','date']); X={d['s']:d for d in pickle.load(open(D+'out.pkl','rb'))}
A,B=pd.Timestamp('2016-12-23'),pd.Timestamp('2026-12-24'); out=[]
def nav(s,tax=.15,a=A):
    x=h[(h.sym==s)&(h.c>0)].reset_index(drop=True); x=x[x.date>=a].reset_index(drop=True); f=FACE.get(s,10)
    an=r[(r.sym==s)&(r['div'].fillna(0)>0)]; p=x.c.shift(1); q=x.ref/p; units=1.; cash=0.; px=[]
    for i in range(len(x)):
        if i and q[i]<.9985 and p[i]>0:
            drop=p[i]-x.ref[i]; t=x.date[i]
            # split / bonus factor: announced bonus in the 120 days before, or a clean split ratio
            b=1.
            for d0,bb in bon(s):
                if pd.Timedelta(0)<=t-d0<=pd.Timedelta(days=110) and (q[i]<1/(1+bb)*1.02): b=1/(1+bb)
            for k in (.1,.2,.5):
                if b==1. and abs(q[i]-k)<.012 and q[i]<.6: b=k
            dv=max(0,p[i]*b-x.ref[i]) if b<1 else drop
            if b==1. and q[i]<.6: dv=0; b=q[i]
            units/=b; net=dv*(1-tax); units*=1+net/x.ref[i]
        px.append(units*x.c[i])
    S_=pd.Series(px,index=x.date); S_.iloc[-1]*=PX[s][0]/x.c.iloc[-1]; return S_
if __name__=='__main__':
    from pipeline.pf.data import index_series; from datetime import datetime
    k=index_series(datetime(2026,12,27)); k.index=pd.to_datetime(k.index); I=k[:B].iloc[-1]/k[:A].iloc[-1]; I5=k[:B].iloc[-1]/k[:'2021-12-24'].iloc[-1]
    cpi=400.52*1.097/150.75; print(f'KSE-100 {I:.2f}x {I**.1-1:.1%}  5y {I5:.2f}x | inflation {cpi:.2f}x {cpi**.1-1:.1%} 5y {400.52*1.097/219.08:.2f}x')
    for s,d in X.items():
        n=nav(s); g=nav(s,0.); m=n.iloc[-1]/n.iloc[0]; n5=n[n.index<='2021-12-24']; m5=n.iloc[-1]/n5.iloc[-1]; e0=d['eps'][0]; e1=d['te']; w=(n/n.cummax()-1).min()
        half=n[n.index<='2021-12-24'].iloc[-1]/n.iloc[0]
        # price only in today's shares: from units without dividends
        p0=h[(h.sym==s)&(h.date>=A)].c.iloc[0]; out.append((s,m,m**.1-1,m5,half,w,d['ny'],d['c9'],e0,e1))
        print(f"{s:6} 10y {m:5.1f}x {m**.1-1:5.1%} (gross {(g.iloc[-1]/g.iloc[0])**.1-1:.1%}) | first5 {half:4.1f}x last5 {m5:4.1f}x | worst fall {w:.0%} | net yield {d['ny']:.1%} | EPS growth {(e1/e0)**.1-1 if e0==e0 and e0>0 else float('nan'):.1%} | P/E now {d['px']/e1:.1f} | 20 lac -> {20*m:.0f} lac",flush=True)
    pickle.dump(out,open(D+'tr.pkl','wb'))

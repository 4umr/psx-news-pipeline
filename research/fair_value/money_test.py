"""Would the stored fair value model have made money for a real buyer? Questions fixed before looking:
1 portfolio: every share at or below 85% of value, equal weights, sold above 100% of value; next-day prices, 0.5% cost each way, dividends in, against the KSE-100 (total return)
2 does it beat simple rules (lowest P/E, P/B, highest yield: same number of shares, same sectors) and random picks?   3 do expensive shares do worse?
4 does the price come to the value, or the value to the price?   5 every year on its own.   Shares trading Rs 5m+ a day only."""
import sys; sys.path[:0]=['.','research/fair_value']
import numpy as np,pandas as pd,pickle,one_model as O
from pipeline import rightprice as R
M=O.M; A=O.A.copy(); P,D0=O.P,O.D0; A['v']=((P+D0)/2).where(A.sector!='FERTILIZER',O.D); A['v']=A.v.where((A.ep>0)&(P>0)&A.v.between(.03,30)); A['c']=1/A.v
sec={s:g for g,l in M.G.items() for s in l}; A['g']=A.sector.map(sec).fillna('Other'); gr={k:v['grade'] for k,v in R.MODEL['sectors'].items()}; A['ab']=A.g.map(gr).isin(['A','B']); A['date']=pd.to_datetime(A.date)
h=pickle.load(open('data/kse_cache.pkl','rb'))['h'][['date','sym','tri','adj_c']]; h['date']=pd.to_datetime(h.date); T=h.pivot_table(index='date',columns='sym',values='tri').ffill(limit=30)
C=h.pivot_table(index='date',columns='sym',values='adj_c').ffill(limit=30)
K=pd.read_pickle('data/kse_ohlc.pkl').c; K.index=pd.to_datetime(K.index); K=K[K.index!='2024-01-07'].reindex(T.index).ffill()
ms=[m for m in sorted(A.m.unique()) if m>='2012-01']; end=A[A.m.isin(ms)].groupby('m').date.max(); nxt=[T.index[min(T.index.searchsorted(d,side='right'),len(T)-1)] for d in end]; nxt.append(T.index[-1])
W={m:t.set_index('sym') for m,t in A[A.adtv>=5e6].groupby('m')}; ret=[(T.loc[nxt[i+1]]/T.loc[nxt[i]]-1) for i in range(len(ms))]; kr=np.array([K[nxt[i+1]]/K[nxt[i]]-1 for i in range(len(ms))])
def run(pick,cost=.005):
    w=pd.Series(dtype=float); out=[]; n=[]; to=0
    for i,m in enumerate(ms):
        s=pick(W[m],list(w.index),i); s=[x for x in s if x in ret[i].index and ret[i][x]==ret[i][x]]; new=pd.Series(1/len(s),s) if s else pd.Series(dtype=float)
        t=new.sub(w,fill_value=0).abs().sum(); to+=t; r=(new*ret[i][new.index]).sum() if len(new) else 0.; out.append((1+r)*(1-cost*t)-1); n.append(len(s)); w=new*(1+ret[i][new.index])/(1+r) if len(new) else new
    run.n,run.to=n,to/2/len(ms)*12; return np.array(out)
def model(t,held,i): t=t[t.ab]; keep=[s for s in held if s in t.index and t.c[s]<=1]; return list(dict.fromkeys(keep+list(t.index[t.c<=.85])))
r0=run(model); N=run.n
def rule(k,asc): return lambda t,h,i:list(t[t.ab&(t.ep>0)].sort_values(k,ascending=asc).index[:N[i]])
A['pe']=1/A.ep
S={'Our model: buy at 85%, sell at 100%':r0}
info={'Our model: buy at 85%, sell at 100%':(np.mean(N),run.to)}
for nm,f in {'Lowest P/E':rule('ep',False),'Lowest P/B':rule('bp',False),'Highest dividend yield':rule('y',False),'Every share in the same sectors':lambda t,h,i:list(t.index[t.ab]),
             'Expensive shares (above 150% of value)':lambda t,h,i:list(t.index[t.ab&(t.c>1.5)]),'Sectors our model refuses: 85% or less':lambda t,h,i:list(t.index[~t.ab&(t.c<=.85)])}.items(): S[nm]=run(f); info[nm]=(np.mean(run.n),run.to)
S['KSE-100']=kr
def st(r):
    q=np.cumprod(1+r); y=len(r)/12; return q[-1]**(1/y)-1,(q/np.maximum.accumulate(np.r_[1,q])[1:]-1).min(),q[-1]
if __name__=='__main__':
    print(f"{ms[0]} to {nxt[-1]:%d %b %Y}, months {len(ms)}")
    for k,r in S.items():
        a,d,x=st(r); e=[st(r[[m<'2019' for m in ms]])[0],st(r[[m>='2019' for m in ms]])[0]]; print(f"{k:42} {a:6.1%} a year | 2012-18 {e[0]:6.1%} 2019-26 {e[1]:6.1%} | worst fall {d:5.0%} | Rs 1 lakh -> {x:5.1f} lakh | shares {info.get(k,(0,0))[0]:.0f} turnover {info.get(k,(0,0))[1]:.0%}")
    Y=pd.DataFrame({k:pd.Series(1+r,[str(nxt[i+1])[:4] for i in range(len(ms))]).groupby(level=0).prod()-1 for k,r in S.items()}); Y.columns=['model','P/E','P/B','yield','all','dear','refused','KSE']; Y['n']=pd.Series(N,[m[:4] for m in ms]).groupby(level=0).mean()
    print((Y*100).round(0).assign(n=Y.n.round(0)).to_string()); print('years model beat KSE',int((Y.model>Y.KSE).sum()),'P/E',int((Y['P/E']>Y.KSE).sum()),'all shares',int((Y['all']>Y.KSE).sum()),'model beat all',int((Y.model>Y['all']).sum()),'of',len(Y))
    rg=np.random.default_rng(1); x=np.log1p(r0)
    for nm in ('KSE-100','Every share in the same sectors','Lowest P/E','Highest dividend yield','Expensive shares (above 150% of value)'):
        d=x-np.log1p(S[nm]); b=[]; L=len(d)
        for _ in range(4000): ix=(rg.integers(0,L,L//12+1)[:,None]+np.arange(12)).ravel()[:L]%L; b.append(d[ix].mean()*12)
        print(f"ahead of {nm}: {np.exp(d.mean()*12)-1:+.1%} a year, 90% range {np.exp(np.quantile(b,.05))-1:+.1%} to {np.exp(np.quantile(b,.95))-1:+.1%}, chance it is above zero {np.mean(np.array(b)>0):.0%}")
    rr=[]
    for q in range(150): rs=np.random.default_rng(q); rr.append(st(run(lambda t,h,i:list(rs.permutation(t.index[t.ab&(t.ep>0)])[:N[i]]),0))[0])
    print(f"random picks, no cost: middle {np.median(rr):.1%}, best of 150 {max(rr):.1%}; model without cost {st(run(model,0))[0]:.1%}")
    # 4 convergence, first month of each year per share
    E=[]; L=A[A.ab&A.v.notna()&(A.adtv>=5e6)&(A.m>='2012-01')].sort_values('date').copy(); L['Y']=L.m.str[:4]
    for t in L.drop_duplicates(['sym','Y']).itertuples():
        if t.sym not in C: continue
        j=C.index.searchsorted(t.date,side='right'); p=C[t.sym].values[j:]; 
        if not len(p) or p[0]!=p[0]: continue
        for n,k in ((1,248),(2,496),(3,744)):
            if len(p)>k: E.append((t.c,n,(p[:k]/p[0]*t.c>=1).any() if t.c<1 else (p[:k]/p[0]*t.c<=1).any(),p[k]/p[0]-1))
    E=pd.DataFrame(E,columns=['c','n','hit','ch'])
    for a,b in ((0,.7),(.7,.85),(.85,1),(1.001,1.5),(1.5,3),(3,99)): print(f"price {a}-{b} of value:",' | '.join(f"{n}y touched value {t.hit.mean():.0%}, price change {t.ch.median():+.0%} (n {len(t)})" for n,t in E[(E.c>=a)&(E.c<b)].groupby('n')))

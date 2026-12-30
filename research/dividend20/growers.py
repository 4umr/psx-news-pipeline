"""A small part for fast growers beside the dividend rule. Point in time: KSE-100 members of that month, quarter-end checks, results known then.
Grower = profit up 15%+ a year over 3 years (per share, corrected for bonus shares and splits), latest quarter not below a year ago, return on equity 20%+,
price at most MAXPE times profit, Rs 10m+ traded a day. Up to 5 names, equal; kept until two weaker quarters or a loss. 0.4% a side, dividends after 15% tax."""
import sys,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']
import pandas as pd,numpy as np, review_points as RV; from plan_as_run import X,N,C,TB,K,dd,ds,G
F=pd.read_pickle('data/fair_panel.pkl')[['sym','m','bv','roe5','F','c','px','adtv','above200','sector']]; F['m']=F.m.astype(str); X['m']=X.date.dt.strftime('%Y-%m')
Z=X.merge(F.rename(columns={'c':'cf'}),on=['sym','m'],how='inner').sort_values(['sym','date']); Z['e']=Z.ttm*Z.px/Z.cf
A=X.merge(F[['sym','m','F','px','c']].rename(columns={'c':'cf'}),on=['sym','m'],how='left'); A['e']=A.ttm*A.px/A.cf; P=A.pivot_table(index='date',columns='sym',values='e')
def ago(r,q):
    i=ds.index(r.date)-q; return P[r.sym].iloc[i] if i>=0 and r.sym in P else np.nan
Z['e3']=[ago(r,12) for r in Z.itertuples()]; Z['e1']=[ago(r,4) for r in Z.itertuples()]
Z['g3']=np.where((Z.e3>0)&(Z.e>0),(Z.e/Z.e3)**(1/3)-1,np.nan); Z['pe']=Z.c/Z.ttm; Z['roe']=Z.ttm/Z.bv
def gate(z,g=.15,roe=.20,pe=10,trend=False):
    f=(z.g3>=g)&(z.roe>=roe)&(z.pe>0)&(z.pe<=pe)&(z.q>=z.qly)&(z.adtv>=1e7)&(z.age<=200); return f&(z.above200==1) if trend else f
Q={d:g.set_index('sym') for d,g in Z.groupby('date')}; T0=[d for d in ds if d>=pd.Timestamp('2015-03-01')]
def sleeve(n=5,yearly=False,skip=(),**k):
    H={};cash=1.;down={};out=[];new=0
    for i,d in enumerate(T0):
        g=Q.get(d); a=G[d]
        if i:
            p=T0[i-1]; cash*=TB[d]/TB[p]
            for s in H: x,y=N[s].get(p),N[s].get(d); H[s]*=y/x if x==x and y==y and x else 1.
        for s in list(H):
            if s in a.index:
                z=a.loc[s]; down[s]=down.get(s,0)+1 if z.q<z.qly else 0
                if z.ttm<0 or down[s]>=2: cash+=H.pop(s)*.996; down.pop(s)
        v=cash+sum(H.values()); 
        for s in list(H):
            if H[s]>2*v/n: cash+=(H[s]-v/n)*.996; H[s]=v/n
        if g is not None and (not yearly or i%4==0):
            f=g[gate(g,**k)].copy(); f['sc']=f.roe.rank(pct=True)+f.g3.clip(upper=.6).rank(pct=True)-f.pe.rank(pct=True)
            for s in f.sort_values('sc',ascending=False).index:
                if s in H or s in skip or N.get(s) is None or len(H)>=n: continue
                w=min(v/n,cash)
                if w<v*.03: continue
                H[s]=w*.996; cash-=w; down[s]=0; new+=1
        v=cash+sum(H.values()); out.append((d,v,1-cash/v,','.join(H)))
    e=dd[-1]; p=T0[-1]; v=cash*TB[e]/TB[p]+sum(x*(N[s].get(e)/N[s].get(p) if N[s].get(e)==N[s].get(e) else 1) for s,x in H.items()); out.append((e,v,0,','.join(H)))
    o=pd.DataFrame(out,columns='d v inv names'.split()).set_index('d'); o.attrs['new']=new; return o
ix=pd.DatetimeIndex(T0+[dd[-1]]); ann=lambda s,a=None,b=None:(lambda z:(z.iloc[-1]/z.iloc[0])**(365.25/(z.index[-1]-z.index[0]).days)-1)(s[(s.index>=(a or '2000'))&(s.index<=(b or '2030'))])
def line(nm,s,ex=''):
    s=s.reindex(ix).ffill(); w=[(s.iloc[i+20]/s.iloc[i],C[s.index[i+20]]/C[s.index[i]]) for i in range(len(s)-20)]; f=[a**.2-1 for a,_ in w]
    print(f"{nm:40s} {ann(s):6.1%} | 15-19 {ann(s,None,'2019-12-31'):6.1%} | 20-22 {ann(s,'2019-12-31','2022-12-31'):6.1%} | 23-26 {ann(s,'2022-12-31'):6.1%} | fall {(s/s.cummax()-1).min():.0%} | 5y worst {min(f):.1%} mid {np.median(f):.1%} best {max(f):.1%} | beat CPI {np.mean([a>b for a,b in w]):.0%} | 16%+ {np.mean([x>=.16 for x in f]):.0%} {ex}")
g=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/series.pkl') if __name__=='__main__' else None
if __name__=='__main__':
    TRs=g['TR'] if isinstance(g,dict) else g; gold=(TRs['GOLD'] if 'GOLD' in getattr(TRs,'columns',[]) else g['GOLD']).reindex(dd,method='ffill').reindex(ix).ffill()
    base=RV.run(cap=.15,trim=True).v.reindex(ix); line('income rule (dividend 9%+)',base); line('KSE-100',K[ix]); line('T-bills',TB[ix]); line('inflation',C[ix]); line('gold',gold)
    S={}
    for nm,k in (('growers, PE<=10',{}),('growers, PE<=8',dict(pe=8)),('growers, PE<=12',dict(pe=12)),('growers, PE<=15',dict(pe=15)),('growers PE10, above 200-day',dict(trend=True)),('growers PE10, ROE 15',dict(roe=.15)),('growers PE10, ROE 25',dict(roe=.25)),('growers PE10, growth 10',dict(g=.10)),('growers PE10, growth 25',dict(g=.25)),('growers PE10, picks once a year',dict(yearly=True)),('growers PE10, 8 names',dict(n=8)),('growers PE10, 3 names',dict(n=3)),('growers PE10 without MEBL, SYS, FFC',dict(skip=('MEBL','SYS','FFC')))):
        o=S[nm]=sleeve(**k); line(nm,o.v,f"new/yr {o.attrs['new']/11.75:.1f} inv {o.inv[:-1].mean():.0%}")
    def mix(w):
        R=pd.DataFrame({'i':base,'g':S['growers, PE<=10'].v,'t':TB[ix],'o':gold}).pct_change().fillna(0); v=1.;h=np.array(w,float);out=[]
        for j,(d,r) in enumerate(R.iterrows()):
            h=h*(1+r.values); 
            if j%4==0: h=h.sum()*np.array(w)
            out.append(h.sum())
        return pd.Series(out,index=ix)
    print()
    for w in ((.75,0,.15,.10),(.60,.15,.15,.10),(.50,.25,.15,.10),(.40,.35,.15,.10),(.55,.35,0,.10),(.60,.30,.05,.05)): line('mix income/growers/T-bill/gold '+'/'.join(f'{x*100:.0f}' for x in w),mix(w))
    for d in ('2016-12-30','2019-12-31','2022-12-30','2024-12-31','2026-09-30'):
        o=S['growers, PE<=10'].names; print(d,o[o.index<=d].iloc[-1])
    L=Z[Z.date==ds[-1]].set_index('sym'); f=L[gate(L)|gate(L,pe=15)]; print(f[['c','pe','roe','g3','net','sector']].sort_values('pe').round(3).to_string()); print(L.reindex(['MEBL','EFERT','SYS','MARI','FFC','UBL','POL','APL','BAFL','HUBC','LUCK'])[['c','pe','roe','g3','q','qly','net']].round(3).to_string())

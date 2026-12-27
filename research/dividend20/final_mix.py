"""History of the final mix by class: five shares, T-bills (after tax), gold. Weights are read from the command line, not stored here."""
import sys; W=dict(x.split('=') for x in sys.argv[1:]); W={k:float(v) for k,v in W.items()}
src=open('research/dividend20/scenarios.py').read(); a=src.index("    V={'FINAL 8.9%'"); src=src[:a].replace("S='POL BAFL HUBC MCB APL FFC OLPL DCR EFERT FABL HMB PAKT MTL'.split()","S=[k for k in W if k not in ('TB','GOLD')]")
src+='''
    G=G.copy(); G[D2>=pd.Timestamp('2026-12-20')]=3646.7*276.11; from all_phases import TB; TBx=TB.reindex(D2).ffill()
    Q=dict(Q); Q['TB']=TBx; Q['GOLD']=G; T=sum(W.values()); g=lambda a,b:sum(w*Q[s][b]/Q[s][a] for s,w in W.items())/T
    P_=[('2017-19 bust','2017-05-24','2019-08-16'),('2021-23 slide','2021-06-14','2023-01-17')]
    for n,a,b in P_: yv=(pd.Timestamp(b)-pd.Timestamp(a)).days/365.25; print(n,f'{g(a,b)**(1/yv)-1:+.1%} a year, total {g(a,b)-1:+.1%}, inflation {(C[b]/C[a])**(1/yv)-1:.1%}')
    for y in (4,5,10): a=D2[D2<=pd.Timestamp('2026-12-24')-pd.DateOffset(years=y)][-1]; print(y,'years to date',f'{g(a,pd.Timestamp("2026-12-24"))**(1/y)-1:.1%}')
    for y in (3,5):
        d=int(365.25*y); w=[(g(D2[i],D2[i+d]),C[D2[i+d]]/C[D2[i]],TBx[D2[i+d]]/TBx[D2[i]]) for i in range(0,len(D2)-d,21)]; v=np.array(w); print(y,'y windows',len(v),f'beat CPI {(v[:,0]>v[:,1]).mean():.0%} TB {(v[:,0]>v[:,2]).mean():.0%} lost {(v[:,0]<1).mean():.0%} worst {v[:,0].min():.2f} mid {np.median(v[:,0]):.2f}')
    print({y:f"{g(D2[D2<=f'{y-1}-12-31'][-1],D2[D2<=(f'{y}-12-31')][-1] if y<2026 else pd.Timestamp('2026-12-24'))-1:+.1%}" for y in range(2017,2027)})
    v=sum(w*Q[s]/Q[s].iloc[0] for s,w in W.items()); print('worst fall buy and hold',f'{(v/v.cummax()-1).min():.0%}')
'''
exec(compile(src,'final_mix','exec'))

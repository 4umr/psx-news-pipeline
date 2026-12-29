"""One rule for every share. P = profit method (book value + 10 years of usual profit above 16%, fading), D = dividend method
(growing at most 8% for 5 years, then 6%, at 16%). Half and half, or weighted by the company's own usual payout?"""
import sys; sys.path[:0]=['.','research/fair_value']
import numpy as np,pandas as pd,model as M
A=M.A; P,D=M.V['fade, steady'],M.V['dividend 6%']; D0=D.fillna(0); w=M.pay3.fillna(0).clip(0,1); d3=M.V['dividend, 3y average']
A['x12']=A.r12-A.groupby('m').r12.transform('median'); A['x36']=A.r36-A.groupby('m').r36.transform('median')
C={'half and half':(P+D0)/2,'payout weighted':w*D0+(1-w)*P,'payout weighted, 3y dividend':w*d3.fillna(0)+(1-w)*P,'payout, at most half':w.clip(upper=.5)*D0+(1-w.clip(upper=.5))*P,'profit only':P,'dividend only':D}
BAND=((0,.5),(.5,.7),(.7,.85),(.85,1),(1,1.5),(1.5,99)); ok=(A.ep>0)&(P>0)
def f(t): 
    t=t.dropna(subset=['r12']); return f"{(t.r12>0).mean():4.0%} {t.r12.median():+5.0%} {(t.x12>0).mean():4.0%} {(t.r12<-.2).mean():3.0%} ({len(t):4d},{t.sym.nunique():3d})"
if __name__=='__main__':
    print('each cell: made money in 12 months, middle return, beat the middle share of that month, lost 20%+ (cases, companies)')
    for k,v in C.items():
        z=A[ok&v.gt(.03)&v.lt(30)].copy(); z['v']=v; z['c']=1/z.v; s=(z.v*z.px).groupby(z.sym).transform(lambda t:(t/t.shift(3)-1).abs()); g=z.dropna(subset=['r12']); ic=g.groupby('m')[['v','r12']].apply(lambda t:t.v.rank().corr(t.r12.rank()) if len(t)>25 else np.nan).dropna()
        print(f"\n{k}: typical price/value {z.c.median():.2f}; value moved {s.median():.0%} a quarter, over 25% in {(s>.25).mean():.0%} of quarters; rank link inside each month {ic[ic.index<'2019'].mean():+.3f} (12-18) {ic[ic.index>='2019'].mean():+.3f} (19-26), positive in {(ic>0).mean():.0%} of months")
        for a,b in BAND: t=z[(z.c>=a)&(z.c<b)]; print(f"  price {a:.2f}-{b if b<9 else 'up':<4} 12-18 {f(t[t.m<'2019'])} | 19-26 {f(t[t.m>='2019'])}")

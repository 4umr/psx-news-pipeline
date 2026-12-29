"""Does a 10%+ yield still help when the company paid out more than it earned? Cheap shares (85% of value or less), same engine as money_test2.py."""
import sys; sys.path[:0]=['.','research/fair_value']
from money_test2 import *
if __name__=='__main__':
    L=A[A.ab&(A.c<=.85)&(A.y>=.10)&(A.adtv>=5e6)&(A.m>='2012-01')].dropna(subset=['r12'])
    for nm,cov in (('covered by profit',True),('paid more than it earned',False)):
        r=run2(lambda t:[x for x in ours(t) if t.y[x]>=.10 and (t.y[x]<=t.ep[x])==cov],dear); a,d,_=st(r); t=L[(L.y<=L.ep)==cov]
        print(f"{nm:26} {a:.1%} a year, fall {d:.0%}, shares {np.mean(run2.n):.1f} | made money in 12 months {(t.r12>0).mean():.0%} of {len(t)}, middle {t.r12.median():+.0%}, lost 20%+ {(t.r12<-.2).mean():.0%}, companies {t.sym.nunique()}")

"""Do SELL / AVOID calls work on the KSE-100? Forward return against the average member. python research/public_calls/sell.py"""
from base import *
m50 = ma(50); mid = np.nan_to_num(eg, nan=9)
ret = lambda k: np.vstack([P[k:] / P[:-k] - 1, np.full((k, nS), np.nan)])
past = lambda k: np.vstack([np.full((k, nS), np.nan), P[k:] / P[:-k] - 1])
dn = mem & (eg < 0); dn30 = mem & (eg < -.3); below = P < MA200; nodiv = ~cons
Q = {"profit down": dn, "profit down 30%+": dn30, "below own 200-day": mem & below, "profit down + below 200-day": dn & below, "profit down 30%+ + below 200-day": dn30 & below,
     "  same + no steady dividend": dn30 & below & nodiv, "  same + weak sector": dn30 & below & (sec < .33), "  same + within 5% under the 50-day (a bounce)": dn30 & below & (P > .95 * m50) & (P <= m50),
     "up 20%+ in 20 sessions, profit down": dn & (past(20) > .2), "up 20%+ in 20 sessions": mem & (past(20) > .2), "at 12.5x dividend, not raised": mem & cons & (y <= .08) & (y > 0) & ~b("raised"),
     "just broke its 200-day": mem & below & prevd(~below), "ALL members": mem}
for h in (10, 20, 60, 120):
    fr = np.vstack([T[1 + h:] / T[1:-h] - 1, np.full((h + 1, nS), np.nan)]); base = np.nanmean(np.where(mem, fr, np.nan), axis=1); medn = np.nanmedian(np.where(mem, fr, np.nan), axis=1)
    print(f"\nnext {h} sessions (weekly look, 2012-26 | 2016-21 | 2021-26): extra against the average member, share behind the middle member, share that fell")
    wk = np.arange(np.searchsorted(DA, "2012-01-01"), nD - h - 1, 5)
    for n, m in Q.items():
        o = []
        for a, z in (("2012", "2027"), (P10, P5), (P5, "2027")):
            I = [i for i in wk if a <= D[i] < z]; ex, be, fe, mo = [], [], [], []
            for i in I:
                v = fr[i][m[i]]; v = v[~np.isnan(v)]
                if len(v): ex.append(v.mean() - base[i]); be += list(v < medn[i]); fe += list(v < 0); mo.append(D[i][:7])
            q = pd.Series(ex).groupby(mo).mean(); q = q.iloc[:: max(1, h // 21)]; o.append(f"{np.mean(ex):+5.1%} t{q.mean()/q.std()*len(q)**.5:+4.1f} {np.mean(be):3.0%} {np.mean(fe):3.0%} n{len(be):5d}")
        print(f"  {n:48s}" + " | ".join(o))

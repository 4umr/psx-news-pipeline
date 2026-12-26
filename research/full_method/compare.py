"""Step 6: the live rule against the full method on one account (8 slots, max 3 a sector) and year by year."""
from core import *
src = open(Path(__file__).with_name("stress.py")).read(); exec(src[src.index("g = {"):src.index("part = sys.argv")])
sect = Mx["sector"].reindex(S).values; ol = BASE[I, J]; fl = np.full(len(I), .15); ten = np.full(len(I), .10)
rank = np.nan_to_num(y[I, J])
def acct(mask, tg, stop, a="2012-01-01", z="2026-12-15", slots=8, cap=3):
    ex_ = {}; [ex_.setdefault(I[n], []).append(n) for n in np.where(mask)[0]]
    a, z = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right") - 1; cash, pos, nav, tr = 1., {}, [], []
    for i in range(a, z):
        for j in [j for j, p in pos.items() if p["out"]]:
            if O[i, j] > 0: p = pos.pop(j); v = p["v"] * (O[i, j] * F[i, j] / P[i-1, j]) * .995; cash += v; tr.append((D[p["i"]], S[j], v / p["c"] - 1))
        eq = cash + sum(p["v"] for p in pos.values()); new = set()
        for n in sorted(ex_.get(i - 1, []), key=lambda n: -rank[n]):
            j = J[n]
            if j in pos or len(pos) >= slots or sum(sect[q] == sect[j] for q in pos) >= cap or cash < eq / slots * .5: continue
            v = min(eq / slots, cash); cash -= v; pos[j] = dict(c=v, v=v * .995 * C[i, j] / O[i, j], e=O[i, j] * F[i, j], t=tg[n], i=i, out=False); new.add(j)
        cash *= 1 + rf_d[i]
        for j, p in pos.items():
            if j not in new and T[i-1, j] > 0: p["v"] *= T[i, j] / T[i-1, j]
            r = P[i, j] / p["e"] - 1; p["out"] = p["out"] or r >= p["t"] or r <= -stop or i - p["i"] + 1 >= 120
        nav.append(cash + sum(p["v"] for p in pos.values()))
    return pd.Series(nav, index=D[a:z]), pd.DataFrame(tr, columns=["d", "s", "r"])
Y = lambda s, v: (lambda q: q.iloc[-1] / q.iloc[0])(s[s.index.str[:4] == v]); c_ = lambda s: (s.iloc[-1] / s.iloc[0]) ** (248 / len(s)) - 1; dd = lambda s: (s / s.cummax() - 1).min(); Ls = {}
V = {"LIVE rule +15/-15": (ol, fl, .15), "LIVE picks, near target, -15": (ol, near, .15), "LIVE picks, near target, -20": (ol, near, .20), "LIVE + chart 5+, near, -15": (ol & (g["T"] >= 5), near, .15), "LIVE + chart 5+, +15/-15": (ol & (g["T"] >= 5), fl, .15),
     "FULL method, near, -20": (Q, near, .20), "FULL method, near, -15": (Q, near, .15), "FULL method, +10, -15": (Q, ten, .15), "FULL method, +15/-15": (Q, fl, .15), "FULL + yield 8%+, near, -15": (Q & (y[I, J] >= .08), near, .15), "FULL + yield 8%+, near, -20": (Q & (y[I, J] >= .08), near, .20), "FULL + yield 8%+, +15/-15": (Q & (y[I, J] >= .08), fl, .15), "FULL or LIVE, near, -15": (Q | ol, near, .15), "LIVE and FULL, near, -15": (Q & ol, near, .15)}
for n, (m, t_, s_) in V.items():
    nv, tr = acct(np.asarray(m), t_, s_); a, b2 = nv[:"2019-12-31"], nv["2020":]; w = tr.r > 0; q = tr[tr.d >= "2026"]; q2 = tr[tr.d.str[:4] == "2022"]
    print(f"{n:32s} {c_(nv):+5.1%}/yr fall {dd(nv):4.0%} | 12-19 {c_(a):+5.1%} {dd(a):4.0%} | 20-26 {c_(b2):+5.1%} {dd(b2):4.0%} | calls {len(tr):3d} won {w.mean():.0%} (12-19 {(tr.r[tr.d<'2020']>0).mean():.0%}, 20-26 {(tr.r[tr.d>='2020']>0).mean():.0%}) avg {tr.r.mean():+.1%} | 2022 {len(q2)} {(q2.r>0).mean():.0%} {q2.r.mean():+.1%} acct {Y(nv,'2022')-1:+.0%} | 2026 {len(q)} {(q.r>0).mean():.0%} {q.r.mean():+.1%} acct {Y(nv,'2026')-1:+.0%}")

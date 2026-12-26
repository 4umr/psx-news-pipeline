"""How to hand the call out: two targets, a highest buying price, sector limit, account windows. python research/public_calls/design.py"""
from base import *
A0 = calls(BASE); A0 = A0[A0.why != "open"]; u = A0[A0.d >= P10]
def path(t, plan, hold=120, stop=.15, cap=None, bump=0., side=.005):
    """plan: list of (share, target). After the first target is hit: rest keeps the same stop, or 'be' = stop at the entry."""
    out = []
    parts, be = plan
    for i, j in zip(t.i, t.j):
        op = O[i + 1, j] * F[i + 1, j]
        if cap and op > P[i, j] * (1 + cap): continue
        pe = op * (1 + bump); left = 1.0; got = 0.0; sl = -stop; todo = list(parts); e = i + 1; k = e; hit = 0
        while left > 1e-9 and k < nD - 1:
            r = P[k, j] / pe - 1
            q = min(k + 1, nD - 1); px = (O[q, j] * F[q, j] if O[q, j] > 0 else P[q, j]) / pe; dv = (T[q, j] / T[e, j]) / (P[q, j] / P[e, j])
            if r <= sl or k - e + 1 >= hold: got += left * px * dv; left = 0; break
            while todo and r >= todo[0][1]:
                s, _ = todo.pop(0); s = min(s, left); got += s * px * dv; left -= s; hit += 1
                if be: sl = max(sl, 0.0)
            k += 1
        if left > 1e-9: got += left * (P[-1, j] / pe) * (T[-1, j] / T[e, j]) / (P[-1, j] / P[e, j])
        out.append((t.d.values[len(out)] if not cap else D[i], got * (1 - side) / (1 + side) - 1, hit, k - e))
    q = pd.DataFrame(out, columns=["d", "r", "hit", "k"]); a, b = q[q.d < P5].r, q[q.d >= P5].r
    return f"n {len(q):3d} won {(q.r>0).mean():3.0%} (16-21 {(a>0).mean():3.0%}, 21-26 {(b>0).mean():3.0%}) avg {q.r.mean():+5.1%} ({a.mean():+5.1%}, {b.mean():+5.1%}) first target hit {(q.hit>0).mean():3.0%} days {q.k.median():3.0f} worst tenth {q.r.quantile(.1):+.0%}"
print("SELLING IN PARTS (last 10 years)")
for n, pl, h, sl in (("all at +15%", ([(1, .15)], 0), 120, .15), ("half +10%, half +15%", ([(.5, .10), (.5, .15)], 0), 120, .15), ("half +10%, half +20%", ([(.5, .10), (.5, .20)], 0), 120, .15), ("half +10%, rest +20%, stop to entry", ([(.5, .10), (.5, .20)], 1), 120, .15),
                     ("half +15%, half +25%", ([(.5, .15), (.5, .25)], 0), 120, .15), ("half +15%, half +30%", ([(.5, .15), (.5, .30)], 0), 120, .15), ("half +15%, rest +25%, stop to entry", ([(.5, .15), (.5, .25)], 1), 120, .15), ("all at +10%", ([(1, .10)], 0), 120, .15), ("all +8%, 40 sessions", ([(1, .08)], 0), 40, .15), ("all at +20%", ([(1, .20)], 0), 120, .15), ("all +15%, stop 12%", ([(1, .15)], 0), 120, .12), ("all +15%, stop 20%", ([(1, .15)], 0), 120, .20)): print(f"  {n:38s}", path(u, pl, h, sl))
print("\nHIGHEST BUYING PRICE"); one = ([(1, .15)], 0)
for c in (.02, .03, .05): print(f"  skip if the open is more than {c:.0%} above the close  ", path(u, one, cap=c))
for z in (.02, .03, .05): print(f"  follower pays {z:.0%} more than the open, targets from own price", path(u, one, bump=z))
sg = pd.Series([Mx["sector"].get(s, "") for s in S]).values
def capped(n):
    import engine as G
    z = BASE.copy()
    return z
print("\nACCOUNT of 8 equal calls, 10 years, by most calls open in one sector")
def simcap(sig, a, z, slots=8, cap=9, side=.005):
    i0, i1 = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right"); pos, cash, nav, tr, out = {}, 1.0, [], [], []
    for i in range(i0, i1):
        for j in list(out):
            if O[i, j] > 0: p = pos.pop(j); out.remove(j); v = p["v"] * O[i, j] * F[i, j] / P[i - 1, j] * (1 - side); cash += v; tr.append((D[p["i"]], S[j], v / p["c"] - 1))
        eq = cash + sum(p["v"] for p in pos.values()); new = set()
        if i > i0:
            for j in sorted([j for j in np.where(sig[i - 1])[0] if j not in pos and O[i, j] > 0 and C[i, j] > 0 and not (H[i, j] == L[i, j] and P[i, j] > P[i - 1, j] * 1.04)], key=lambda j: -sco[i - 1, j]):
                if len(pos) >= slots: break
                if sum(sg[q] == sg[j] for q in pos) >= cap: continue
                v = min(eq / slots, cash)
                if v < eq / slots * .5: break
                cash -= v; pos[j] = dict(i=i, c=v, v=v * (1 - side) * C[i, j] / O[i, j], e=O[i, j] * F[i, j]); new.add(j)
        cash *= 1 + rf_d[i]
        for j, p in pos.items():
            if j not in new and T[i - 1, j] > 0: p["v"] *= T[i, j] / T[i - 1, j]
            r = P[i, j] / p["e"] - 1
            if j not in out and (r >= .15 or r <= -.15 or i - p["i"] + 1 >= 120): out.append(j)
        nav.append(cash + sum(p["v"] for p in pos.values()))
    return pd.Series(nav, index=D[i0:i1]), pd.DataFrame(tr, columns=["d", "s", "r"])
for cap in (9, 4, 3, 2):
    o = []
    for a, z in (("2016-12-15", "2021-12-14"), ("2021-12-15", "2026-12-15"), ("2016-12-15", "2026-12-15")):
        n, t = simcap(BASE, a, z, cap=cap); o.append(f"{n.iloc[-1]**(248/len(n))-1:+6.1%} fall {(n/n.cummax()-1).min():4.0%} calls {len(t):3d} won {(t.r>0).mean():3.0%} avg {t.r.mean():+5.1%}")
    print(f"  max {cap}: " + " | ".join(o))
n, t = simcap(BASE, "2016-12-15", "2026-12-15", cap=3); i0 = np.searchsorted(DA, "2016-12-15"); k = pd.Series(CW[i0:i0 + len(n)] / CW[i0], index=n.index); rf = pd.Series(np.cumprod(1 + rf_d[i0:i0 + len(n)]), index=n.index)
print(f"  KSE-100 with dividends {k.iloc[-1]**(248/len(k))-1:+.1%} fall {(k/k.cummax()-1).min():.0%}; T-bills {rf.iloc[-1]**(248/len(rf))-1:+.1%}")
print("\nSHORT ACCOUNT WINDOWS (max 3 a sector, last 10 years, every start day)")
for m, w in ((1, 21), (3, 62), (6, 124), (12, 248), (24, 496), (36, 744)):
    a, b = (n.shift(-w) / n - 1).dropna(), (k.shift(-w) / k - 1).dropna(); print(f"  {m:2d} months: lost money {np.mean(a<0):3.0%} (KSE-100 {np.mean(b<0):3.0%}); worst {a.min():+4.0%} ({b.min():+4.0%}); middle {a.median():+5.1%} ({b.median():+5.1%}); ahead of the KSE-100 {np.mean(a.values>b.values):3.0%}")
y4 = n.index.str[:4]; print("  years:", "; ".join(f"{q} {n[y4==q].iloc[-1]/(n[n.index<q].iloc[-1] if (n.index<q).any() else 1)-1:+.0%} ({k[y4==q].iloc[-1]/(k[k.index<q].iloc[-1] if (k.index<q).any() else 1)-1:+.0%}) calls {(t.d.str[:4]==q).sum()}" for q in sorted(set(y4))))
i = nD - 1; print("\nqualify", D[i], [(S[j], round(C[i, j], 2), f"{sco[i, j]:.1%}", sg[j]) for j in np.where(BASE[i])[0]])

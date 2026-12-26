"""Trying to break the public buy call. python research/public_calls/stress.py"""
from base import *
t0 = calls(BASE); print("ALL 2012-26 ", desc(t0)); [print(f"{a[:4]}-{z[:4]}   ", desc(t0[(t0.d >= a) & (t0.d < z)])) for a, z in (("2012", "2016-12-15"), (P10, P5), (P5, "2027"), (P10, "2027"))]
print("\nFOLLOWERS WHO BUY LATE (last 10 years)")
for n, e in (("next open (the call)", "open"), ("worst price of that day", "high"), ("that day's close", "close"), ("one day later, close", "d2"), ("four days later, close", "d5")): print(f"  {n:26s}", desc(calls(BASE, a=P10, entry=e)))
print("  costs 1% a side           ", desc(calls(BASE, a=P10, side=.01)))
print("\nSHORT CHECKPOINTS of the same calls (10 years): return n sessions after the entry, no exit")
u = t0[t0.d >= P10]
for h in (1, 5, 10, 20, 40, 60, 90, 120):
    q = [(P[i + 1 + h, j] / (O[i + 1, j] * F[i + 1, j]) - 1, CW[i + 1 + h] / CW[i + 1] - 1) for i, j in zip(u.i, u.j) if i + 1 + h < nD]; q = np.array(q); print(f"  {h:3d}: up {np.mean(q[:,0]>0):3.0%} avg {q[:,0].mean():+5.1%} KSE-100 {q[:,1].mean():+5.1%} ahead of it {np.mean(q[:,0]>q[:,1]):3.0%}")
print("\nON THE WAY: worst dip of calls that ended as winners:", f"median {u[u.r>0].low.median():+.1%}, 1 in 10 worse than {u[u.r>0].low.quantile(.1):+.1%}; losers' best gain first: median {u[u.r<=0].high.median():+.1%}")
print("\nYEAR BY YEAR (year of the call)"); [print(f"  {q}", desc(g)) for q, g in t0.groupby(t0.d.str[:4])]
print("\nBAD TIMES: calls made in the 60 sessions BEFORE the KSE-100 bottom, and in the 60 after the top")
for n, a, z in (("2017 fall", "2017-05-24", "2017-12-19"), ("2018-19 slide", "2018-04-01", "2019-08-16"), ("COVID", "2020-01-13", "2020-03-25"), ("2021-23 slide", "2021-06-14", "2023-06-26"), ("2026 fall", "2026-01-22", "2026-12-15")):
    g = t0[(t0.d >= a) & (t0.d <= z)]; i0, i1 = np.searchsorted(DA, a), min(np.searchsorted(DA, z), nD - 1); print(f"  {n:14s} KSE-100+div {CW[i1]/CW[i0]-1:+4.0%}", desc(g))
print("\nROLLING WINDOWS, calls made in the window (starts every month, last 10 years)")
for mth in (3, 6, 12, 24):
    rows = []
    for s in pd.period_range("2016-12", str(pd.Period("2026-12") - mth), freq="M"):
        e = s + mth; g = t0[(t0.d >= str(s)) & (t0.d < str(e)) & (t0.why != "open")]
        rows.append((len(g), (g.r > 0).mean() if len(g) else np.nan, g.r.mean() if len(g) else np.nan))
    q = pd.DataFrame(rows, columns=["n", "w", "a"]); v = q[q.n >= 3]; print(f"  {mth:2d} months: calls {q.n.median():.0f} (0 calls in {np.mean(q.n==0):.0%}); average call positive in {np.mean(v.a>0):.0%} of windows, worst window {v.a.min():+.1%}, win rate 1 in 10 under {v.w.quantile(.1):.0%}")
rng = np.random.default_rng(1); ms = u[u.why != "open"].assign(m=u.d.str[:7]); G_ = [x.r.values for _, x in ms.groupby("m")]
bs = [np.concatenate([G_[k] for k in rng.integers(0, len(G_), len(G_))]) for _ in range(4000)]; print(f"\nBOOTSTRAP by month, 10 years: win rate 90% range {np.percentile([np.mean(x>0) for x in bs],5):.0%} to {np.percentile([np.mean(x>0) for x in bs],95):.0%}, average call {np.percentile([x.mean() for x in bs],5):+.1%} to {np.percentile([x.mean() for x in bs],95):+.1%}")
r = ms.sort_values("d").r.values; run = [np.concatenate([rng.permutation(r)])[:20] for _ in range(8000)]; print("next 20 calls: chance the average is negative", f"{np.mean([x.mean()<0 for x in run]):.1%}", "| under 60% winners", f"{np.mean([np.mean(x>0)<.6 for x in run]):.0%}", "| 3+ losers in a row", f"{np.mean([max(len(s) for s in ''.join('L' if v<=0 else 'W' for v in x).split('W'))>=3 for x in run]):.0%}")
P_ = mem & ab; rng = np.random.default_rng(5); rb = []
for q in range(30):
    z = np.zeros_like(P_)
    for i, n in u.groupby("i").size().items(): js = np.where(P_[i])[0]; z[i, rng.choice(js, min(n, len(js)), replace=False)] = True
    x = calls(z, a=P10); x = x[x.why != "open"]; rb.append(((x.r > 0).mean(), x.r.mean()))
rb = np.array(rb); print(f"PLACEBO: random KSE-100 stocks above their 200-day called on the same days, 30 tries: won {rb[:,0].mean():.0%} (best try {rb[:,0].max():.0%}), average {rb[:,1].mean():+.1%} (best {rb[:,1].max():+.1%})")
print("\nsectors", u.s.map(Mx["sector"]).value_counts().head(8).to_dict()); print("exits", u.groupby("why").r.agg(["size", "mean"]).round(3).to_dict())
bk = u.s.map(Mx["sector"]).str.contains("BANK", case=False) & ~u.s.map(Mx["sector"]).str.contains("INV", case=False); print("banks    ", desc(u[bk])); print("not banks", desc(u[~bk]))

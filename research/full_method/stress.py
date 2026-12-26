"""Step 3: break the chosen method. python stress.py a|b|c"""
from core import *
g = {p: X[[c for c in CH if c[0] == p]].sum(axis=1).values for p in "FST"}
r60, r250 = (hi60 / P - 1)[I, J], room[I, J]
near = np.clip(np.where(r60 >= .06, r60, np.where(r250 >= .06, r250, .10)), .06, .15) - .005
Q = (g["F"] == 4) & (g["S"] >= 2) & (g["T"] >= 5); ix = np.where(Q)[0]
run = lambda ix, st=9., h_=120, tg=None: dedupe(out(near[ix] if tg is None else tg, st, h_, ix))
def two(n, t): a, z = split(t); print(f"{n:46s} {line(a)}\n{'':46s} {line(z)} | worst {t.r.min():+.0%} lost 20%+ {(t.r<-.2).mean():.1%}")
part = sys.argv[1]; M0 = run(ix)
if part == "a":
    two("CHOSEN: no stop, 120 sessions", M0)
    for s in (.10, .12, .15, .20, .25): two(f"stop -{s:.0%}", run(ix, s))
    two("250... half time: 60 sessions", run(ix, h_=60)); two("without the chart", run(np.where((g['F'] == 4) & (g['S'] >= 2))[0])); two("without sir's rules", run(np.where((g['F'] == 4) & (g['T'] >= 5))[0]))
    two("without fundamentals", run(np.where((g['S'] >= 2) & (g['T'] >= 5))[0])); two("chart 4+", run(np.where((g['F'] == 4) & (g['S'] >= 2) & (g['T'] >= 4))[0])); two("chart 6+", run(np.where((g['F'] == 4) & (g['S'] >= 2) & (g['T'] >= 6))[0]))
    two("sir 3+", run(np.where((g['F'] == 4) & (g['S'] >= 3) & (g['T'] >= 5))[0])); two("same + yield 8%+", run(np.where(Q & (y[I, J] >= .08))[0]))
    old = np.where(BASE[I, J])[0]; two("LIVE rule today (+15/-15/120)", run(old, .15, 120, .15)); two("live picks with the new exit", run(old))
    print("\nby year:", {yy: f"{len(x)}: {(x.r>0).mean():.0%} {x.r.mean():+.1%} (KSE {x.cw.mean():+.1%})" for yy, x in M0.groupby(M0.d.str[:4])})
    print("ends:", M0.why.value_counts(normalize=True).round(2).to_dict(), "| target size", np.percentile(near[M0.index], [10, 50, 90]).round(3), "| days to target", M0[M0.why == "target"].k.quantile([.25, .5, .75]).tolist())
    print("ended by time:", (M0.why == "time").sum(), "avg", round(M0[M0.why == "time"].r.mean(), 3), "\nworst 8:\n", M0.nsmallest(8, "r")[["d", "s", "r", "cw", "k"]].round(2).to_string(index=False))
    dip = np.array([np.nanmin(R_[n, :k]) for n, k in zip(M0.index, M0.k)]); print("dip on the way: middle", round(np.median(dip), 3), "1 in 10 over", round(np.quantile(dip, .1), 3))
    e = (M0.r - M0.cw); m = e.groupby(M0.d.str[:7]).mean().values; rg = np.random.default_rng(1); mm = M0.groupby(M0.d.str[:7]); keys = list(mm.groups); W = []
    for _ in range(1000): q = pd.concat([M0.loc[mm.groups[k]] for k in rg.choice(keys, len(keys))]) if _ < 200 else None; W.append(((q.r > 0).mean(), q.r.mean(), (q.r - q.cw).mean())) if q is not None else None
    print("bootstrap by month 90%: won, average, over KSE", np.percentile(W, [5, 95], axis=0).round(3).tolist())
if part == "b":
    rg = np.random.default_rng(7); by = {}; [by.setdefault(i, []).append(n) for n, i in enumerate(I)]; res = []
    for _ in range(60):
        pick = np.array([rg.choice(by[i]) for i in M0.i]); t = out(near[M0.index], 9., 120, pick); a, z = split(t); res.append(((t.r > 0).mean(), t.r.mean(), (a.r > 0).mean(), (z.r > 0).mean(), t.r.quantile(.1), (t.r < -.2).mean()))
    res = np.array(res); print("RANDOM members, same days, same targets, 60 tries: won, avg, won 12-19, won 20-26, worst tenth, lost 20%+:", res.mean(0).round(3), "best try", res.max(0)[:2].round(3))
    up = np.where(X["T above 200-day"].values & X["F profit not falling"].values)[0]; print("any member with profit up and above its 200-day:", line(run(up)))
    near2 = near.copy()
    for late in (.01, .02, .03):                                 # buyer pays more than the open, same rupee target
        t = M0.copy(); r2 = (1 + t.r) / (1 + late) - 1; print(f"buyer pays {late:.0%} more: won {(r2>0).mean():.0%} avg {r2.mean():+.1%}")
    # quarter by quarter cut-offs moved
    for nm, q in (("ROE 12%", (ROE >= 12)[I, J] & X["F no loss in the record"] & X["F P/E under 8"]), ("ROE 20%", (ROE >= 20)[I, J] & X["F no loss in the record"] & X["F P/E under 8"]), ("P/E under 7", (EP >= 1/7)[I, J] & X["F 5-year ROE 15%+"] & X["F no loss in the record"]), ("P/E under 10", (EP >= .10)[I, J] & X["F 5-year ROE 15%+"] & X["F no loss in the record"])):
        two(nm, run(np.where(np.asarray(q) & X["F profit not falling"].values & (g["S"] >= 2) & (g["T"] >= 5))[0]))
    sect = Mx["sector"].reindex(S).values; print("\nby sector:", {k: f"{len(x)} {(x.r>0).mean():.0%} {x.r.mean():+.1%}" for k, x in M0.groupby(sect[M0.j]) if len(x) >= 15}); print("stocks", M0.s.nunique(), "share of the five most called", round(M0.s.value_counts(normalize=True).head(5).sum(), 2))
if part == "c":
    sect = Mx["sector"].reindex(S).values; ex_ = {}; [ex_.setdefault(i, []).append(n) for n, i in zip(ix, I[ix])]
    sc = g["F"] * 0 + g["S"] + g["T"] + np.nan_to_num(y[I, J])
    def acct(a, z, stop, slots=8, cap=3):
        i0_, i1_ = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right") - 1; cash, pos, nav, tr = 1., {}, [], []
        for i in range(i0_, i1_):
            for j in [j for j, p in pos.items() if p["out"]]:
                if O[i, j] > 0: p = pos.pop(j); v = p["v"] * (O[i, j] * F[i, j] / P[i-1, j]) * .995; cash += v; tr.append(v / p["c"] - 1)
            eq = cash + sum(p["v"] for p in pos.values()); new = set()
            for n in sorted(ex_.get(i - 1, []), key=lambda n: -sc[n]):
                j = J[n]
                if j in pos or len(pos) >= slots or sum(sect[q] == sect[j] for q in pos) >= cap or cash < eq / slots * .5: continue
                v = min(eq / slots, cash); cash -= v; pos[j] = dict(c=v, v=v * .995 * C[i, j] / O[i, j], e=O[i, j] * F[i, j], t=near[n], i=i, out=False); new.add(j)
            cash *= 1 + rf_d[i]
            for j, p in pos.items():
                if j not in new and T[i-1, j] > 0: p["v"] *= T[i, j] / T[i-1, j]
                r = P[i, j] / p["e"] - 1; p["out"] = p["out"] or r >= p["t"] or r <= -stop or i - p["i"] + 1 >= 120
            nav.append(cash + sum(p["v"] for p in pos.values()))
        return pd.Series(nav, index=D[i0_:i1_]), tr
    kse = pd.Series(CWv, index=D); tb = pd.Series(np.cumprod(1 + rf_d), index=D)
    for st in (9., .20, .15):
        for a, z in (("2012-01-01", "2019-12-31"), ("2020-01-01", "2026-12-15"), ("2023-12-15", "2026-12-15"), ("2012-01-01", "2026-12-15")):
            nv, tr = acct(a, z, st); c_ = lambda s: (s.iloc[-1] / s.iloc[0]) ** (248 / len(s)) - 1; dd = lambda s: (s / s.cummax() - 1).min(); k_, b_ = kse.loc[nv.index[0]:nv.index[-1]], tb.loc[nv.index[0]:nv.index[-1]]
            print(f"stop {st:.0%} {a[:7]}..{z[:7]}: {c_(nv):+.1%}/yr fall {dd(nv):.0%} calls {len(tr)} won {np.mean(np.array(tr)>0):.0%} | KSE {c_(k_):+.1%} {dd(k_):.0%} | T-bills {c_(b_):+.1%} | Rs 2 lac -> {2*nv.iloc[-1]/nv.iloc[0]:.2f} vs {2*k_.iloc[-1]/k_.iloc[0]:.2f}")
        if st == 9.: r12 = {m_: ((nv.shift(-m_*21)/nv-1).dropna().lt(0).mean().round(2), (nv.shift(-m_*21)/nv-1).dropna().min().round(2)) for m_ in (1, 3, 6, 12)}; print("  account lost money over 1/3/6/12 months (share, worst):", r12)
    i = nD - 1; print("\nTODAY", D[i], "inputs last seen: roe", max(np.where(np.isfinite(ROE).sum(1) > 20)[0]) and D[max(np.where(np.isfinite(ROE).sum(1) > 20)[0])], "ep", D[max(np.where(np.isfinite(EP).sum(1) > 20)[0])], "eg", D[max(np.where(np.isfinite(eg).sum(1) > 20)[0])])

"""Step 2. e: the two better groups, with an 'I was wrong' buy-back. f: which holding to sell first (next 60 sessions against the middle member)."""
import sys; m2 = sys.argv[1]; sys.argv[1] = "x"
exec(open("research/lock_gains/test.py").read())
hot = (r20 >= .20) | (P / m50 >= 1.25); under = P < m200
if m2 in "eg":
    G = {"e": (("hot, profit not up", hot & ~pu), ("hot, profit up", hot & pu)), "g": (("bounce 10%+ under 200-day, profit not up", (r20 >= .10) & under & ~pu), ("hot, profit not up, not a 10% dividend payer", hot & ~pu & ~np.asarray(v2).astype(bool)))}[m2]
    for nm, s in G:
        for k, N, g in ((.05, 20, None), (.05, 20, .05), (.08, 40, .03), (.08, 40, .05), (.08, 40, .08), (.10, 60, .05)):
            print(f"{nm:44s} -{k:.0%}/{N}d wrong at {g}: {line(run(s, k, N, g))}")
if m2 == "f":
    fw = {n: (Td.shift(-n - 1) / Td.shift(-1) - 1).values for n in (20, 60, 120)}
    q = np.asarray(v2).astype(bool)
    rows = np.arange(np.searchsorted(DA, "2012-01-01"), nD - 2, 5)
    G = {"profit not up + under 200-day": ~pu & under, "profit up + under 200-day": pu & under, "profit not up + above 200-day": ~pu & ~under, "profit up + above 200-day": pu & ~under,
         "10% dividend, profit up, above 200-day": q & pu & ~under, "10% dividend, profit not up, under 200-day": q & ~pu & under,
         "weak (both bad) and hot": ~pu & under & (r20 >= .10), "down 20%+ from year high, both bad": ~pu & under & (P / hi250 <= .8), "within 5% of year high, both good": pu & ~under & (P / hi250 >= .95)}
    for nm, g in G.items():
        o = f"{nm:44s}"
        for n in (20, 60, 120):
            X = []
            for i in rows[rows < nD - n - 2]:
                f = np.where(M[i], fw[n][i], np.nan); md = np.nanmedian(f); v = f[g[i]]; v = v[~np.isnan(v)]
                X += [(D[i], a, a - md) for a in v]
            X = pd.DataFrame(X, columns="d r x".split()); mm = X.groupby(X.d.str[:7]).x.mean()
            o += f" | {n}d n{len(X):6d} made {(X.r>0).mean():3.0%} beat {(X.x>0).mean():3.0%} extra {X.x.mean():+5.1%} t(adj) {mm.mean()/mm.std()*(len(mm)*20/max(n,20))**.5:+4.1f} ({X.x[X.d<'2020'].mean():+4.1%}/{X.x[X.d>='2020'].mean():+4.1%})"
        print(o)

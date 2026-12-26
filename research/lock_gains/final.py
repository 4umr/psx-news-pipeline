"""Step 3, exactly as the bot does it: last quarter KNOWN and below a year ago. part 1 = the two alerts, part 2 = the order."""
import sys; part = sys.argv[1]; sys.argv[1] = "x"
exec(open("research/lock_gains/test.py").read())
known = np.isfinite(eg); dn = known & ~pu; under = P < m200; q = np.asarray(v2).astype(bool)
hot = (r20 >= .20) | (P / m50 >= 1.25); bn = (r20 >= .10) & under
if part == "1":
    for nm, s in (("BOUNCE (under 200-day)", bn & dn), ("HOT (above 200-day)", hot & dn & ~under), ("both together", (bn | hot) & dn), ("hot, profit UP: leave alone", hot & pu)):
        t = run(s, .08, 40, .08); print(f"{nm:30s} {line(t)} | days out {t.n.mean():.0f} | avg when wrong {t.x[t.x<=0].mean():+.1%}")
else:
    fw = {n: (Td.shift(-n - 1) / Td.shift(-1) - 1).values for n in (60,)}; rows = np.arange(np.searchsorted(DA, "2012-01-01"), nD - 62, 5)
    G = {"1 profit down, under 200-day": dn & under & ~q, "2 profit down, above 200-day": dn & ~under & ~q, "3 profit up, under 200-day": pu & under & ~q, "4 profit up, above 200-day": pu & ~under & ~q,
         "5 dividend 10%+, one of the two bad": q & known & (dn | under), "6 dividend 10%+, both good": q & pu & ~under}
    for nm, g in G.items():
        X = []
        for i in rows:
            f = np.where(M[i], fw[60][i], np.nan); md = np.nanmedian(f); v = f[g[i]]; X += [(D[i], a, a - md) for a in v[~np.isnan(v)]]
        X = pd.DataFrame(X, columns="d r x".split()); e = X[X.d < "2020"]; l = X[X.d >= "2020"]
        print(f"{nm:38s} n {len(X):6d} made money {(X.r>0).mean():3.0%} beat the middle stock {(X.x>0).mean():3.0%} ({(e.x>0).mean():3.0%} / {(l.x>0).mean():3.0%})")

"""Which call survives on SHORT holds? 16 setups x short exits; read 2016-21 and 2021-26 separately. python research/public_calls/short.py"""
from base import *
from joblib import Parallel, delayed
X2 = {"5 sessions": (5,0,0), "10 sessions": (10,0,0), "20 sessions": (20,0,0), "+5 / -5, 20": (20,.05,.05), "+6 / -6, 30": (30,.06,.06), "+8 / -8, 40": (40,.08,.08), "+10 / -10, 40": (40,.10,.10), "+10 / -10, 60": (60,.10,.10), "+10 / -15, 60": (60,.15,.10), "+15 / -15, 120": (120,.15,.15)}
def job(n, x):
    t = calls(SET[n], *X2[x], a=P10); t = t[t.why != "open"]; o = {"setup": n[:58], "exit": x}
    for lab, g in (("a", t[t.d < P5]), ("b", t[t.d >= P5])):
        o |= {f"n_{lab}": len(g), f"win_{lab}": (g.r > 0).mean(), f"avg_{lab}": g.r.mean(), f"ex_{lab}": (g.r - g.cw).mean(), f"exew_{lab}": (g.r - g.ew).mean()}
    m = (t.r - t.cw).groupby(t.d.str[:7]).mean(); o["t"] = m.mean() / m.std() * len(m) ** .5; o["perday"] = t.r.mean() / t.k.mean() * 100
    return o
R = pd.DataFrame(Parallel(n_jobs=4)(delayed(job)(n, x) for n in SET for x in X2)); R.to_csv("short.csv", index=False)
pd.set_option("display.width", 260)
print("each exit averaged over setups"); print(R.groupby("exit", sort=False)[["win_a","win_b","avg_a","avg_b","ex_a","ex_b"]].mean().round(3).to_string())
g = R[(R.n_a >= 20) & (R.n_b >= 20)]; g = g.assign(mn=g[["ex_a","ex_b"]].min(axis=1), mw=g[["win_a","win_b"]].min(axis=1))
print("\nbest by the WEAKER half's extra over the KSE-100"); print(g.sort_values("mn", ascending=False).head(18).round(3).to_string(index=False))
print("\nD4 on every exit"); print(R[R.setup.str.startswith("D4")].round(3).to_string(index=False))

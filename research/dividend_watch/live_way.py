"""The four checks exactly as the live post works them out: payout from the last four announced quarters (splits and bonus adjusted),
'paid every year' from the announcements of the last five fiscal years. Reads repeat.csv.gz for the outcomes."""
import sys, pickle, warnings; warnings.filterwarnings("ignore"); sys.path.insert(0, ".")
import numpy as np, pandas as pd
from pipeline import divrecord, earnings
X = pd.read_csv("research/dividend_watch/repeat.csv.gz"); X["T"] = pd.to_datetime(X.t)
h = pickle.load(open("data/kse_cache.pkl", "rb"))["h"][["sym", "dt", "F", "dps12", "adj_c"]]
r = earnings.classify(pd.read_csv("data/results.csv.gz")); r["dt"] = pd.to_datetime(r["date"]); r = r.sort_values("dt")
f = {s: g.sort_values("dt") for s, g in h.groupby("sym")}; q = {s: g for s, g in r.groupby("sym")}
def one(z):
    g, a = q.get(z.sym), f[z.sym]
    if g is None: return np.nan, np.nan
    g = g[g.dt <= z.T]; e = g[g.eps_q.notna()].tail(4); now = a[a.dt <= z.T].iloc[-1]; pay = np.nan
    if len(e) == 4 and (z.T - e.dt.iloc[0]).days < 480:
        F = [a.F.values[max(np.searchsorted(a.dt.values, d, side="right") - 1, 0)] for d in e.dt.values]
        ttm = float((e.eps_q.values * np.array(F)).sum()); pay = now.dps12 / ttm if ttm > 0 else 9.
    y = [x for x in divrecord.years(g) if x["final"]][-5:]
    return pay, (np.nan if len(y) < 5 or y[-1]["yy"] - y[0]["yy"] != 4 else float(all(x["cash"] > 0 for x in y)))
X[["pay2", "five2"]] = [one(z) for z in X.itertuples()]
K = X[X.five2.notna() & X.pay2.notna() & X.yoy.notna()].copy()
K["S"] = K.five2 + (K.pay2 <= .8) + (K.yoy >= 0) + K.grew.astype(int)
L = lambda a: f"n {len(a):4d} ({a.sym.nunique():3d}) same+ {(a.k >= .98).mean():.0%} 80%+ {(a.k >= .8).mean():.0%} nothing {(a.k < .02).mean():.0%} middle {a.k.median():.2f}x"
print("cases", len(K), "of", len(X))
for nm, a in [(f"{s} checks", K[K.S == s]) for s in range(5)] + [("yield 7%+, 4 checks", K[(K.S == 4) & (K.y >= .07)]), ("yield 7%+, 3 checks", K[(K.S == 3) & (K.y >= .07)]), ("yield 7%+, 0-2 checks", K[(K.S <= 2) & (K.y >= .07)]), ("yield 15%+", K[K.y >= .15])]:
    print(f"{nm:24s} {L(a)} | to 2019 {L(a[a.t < '2020'])} | 2020 on {L(a[a.t >= '2020'])}")

z = K[K.S <= 2]; print("0 to 2 checks together ", L(z)); print("4 checks: worst year", K[K.S == 4].groupby(K.t.str[:4]).k.apply(lambda q: round((q >= .8).mean(), 2)).to_dict())

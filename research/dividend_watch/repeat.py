"""Will the dividend be paid again? Point in time, every quarter end 2013-2025 (12 months ahead known): shares trading Rs 5m+ a
day that paid in both of the last two years. Next 12 months' cash dividend a share against the last 12 (splits and bonus adjusted)."""
import sys, pickle, warnings; warnings.filterwarnings("ignore"); sys.path.insert(0, ".")
import numpy as np, pandas as pd
from pipeline import earnings
h = pickle.load(open("data/kse_cache.pkl", "rb"))["h"][["sym", "dt", "c", "adtv", "F", "dps12", "prev", "y", "cons", "div", "tri", "sector", "mcap", "adj_c", "uni_cw"]]
h = h.sort_values(["sym", "dt"]); h["d"] = h.dps12 * h.F
r = earnings.classify(pd.read_csv("data/results.csv.gz")); r["dt"] = pd.to_datetime(r["date"]); r = r[r.yoy_q.notna()].sort_values("dt")
A = pickle.load(open("data/model2_v2.pkl", "rb"))["A"][["sym", "m", "ep"]]; A = A.assign(k=[str(pd.Period(m) + 1) for m in A.m]).drop_duplicates(["sym", "k"], keep="last").set_index(["sym", "k"]).ep
paid = {s: g.loc[g["div"] > 0, "dt"].values for s, g in h.groupby("sym")}; first = h.groupby("sym").dt.min()
days = np.sort(h["dt"].values.astype("datetime64[ns]")); days = np.unique(days); rows = []
by = {s: g.set_index("dt") for s, g in h.groupby("sym")}
rr = {s: g for s, g in r.groupby("sym")}
for q in pd.date_range("2013-03-31", "2025-12-14", freq="QE"):
    t = days[days <= np.datetime64(q, "ns")][-1]; t1 = days[days <= np.datetime64(pd.Timestamp(t) + pd.Timedelta(days=365), "ns")][-1]
    x = h[(h.dt == t) & h.cons & (h.adtv >= 5e6)]
    for z in x.itertuples():
        g = by[z.sym]
        if t1 not in g.index: continue
        n = g.loc[t1]; ds = pd.DatetimeIndex(paid[z.sym]); T = pd.Timestamp(t)
        yrs = [((ds > T - pd.Timedelta(days=365 * (k + 1))) & (ds <= T - pd.Timedelta(days=365 * k))).any() for k in range(5)] if (T - first[z.sym]).days >= 1790 else None
        lr = rr.get(z.sym); lr = lr[(lr.dt <= T) & (lr.dt > T - pd.Timedelta(days=150))] if lr is not None else None
        ep = A.get((z.sym, str(T)[:7]))
        rows.append(dict(t=str(T.date()), sym=z.sym, y=z.y, net=z.y * .85, k=float(n.d / z.d) if z.d > 0 else np.nan, five=None if yrs is None else all(yrs), grew=z.d >= .98 * z.prev * z.F,
                         yoy=float(lr.yoy_q.iloc[-1]) if lr is not None and len(lr) else np.nan, pay=z.y / ep if ep and ep > 0 else (9. if ep is not None and ep <= 0 else np.nan),
                         ret=float(n.tri / g.loc[t].tri - 1), ix=float(n.uni_cw) if False else np.nan, big=z.mcap >= 3e10))
X = pd.DataFrame(rows); X.to_csv("research/dividend_watch/repeat.csv.gz", index=False, float_format="%.4f")
def L(q):
    return f"n {len(q):4d} ({q.sym.nunique():3d} shares) same or more {(q.k >= .98).mean():4.0%} | 80%+ of it {(q.k >= .8).mean():4.0%} | nothing {(q.k < .02).mean():4.0%} | middle {q.k.median():.2f}x | share made money {(q.ret > 0).mean():4.0%} avg {q.ret.mean():+.0%}" if len(q) >= 15 else f"n {len(q)}"
def two(nm, m):
    a = X[m]; print(f"{nm:46s} {L(a)}\n{'':46s}   to 2019: {L(a[a.t < '2020'])}\n{'':46s}   2020 on: {L(a[a.t >= '2020'])}")
two("all that paid in both years", X.k.notna())
for lo, hi in ((0, .04), (.04, .07), (.07, .10), (.10, .15), (.15, 9)): two(f"yield {lo:.0%} to {min(hi, 1):.0%}", (X.y >= lo) & (X.y < hi))
two("paid every one of the last 5 years", X.five == True); two("  not every year", X.five == False)
two("payout under 80% of profit", X.pay < .8); two("payout 80 to 100%", (X.pay >= .8) & (X.pay <= 1)); two("payout above 100% or a loss", X.pay > 1)
two("last quarter not below a year ago", X.yoy >= 0); two("last quarter below a year ago", X.yoy < 0)
two("dividend not lower than the year before", X.grew)
S = (X.five == True).astype(int) + (X.pay <= .8).astype(int) + (X.yoy >= 0).astype(int) + X.grew.astype(int)
K = X.five.notna() & X.pay.notna() & X.yoy.notna()
for s in range(5): two(f"checks passed: {s} of 4", K & (S == s))
two("yield 7%+ and all 4", K & (S == 4) & (X.y >= .07)); two("yield 7%+ and 0-2 checks", K & (S <= 2) & (X.y >= .07))

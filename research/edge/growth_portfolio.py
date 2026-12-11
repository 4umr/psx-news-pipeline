"""Monthly portfolio of the stocks with the best LAST result (point in time), PSX 2011-2026.

Universe each month-end: the 120 most traded stocks (60-day median value). Score = the latest result announced
BEFORE that month-end (within 120 days): (a) quarter EPS change vs a year earlier scaled by price (SUE), (b) plus the
reaction-day return of that result (EAR). Hold the top 20 (or top fifth) equally for one month, adjusted closes
(dividends and bonus included), 0.4% cost a side on what changes. Benchmarks: the same 120 stocks equal weight, KSE-100.
Reports CAGR, excess a year, t on monthly excess, years beating, halves, worst fall.
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
ev = pd.read_csv(os.path.join(HERE, "pead_events.csv.gz"), parse_dates=["date"])
from pipeline import prices
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)[["date", "sym", "ac", "val"]]
P = px.pivot(index="date", columns="sym", values="ac").sort_index()
V = px.pivot(index="date", columns="sym", values="val").sort_index()
me = P.groupby(P.index.to_period("M")).tail(1).index  # month-end sessions
me = me[me >= "2011-06-01"]
liq = V.rolling(60, min_periods=40).median()
ev = ev.sort_values("date")
rows = []
prev_w = {}
for a, b in zip(me[:-1], me[1:]):
    u = liq.loc[a].dropna().sort_values(ascending=False).head(120).index
    e = ev[(ev.date <= a) & (ev.date > a - pd.Timedelta(days=120)) & ev.sym.isin(u)].groupby("sym").tail(1).set_index("sym")
    r = (P.loc[b, u] / P.loc[a, u] - 1).clip(-0.6, 2.0)
    r = r.dropna()
    if len(r) < 60: continue
    bench = r.mean()
    out = {"m": b, "bench": bench}
    for name, score in (("sue", e["sue"]), ("sue+ear", e["sue"].rank(pct=True) + e["ear"].rank(pct=True)),
                        ("ear", e["ear"])):
        s = score.reindex(r.index).dropna()
        if len(s) < 40: continue
        top = s.sort_values(ascending=False).head(20).index
        bot = s.sort_values().head(20).index
        w = {k: 1 / len(top) for k in top}
        pw = prev_w.get(name, {})
        turn = sum(abs(w.get(k, 0) - pw.get(k, 0)) for k in set(w) | set(pw)) / 2
        out[name] = r[top].mean() - turn * 0.008
        out[name + "_bot"] = r[bot].mean()
        prev_w[name] = w
    rows.append(out)
m = pd.DataFrame(rows).set_index("m")
def rep(col):
    x = m[[col, "bench"]].dropna(); ex = x[col] - x["bench"]
    yrs = (1 + x).groupby(x.index.year).prod() - 1
    cagr = (1 + x[col]).prod() ** (12 / len(x)) - 1; cb = (1 + x["bench"]).prod() ** (12 / len(x)) - 1
    v = (1 + x[col]).cumprod(); dd = (v / v.cummax() - 1).min()
    t = ex.mean() / ex.std() * np.sqrt(len(ex))
    h1 = ex[ex.index.year <= 2017].mean() * 12; h2 = ex[ex.index.year >= 2018].mean() * 12
    print(f"{col:10s} CAGR {cagr*100:5.1f}% vs universe {cb*100:5.1f}%  excess {ex.mean()*1200:+5.1f}%/yr t {t:4.2f}  "
          f"years beat {(yrs[col] > yrs['bench']).sum()}/{len(yrs)}  2011-17 {h1*100:+5.1f} 2018-26 {h2*100:+5.1f}  worst fall {dd*100:5.1f}%")
for c in ("sue", "ear", "sue+ear"): rep(c)
for c in ("sue_bot", "ear_bot", "sue+ear_bot"): rep(c)
m.to_csv(os.path.join(HERE, "growth_portfolio_months.csv"))

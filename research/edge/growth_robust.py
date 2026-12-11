"""Robustness of growth_portfolio.py: universe size, number held, costs, score age, KSE-100 comparison."""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices
ev = pd.read_csv(os.path.join(HERE, "pead_events.csv.gz"), parse_dates=["date"]).sort_values("date")
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)[["date", "sym", "ac", "val"]]
P = px.pivot(index="date", columns="sym", values="ac").sort_index()
V = px.pivot(index="date", columns="sym", values="val").sort_index()
liq = V.rolling(60, min_periods=40).median()
me = P.groupby(P.index.to_period("M")).tail(1).index; me = me[me >= "2011-06-01"]
from pipeline.sources import scs
k = pd.DataFrame(scs.index_history(7000)); k["date"] = pd.to_datetime(k["date"].map(lambda x: f"{x:%Y-%m-%d}"))
K = k.set_index("date")["kse_index_close"].astype(float).sort_index()
def run(U=120, N=20, cost=0.004, age=120, score="sue+ear", minval=0):
    rows, pw = [], {}
    for a, b in zip(me[:-1], me[1:]):
        l = liq.loc[a].dropna(); l = l[l >= minval]
        u = l.sort_values(ascending=False).head(U).index
        e = ev[(ev.date <= a) & (ev.date > a - pd.Timedelta(days=age)) & ev.sym.isin(u)].groupby("sym").tail(1).set_index("sym")
        r = (P.loc[b, u] / P.loc[a, u] - 1).clip(-0.6, 2.0).dropna()
        if len(r) < U / 2: continue
        s = {"sue": e["sue"], "ear": e["ear"], "sue+ear": e["sue"].rank(pct=True) + e["ear"].rank(pct=True)}[score].reindex(r.index).dropna()
        if len(s) < N * 2: continue
        top = s.sort_values(ascending=False).head(N).index
        w = {x: 1 / N for x in top}
        turn = sum(abs(w.get(x, 0) - pw.get(x, 0)) for x in set(w) | set(pw)) / 2; pw = w
        kk = K.asof(b) / K.asof(a) - 1
        rows.append((b, r[top].mean() - turn * 2 * cost, r.mean(), kk, turn))
    m = pd.DataFrame(rows, columns=["m", "p", "u", "k", "turn"]).set_index("m")
    ex = m.p - m.u; t = ex.mean() / ex.std() * np.sqrt(len(ex))
    c = (1 + m.p).prod() ** (12 / len(m)) - 1; cu = (1 + m.u).prod() ** (12 / len(m)) - 1; ck = (1 + m.k).prod() ** (12 / len(m)) - 1
    v = (1 + m.p).cumprod(); dd = (v / v.cummax() - 1).min()
    yrs = (1 + m[["p", "u", "k"]]).groupby(m.index.year).prod() - 1
    return (f"CAGR {c*100:5.1f}% | universe {cu*100:5.1f}% | KSE-100 price {ck*100:5.1f}% | excess {ex.mean()*1200:+5.1f}%/yr t {t:4.2f} | "
            f"yrs>univ {(yrs.p > yrs.u).sum()}/{len(yrs)} yrs>KSE {(yrs.p > yrs.k).sum()}/{len(yrs)} | turnover {m.turn.mean()*100:3.0f}%/mo | worst fall {dd*100:5.1f}%")
print("base (120 stocks, top 20, 0.4% a side, result <= 120 days):", run())
print("top 10:", run(N=10)); print("top 30:", run(N=30))
print("60 most traded:", run(U=60, N=12)); print("Rs 10m+/day only:", run(minval=10e6))
print("cost 0.8% a side:", run(cost=0.008))
print("result <= 60 days old:", run(age=60))
print("score SUE only:", run(score="sue")); print("score reaction only:", run(score="ear"))

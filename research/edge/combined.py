"""ONE model from everything we have: does combining results, price, seasonality and fundamentals predict better
than any single signal? (11 Dec 2026)

Monthly panel 2012-2026: each month-end, the 150 most traded stocks (Rs 2m+/day). Features, all point in time:
  results   sue, ear (latest result within 120 days), strong-result flag
  price     12-1 month momentum, last-month reversal, 60-day volatility, 52-week high distance
  calendar  the stock's own average excess return in the coming calendar month over the past 5-10 years
  quality   Piotroski F-score, P/B, dividend yield, dividend raised (statements of the year before each 1 May)
Each feature becomes a 0-1 rank within the month (missing = 0.5).
Models: (A) fixed-sign equal-weight composite (no fitting); (B) walk-forward ridge regression: trained only on
months BEFORE each test year (expanding), tested 2016-2026. Outcome: next-month return minus the universe average.
Reports: rank IC (correlation of score and outcome), top-20 portfolio after 0.4% a side, decile spread,
calibration (score decile -> share that beat the market), and single signals for comparison.
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index()
VAL = px.pivot(index="date", columns="sym", values="val").sort_index()
LIQ = VAL.rolling(60, min_periods=40).median()
R1 = AC.pct_change()
VOL = R1.rolling(60, min_periods=40).std()
HI = AC.rolling(250, min_periods=150).max()
ev = pd.read_csv(os.path.join(HERE, "pead_events.csv.gz"), parse_dates=["date"]).sort_values("date")
fu = pd.read_csv(os.path.join(ROOT, "research", "patterns", "fundamentals_rows.csv.gz"))
fu["du"] = fu["div_up"].map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0})
me = AC.groupby(AC.index.to_period("M")).tail(1).index
me = me[me >= "2011-01-01"]
M = AC.loc[me].pct_change().clip(-0.6, 2); M.index = M.index.to_period("M")
EXM = M.sub(M.mean(axis=1), axis=0)
FEATS = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas", "fscore", "pb", "dy", "du"]
SIGN = {"sue": 1, "ear": 1, "good": 1, "mom": 1, "rev": -1, "vol": -1, "hi": 1, "seas": 1, "fscore": 1, "pb": -1, "dy": 1, "du": 1}
rows = []
for i in range(13, len(me) - 1):
    a, b = me[i], me[i + 1]
    per_next = M.index[i + 1]
    l = LIQ.loc[a].dropna(); l = l[l >= 2e6]
    u = l.sort_values(ascending=False).head(150).index
    ret = (AC.loc[b, u] / AC.loc[a, u] - 1).clip(-0.6, 2).dropna()
    if len(ret) < 80: continue
    u = ret.index
    f = pd.DataFrame(index=u)
    e = ev[(ev.date <= a) & (ev.date > a - pd.Timedelta(days=120)) & ev.sym.isin(u)].groupby("sym").tail(1).set_index("sym")
    f["sue"], f["ear"] = e["sue"], e["ear"]
    f["good"] = e["cls"].isin(["big_up", "turnaround"]).astype(float) if "cls" in e else np.nan
    a21 = AC.index[AC.index.get_loc(a) - 21]; a252 = AC.index[max(AC.index.get_loc(a) - 252, 0)]
    f["mom"] = AC.loc[a21, u] / AC.loc[a252, u] - 1
    f["rev"] = AC.loc[a, u] / AC.loc[a21, u] - 1
    f["vol"] = VOL.loc[a, u]
    f["hi"] = AC.loc[a, u] / HI.loc[a, u]
    past = [p for p in M.index[:i + 1] if p.month == per_next.month and per_next.year - 10 <= p.year < per_next.year]
    if len(past) >= 5:
        h = EXM.loc[past, [s for s in u if s in EXM.columns]]
        f["seas"] = h.mean().where(h.notna().sum() >= 5)
    fy = a.year if a.month >= 5 else a.year - 1
    g = fu[fu.y == fy].set_index("sym")
    for c, src in (("fscore", "fscore"), ("pb", "pb"), ("dy", "dy"), ("du", "du")):
        f[c] = g[src].reindex(u) if src in g else np.nan
    rk = f.rank(pct=True).fillna(0.5)
    for c in FEATS:
        if c not in rk: rk[c] = 0.5
    rk = rk[FEATS]
    rk["y"] = ret.sub(ret.mean())
    rk["beat"] = (rk["y"] > 0).astype(float)
    rk["m"] = per_next; rk["sym"] = u
    rows.append(rk.reset_index(drop=True))
P = pd.concat(rows, ignore_index=True)
P.to_csv(os.path.join(HERE, "combined_panel.csv.gz"), index=False)
P["comp"] = sum(SIGN[c] * (P[c] - 0.5) for c in FEATS)
# walk-forward ridge on ranks
P["year"] = P["m"].dt.year
P["ridge"] = np.nan
coefs = {}
for Y in range(2016, int(P.year.max()) + 1):
    tr, te = P[P.year < Y], P[P.year == Y]
    if te.empty: continue
    X = tr[FEATS].values - 0.5; yv = tr["y"].clip(-0.5, 0.5).values
    lam = 50.0 * len(X) / 1000
    w = np.linalg.solve(X.T @ X + lam * np.eye(len(FEATS)), X.T @ yv)
    coefs[Y] = w
    P.loc[te.index, "ridge"] = (te[FEATS].values - 0.5) @ w
T = P[P.year >= 2016].copy()
def evaluate(col, name):
    ic = T.groupby("m").apply(lambda x: x[col].corr(x["y"], method="spearman"))
    t_ic = ic.mean() / ic.std() * np.sqrt(len(ic))
    pw, port = {}, []
    for m, x in T.groupby("m"):
        top = x.nlargest(20, col); w = dict(zip(top.sym, [0.05] * 20))
        turn = sum(abs(w.get(k, 0) - pw.get(k, 0)) for k in set(w) | set(pw)) / 2; pw = w
        port.append((m, top.y.mean() - turn * 0.008, x.nsmallest(20, col).y.mean()))
    pt = pd.DataFrame(port, columns=["m", "top", "bot"]).set_index("m")
    tt = pt.top.mean() / pt.top.std() * np.sqrt(len(pt))
    yrs = pt.top.groupby(pt.index.year).sum()
    print(f"{name:28s} IC {ic.mean():+.3f} (t {t_ic:4.1f}, positive {(ic>0).mean()*100:3.0f}% of months) | top-20 after costs "
          f"{pt.top.mean()*1200:+5.1f}%/yr over the universe (t {tt:4.2f}, years + {(yrs>0).sum()}/{len(yrs)}) | bottom-20 {pt.bot.mean()*1200:+5.1f}%/yr")
    return pt
print(f"panel: {len(P)} stock-months, {P.m.nunique()} months, tested 2016-2026 ({T.m.nunique()} months)\n")
print("Single signals (rank, sign as theory says):")
for c in FEATS:
    T["_s"] = SIGN[c] * T[c]; evaluate("_s", c)
print("\nCombined:")
evaluate("comp", "A. equal-weight composite"); pr = evaluate("ridge", "B. walk-forward ridge")
T["res2"] = T.sue + T.ear; evaluate("res2", "Results Leaders (sue+ear)")
T["res_seas"] = T.sue + T.ear + T.seas; evaluate("res_seas", "results + seasonality")
T["res_seas_q"] = T.sue + T.ear + T.seas + T.fscore - T.vol; evaluate("res_seas_q", "results+seas+quality-vol")
print("\nCalibration (ridge score decile -> share of stocks that beat the market next month, avg excess):")
T["dec"] = T.groupby("m")["ridge"].transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False) + 1)
for d, x in T.groupby("dec"):
    print(f"   decile {int(d):2d}: beat {x.beat.mean()*100:4.1f}%  avg excess {x.y.mean()*100:+5.2f}%  median {x.y.median()*100:+5.2f}%")
print("\nRidge weights learned (last year), per 1.0 of rank:", {c: round(v * 100, 2) for c, v in zip(FEATS, coefs[max(coefs)])})
print("Halves (ridge top-20 over universe): 2016-20", f"{pr[pr.index.year<=2020].top.mean()*1200:+.1f}%/yr", "| 2021-26", f"{pr[pr.index.year>=2021].top.mean()*1200:+.1f}%/yr")

# 3-month view: score at month m, outcome = excess in months m, m+1, m+2 summed (same stock)
Y3 = P.set_index(["sym", "m"])["y"]
T["y3"] = [sum(Y3.get((s, m + k), np.nan) for k in range(3)) for s, m in zip(T.sym, T.m)]
print("\n3-month calibration (ridge decile -> beat the market over 3 months, avg, median):")
for d, x in T[T.y3.notna()].groupby("dec"):
    print(f"   decile {int(d):2d}: beat {(x.y3>0).mean()*100:4.1f}%  avg {x.y3.mean()*100:+5.2f}%  median {x.y3.median()*100:+5.2f}%")
T["cdec"] = T.groupby("m")["comp"].transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False) + 1)
print("composite decile 1 (worst) 3-month: beat", f"{(T[T.cdec==1].y3>0).mean()*100:.1f}%", "avg", f"{T[T.cdec==1].y3.mean()*100:+.2f}%",
      "| decile 10:", f"{(T[T.cdec==10].y3>0).mean()*100:.1f}%", f"{T[T.cdec==10].y3.mean()*100:+.2f}%")

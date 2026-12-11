"""Post-earnings drift on PSX: earnings surprise (vs a year earlier, scaled by price) x the market's reaction.

Every result 2011-2026 mapped to its reaction session (same day, or the next one after hours). Surprise
SUE = (quarter EPS - same quarter a year earlier) / share price before the result. EAR = reaction-day return.
Outcome = buy at the next open (skipped if locked at the limit), hold 20 / 60 sessions, minus tier costs, minus the
average of same-size liquid stocks bought the same day (backtest.forward 'base'). Buckets are ranked WITHIN each
year so no future information is used. Reports n, average, median, share beating, years positive, both halves,
t on calendar months (one average per month, so overlapping trades do not inflate it).
Run: python research/edge/pead.py  (needs data/history_2010.csv.gz, data/results.csv.gz)
"""
import json, os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import backtest, earnings, prices
from pipeline.signals import features

meta = json.load(open(os.path.join(ROOT, "research", "validation", "meta_shares.json")))
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
raw = raw[raw.date >= "2010-06-01"]
df = features(prices.adjust(raw), meta)
dates = pd.Series(1.0, index=pd.DatetimeIndex(sorted(df.date.unique())))
d = backtest.forward(df.copy(), dates, 2e6, backtest.DEFAULT_COST)
res = earnings.classify(pd.read_csv(os.path.join(ROOT, "data", "results.csv.gz"), parse_dates=["date"]))
res = res[res["date"] >= d["date"].min()].copy()
rowid = pd.Series(range(len(d)), index=d.index)
pos = {s: (g["date"].values, rowid[g.index].values) for s, g in d.groupby("sym", sort=False)}
R = []
for sym, dt, ah in zip(res["sym"], res["date"], res["after_hours"]):
    if sym not in pos: R.append(-1); continue
    ds, ids = pos[sym]; k = ds.searchsorted(pd.Timestamp(dt).to_datetime64(), side="right" if ah else "left")
    R.append(int(ids[k]) if k < len(ids) else -1)
res["R"] = R; res = res[res.R > 0]
res = res[d["sym"].values[res.R.values - 1] == res["sym"].values]
pre = d["c"].values[res.R.values - 1]
res["sue"] = (res["eps_q"] - res["eps_q_ly"]) / pre
res["ear"] = d["chg"].values[res.R.values]
for c in ("tier", "adtv20", "no_fill", "cost", "ret20", "base20", "bad20", "ret60", "base60", "bad60"):
    res[c] = d[c].values[res.R.values]
res = res[res.adtv20 >= 2e6]
res = res[res.sue.notna() & np.isfinite(res.sue) & res.ear.notna()]
res["sue"] = res["sue"].clip(-0.5, 0.5)
for h in (20, 60):
    ok = res[f"ret{h}"].notna() & ~res[f"bad{h}"].astype(bool) & ~res["no_fill"].astype(bool) & res[f"base{h}"].notna()
    res[f"e{h}"] = np.where(ok, res[f"ret{h}"] - res["cost"] - res[f"base{h}"], np.nan)
res["y"] = res["date"].dt.year
res["m"] = res["date"].dt.to_period("M")
res["sq"] = res.groupby("y")["sue"].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) + 1)
res["rq"] = res.groupby("y")["ear"].transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=False) + 1)
res.to_csv(os.path.join(HERE, "pead_events.csv.gz"), index=False)
if __name__ != "__main__" or os.environ.get("PEAD_ONLY_BUILD"): raise SystemExit

def st(x, col="e60"):
    x = x[x[col].notna()]
    if len(x) < 25: return f"n {len(x)}"
    mm = x.groupby("m")[col].mean(); t = mm.mean() / mm.std(ddof=1) * np.sqrt(len(mm)) if len(mm) > 2 else np.nan
    yy = x.groupby("y")[col].mean()
    a, b = x[x.y <= 2017][col].mean(), x[x.y >= 2018][col].mean()
    return (f"n {len(x):5d} avg {x[col].mean()*100:+5.1f}% med {x[col].median()*100:+5.1f}% beat {(x[col]>0).mean()*100:3.0f}% "
            f"t(month) {t:4.1f} yrs+ {(yy>0).sum()}/{len(yy)} 2011-17 {a*100:+5.1f} 2018-26 {b*100:+5.1f}")
print("All results (liquid Rs 2m+):", st(res))
print("\nSurprise quintile (1 = worst, 5 = best), 60 sessions:")
for q in range(1, 6): print(f"  SUE {q}:", st(res[res.sq == q]))
print("\nReaction tercile, 60 sessions:")
for q in range(1, 4): print(f"  EAR {q}:", st(res[res.rq == q]))
print("\nSurprise x reaction, 60 sessions:")
for q in (1, 5):
    for e in (1, 2, 3): print(f"  SUE {q} EAR {e}:", st(res[(res.sq == q) & (res.rq == e)]))
print("\n20 sessions: SUE5&EAR3", st(res[(res.sq == 5) & (res.rq == 3)], "e20"), "| SUE1&EAR1", st(res[(res.sq == 1) & (res.rq == 1)], "e20"))
print("\nBy tier, SUE 5 & EAR 3:")
for t in ("Large", "Mid", "Small", "Micro"): print(f"  {t}:", st(res[(res.sq == 5) & (res.rq == 3) & (res.tier == t)]))
print("\nRs 10m+ only:")
r10 = res[res.adtv20 >= 10e6]
print("  SUE 5 & EAR 3:", st(r10[(r10.sq == 5) & (r10.rq == 3)]))
print("  SUE 1 & EAR 1:", st(r10[(r10.sq == 1) & (r10.rq == 1)]))
print("  SUE 5 any EAR:", st(r10[r10.sq == 5]))

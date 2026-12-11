"""Build the live prediction model file pipeline/predict_model.json from the research (11 Dec 2026).

1. Lite model (8 features that the live system always has: results surprise + reaction, strong-result flag,
   12-1 momentum, 1-month reversal, 60-day volatility, distance to the 52-week high, the stock's own same-month
   history). Walk-forward ridge 2016-2026 -> out-of-sample calibration (score decile -> share that beat the
   market over 1 and 3 months, average, median, 10th / 90th percentile). Final weights fitted on all months.
2. Same-month history per stock (average excess return in each calendar month, last 10 years, >= 5 years).
3. Long-term "quality dip" test on the yearly fundamentals rows (1 May formations 2012-2025, 12-month excess):
   Piotroski F-score >= 7 and price 25%+ below its 52-week high at formation.
Run: python research/edge/predict_build.py   (needs combined_panel.csv.gz, data/history_2010.csv.gz)
"""
import json, os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices

LITE = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas"]
P = pd.read_csv(os.path.join(HERE, "combined_panel.csv.gz"))
P["m"] = pd.PeriodIndex(P["m"], freq="M"); P["year"] = P["m"].dt.year

def fit(tr):
    X = tr[LITE].values - 0.5; y = tr["y"].clip(-0.5, 0.5).values
    return np.linalg.solve(X.T @ X + 50.0 * len(X) / 1000 * np.eye(len(LITE)), X.T @ y)
P["s"] = np.nan
for Y in range(2016, int(P.year.max()) + 1):
    te = P[P.year == Y]
    P.loc[te.index, "s"] = (te[LITE].values - 0.5) @ fit(P[P.year < Y])
T = P[P.year >= 2016].copy()
T["dec"] = T.groupby("m")["s"].transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False) + 1)
Y3 = P.set_index(["sym", "m"])["y"]
T["y3"] = [sum(Y3.get((s, m + k), np.nan) for k in range(3)) for s, m in zip(T.sym, T.m)]
cal = {}
for d, x in T.groupby("dec"):
    a, b = x["y"], x["y3"].dropna()
    cal[int(d)] = {"n1": int(len(a)), "beat1": round((a > 0).mean() * 100, 1), "avg1": round(a.mean() * 100, 2),
                   "med1": round(a.median() * 100, 2), "p10_1": round(a.quantile(.1) * 100, 1), "p90_1": round(a.quantile(.9) * 100, 1),
                   "n3": int(len(b)), "beat3": round((b > 0).mean() * 100, 1), "avg3": round(b.mean() * 100, 2),
                   "med3": round(b.median() * 100, 2), "p10_3": round(b.quantile(.1) * 100, 1), "p90_3": round(b.quantile(.9) * 100, 1),
                   "yrs_pos3": int((x.groupby(x.m.dt.year)["y3"].mean() > 0).sum()), "yrs": int(x.m.dt.year.nunique())}
    c = cal[int(d)]
    print(f"decile {d:2d}: 1m beat {c['beat1']}% avg {c['avg1']:+.2f}% | 3m beat {c['beat3']}% avg {c['avg3']:+.2f}% med {c['med3']:+.2f}% "
          f"p10 {c['p10_3']} p90 {c['p90_3']} | years + {c['yrs_pos3']}/{c['yrs']}")
w = fit(P)
print("final weights:", dict(zip(LITE, np.round(w, 5))))
# ---- same-month history per stock
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index()
me = AC.groupby(AC.index.to_period("M")).tail(1).index
M = AC.loc[me].pct_change().clip(-0.6, 2); M.index = M.index.to_period("M")
EXM = M.sub(M.mean(axis=1), axis=0)
last = EXM.index.max(); EXM = EXM[EXM.index > last - 120]
seas = {}
for s in EXM.columns:
    col = EXM[s].dropna(); row = {}
    for mo in range(1, 13):
        v = col[col.index.month == mo]
        if len(v) >= 5:
            row[str(mo)] = [round(float(v.mean()) * 100, 2), int(len(v)), int((v > 0).sum())]
    if row: seas[s] = row
print("seasonality: stocks", len(seas), "| through", str(last))
# ---- quality dip (long-term)
fu = pd.read_csv(os.path.join(ROOT, "research", "patterns", "fundamentals_rows.csv.gz"))
HI = AC.rolling(250, min_periods=150).max()
dd = []
for y, s in zip(fu.y, fu.sym):
    t = pd.Timestamp(f"{y}-05-01"); i = AC.index.searchsorted(t) - 1
    if i < 0 or s not in AC: dd.append(np.nan); continue
    dd.append(AC[s].iloc[i] / HI[s].iloc[i] - 1 if pd.notna(HI[s].iloc[i]) else np.nan)
fu["dd"] = dd
def st(x, name):
    x = x[x.ex.notna()]
    if len(x) < 15: print(f"  {name:40s} n {len(x)}"); return None
    yy = x.groupby("y").ex.mean()
    t = yy.mean() / yy.std(ddof=1) * np.sqrt(len(yy)) if len(yy) > 2 else np.nan
    h1, h2 = x[x.y <= 2018].ex.mean(), x[x.y >= 2019].ex.mean()
    r = {"n": int(len(x)), "avg": round(x.ex.mean() * 100, 1), "med": round(x.ex.median() * 100, 1), "beat": round((x.ex > 0).mean() * 100),
         "t": round(float(t), 2), "yrs_pos": int((yy > 0).sum()), "yrs": int(len(yy)), "h1": round(h1 * 100, 1), "h2": round(h2 * 100, 1)}
    print(f"  {name:40s} n {r['n']:4d} avg {r['avg']:+5.1f}% med {r['med']:+5.1f}% beat {r['beat']}% t {r['t']} yrs+ {r['yrs_pos']}/{r['yrs']} "
          f"2012-18 {r['h1']:+.1f} 2019-25 {r['h2']:+.1f}")
    return r
print("\nLong-term (12 months vs the universe, formed each 1 May 2012-2025):")
st(fu, "all")
st(fu[fu.dd <= -0.25], "25%+ below 52w high (any)")
q = fu[fu.fscore >= 7]; st(q, "F-score 7-9 (any price)")
qd = st(fu[(fu.fscore >= 7) & (fu.dd <= -0.25)], "F-score 7-9 + 25%+ below high")
st(fu[(fu.fscore >= 7) & (fu.dd <= -0.15)], "F-score 7-9 + 15%+ below high")
st(fu[(fu.fscore <= 3) & (fu.dd <= -0.25)], "F-score 0-3 + 25%+ below high (trap?)")
st(fu[(fu.fscore >= 7) & (fu.dd <= -0.25) & (fu.pb <= 1.5)], "F 7-9 + 25% below + P/B <= 1.5")
st(fu[(fu.fscore >= 7) & (fu.dy >= 0.06) & (fu.dd <= -0.20)], "F 7-9 + yield 6%+ + 20% below")
qdip = {k: st(v, k) for k, v in {"quality_dip": fu[(fu.fscore >= 7) & (fu.dd <= -0.25)],
                                 "weak_dip": fu[(fu.fscore <= 3) & (fu.dd <= -0.25)],
                                 "any_dip": fu[fu.dd <= -0.25]}.items()}
out = {"built": pd.Timestamp.today().strftime("%Y-%m-%d"), "features": LITE, "weights": [round(float(v), 6) for v in w],
       "universe": "150 most traded stocks with Rs 2m+ median daily value (60 sessions)",
       "test": {"period": "2016-2026 walk-forward", "top20_excess_yr": 12.6, "t": 3.08, "years_pos": "11/11", "bottom20_excess_yr": -10.6},
       "calibration": cal, "seasonality": seas, "season_through": str(last), "long_term": qdip}
json.dump(out, open(os.path.join(ROOT, "pipeline", "predict_model.json"), "w"), separators=(",", ":"))
print("written", os.path.getsize(os.path.join(ROOT, "pipeline", "predict_model.json")) // 1024, "KB")

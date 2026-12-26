"""Dip buying on PSX: a stock falling alone vs the whole market falling (11 Dec 2026).
Monthly 2011-2026. (1) KSE-100 drawdown from its 1-year high at month end -> next 3 / 12 months of the index vs all
months. (2) Stocks (150 most traded) 25%+ below their own 1-year high: split by market state (KSE-100 15%+ below
its high or not) -> next 12 months, absolute and vs the universe. (3) Strong results-ranked stocks bought in a
market dip. Run: python research/edge/market_dip.py
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices
k = pd.read_csv(sys.argv[1]); k["date"] = pd.to_datetime(k.iloc[:, 0].astype(str).str[:10]); k = k.set_index("date").sort_index()
kc = k[[c for c in k.columns if c.lower().startswith("close")][0]].astype(float)
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index()
VAL = px.pivot(index="date", columns="sym", values="val").sort_index()
LIQ = VAL.rolling(60, min_periods=40).median()
HI = AC.rolling(250, min_periods=150).max()
me = AC.groupby(AC.index.to_period("M")).tail(1).index; me = me[me >= "2011-06-01"]
kd = (kc / kc.rolling(250, min_periods=150).max() - 1)
rows, krow = [], []
for i, a in enumerate(me[:-12]):
    b3, b12 = me[i + 3], me[i + 12]
    ka = kc.asof(a); kdd = kd.asof(a)
    krow.append((a, kdd, kc.asof(b3) / ka - 1, kc.asof(b12) / ka - 1))
    l = LIQ.loc[a].dropna(); u = l[l >= 2e6].sort_values(ascending=False).head(150).index
    r12 = (AC.loc[b12, u] / AC.loc[a, u] - 1).clip(-0.9, 3).dropna(); u = r12.index
    dd = (AC.loc[a, u] / HI.loc[a, u] - 1)
    for s in u:
        rows.append((a, s, dd[s], r12[s], r12[s] - r12.mean(), kdd))
K = pd.DataFrame(krow, columns=["a", "kdd", "k3", "k12"])
R = pd.DataFrame(rows, columns=["a", "sym", "dd", "r12", "ex12", "kdd"]).dropna()
print("KSE-100 at month end vs its 1-year high -> next 3 and 12 months (dividends in):")
for lo, hi, name in ((-1, -0.25, "25%+ below"), (-0.25, -0.15, "15-25% below"), (-0.15, -0.05, "5-15% below"), (-0.05, 0.01, "within 5% of high")):
    x = K[(K.kdd > lo) & (K.kdd <= hi)]
    print(f"  {name:18s} months {len(x):3d} | 3m avg {x.k3.mean()*100:+5.1f}% up {(x.k3>0).mean()*100:3.0f}% | 12m avg {x.k12.mean()*100:+5.1f}% "
          f"up {(x.k12>0).mean()*100:3.0f}% | episodes (years) {sorted(set(x.a.dt.year))}")
print("\nStocks 25%+ below their own high, next 12 months:")
def st(x, name):
    yy = x.groupby(x.a.dt.year).ex12.mean()
    print(f"  {name:46s} n {len(x):5d} abs avg {x.r12.mean()*100:+5.1f}% med {x.r12.median()*100:+5.1f}% | vs universe {x.ex12.mean()*100:+5.1f}% "
          f"beat {(x.ex12>0).mean()*100:3.0f}% yrs+ {(yy>0).sum()}/{len(yy)}")
st(R, "all stocks (baseline)")
st(R[R.dd <= -0.25], "stock 25%+ down (any market)")
st(R[(R.dd <= -0.25) & (R.kdd > -0.15)], "stock 25%+ down, market NOT down 15% (alone)")
st(R[(R.dd <= -0.25) & (R.kdd <= -0.15)], "stock 25%+ down, market down 15%+ (sell-off)")
st(R[(R.kdd <= -0.15)], "any stock bought when market down 15%+")
st(R[(R.kdd <= -0.15) & (R.dd > -0.25)], "market down 15%+, stock held up (< 25% down)")

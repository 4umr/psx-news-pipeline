"""Do charts and money flow warn before a shock, and does a weekly close under the year's low mean a deeper fall?
Global signs are used one day late (known at the PSX open). Needs data/kse_ohlc.pkl, data/iran_war.pkl, data/history_2010.csv.gz."""
import sys, warnings
warnings.filterwarnings("ignore"); sys.path.insert(0, ".")
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
from pipeline.common import http
K = pd.read_pickle("data/kse_ohlc.pkl")["c"].astype(float); K.index = pd.to_datetime(K.index)
i2 = pd.read_pickle("data/iran_war.pkl")["idx"]; K = pd.concat([K, i2[i2.index > K.index[-1]]]); K = K[~K.index.duplicated()]
def y(s):
    r = http().get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1230768000&period2=1799000000&interval=1d", timeout=30).json()["chart"]["result"][0]
    return pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s").normalize()).dropna()
with ThreadPoolExecutor(4) as t: B, SP, VX, G = t.map(y, ["BZ=F", "%5EGSPC", "%5EVIX", "GC=F"])
g = lambda s: s.shift(1).reindex(K.index, method="ffill")          # noqa: E731
h = pd.read_csv("data/history_2010.csv.gz"); print(h.columns.tolist())
h["date"] = pd.to_datetime(h["date"]); vc = "v" if "v" in h else "volume"; cc = "c" if "c" in h else "close"
V = (h[vc] * h[cc]).groupby(h["date"]).sum().reindex(K.index); print("value data", V.dropna().index[0].date(), V.dropna().index[-1].date())
r = K.pct_change()
dist = ((r <= -.005) & (V > V.shift(1))).astype(float).where(V.notna()).rolling(20).sum()
sig = {"KSE closes at a 20-day low": K <= K.rolling(20).min(), "KSE closes at a 50-day low": K <= K.rolling(50).min(),
       "KSE under its 50-day average": K < K.rolling(50).mean(), "5+ heavy selling days in 20": dist >= 5,
       "Brent up 10% in 10 days": g(B.pct_change(10)) >= .10, "Brent up 5% in a day": g(B.pct_change()) >= .05,
       "US S&P at a 50-day low": g((SP <= SP.rolling(50).min()).astype(float)) == 1, "VIX up 30% in 10 days": g(VX.pct_change(10)) >= .30,
       "Gold up 5% in 10 days": g(G.pct_change(10)) >= .05}
fwd = pd.concat([K.shift(-n) for n in range(1, 11)], axis=1).min(axis=1) / K - 1; f20 = K.shift(-20) / K - 1
ok = (K.index >= "2011-01-01") & fwd.notna() & f20.notna(); C = fwd <= -.05
def first(s, gap=10):                                                 # one case per 10 sessions
    o, j = [], -99
    for i, v in enumerate(s.to_numpy()):
        if v and ok[i] and i - j >= gap: o.append(i); j = i
    return o
every = [i for i in range(len(K)) if ok[i]]
print(f"normal day: fell 5%+ within 10 sessions {C.iloc[every].mean():.0%}, next 20 sessions avg {f20.iloc[every].mean():+.1%}")
for n, s in sig.items():
    c = first(s.fillna(False).astype(bool)); print(f"{n:32} cases {len(c):4}  then fell 5%+ {C.iloc[c].mean():.0%}  false alarms {1-C.iloc[c].mean():.0%}  next 20 avg {f20.iloc[c].mean():+.1%}")
n_ = sum(s.fillna(False).astype(int) for s in sig.values())
for k in (3, 4, 5): c = first(n_ >= k); print(f"{k}+ signs together: cases {len(c)} fell 5%+ {C.iloc[c].mean():.0%} next 20 {f20.iloc[c].mean():+.1%}")
print("\nsigns on at the last close BEFORE each shock")
for e, d in {"12-day war": "2025-06-13", "War 28 Feb": "2026-03-02", "8 Jul": "2026-07-08", "13 Jul": "2026-07-13", "23 Jul": "2026-07-23", "10 Sep": "2026-09-10", "30 Oct": "2026-10-30", "17 Dec": "2026-12-17", "NOW (1 Jan close)": "2030-01-01"}.items():
    i = K.index.searchsorted(pd.Timestamp(d)) - 1; print(f"{e:18} {K.index[i].date()} {[n for n, s in sig.items() if bool(s.fillna(False).iloc[i])]}  KSE 10d {K.iloc[i]/K.iloc[i-10]-1:+.1%}")
W = K.resample("W-FRI").last().dropna(); print("\nlowest weekly closes, 12 months\n", W["2026-01-01":].nsmallest(5).round(0).to_string())
print("weekly lows since 2025-05", W["2025-05-01":"2025-12-31"].tail(28).round(0).to_dict().__repr__()[:1500])
low = W.shift(1).rolling(52).min(); br = W < low; L = []
j = -99
for i, v in enumerate(br.to_numpy()):
    if v and i - j >= 13: L.append(i); j = i
print("weekly close under the 52-week low, one case per 13 weeks:", len(L))
for i in L: print(W.index[i].date(), round(W.iloc[i]), " ".join(f"{n}w {W.iloc[min(i+n,len(W)-1)]/W.iloc[i]-1:+.0%}" for n in (4, 13, 26, 52)), f"lowest in 26w {W.iloc[i:i+27].min()/W.iloc[i]-1:+.0%}")

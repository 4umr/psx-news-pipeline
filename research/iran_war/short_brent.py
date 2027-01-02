"""Shorting Brent at the close of a jump day or the first session after a shock (front-month, roll gaps included)."""
import sys; sys.path.insert(0, ".")
import numpy as np, pandas as pd
from pipeline.common import http
r = http().get("https://query1.finance.yahoo.com/v8/finance/chart/BZ=F?period1=1230768000&period2=1799000000&interval=1d", timeout=30).json()["chart"]["result"][0]
b = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s").normalize()).dropna(); c = b.pct_change()
def line(n, I):
    o = []
    for k in (1, 5, 20):
        x = np.array([-(b.iloc[i + k] / b.iloc[i] - 1) for i in I if i + k < len(b)]); o.append(f"{k}s avg {x.mean():+.1%} won {(x > 0).mean():.0%}")
    w = [-(b.iloc[i:i + 21].max() / b.iloc[i] - 1) for i in I if i + 20 < len(b)]; print(f"{n:34} {len(I):3} | " + " | ".join(o) + f" | worst point in 20s: middle {np.median(w):+.1%} worst {min(w):+.1%}")
def gap(m, g=5):
    o, j = [], -99
    for i, v in enumerate(m.to_numpy()):
        if v and i - j >= g: o.append(i); j = i
    return o
line("after +5% days, since 2009", gap(c >= .05)); line("after +5% days, 2026 war", [i for i in gap(c >= .05) if b.index[i] >= pd.Timestamp("2026-02-28")]); line("after +8% days, since 2009", gap(c >= .08))
for n, d in (("12-day war", "2025-06-13"), ("War starts", "2026-03-02"), ("8 Jul", "2026-07-08"), ("13 Jul", "2026-07-13"), ("10 Sep", "2026-09-10"), ("17 Dec", "2026-12-17")):
    i = b.index.searchsorted(pd.Timestamp(d)); print(f"{n:12} first close {b.iloc[i]:.2f} ", " ".join(f"{k}s short {-(b.iloc[min(i+k,len(b)-1)]/b.iloc[i]-1):+.0%}" for k in (1, 5, 20)), f"highest in 20s {b.iloc[i:i+21].max():.2f}")

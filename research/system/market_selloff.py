"""When the whole market falls: KSE-100 X% below its 52-week high -> what came next? (12 Dec 2026)
Daily KSE-100 2008-2026 (scstrade). For each threshold, the first day of each episode (an episode ends when the
index makes a new 52-week high), returns 3 / 6 / 12 months later; plus all days below the threshold vs all days.
Also: does adding during a sell-off beat waiting for the trend filter to turn back up?
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline.sources import scs
idx = pd.DataFrame(scs.index_history(days=7000)); idx["date"] = pd.to_datetime(idx["date"]).dt.tz_localize(None).dt.normalize()
K = idx.set_index("date")["kse_index_close"].astype(float).sort_index(); K = K[~K.index.duplicated()]
print(f"KSE-100 {K.index.min():%Y-%m-%d} to {K.index.max():%Y-%m-%d}, {len(K)} days")
hi = K.rolling(250, min_periods=120).max(); dd = K / hi - 1
f = {h: K.shift(-h) / K - 1 for h in (63, 126, 250)}
print("All days:", "  ".join(f"{h}d avg {f[h].mean()*100:+5.1f}% up {(f[h] > 0).mean()*100:3.0f}%" for h in f))
for thr in (0.10, 0.15, 0.20, 0.25, 0.30):
    below = dd <= -thr
    first, eps, inep = [], [], False
    for t, b in below.items():
        if b and not inep: first.append(t); inep = True
        if inep and dd[t] >= -0.001: inep = False
    print(f"\n{int(thr*100)}% below the 52-week high: {below.sum()} days, {len(first)} episodes "
          f"({', '.join(f'{t:%b %Y}' for t in first)})")
    print("  all such days:", "  ".join(f"{h}d avg {f[h][below].mean()*100:+5.1f}% up {(f[h][below] > 0).mean()*100:3.0f}%" for h in f))
    for t in first:
        print(f"   {t:%d %b %Y}: index {K[t]:,.0f}; 3m {f[63].get(t, np.nan)*100:+6.1f}%  6m {f[126].get(t, np.nan)*100:+6.1f}%  "
              f"12m {f[250].get(t, np.nan)*100:+6.1f}%;  further fall from here {(K[t:].iloc[:250].min()/K[t]-1)*100:+6.1f}%")

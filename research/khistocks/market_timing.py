"""Market-level footprints from Karachi Stocks, tested against the KSE-100 (Umer, 9 Dec 2026: "what edge can we get
from the khistocks research website, take that edge"). The stock-level footprints (MTS, futures, delivery) were
tested on 8 Dec (docs/smart-money.md). Not tested before: the same data added up for the WHOLE market, and the
Karachi Stocks index P/E, as a market-timing signal.
  python research/khistocks/market_timing.py     (repo root; needs data/khi_stock, data/history_2010.csv.gz, network for the index)
Point in time: each feature uses only data up to that day; buckets use a trailing 250-session percentile."""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
from pipeline.sources import khi, scs  # noqa: E402

h = pd.read_csv("data/history_2010.csv.gz", usecols=["date", "sym", "c", "v"], parse_dates=["date"])
h["val"] = h["c"] * h["v"]
# market: KSE-100 close (scstrade index history)
rows = scs.index_history(days=6000)
idx = pd.Series({pd.Timestamp(r["date"]).tz_localize(None).normalize(): float(r["kse_index_close"]) for r in rows}).sort_index()
idx = idx[~idx.index.duplicated()]
fwd = {k: idx.shift(-k) / idx - 1 for k in (20, 60, 120)}

# ---- build market-wide series from the stock files
dv, mt, fu = [], [], []
for f in glob.glob("data/khi_stock/*.json"):
    s = os.path.basename(f)[:-5]
    d = json.load(open(f))
    if d.get("deliv") and len(d["deliv"]) > 100:
        dv.append(pd.Series({pd.Timestamp(a): b for a, b in d["deliv"]}, name=s))
    if d.get("mts") and len(d["mts"]) > 100:
        mt.append(pd.Series({pd.Timestamp(r["date"]): r["net_amt"] for r in d["mts"]}, name=s))
    if d.get("fut") and len(d["fut"]) > 100:
        x = pd.DataFrame(d["fut"]); x["date"] = pd.to_datetime(x["date"])
        fu.append(x.groupby("date")["oi_rs"].sum().rename(s))
DV, MT, FU = pd.concat(dv, axis=1).sort_index(), pd.concat(mt, axis=1).sort_index(), pd.concat(fu, axis=1).sort_index()
print(f"stocks with delivery {DV.shape[1]}, MTS {MT.shape[1]}, futures {FU.shape[1]}")
val = h.pivot_table(index="date", columns="sym", values="val")
feat = pd.DataFrame(index=idx.index)
feat["deliv"] = DV.reindex(idx.index).mean(axis=1)                         # average delivered share of volume
feat["deliv20"] = feat["deliv"].rolling(20).mean()
ok = [c for c in MT.columns if c in val.columns]
feat["mts"] = MT[ok].reindex(idx.index).ffill().sum(axis=1, min_count=5)
feat["mts_chg"] = feat["mts"] / feat["mts"].shift(20) - 1                  # 20-session change of margin financing
okf = [c for c in FU.columns if c in val.columns]
fut = FU[okf].reindex(idx.index).ffill().sum(axis=1, min_count=5)
feat["fut_rel"] = fut / val[okf].reindex(idx.index).sum(axis=1).rolling(20).mean()   # futures OI in days of value traded
try:
    pe = pd.Series({pd.Timestamp(d): p for d, c, p in khi.index_pe("Brindex100", "2010-01-01")}).sort_index()
    feat["pe"] = pe.reindex(idx.index).ffill()
except Exception as e:  # noqa: BLE001
    print("index P/E unavailable:", e)


def pct_rank(s: pd.Series, n: int = 250) -> pd.Series:
    """Percentile of today's value among the previous n sessions (point in time)."""
    return s.rolling(n, min_periods=120).apply(lambda w: (w[:-1] < w[-1]).mean(), raw=True)


print("\nKSE-100 forward return by tercile of the feature's trailing-250-session percentile (every 20th session sampled)")
print(f"{'feature':12s} {'bucket':7s} {'n':>4s} {'fwd20':>7s} {'up20':>5s} {'fwd60':>7s} {'up60':>5s} {'fwd120':>7s}   halves fwd60 (first/second)")
for name in ("deliv20", "mts_chg", "fut_rel", "pe"):
    if name not in feat or feat[name].dropna().empty:
        continue
    pr = pct_rank(feat[name]).dropna()
    df = pd.DataFrame({"p": pr, "f20": fwd[20], "f60": fwd[60], "f120": fwd[120]}).dropna(subset=["p", "f60"])
    df = df.iloc[::20]
    df["b"] = pd.cut(df["p"], [-0.01, 1 / 3, 2 / 3, 1.01], labels=["low", "mid", "high"])
    base = df["f60"].mean()
    mid_date = df.index[len(df) // 2]
    for b in ("low", "mid", "high"):
        x = df[df["b"] == b]
        a, c2 = x[x.index < mid_date]["f60"].mean(), x[x.index >= mid_date]["f60"].mean()
        print(f"{name:12s} {b:7s} {len(x):4d} {x['f20'].mean() * 100:+6.1f}% {(x['f20'] > 0).mean() * 100:4.0f}% "
              f"{x['f60'].mean() * 100:+6.1f}% {(x['f60'] > 0).mean() * 100:4.0f}% {x['f120'].mean() * 100:+6.1f}%   "
              f"{a * 100:+5.1f} / {c2 * 100:+5.1f}")
    lo, hi = df[df["b"] == "low"]["f60"], df[df["b"] == "high"]["f60"]
    t = (hi.mean() - lo.mean()) / np.sqrt(hi.var() / max(len(hi), 1) + lo.var() / max(len(lo), 1))
    print(f"{'':12s} high minus low (60 sessions): {(hi.mean() - lo.mean()) * 100:+.1f}%, rough t {t:.1f}, all samples average {base * 100:+.1f}%, "
          f"{len(df)} samples = {len(df) * 20 / 250:.1f} years\n")
if "pe" in feat:
    p = feat["pe"].dropna()
    print("Index P/E now", round(p.iloc[-1], 2), "range", round(p.min(), 2), "-", round(p.max(), 2), "from", p.index[0].date())
    for lo_, hi_ in ((0, 5), (5, 6), (6, 7), (7, 8), (8, 99)):
        m = (feat["pe"] >= lo_) & (feat["pe"] < hi_)
        x = pd.DataFrame({"f60": fwd[60], "f120": fwd[120]})[m].dropna().iloc[::10]
        if len(x):
            print(f"  P/E {lo_}-{hi_}: {len(x)} samples, next 60 sessions {x['f60'].mean() * 100:+.1f}%, next 120 {x['f120'].mean() * 100:+.1f}%, up {(x['f60'] > 0).mean() * 100:.0f}%")

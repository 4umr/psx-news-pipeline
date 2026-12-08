"""Is there a price a PSX stock is pulled to ("magnet")? Candidates, all point in time:
MA20, MA50, MA200, POC (120-session volume-at-price peak), 52-week VWAP, nearest unfilled gap, nearest round number.
Test per weekly stock-day (liquid Rs 2m+/day), level 2-15% away:
  touch rate within 20 sessions vs a MIRROR level at the same distance on the other side (same stock, same day);
  return toward the level vs same-tier liquid stocks (20 sessions). Both halves of the data, by year.
Usage: python magnet.py hist.csv.gz meta.json"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/psx-news-pipeline")
from pipeline import prices, signals  # noqa: E402

H = 20
df = prices.adjust(prices.load(__import__("pathlib").Path(sys.argv[1])))
meta = json.load(open(sys.argv[2]))
df = signals.features(df, None)
# size proxy: rank by 20-day value traded each day (no historical share counts here)
df["rank"] = df.groupby("date")["adtv20"].rank(ascending=False)
df["tier"] = df["rank"].map(signals._tier)
df = df[df["date"] >= "2010-01-01"].reset_index(drop=True)
g = df.groupby("sym", sort=False)
df["ma20"] = g["ac"].transform(lambda s: s.rolling(20).mean())
df["ma200"] = df["sma200"]
df["ma50"] = df["sma50"]
vv = df["v"].astype(float)
num = (df["ac"] * vv).groupby(df["sym"]).transform(lambda s: s.rolling(250, min_periods=200).sum())
den = vv.groupby(df["sym"]).transform(lambda s: s.rolling(250, min_periods=200).sum())
df["vwap250"] = num / den
# forward extremes over the next H sessions (adjusted)
fh = pd.concat([g["ah"].shift(-k) for k in range(1, H + 1)], axis=1).max(axis=1)
fl = pd.concat([g["al"].shift(-k) for k in range(1, H + 1)], axis=1).min(axis=1)
df["fh"], df["fl"] = fh, fl
df["fret"] = g["ac"].shift(-H) / df["ac"] - 1
bad = g["bad"].cumsum()
df["fbad"] = (bad.groupby(df["sym"]).shift(-H) - bad) > 0
exf = (df["exf"] < 0.999).astype(int).groupby(df["sym"]).cumsum()
df["fex"] = (exf.groupby(df["sym"]).shift(-H) - exf) > 0      # an ex-date inside the window (raw != adjusted)
liq = (df["adtv20"] >= 2e6) & df["fret"].notna() & ~df["fbad"] & df["fh"].notna()
base = df[liq].groupby(["date", "tier"])["fret"].mean().rename("fbase")
df = df.join(base, on=["date", "tier"])

# POC, gaps, round numbers: per stock loops on weekly sample days
df["sample"] = (df.groupby("sym").cumcount() % 5 == 0) & liq
poc = np.full(len(df), np.nan)
gap = np.full(len(df), np.nan)
for sym, sub in df.groupby("sym", sort=False):
    idx = sub.index.values
    c, v, h, l = sub["ac"].values, (sub["ac"] * sub["v"]).values, sub["ah"].values, sub["al"].values
    samp = sub["sample"].values
    open_gaps: list[float] = []   # fill levels of gaps not yet filled
    for i in range(1, len(sub)):
        # gap up: today's low above yesterday's high -> fill level = yesterday's high; down mirror
        if l[i] > h[i - 1] * 1.005:
            open_gaps.append(h[i - 1])
        elif h[i] < l[i - 1] * 0.995:
            open_gaps.append(l[i - 1])
        open_gaps = [x for x in open_gaps if not (l[i] <= x <= h[i])][-30:]
        if samp[i]:
            if open_gaps:
                gap[idx[i]] = min(open_gaps, key=lambda x: abs(x / c[i] - 1))
            if i >= 120:
                cc, vv_ = c[i - 119:i + 1], v[i - 119:i + 1]
                lo, hi = cc.min(), cc.max()
                if hi > lo:
                    edges = np.linspace(lo, hi, 31)
                    b = np.clip(np.digitize(cc, edges) - 1, 0, 29)
                    val = np.bincount(b, weights=vv_, minlength=30)
                    k = int(val.argmax())
                    poc[idx[i]] = (edges[k] + edges[k + 1]) / 2
df["poc"], df["gap"] = poc, gap
# round numbers on the RAW price grid (what traders see); only windows without an ex-date
step = 10 ** np.floor(np.log10(df["c"].clip(lower=1))) / 2
up_r, dn_r = np.ceil(df["c"] / step) * step, np.floor(df["c"] / step) * step
near = np.where((up_r - df["c"]) < (df["c"] - dn_r), up_r, dn_r)
df["round"] = (near / df["c"]) * df["ac"]          # same level on the adjusted scale
df.loc[df["fex"], "round"] = np.nan

S = df[df["sample"] & df["fbase"].notna()].copy()
S["half"] = np.where(S["date"] < "2018-01-01", "2010-17", "2018-26")
out = []
for name in ("ma20", "ma50", "ma200", "poc", "vwap250", "gap", "round"):
    L = S[name]
    d = L / S["ac"] - 1
    m = d.abs().between(0.02, 0.15) & L.notna()
    x = S[m].copy()
    dd = d[m]
    above = dd > 0
    mirror = x["ac"] * (1 - dd)
    lv = x[name]
    touch = np.where(above, x["fh"] >= lv, x["fl"] <= lv)
    mtouch = np.where(above, x["fl"] <= mirror, x["fh"] >= mirror)
    toward = np.sign(dd) * (x["fret"] - x["fbase"])
    x = x.assign(touch=touch, mtouch=mtouch, toward=toward, above=above, dist=dd.abs())
    for side, y in (("above", x[x["above"]]), ("below", x[~x["above"]]), ("all", x)):
        if len(y) < 200:
            continue
        yrs = y.groupby(y["date"].dt.year).apply(lambda z: z["touch"].mean() - z["mtouch"].mean())
        r = {"level": name, "side": side, "n": len(y), "dist": y["dist"].median() * 100,
             "touch%": y["touch"].mean() * 100, "mirror%": y["mtouch"].mean() * 100,
             "pull pts": (y["touch"].mean() - y["mtouch"].mean()) * 100,
             "yrs+": f"{(yrs > 0).sum()}/{len(yrs)}",
             "toward%": y["toward"].mean() * 100, "toward_med": y["toward"].median() * 100}
        for hlf, z in y.groupby("half"):
            r[f"pull {hlf}"] = (z["touch"].mean() - z["mtouch"].mean()) * 100
            r[f"toward {hlf}"] = z["toward"].mean() * 100
        out.append(r)
    # by distance band, all sides
    for lo, hi in ((0.02, 0.05), (0.05, 0.10), (0.10, 0.15)):
        y = x[x["dist"].between(lo, hi)]
        if len(y) >= 200:
            out.append({"level": name, "side": f"dist {lo*100:.0f}-{hi*100:.0f}%", "n": len(y), "dist": y["dist"].median() * 100,
                        "touch%": y["touch"].mean() * 100, "mirror%": y["mtouch"].mean() * 100,
                        "pull pts": (y["touch"].mean() - y["mtouch"].mean()) * 100, "toward%": y["toward"].mean() * 100,
                        "toward_med": y["toward"].median() * 100})
R = pd.DataFrame(out)
pd.set_option("display.width", 250)
print(R.round(1).to_string(index=False))
S.to_pickle(sys.argv[1] + ".S.pkl")

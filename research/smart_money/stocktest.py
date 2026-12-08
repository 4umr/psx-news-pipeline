"""Stock-level footprints of leveraged / speculative vs patient money on PSX (Karachi Stocks history, 2021-2026):
- MTS (Margin Trading System: brokers' clients buying on borrowed money, mostly individuals): shares financed,
  change over 20 sessions in days of average volume;
- deliverable futures open interest (Rs, all contracts), change over 20 sessions in days of average value traded;
- delivered share of traded volume (settlement %): 20-session average vs its own 120-session average.
Weekly samples (Fridays), liquid Rs 2m+, next open, 20 / 60 sessions vs same-size liquid stocks, before costs.
Halves 2021-23 / 2024-26. Usage (repo root): python research/smart_money/stocktest.py data/history_2010.csv.gz data/khi_stock"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
from pipeline import prices, signals  # noqa: E402

df = prices.adjust(prices.load(Path(sys.argv[1])))
df = df[df["date"] >= "2020-06-01"]
df = signals.features(df, None)
df["rank"] = df.groupby("date")["adtv20"].rank(ascending=False)
df["tier"] = df["rank"].map(signals._tier)
g = df.groupby("sym", sort=False)
entry = g["ao"].shift(-1)
n_o, n_h, n_l = g["o"].shift(-1), g["h"].shift(-1), g["l"].shift(-1)
n_ref, n_lim = g["c"].shift(-1) / (1 + g["chg"].shift(-1)), g["limit"].shift(-1)
df["no_fill"] = (n_o >= n_ref * (1 + n_lim - 0.006)) & (n_h <= n_l)
bad = g["bad"].cumsum()
liq = df["adtv20"] >= 2e6
for h in (20, 60):
    df[f"r{h}"] = g["ac"].shift(-h) / entry - 1
    fb = (bad.groupby(df["sym"]).shift(-h) - bad) > 0
    ok = liq & df[f"r{h}"].notna() & ~fb
    base = df[ok].groupby(["date", "tier"])[f"r{h}"].mean().rename(f"b{h}")
    df = df.join(base, on=["date", "tier"])
    df[f"x{h}"] = (df[f"r{h}"] - df[f"b{h}"]).where(ok & ~df["no_fill"])
df["ret20"] = g["ac"].transform(lambda s: s / s.shift(20) - 1)
df["vol20"] = g["v"].transform(lambda s: s.rolling(20, min_periods=10).mean())

parts = []
for f in os.listdir(sys.argv[2]):
    sym = f[:-5]
    d = json.load(open(os.path.join(sys.argv[2], f)))
    m = pd.DataFrame(d.get("mts") or [])
    if len(m):
        m = m.groupby("date")["net_vol"].sum().rename("mts")
    fu = pd.DataFrame(d.get("fut") or [])
    if len(fu):
        fu = fu.groupby("date")["oi_rs"].sum().rename("foi")
    dv = (pd.DataFrame(d.get("deliv"), columns=["date", "deliv"]).groupby("date")["deliv"].last()
          if d.get("deliv") else None)
    cols = [x for x in (m if len(m) else None, fu if len(fu) else None, dv) if x is not None]
    if not cols:
        continue
    x = pd.concat(cols, axis=1)
    x.index = pd.to_datetime(x.index)
    x["sym"] = sym
    parts.append(x.reset_index().rename(columns={"index": "date"}))
F = pd.concat(parts)
df = df.merge(F, on=["sym", "date"], how="left")
g = df.groupby("sym", sort=False)
for c in ("mts", "foi"):
    if c in df:
        df[c] = g[c].transform(lambda s: s.ffill(limit=3))
df["has_mts"] = df["mts"].notna()
df["mts_chg"] = (df["mts"] - g["mts"].shift(20)) / df["vol20"]          # days of volume newly financed
df["foi_chg"] = (df["foi"] - g["foi"].shift(20)) / df["adtv20"]          # days of value traded in new futures OI
df["deliv20"] = g["deliv"].transform(lambda s: s.rolling(20, min_periods=12).mean())
df["deliv120"] = g["deliv"].transform(lambda s: s.rolling(120, min_periods=60).mean())
df["deliv_d"] = df["deliv20"] - df["deliv120"]
W = df[(df["date"].dt.weekday == 4) & liq & (df["date"] >= "2021-06-01")].copy()
for c in ("mts_chg", "foi_chg", "deliv_d", "deliv20"):
    W[c + "_q"] = W.groupby("date")[c].rank(pct=True)
print("stock-weeks", len(W), "with MTS", W["mts"].notna().sum(), "with futures", W["foi"].notna().sum(),
      "with delivery", W["deliv20"].notna().sum())


def report(name, r):
    r = r.dropna(subset=["x60"])
    if len(r) < 30:
        print(f"{name:62s} n {len(r)} (too few)")
        return
    yrs = r.groupby(r["date"].dt.year)["x60"].mean()
    h1, h2 = r[r["date"] < "2024-01-01"]["x60"].mean() * 100, r[r["date"] >= "2024-01-01"]["x60"].mean() * 100
    per = r.groupby("date")["x60"].mean()
    per = per.iloc[::12]   # ~non-overlapping 60-session windows
    t = per.mean() / (per.std() / np.sqrt(len(per))) if len(per) > 3 else np.nan
    print(f"{name:62s} n {len(r):5d}  20s {r['x20'].mean()*100:+5.1f}%  60s {r['x60'].mean()*100:+5.1f}% "
          f"(med {r['x60'].median()*100:+5.1f}%, beat {(r['x60']>0).mean()*100:3.0f}%, t~ {t:+4.1f})  "
          f"halves {h1:+5.1f} / {h2:+5.1f}  yrs+ {(yrs>0).sum()}/{len(yrs)}")


M = W[W["has_mts"]]
report("all MTS-eligible stock-weeks (yardstick)", M)
report("MTS build-up top 10% (leveraged buyers piling in)", M[M["mts_chg_q"] > 0.9])
report("MTS build-up top 10% + price up 15%+ in 20 sessions", M[(M["mts_chg_q"] > 0.9) & (M["ret20"] > 0.15)])
report("price up 15%+ in 20 sessions, MTS NOT building (bottom half)", M[(M["mts_chg_q"] <= 0.5) & (M["ret20"] > 0.15)])
report("MTS unwinding bottom 10% (forced / tired sellers)", M[M["mts_chg_q"] <= 0.1])
report("MTS unwinding bottom 10% + price down 15%+", M[(M["mts_chg_q"] <= 0.1) & (M["ret20"] < -0.15)])
report("price down 15%+ in 20 sessions (all, yardstick for the line above)", M[M["ret20"] < -0.15])
FU = W[W["foi"].notna()]
report("all futures stock-weeks (yardstick)", FU)
report("futures OI build-up top 10%", FU[FU["foi_chg_q"] > 0.9])
report("futures OI build-up top 10% + price up 15%+", FU[(FU["foi_chg_q"] > 0.9) & (FU["ret20"] > 0.15)])
report("futures OI falling bottom 10%", FU[FU["foi_chg_q"] <= 0.1])
D = W[W["deliv_d"].notna()]
report("all stock-weeks with delivery data (yardstick)", D)
report("delivered share rising (top 20% vs own 120-day)", D[D["deliv_d_q"] > 0.8])
report("delivered share falling (bottom 20%)", D[D["deliv_d_q"] <= 0.2])
report("price up 15%+ AND delivery falling (speculative rally)", D[(D["ret20"] > 0.15) & (D["deliv_d_q"] <= 0.3)])
report("price up 15%+ AND delivery rising (accumulation rally)", D[(D["ret20"] > 0.15) & (D["deliv_d_q"] > 0.7)])
report("price up 15%+ (all, yardstick)", D[D["ret20"] > 0.15])
report("highest delivered share (top 20% of the market)", D[D["deliv20_q"] > 0.8])
report("lowest delivered share (bottom 20%, day-trader stocks)", D[D["deliv20_q"] <= 0.2])
T = W[W["has_mts"] & W["deliv_d"].notna()]
report("TRAP: up 15%+, MTS build-up top 30%, delivery falling", T[(T["ret20"] > 0.15) & (T["mts_chg_q"] > 0.7) & (T["deliv_d_q"] <= 0.3)])
report("CLEAN: up 15%+, MTS not building, delivery rising", T[(T["ret20"] > 0.15) & (T["mts_chg_q"] <= 0.5) & (T["deliv_d_q"] > 0.7)])
# the live rule uses fixed thresholds (the weekly 90th percentiles' median): MTS +0.4 days of volume, futures +0.5 days
report("LIVE RULE: up 15%+ and MTS shares financed +0.4 days of volume (20 sessions)", M[(M["ret20"] > 0.15) & (M["mts_chg"] >= 0.4)])
report("LIVE RULE: up 15%+ and futures OI +0.5 days of value traded", FU[(FU["ret20"] > 0.15) & (FU["foi_chg"] >= 0.5)])
E = W[(W["ret20"] > 0.15) & ((W["mts_chg"] >= 0.4) | (W["foi_chg"] >= 0.5))]
report("LIVE RULE: either", E)
report("  either, large caps (top 30)", E[E["tier"] == "Large"])
report("  either, mid / small", E[E["tier"] != "Large"])
report("up 15%+, MTS-or-futures stock, NEITHER building (control)",
       W[(W["ret20"] > 0.15) & (W["has_mts"] | W["foi"].notna()) & ~((W["mts_chg"] >= 0.4) | (W["foi_chg"] >= 0.5))])
W.to_pickle(Path(sys.argv[2]).parent / "smart_stock_samples.pkl")

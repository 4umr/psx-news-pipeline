"""Event studies 2010-2026, liquid Rs 2m+/day, entry next session's open (no-fill skip), outcome after 20 and 60
sessions minus the same-size (value-traded rank) liquid stocks bought and sold the same days, before costs.
A) Dividends (results announcements, cash dividend % of face value summed per fiscal year):
   skip (paid last year, nothing this year; split by profit / loss), cut (< 2/3 of last year), raise (> 1.1x),
   3 raises in a row, resumed after a skip; interim skipped (paid at the same quarter last year, not now).
   Split / bonus between the two years (adjustment factor < 0.9) -> growth comparisons dropped.
B) 20-day average: stretched 10%+ above / below it, crossing above / below with it rising / falling, and
   good results (+50% / turnaround) + up 3% split by where the price was vs the 20-day the day before.
Usage: python divma.py hist.csv.gz results.csv.gz"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/psx-news-pipeline")
from pipeline import prices, signals  # noqa: E402

df = prices.adjust(prices.load(Path(sys.argv[1])))
df = signals.features(df, None)
df["rank"] = df.groupby("date")["adtv20"].rank(ascending=False)
df["tier"] = df["rank"].map(signals._tier)
g = df.groupby("sym", sort=False)
df["ma20"] = g["ac"].transform(lambda s: s.rolling(20).mean())
df["ma20_5"] = g["ma20"].shift(5)
entry = g["ao"].shift(-1)
n_o, n_h, n_l = g["o"].shift(-1), g["h"].shift(-1), g["l"].shift(-1)
n_ref, n_lim = g["c"].shift(-1) / (1 + g["chg"].shift(-1)), g["limit"].shift(-1)
df["no_fill"] = (n_o >= n_ref * (1 + n_lim - 0.006)) & (n_h <= n_l)
bad = g["bad"].cumsum()
liq = df["adtv20"] >= 2e6
for h in (20, 60):
    df[f"r{h}x"] = g["ac"].shift(-h) / entry - 1
    fb = (bad.groupby(df["sym"]).shift(-h) - bad) > 0
    ok = liq & df[f"r{h}x"].notna() & ~fb
    base = df[ok].groupby(["date", "tier"])[f"r{h}x"].mean().rename(f"b{h}")
    df = df.join(base, on=["date", "tier"])
    df[f"x{h}"] = (df[f"r{h}x"] - df[f"b{h}"]).where(ok & ~df["no_fill"])
df = df[df["date"] >= "2010-01-01"]


def report(name, rows):
    rows = rows.dropna(subset=["x60"])
    rows = rows[rows["date"] < "2026-09-01"]
    if len(rows) < 15:
        print(f"{name:52s} n {len(rows)} (too few)")
        return
    yrs = rows.groupby(rows["date"].dt.year)["x60"].mean()
    h1 = rows[rows["date"] < "2018-01-01"]["x60"].mean() * 100
    h2 = rows[rows["date"] >= "2018-01-01"]["x60"].mean() * 100
    t = rows["x60"].mean() / (rows["x60"].std() / np.sqrt(len(rows)))
    print(f"{name:52s} n {len(rows):5d}  20s {rows['x20'].mean()*100:+5.1f}%  60s {rows['x60'].mean()*100:+5.1f}% "
          f"(median {rows['x60'].median()*100:+5.1f}%, beat {(rows['x60'] > 0).mean()*100:3.0f}%, t {t:+4.1f})  "
          f"halves {h1:+5.1f} / {h2:+5.1f}  years+ {(yrs > 0).sum()}/{len(yrs)}")


# ------------------------------------------------------------ dividends
res = pd.read_csv(sys.argv[2])
res["date"] = pd.to_datetime(res["date"], errors="coerce")
res = res[(res["date"] >= "2009-06-01")].dropna(subset=["yy"])
res["kind"] = res["kind"].replace({"1HY": "HY", "1H": "HY"})
res["div"] = res["div"].fillna(0.0)
tot = res.groupby(["sym", "yy"])["div"].sum()
annual = res[res["kind"].isin(["FY", "CY"])].drop_duplicates(["sym", "yy"], keep="last").copy()
annual["tot"] = [tot.get((s, y), 0.0) for s, y in zip(annual["sym"], annual["yy"])]
annual = annual.sort_values(["sym", "yy"])
ga = annual.groupby("sym")
for k in (1, 2, 3):
    annual[f"tot_{k}"] = ga["tot"].shift(k)
    annual[f"yy_{k}"] = ga["yy"].shift(k)
annual = annual[annual["yy_1"] == annual["yy"] - 1]
# split / bonus between last year's announcement and this one: cumulative adjustment factors excluding small ones
exf = df[["sym", "date", "exf"]].copy()
exf["big"] = np.where(exf["exf"] < 0.9, np.log(exf["exf"]), 0.0)
exf["cum"] = exf.groupby("sym")["big"].cumsum()
pos = {s: (sub["date"].values, sub.index.values) for s, sub in df.groupby("sym", sort=False)}


def row_at(sym, d):
    if sym not in pos:
        return None
    dates, ids = pos[sym]
    i = np.searchsorted(dates, np.datetime64(d), side="right") - 1
    return ids[i] if i >= 0 else None


def cum_at(sym, d):
    i = row_at(sym, d)
    return exf.loc[i, "cum"] if i is not None else np.nan


annual["prev_date"] = ga["date"].shift(1)
annual["split"] = [abs(cum_at(s, d) - cum_at(s, p)) > 1e-9 if pd.notna(p) else True
                   for s, d, p in zip(annual["sym"], annual["date"], annual["prev_date"])]
annual["rid"] = [row_at(s, d) for s, d in zip(annual["sym"], annual["date"])]
annual = annual[annual["rid"].notna()]
ev = df.loc[annual["rid"].astype(int)].reset_index(drop=True)
A = pd.concat([annual.reset_index(drop=True)[["sym", "yy", "tot", "tot_1", "tot_2", "tot_3", "split", "eps_cum", "label"]],
               ev[["date", "x20", "x60", "adtv20", "ac", "ma20"]]], axis=1)
A = A[A["adtv20"] >= 2e6]
print("\nDIVIDENDS (annual results, 60 sessions vs same-size liquid stocks)")
report("every annual result (yardstick)", A)
report("skipped: paid last year, no cash dividend now", A[(A["tot"] == 0) & (A["tot_1"] > 0)])
report("  skipped although profitable", A[(A["tot"] == 0) & (A["tot_1"] > 0) & (A["eps_cum"] > 0)])
report("  skipped with a loss", A[(A["tot"] == 0) & (A["tot_1"] > 0) & (A["eps_cum"] <= 0)])
report("skipped after 3+ years of paying", A[(A["tot"] == 0) & (A["tot_1"] > 0) & (A["tot_2"] > 0) & (A["tot_3"] > 0)])
report("no dividend two years running", A[(A["tot"] == 0) & (A["tot_1"] == 0)])
report("resumed after a skip", A[(A["tot"] > 0) & (A["tot_1"] == 0)])
nos = ~A["split"]
report("cut below 2/3 of last year (no split)", A[nos & (A["tot"] > 0) & (A["tot"] < A["tot_1"] * 0.67)])
report("raised 10%+ (no split)", A[nos & (A["tot_1"] > 0) & (A["tot"] > A["tot_1"] * 1.1)])
report("raised 3 years in a row (no split this year)", A[nos & (A["tot"] > A["tot_1"]) & (A["tot_1"] > A["tot_2"])
                                                       & (A["tot_2"] > A["tot_3"]) & (A["tot_3"] > 0)])
report("raised 3 in a row, profitable", A[nos & (A["tot"] > A["tot_1"]) & (A["tot_1"] > A["tot_2"])
                                         & (A["tot_2"] > A["tot_3"]) & (A["tot_3"] > 0) & (A["eps_cum"] > 0)])
report("steady payer: paid 4 years, no cut this year", A[nos & (A["tot"] >= A["tot_1"]) & (A["tot_1"] > 0) & (A["tot_2"] > 0) & (A["tot_3"] > 0)])

# interim dividend skipped (same quarter label last year paid)
inter = res[res["kind"].isin(["1Q", "HY", "3Q"])].drop_duplicates(["sym", "kind", "yy"], keep="last").copy()
prev = inter.set_index(["sym", "kind", "yy"])["div"]
inter["div_ly"] = [prev.get((s, k, y - 1), np.nan) for s, k, y in zip(inter["sym"], inter["kind"], inter["yy"])]
inter["rid"] = [row_at(s, d) for s, d in zip(inter["sym"], inter["date"])]
inter = inter[inter["rid"].notna()]
evi = df.loc[inter["rid"].astype(int)].reset_index(drop=True)
I = pd.concat([inter.reset_index(drop=True)[["sym", "kind", "div", "div_ly", "eps_cum"]], evi[["date", "x20", "x60", "adtv20"]]], axis=1)
I = I[I["adtv20"] >= 2e6]
report("every interim result (yardstick)", I)
report("interim skipped (paid at this quarter last year)", I[(I["div"] == 0) & (I["div_ly"] > 0)])
report("interim cut below 2/3", I[(I["div"] > 0) & (I["div"] < I["div_ly"] * 0.67)])
report("interim raised 10%+", I[(I["div_ly"] > 0) & (I["div"] > I["div_ly"] * 1.1)])

# ------------------------------------------------------------ 20-day average
print("\n20-DAY AVERAGE (weekly samples, liquid)")
W = df[(df.groupby("sym").cumcount() % 5 == 0) & liq & df["ma20"].notna()]
gap = W["ac"] / W["ma20"] - 1
report("every stock-week (yardstick)", W)
report("10%+ above its 20-day", W[gap >= 0.10])
report("20%+ above its 20-day", W[gap >= 0.20])
report("10%+ below its 20-day", W[gap <= -0.10])
report("20%+ below its 20-day", W[gap <= -0.20])
report("above 20-day, 20-day rising", W[(gap > 0) & (W["ma20"] > W["ma20_5"])])
report("below 20-day, 20-day falling", W[(gap < 0) & (W["ma20"] < W["ma20_5"])])
D = df[liq & df["ma20"].notna()]
prev_gap = D.groupby("sym")["ac"].shift(1) / D.groupby("sym")["ma20"].shift(1) - 1
gp = D["ac"] / D["ma20"] - 1
cross_up = (prev_gap < 0) & (gp > 0.01) & (D["ma20"] > D["ma20_5"])
cross_dn = (prev_gap > 0) & (gp < -0.01) & (D["ma20"] < D["ma20_5"])
report("closed back above a rising 20-day", D[cross_up])
report("closed below a falling 20-day", D[cross_dn])

# good results + up 3%, by price vs 20-day the day before
r2 = res.copy()
r2["eps"] = pd.to_numeric(r2["eps_q"], errors="coerce").where(~r2["kind"].isin(["FY", "CY"]), pd.to_numeric(r2["eps_cum"], errors="coerce"))
key = r2.set_index(["sym", "kind", "yy"])["eps"]
r2 = r2.drop_duplicates(["sym", "kind", "yy"], keep="last")
r2["ly"] = [key.get((s, k, y - 1), np.nan) for s, k, y in zip(r2["sym"], r2["kind"], r2["yy"])]
if isinstance(r2["ly"].iloc[0], pd.Series):
    r2["ly"] = r2["ly"].apply(lambda v: v.iloc[-1] if isinstance(v, pd.Series) else v)
good = ((r2["ly"] > 0) & (r2["eps"] >= 1.5 * r2["ly"])) | ((r2["ly"] <= 0) & (r2["eps"] > 0))
r2 = r2[good.fillna(False)]
r2["rid"] = [row_at(s, d) for s, d in zip(r2["sym"], r2["date"])]
r2 = r2[r2["rid"].notna()]
E = df.loc[r2["rid"].astype(int)].copy()
E["pg"] = df.groupby("sym")["ac"].shift(1).loc[E.index] / df.groupby("sym")["ma20"].shift(1).loc[E.index] - 1
E = E[(E["chg"] >= 0.03) & (E["adtv20"] >= 2e6) & E["tier"].isin(["Mid", "Small", "Micro"])]
report("good results + up 3% (mid/small)", E)
report("  ... was ABOVE its 20-day the day before", E[E["pg"] > 0])
report("  ... was BELOW its 20-day the day before", E[E["pg"] <= 0])

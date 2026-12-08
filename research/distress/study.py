"""Distressed asset-heavy companies on PSX, 2011-2026, point in time.
Statements: Karachi Stocks (Business Recorder) yearly figures per company (fin/SYM.json). Fiscal year Y counts
from its annual result announcement (data/results.csv.gz, kind FY/CY, yy = Y), else 1 May of Y+1 (after every
filing deadline). Samples on the first session of Jan/Apr/Jul/Oct (non-overlapping 60-session windows), liquid
Rs 2m+/day, non-financial sectors. Outcome: entry next open (no-fill skip), 20 / 60 / 120 sessions, minus the
same-size liquid stocks over the same days, before costs. Survivorship: the price file only has companies listed
today, which flatters distressed groups most (the ones that went bust are missing).
Usage: python study.py hist.csv.gz results.csv.gz fin_dir sectors.json"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/psx-news-pipeline")
from pipeline import prices, signals  # noqa: E402

FIN_SECT = ("BANK", "INSURANCE", "MODARABA", "LEASING", "INV. BANKS", "INV. COS", "MUTUAL", "CLOSE", "EXCHANGE TRADED",
            "REAL ESTATE INVESTMENT")
sect = json.load(open(sys.argv[4]))
fin_syms = {s for s, v in sect.items() if any(k in str(v).upper() for k in FIN_SECT)}

df = prices.adjust(prices.load(Path(sys.argv[1])))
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
for h in (20, 60, 120, 250):
    df[f"r{h}"] = g["ac"].shift(-h) / entry - 1
    fb = (bad.groupby(df["sym"]).shift(-h) - bad) > 0
    ok = liq & df[f"r{h}"].notna() & ~fb
    base = df[ok].groupby(["date", "tier"])[f"r{h}"].mean().rename(f"b{h}")
    df = df.join(base, on=["date", "tier"])
    df[f"x{h}"] = (df[f"r{h}"] - df[f"b{h}"]).where(ok & ~df["no_fill"])
df["hi3y"] = g["ac"].transform(lambda s: s.rolling(750, min_periods=250).max())

# --- statements, point in time
res = pd.read_csv(sys.argv[2])
res["date"] = pd.to_datetime(res["date"], errors="coerce")
ann = res[res["kind"].isin(["FY", "CY"])].dropna(subset=["yy", "date"])
ann_date = ann.groupby(["sym", "yy"])["date"].min().to_dict()
q = res[res["kind"].isin(["1Q", "HY", "3Q", "FY", "CY"])].dropna(subset=["yy", "date", "eps_q"]).copy()
q["kind"] = q["kind"].replace({"CY": "FY"})
q = q.sort_values("date").drop_duplicates(["sym", "kind", "yy"], keep="last")
ly = q.set_index(["sym", "kind", "yy"])["eps_q"]
q["eps_ly"] = [ly.get((s, k, y - 1)) for s, k, y in zip(q["sym"], q["kind"], q["yy"])]
q["good"] = q["eps_ly"].notna() & (((q["eps_q"] > 0) & (q["eps_ly"] <= 0)) |
                                     ((q["eps_ly"] > 0) & (q["eps_q"] >= q["eps_ly"] * 1.5)))
q["badq"] = q["eps_ly"].notna() & (q["eps_q"] < 0) & (q["eps_q"] < q["eps_ly"])

rows = []
for f in os.listdir(sys.argv[3]):
    sym = f[:-5]
    d = json.load(open(os.path.join(sys.argv[3], f)))
    if not d.get("years") or sym in fin_syms:
        continue
    badset = set(map(str, d.get("bad_years") or []))
    for i, y in enumerate(d["years"]):
        if str(y) in badset:
            continue
        def v(k):
            x = (d.get(k) or [None] * 99)[i] if i < len(d.get(k) or []) else None
            return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)
        yi = int(str(y)[:4])
        av = ann_date.get((sym, yi % 100), pd.Timestamp(f"{yi + 1}-05-01"))
        rows.append({"sym": sym, "fy": yi, "avail": av, "fa": v("Fixed Assets"), "ta": v("Total Assets"),
                     "eq": v("Shareholder Equity"), "reval": v("Surplus On Revaluation of Assets") or 0.0,
                     "pat": v("PAT"), "ebit": v("EBIT"), "fc": v("Financial Charges"),
                     "ibd": (v("Interest Bearing Long Term Liability") or 0) + (v("Interest Bearing Short Term Liability") or 0),
                     "ca": v("Current Assets"), "cl": v("Total Current Liabilities"), "sh": v("Number of Shares")})
st = pd.DataFrame(rows).dropna(subset=["fa", "ta", "eq", "pat", "sh"])
st = st[(st["ta"] > 0) & (st["sh"] > 0)].sort_values("avail")
print("statements", len(st), "companies", st["sym"].nunique())

# --- samples: first session of each quarter
dates = sorted(df["date"].unique())
ds = pd.Series(dates)
firsts = ds.groupby([ds.dt.year, ds.dt.quarter]).first()
firsts = [d for d in firsts if pd.Timestamp("2011-01-01") <= d <= pd.Timestamp("2026-06-30")]
S = df[df["date"].isin(firsts) & liq & ~df["sym"].isin(fin_syms)][
    ["date", "sym", "c", "ac", "hi3y", "x20", "x60", "x120", "x250", "r250", "tier"]].copy()
S = pd.merge_asof(S.sort_values("date"), st.rename(columns={"avail": "date_av"}).sort_values("date_av"),
                  left_on="date", right_on="date_av", by="sym", direction="backward")
S = S.dropna(subset=["fy"])
S = S[(S["date"] - S["date_av"]).dt.days <= 550]
# raw price per ORIGINAL share at the statement date: raw close at the first session on/after it x adjusted return since
anc = df[["sym", "date", "c", "ac"]].rename(columns={"date": "da", "c": "c0", "ac": "ac0"}).sort_values("da")
S = pd.merge_asof(S.sort_values("date_av"), anc, left_on="date_av", right_on="da", by="sym", direction="forward")
S["p"] = S["c0"] * S["ac"] / S["ac0"]
S["bvps"] = S["eq"] / S["sh"]
S["bvx"] = (S["eq"] - S["reval"]) / S["sh"]
S["pb"] = np.where(S["eq"] > 0, S["p"] / S["bvps"], np.nan)
S["pbx"] = np.where(S["eq"] - S["reval"] > 0, S["p"] / S["bvx"], np.nan)
S["fa_ta"] = S["fa"] / S["ta"]
S["loss"] = S["pat"] < 0
S["cover_bad"] = (S["fc"].fillna(0) > 0) & (S["ebit"] < S["fc"])
S["debt_bad"] = (S["eq"] <= 0) | (S["ibd"] >= S["eq"])
S["liq_bad"] = (S["cl"] > 0) & (S["ca"] < S["cl"])
S["score"] = S[["loss", "cover_bad", "debt_bad", "liq_bad"]].sum(axis=1)
S["heavy"] = S["fa_ta"] >= 0.5
S["dist"] = S["heavy"] & (S["score"] >= 2)
S["deep"] = S["ac"] < S["hi3y"] * 0.4
# latest quarterly result before the sample date (within 100 days)
qq = q[["sym", "date", "good", "badq"]].rename(columns={"date": "dq"}).sort_values("dq")
S = pd.merge_asof(S.sort_values("date"), qq, left_on="date", right_on="dq", by="sym", direction="backward",
                  allow_exact_matches=False)
fresh = (S["date"] - S["dq"]).dt.days <= 100
S["good"] = S["good"].fillna(False).astype(bool) & fresh
S["badq"] = S["badq"].fillna(False).astype(bool) & fresh
S.to_pickle(Path(sys.argv[3]).parent / "samples.pkl")


def report(name, r):
    r = r.dropna(subset=["x60"])
    if len(r) < 15:
        print(f"{name:58s} n {len(r)} (too few)")
        return
    per_q = r.groupby("date")["x60"].mean()
    t = per_q.mean() / (per_q.std() / np.sqrt(len(per_q))) if len(per_q) > 2 else np.nan
    yrs = r.groupby(r["date"].dt.year)["x60"].mean()
    h1 = r[r["date"] < "2019-01-01"]["x60"].mean() * 100
    h2 = r[r["date"] >= "2019-01-01"]["x60"].mean() * 100
    r250 = r["r250"].dropna()
    print(f"{name:58s} n {len(r):5d} co {r['sym'].nunique():3d}  20s {r['x20'].mean()*100:+5.1f}  "
          f"60s {r['x60'].mean()*100:+5.1f} (med {r['x60'].median()*100:+5.1f}, beat {(r['x60']>0).mean()*100:3.0f}%, "
          f"t {t:+4.1f})  120s {r['x120'].mean()*100:+5.1f}  1y {r['x250'].mean()*100:+5.1f}  "
          f"halves {h1:+5.1f}/{h2:+5.1f}  yrs+ {(yrs>0).sum()}/{len(yrs)}  1y fell 50%+ {(r250<-0.5).mean()*100:3.0f}%")


report("all liquid non-financial", S)
report("asset-heavy (fixed >= 50% of assets)", S[S["heavy"]])
report("asset-heavy, healthy (score 0)", S[S["heavy"] & (S["score"] == 0)])
report("asset-heavy, score 1", S[S["heavy"] & (S["score"] == 1)])
report("DISTRESSED asset-heavy (score >= 2)", S[S["dist"]])
report("  score 3+", S[S["dist"] & (S["score"] >= 3)])
report("  all four", S[S["dist"] & (S["score"] == 4)])
report("  loss + cover < 1", S[S["heavy"] & S["loss"] & S["cover_bad"]])
report("  P/B <= 0.5", S[S["dist"] & (S["pb"] <= 0.5)])
report("  P/B 0.5-1", S[S["dist"] & (S["pb"] > 0.5) & (S["pb"] <= 1)])
report("  P/B > 1", S[S["dist"] & (S["pb"] > 1)])
report("  negative equity", S[S["dist"] & (S["eq"] <= 0)])
report("  P/B ex-revaluation <= 1", S[S["dist"] & (S["pbx"] <= 1)])
report("  cheap only because of revaluation (pb<=1, pbx>1 or ex-reval equity <= 0)",
       S[S["dist"] & (S["pb"] <= 1) & ((S["pbx"] > 1) | ((S["eq"] - S["reval"]) <= 0))])
report("  60%+ below 3-year high", S[S["dist"] & S["deep"]])
report("  + latest quarter GOOD (turn)", S[S["dist"] & S["good"]])
report("  + latest quarter GOOD + P/B ex-reval <= 1", S[S["dist"] & S["good"] & (S["pbx"] <= 1)])
report("  + latest quarter BAD (loss widened)", S[S["dist"] & S["badq"]])
report("  no GOOD quarter", S[S["dist"] & ~S["good"]])
report("non-heavy distressed (score >= 2)", S[~S["heavy"] & (S["score"] >= 2)])
report("any distressed (score>=2) + GOOD quarter", S[(S["score"] >= 2) & S["good"]])

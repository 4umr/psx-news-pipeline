"""What did PSX's 5-year winners look like at the start, and could it have been calculated? (Umer, 8 Dec 2026:
"FFC bought 5 years ago would have made ~7x, ~9.7x with dividends reinvested; how to find the next one?")

Point in time. Cohorts on the first session of December 2010 ... 2021; outcome = total return (adjusted for
dividends, bonus and splits) to the first session of December five years later. Universe at the start: listed
1+ year, median value traded over 60 sessions >= Rs 2m. Statements: Karachi Stocks (Business Recorder) yearly
figures (data/khi_fin), fiscal year Y counted from its annual result date (data/results.csv.gz), else 1 May of Y+1;
statements older than 550 days are not used. Market value = raw close x shares of that statement, corrected for
bonus / split factors since (price factors below 0.92 on an ex-date). Survivorship: the price file only holds
companies listed today, so the losers that were delisted are missing (all averages are flattered).
Usage (repo root): python research/five_year/study.py data/history_2010.csv.gz data/results.csv.gz data/khi_fin
                   data/history_2010.sectors.json"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
from pipeline import prices  # noqa: E402

FIN_SECT = ("BANK", "INSURANCE", "MODARABA", "LEASING", "INV. BANKS", "INV. COS", "MUTUAL", "CLOSE",
            "EXCHANGE TRADED", "REAL ESTATE INVESTMENT")
sect = json.load(open(sys.argv[4]))
is_fin = {s for s, v in sect.items() if any(k in str(v).upper() for k in FIN_SECT)}

df = prices.adjust(prices.load(Path(sys.argv[1]))).sort_values(["sym", "date"])
df["val"] = df["c"] * df["v"]
g = df.groupby("sym", sort=False)
df["adv60"] = g["val"].transform(lambda s: s.rolling(60, min_periods=40).median())
df["F"] = df["ac"] / df["c"]                       # cumulative later factors
df["fac"] = df["F"] / g["F"].shift(1)              # >1 means an ex-date happened on the NEXT day... see below
# ac_t = c_t x F_t with F_t = product of factors AFTER t: on an ex-date t, F_{t-1} = F_t x factor_t
df["exf"] = g["F"].shift(1) / df["F"]              # factor_t (<1 on ex-dates)
df["split"] = df["exf"].where(df["exf"] < 0.92, 1.0)
df["lsplit"] = np.log(df["split"]).fillna(0)
df["cumsplit"] = df.groupby("sym")["lsplit"].cumsum()
df["mom12"] = g["ac"].shift(21) / g["ac"].shift(252) - 1
df["hi5"] = g["ac"].transform(lambda s: s.rolling(1250, min_periods=250).max())
df["vol1"] = g["ac"].transform(lambda s: np.log(s).diff().rolling(250, min_periods=150).std() * np.sqrt(250))
df["first"] = g["date"].transform("min")

dates = pd.Series(sorted(df["date"].unique()))
starts = [dates[dates >= pd.Timestamp(f"{y}-12-01")].iloc[0] for y in range(2010, 2022)]
ends = [dates[dates <= pd.Timestamp(f"{s.year + 5}-12-01")].iloc[-1] for s in starts]
starts.append(dates.iloc[-1])      # today: the current screen (no outcome yet)
ends.append(dates.iloc[-1])

# --- statements, point in time
res = pd.read_csv(sys.argv[2])
res["date"] = pd.to_datetime(res["date"], errors="coerce")
ann = res[res["kind"].isin(["FY", "CY"])].dropna(subset=["yy", "date"])
ann_date = ann.groupby(["sym", "yy"])["date"].min().to_dict()
rows = []
for f in os.listdir(sys.argv[3]):
    sym = f[:-5]
    d = json.load(open(os.path.join(sys.argv[3], f)))
    if not d.get("years"):
        continue
    badset = set(map(str, d.get("bad_years") or []))
    ser = {k: d.get(k) or [] for k in d if k not in ("years", "bad_years")}

    def v(k, i):
        a = ser.get(k) or []
        x = a[i] if i < len(a) else None
        return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)
    for i, y in enumerate(d["years"]):
        if str(y) in badset:
            continue
        yi = int(str(y)[:4])
        av = ann_date.get((sym, yi % 100), pd.Timestamp(f"{yi + 1}-05-01"))
        rows.append({"sym": sym, "fy": yi, "avail": av, "pat": v("PAT", i), "eq": v("Shareholder Equity", i),
                     "sh": v("Number of Shares", i), "sales": v("Sales", i), "ebit": v("EBIT", i),
                     "fc": v("Financial Charges", i), "ocf": v("Operating Cash Flow", i),
                     "capex": v("Captial Expenditure", i), "dps": v("Annual Dividend per Share", i),
                     "ta": v("Total Assets", i), "cash": v("Cash in Hand and Bank", i),
                     "ibd": (v("Interest Bearing Long Term Liability", i) or 0) +
                            (v("Interest Bearing Short Term Liability", i) or 0),
                     "ca": v("Current Assets", i), "cl": v("Total Current Liabilities", i),
                     "gp": v("Gross Profit", i)})
st = pd.DataFrame(rows).dropna(subset=["pat", "eq", "sh"])
st = st[st["sh"] > 0].sort_values(["sym", "fy"])
gs = st.groupby("sym")
st["roe"] = np.where(st["eq"] > 0, st["pat"] / st["eq"], np.nan)
st["roe5"] = gs["roe"].transform(lambda s: s.rolling(5, min_periods=4).mean())
st["roe5min"] = gs["roe"].transform(lambda s: s.rolling(5, min_periods=4).min())
st["eps"] = st["pat"] / st["sh"]
st["loss_yrs5"] = gs["pat"].transform(lambda s: (s < 0).astype(float).rolling(5, min_periods=4).sum())
p3 = gs["pat"].shift(3)
st["g3"] = np.where((st["pat"] > 0) & (p3 > 0), (st["pat"] / p3) ** (1 / 3) - 1, np.nan)
s3 = gs["sales"].shift(3)
st["sg3"] = np.where((st["sales"] > 0) & (s3 > 0), (st["sales"] / s3) ** (1 / 3) - 1, np.nan)
st["pat_up5"] = gs["pat"].transform(lambda s: (s.diff() > 0).astype(float).rolling(5, min_periods=4).sum())
# Piotroski F-score (9 tests, simple version)
roa = st["pat"] / st["ta"]
cr = st["ca"] / st["cl"]
gm = st["gp"] / st["sales"]
at = st["sales"] / st["ta"]
lev = st["ibd"] / st["ta"]
F = ((roa > 0).astype(int) + (st["ocf"] > 0).astype(int) + (roa > gs["pat"].shift(1) / gs["ta"].shift(1)).astype(int)
     + (st["ocf"] > st["pat"]).astype(int) + (lev <= lev.groupby(st["sym"]).shift(1)).astype(int)
     + (cr > cr.groupby(st["sym"]).shift(1)).astype(int) + (st["sh"] <= gs["sh"].shift(1) * 1.001).astype(int)
     + (gm > gm.groupby(st["sym"]).shift(1)).astype(int) + (at > at.groupby(st["sym"]).shift(1)).astype(int))
st["fscore"] = F
print("statements", len(st), "companies", st["sym"].nunique())

# --- cohorts
S = []
for s0, s1 in zip(starts, ends):
    a = df[df["date"] == s0].set_index("sym")
    b = df[df["date"] <= s1].groupby("sym").last()
    a = a[(a["adv60"] >= 2e6) & ((s0 - a["first"]).dt.days >= 365)]
    x = a[["c", "ac", "adv60", "mom12", "hi5", "vol1", "cumsplit"]].copy()
    x["end_ac"] = b["ac"].reindex(x.index)
    x["end_date"] = b["date"].reindex(x.index)
    x["start"], x["end"] = s0, s1
    S.append(x.reset_index())
S = pd.concat(S, ignore_index=True)
S["R5"] = (S["end_ac"] / S["ac"]).where(S["start"] < dates.iloc[-1])
S["stale_end"] = (S["end"] - S["end_date"]).dt.days > 90      # stopped trading before the end
S = pd.merge_asof(S.sort_values("start"), st.rename(columns={"avail": "date_av"}).sort_values("date_av"),
                  left_on="start", right_on="date_av", by="sym", direction="backward")
S = S[(S["start"] - S["date_av"]).dt.days <= 550].copy()
# shares now = statement shares x bonus / split factors since the statement became available
cs_av = pd.merge_asof(S[["sym", "date_av"]].reset_index().sort_values("date_av"),
                      df[["sym", "date", "cumsplit"]].rename(columns={"date": "d"}).sort_values("d"),
                      left_on="date_av", right_on="d", by="sym", direction="backward").set_index("index")["cumsplit"]
S["split_since"] = np.exp(-(S["cumsplit"] - cs_av.reindex(S.index).fillna(S["cumsplit"])))
S["mcap"] = S["c"] * S["sh"] * S["split_since"]
S["pe"] = np.where(S["pat"] > 0, S["mcap"] / S["pat"], np.nan)
S["ey"] = S["pat"] / S["mcap"]
S["pb"] = np.where(S["eq"] > 0, S["mcap"] / S["eq"], np.nan)
S["dy"] = (S["dps"].fillna(0) * S["sh"]) / S["mcap"]
S["de"] = np.where(S["eq"] > 0, S["ibd"] / S["eq"], np.nan)
S["cover"] = np.where(S["fc"] > 0, S["ebit"] / S["fc"], 50)
S["ocf_pat"] = np.where(S["pat"] > 0, S["ocf"] / S["pat"], np.nan)
S["ev"] = S["mcap"] + S["ibd"] - S["cash"].fillna(0)
S["ebit_ev"] = np.where(S["ev"] > 0, S["ebit"] / S["ev"], np.nan)
S["roce"] = S["ebit"] / (S["eq"] + S["ibd"])
S["dd5"] = S["ac"] / S["hi5"] - 1
S["fin"] = S["sym"].isin(is_fin)
S["sector"] = S["sym"].map(sect)
# sanity: drop absurd valuations (unit slips)
S = S[(S["pe"].isna() | (S["pe"] < 500)) & (S["pb"].isna() | (S["pb"] < 100)) & (S["dy"] < 0.6)]
NOW = S[S["start"] == dates.iloc[-1]].copy()
NOW.to_pickle(Path(sys.argv[3]).parent / "five_year_now.pkl")
print("current screen", len(NOW), "stocks, median P/E", round(NOW["pe"].median(), 1), "date", dates.iloc[-1].date())
S = S[S["start"] < dates.iloc[-1]].copy()
S["lr"] = np.log(S["R5"])
S["rel"] = S["lr"] - S.groupby("start")["lr"].transform("median")   # log excess vs the cohort's median stock
S["top20"] = S.groupby("start")["R5"].rank(pct=True) > 0.8
S["x3"] = S["R5"] >= 3
S["mult_mkt"] = np.exp(S["rel"])
out = Path(sys.argv[3]).parent / "five_year_samples.pkl"
S.to_pickle(out)
print("samples", len(S), "per cohort", S.groupby(S["start"].dt.year).size().to_dict())
print("cohort median 5y multiple", S.groupby(S["start"].dt.year)["R5"].median().round(2).to_dict())
print("cohort median P/E at start", S.groupby(S["start"].dt.year)["pe"].median().round(1).to_dict())

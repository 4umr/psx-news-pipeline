"""Where did the 5-year winners' returns come from, and could the PROFIT GROWTH have been seen at the start?
(Umer, 8 Dec 2026: "something is missing; POL has no growth; dig deeper for the next FFC".)

1. Decomposition: 5-year total return = EPS growth x P/E change x dividends (per share, split-adjusted).
   P/E at the end = the same stock in the cohort five years later (or today's screen for the 2021 cohort).
2. Which facts at the start predicted EPS growth over the next 5 years: reinvestment (ROE x retention), capex vs
   depreciation (EBITDA - EBIT), fixed-asset growth (new capacity), sales / profit growth, margin trend, ROE trend,
   cash conversion, debt, payout. Rank correlation within each cohort, quintile spreads, both halves.
3. Combined "growth at a cheap price" scores vs 5-year return, and today's screen on the best score.
Usage (repo root, after study.py): python research/five_year/growth.py data"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
S = pd.read_pickle(D / "five_year_samples.pkl")
N = pd.read_pickle(D / "five_year_now.pkl")
S["yr"] = S["start"].dt.year
N["yr"] = 2026

# ---- extra statement fields, keyed by (sym, fy)
rows = []
for f in os.listdir(D / "khi_fin"):
    d = json.load(open(D / "khi_fin" / f))
    if not d.get("years"):
        continue

    def v(k, i, d=d):
        a = d.get(k) or []
        x = a[i] if i < len(a) else None
        return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)
    for i, y in enumerate(d["years"]):
        rows.append({"sym": f[:-5], "fy": int(str(y)[:4]), "fa": v("Fixed Assets", i), "ebitda": v("EBITDA", i),
                     "ebit2": v("EBIT", i), "npm": v("Net Profit Margin (%)", i), "gpm": v("Gross Profit Margin (%)", i),
                     "sales2": v("Sales", i), "pat2": v("PAT", i), "ta2": v("Total Assets", i)})
X = pd.DataFrame(rows).sort_values(["sym", "fy"])
gx = X.groupby("sym")
X["dep"] = X["ebitda"] - X["ebit2"]
X["fa_g2"] = X["fa"] / gx["fa"].shift(2) - 1
X["ta_g1"] = X["ta2"] / gx["ta2"].shift(1) - 1
X["npm_ch3"] = X["npm"] - gx["npm"].shift(3)
X["gpm_ch3"] = X["gpm"] - gx["gpm"].shift(3)
X["sales_g1"] = X["sales2"] / gx["sales2"].shift(1) - 1
X["pat_g1"] = np.where((X["pat2"] > 0) & (gx["pat2"].shift(1) > 0), X["pat2"] / gx["pat2"].shift(1) - 1, np.nan)
X = X[["sym", "fy", "dep", "fa_g2", "ta_g1", "npm_ch3", "gpm_ch3", "sales_g1", "pat_g1", "npm"]]


def enrich(df):
    df = df.merge(X, on=["sym", "fy"], how="left")
    df["payout"] = np.clip(np.where(df["pat"] > 0, df["dps"].fillna(0) * df["sh"] / df["pat"], np.nan), 0, 1.5)
    df["reinv"] = df["roe"] * (1 - np.clip(df["payout"], 0, 1))           # fundable growth
    df["capex_dep"] = np.where(df["dep"] > 0, df["capex"] / df["dep"], np.nan)
    df["capex_ta"] = df["capex"] / df["ta"]
    df["roe_trend"] = df["roe"] - df["roe5"]
    return df


S = enrich(S)
N = enrich(N)

# ---- 1. decomposition (per share, split-adjusted)
E = S[["sym", "yr", "c", "cumsplit", "pe"]].copy()
E["yr"] = E["yr"] - 5
end = pd.concat([E, N[["sym", "c", "cumsplit", "pe"]].assign(yr=2021)])
end = end.rename(columns={"c": "c_end", "cumsplit": "cs_end", "pe": "pe_end"})
S = S.merge(end, on=["sym", "yr"], how="left")
S["px5"] = S["c_end"] / S["c"] / np.exp(S["cs_end"] - S["cumsplit"])      # split-adjusted price ratio
S["divf"] = S["R5"] / S["px5"]
S["pe_ch"] = S["pe_end"] / S["pe"]
S["eps5"] = S["px5"] / S["pe_ch"]                                          # EPS growth implied
ok = S[(S["pe"] > 0) & (S["pe_end"] > 0) & S["px5"].notna() & (S["divf"].between(0.8, 6))].copy()
print(f"decomposed {len(ok)} of {len(S)} cases (positive P/E at both ends)")
for name, m in [("5x+ winners", ok["R5"] >= 5), ("3x-5x", ok["R5"].between(3, 5)), ("1x-3x", ok["R5"].between(1, 3)),
                ("losers", ok["R5"] < 1)]:
    x = ok[m]
    print(f"  {name:12s} n {len(x):4d}  median: EPS growth x{x['eps5'].median():.2f}  P/E change x{x['pe_ch'].median():.2f}  "
          f"dividends x{x['divf'].median():.2f}   share of log return from EPS "
          f"{(np.log(x['eps5']).sum() / np.log(x['R5']).sum()) * 100:.0f}%, P/E "
          f"{(np.log(x['pe_ch']).sum() / np.log(x['R5']).sum()) * 100:.0f}%")
w = ok[ok["R5"] >= 5].sort_values("R5", ascending=False)
print(w[["sym", "yr", "R5", "eps5", "pe_ch", "divf", "pe", "pe_end", "reinv", "capex_dep", "fa_g2", "sg3", "g3"]]
      .round(2).to_string(index=False))
print("corr log R5 with log EPS growth", round(np.corrcoef(np.log(ok["R5"]), np.log(ok["eps5"]))[0, 1], 2),
      "with log P/E change", round(np.corrcoef(np.log(ok["R5"]), np.log(ok["pe_ch"]))[0, 1], 2))

# ---- 2. what predicted EPS growth (and the 5-year return)
FACT = [("reinv", "Reinvestment ROE x retention"), ("capex_dep", "Capex / depreciation"), ("capex_ta", "Capex / assets"),
        ("fa_g2", "Fixed assets growth 2y (new capacity)"), ("ta_g1", "Total assets growth 1y"),
        ("sg3", "Sales growth 3y"), ("sales_g1", "Sales growth 1y"), ("g3", "Profit growth 3y"),
        ("pat_g1", "Profit growth 1y"), ("npm_ch3", "Net margin change 3y"), ("gpm_ch3", "Gross margin change 3y"),
        ("roe_trend", "ROE now minus 5y avg"), ("roe5", "ROE 5y avg"), ("payout", "Payout (high = low reinvest)"),
        ("ocf_pat", "Cash from ops / profit"), ("de", "Debt / equity"), ("ey", "Earnings yield"),
        ("mom12", "12-1 momentum"), ("lmc", "Size")]
S["lmc"] = np.log(S["mcap"])
ok = S[(S["pe"] > 0) & (S["pe_end"] > 0) & S["px5"].notna() & (S["divf"].between(0.8, 6))].copy()
ok["leps"] = np.log(ok["eps5"])
print("\nPredicting EPS growth over the next 5 years (rank corr within cohort, avg over cohorts; quintile medians)")
print(f"{'factor':40s} {'corr EPS':>9s} {'halves':>13s} | {'EPS Q1':>7s} {'EPS Q5':>7s} | {'corr R5':>8s} {'R5 Q1':>6s} {'R5 Q5':>6s}")
for c, name in FACT:
    x = ok.dropna(subset=[c])
    y = S.dropna(subset=[c, "R5"])
    if len(x) < 250:
        continue
    cc = x.groupby("yr").apply(lambda g: g[c].rank().corr(g["leps"].rank()) if len(g) > 8 else np.nan)
    cr = y.groupby("yr").apply(lambda g: g[c].rank().corr(g["R5"].rank()) if len(g) > 8 else np.nan)
    qx = x.groupby("yr")[c].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) + 1)
    qy = y.groupby("yr")[c].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) + 1)
    print(f"{name:40s} {cc.mean():+9.2f} {cc[cc.index <= 2015].mean():+6.2f}/{cc[cc.index > 2015].mean():+5.2f} | "
          f"{x.loc[qx == 1, 'eps5'].median():7.2f} {x.loc[qx == 5, 'eps5'].median():7.2f} | "
          f"{cr.mean():+8.2f} {y.loc[qy == 1, 'R5'].median():6.2f} {y.loc[qy == 5, 'R5'].median():6.2f}")

# ---- 3. combined scores vs 5-year return
r = lambda df, c: df.groupby("yr")[c].rank(pct=True)   # noqa: E731
for df in (S, N):
    df["qv"] = r(df, "roe5") + r(df, "ey") + r(df, "dy")
print("\nCombined scores: best fifth vs 5-year return")
for name in ["qv", "garp", "garp2", "grow", "garp3"]:
    for df in (S, N):
        if name == "garp":     # reinvesting quality bought cheap
            df[name] = r(df, "reinv").fillna(0.5) + r(df, "ey") + r(df, "roe5")
        elif name == "garp2":  # + capacity being built
            df[name] = r(df, "reinv").fillna(0.5) + r(df, "ey") + r(df, "roe5") + r(df, "fa_g2").fillna(0.5)
        elif name == "grow":   # growth momentum of the business, cheap
            df[name] = r(df, "sg3").fillna(0.5) + r(df, "g3").fillna(0.5) + r(df, "ey")
        elif name == "garp3":  # quality value yield + reinvestment
            df[name] = df["qv"] + r(df, "reinv").fillna(0.5)
    x = S.dropna(subset=[name, "R5"]).copy()
    x["q"] = x.groupby("yr")[name].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) + 1)
    t = x[x["q"] == 5]
    per = x.groupby(["yr", "q"])["rel"].mean().unstack()
    h1, h2 = per[per.index <= 2015], per[per.index > 2015]
    print(f"  {name:6s} best fifth median {t['R5'].median():.2f}x mean {t['R5'].mean():.2f}x  3x+ {(t['R5'] >= 3).mean() * 100:3.0f}%  "
          f"5x+ {(t['R5'] >= 5).mean() * 100:3.0f}%  lost {(t['R5'] < 1).mean() * 100:3.0f}%  vs median stock "
          f"{(np.exp(t['rel'].mean()) - 1) * 100:+.0f}%  Q5>Q1 {(per[5] > per[1]).sum()}/{len(per)}  halves "
          f"{(np.exp((h1[5] - h1[1]).mean()) - 1) * 100:+.0f}/{(np.exp((h2[5] - h2[1]).mean()) - 1) * 100:+.0f}%")
S.to_pickle(D / "five_year_growth_samples.pkl")
N.to_pickle(D / "five_year_growth_now.pkl")

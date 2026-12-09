"""Follow-up to growth.py: winners' EPS growth was NOT predictable from growth figures (past growth, capex,
reinvestment all mean-revert). Test the classic alternative: a good business with DEPRESSED profits, cheap on its
NORMAL (5-year average) earnings, and the same at sector level. Usage: python research/five_year/trough.py data"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
S = pd.read_pickle(D / "five_year_growth_samples.pkl")
N = pd.read_pickle(D / "five_year_growth_now.pkl")
for df in (S, N):
    df["eyn"] = np.where(df["pb"] > 0, df["roe5"] / df["pb"], np.nan)        # normal earnings yield
    df["dep_ratio"] = df["roe"] / df["roe5"]                                   # < 1 = profits below normal
    df["sec_roe"] = df.groupby(["yr", "sector"])["roe"].transform("median")
    df["sec_roe5"] = df.groupby(["yr", "sector"])["roe5"].transform("median")
    df["sec_dep"] = df["sec_roe"] / df["sec_roe5"]
    df["sec_n"] = df.groupby(["yr", "sector"])["sym"].transform("count")


def rep(name, m, df=S):
    x = df[m & df["R5"].notna()]
    if len(x) < 15:
        print(f"{name:58s} n {len(x)}"); return
    per = x.groupby("yr")["rel"].mean()
    print(f"{name:58s} n {len(x):4d} med {x['R5'].median():.2f}x mean {x['R5'].mean():.2f}x 3x+ {(x['R5'] >= 3).mean() * 100:3.0f}% "
          f"5x+ {(x['R5'] >= 5).mean() * 100:3.0f}% lost {(x['R5'] < 1).mean() * 100:3.0f}% vs med {(np.exp(x['rel'].mean()) - 1) * 100:+4.0f}% "
          f"cohorts+ {(per > 0).sum()}/{len(per)} halves {(np.exp(x.loc[x.yr <= 2015, 'rel'].mean()) - 1) * 100:+.0f}/"
          f"{(np.exp(x.loc[x.yr > 2015, 'rel'].mean()) - 1) * 100:+.0f}%")


q = lambda c: S.groupby("yr")[c].rank(pct=True)  # noqa: E731
S["qv"] = q("roe5") + q("ey") + q("dy")
S["qvp"] = S.groupby("yr")["qv"].rank(pct=True)
good = (S["roe5"] >= 0.15) & (S["roe5min"] > 0) & (S["loss_yrs5"] == 0)
rep("everyone", S["R5"] > 0)
rep("good business (ROE5 15%+, no loss in 5y)", good)
rep("good + profits depressed (ROE < 0.75x own 5y avg)", good & (S["dep_ratio"] < 0.75))
rep("good + profits at a peak (ROE > 1.25x own avg)", good & (S["dep_ratio"] > 1.25))
rep("good + cheap on NORMAL earnings (eyn top 30%)", good & (S.groupby("yr")["eyn"].rank(pct=True) >= 0.7))
rep("good + depressed + cheap on normal earnings", good & (S["dep_ratio"] < 0.75) & (S.groupby("yr")["eyn"].rank(pct=True) >= 0.7))
rep("good + depressed + P/B <= 1.5", good & (S["dep_ratio"] < 0.75) & (S["pb"] <= 1.5))
rep("best fifth qv", S["qvp"] >= 0.8)
rep("best fifth qv + depressed", (S["qvp"] >= 0.8) & (S["dep_ratio"] < 0.85))
rep("best fifth qv + at peak", (S["qvp"] >= 0.8) & (S["dep_ratio"] > 1.15))
print()
rep("sector profits depressed (sector ROE < 0.75x its 5y, 3+ firms)", (S["sec_dep"] < 0.75) & (S["sec_n"] >= 3))
rep("sector profits at peak (> 1.25x)", (S["sec_dep"] > 1.25) & (S["sec_n"] >= 3))
rep("depressed sector + good business", (S["sec_dep"] < 0.75) & (S["sec_n"] >= 3) & good)
rep("depressed sector + good + P/B <= 1.5", (S["sec_dep"] < 0.75) & (S["sec_n"] >= 3) & good & (S["pb"] <= 1.5))
print("\nby sector state, cohort list (depressed sectors):")
z = S[(S["sec_dep"] < 0.75) & (S["sec_n"] >= 3)].groupby(["yr", "sector"]).agg(n=("sym", "size"), R5=("R5", "median"), dep=("sec_dep", "first"))
print(z.round(2).to_string())
print("\nTODAY sector profit state (median ROE now / 5-year avg, 3+ firms):")
t = N[N["sec_n"] >= 3].groupby("sector").agg(n=("sym", "size"), roe=("sec_roe", "first"), roe5=("sec_roe5", "first"), dep=("sec_dep", "first"),
                                              pb=("pb", "median"), pe=("pe", "median")).sort_values("dep")
print(t.round(2).to_string())
N["good"] = (N["roe5"] >= 0.15) & (N["roe5min"] > 0) & (N["loss_yrs5"] == 0)
print("\nTODAY good businesses with depressed profits (ROE < 0.85x own 5y avg), by normal earnings yield:")
c = N[N["good"] & (N["dep_ratio"] < 0.85)].sort_values("eyn", ascending=False)
c = c.assign(adv=c["adv60"] / 1e6, mcap_bn=c["mcap"] / 1e9)
print(c[["sym", "sector", "c", "pe", "pb", "dy", "roe", "roe5", "roe5min", "dep_ratio", "eyn", "adv", "mcap_bn", "fy"]].round(2).to_string(index=False))

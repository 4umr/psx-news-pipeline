"""Factor test on the 5-year cohorts built by study.py (data/five_year_samples.pkl).
For each factor: quintiles within each cohort; average 5-year result vs the cohort's median stock (geometric),
share of the cohort's top-20% winners (base 20%), share that made 3x+, cohorts where the best fifth beat the
worst fifth, and the two halves (cohorts 2010-15 / 2016-21). Cohorts overlap (5-year windows started a year apart),
so there are only ~2.4 independent periods: read consistency, not t-stats.
Usage: python research/five_year/analyze.py data/five_year_samples.pkl [--nonfin]"""
import sys

import numpy as np
import pandas as pd

S = pd.read_pickle(sys.argv[1])
if "--nonfin" in sys.argv:
    S = S[~S["fin"]]
S["yr"] = S["start"].dt.year
S["neg_pb"] = -S["pb"]
S["neg_de"] = -S["de"]
S["neg_vol"] = -S["vol1"]
S["lmcap"] = np.log(S["mcap"])
S["ey_all"] = S["ey"]                       # losses = negative earnings yield = lowest
r = lambda c: S.groupby("yr")[c].rank(pct=True)   # noqa: E731
S["magic"] = r("ebit_ev") + r("roce")
S["qv"] = r("roe5") + r("ey_all") + r("dy")
S["qvm"] = S["qv"] + r("mom12")
S["qual"] = r("roe5") + r("roe5min") + r("ocf_pat").fillna(0.5) + r("neg_de").fillna(0.5)
FACTORS = [("ey_all", "Cheap on earnings (earnings yield; losses lowest)"), ("neg_pb", "Cheap on book (low P/B)"),
           ("dy", "Dividend yield"), ("roe", "ROE latest year"), ("roe5", "ROE 5-year average"),
           ("roe5min", "ROE worst of 5 years (steadiness)"), ("g3", "Profit growth 3 years"),
           ("sg3", "Sales growth 3 years"), ("pat_up5", "Profit rose in how many of 5 years"),
           ("neg_de", "Low debt (borrowings / equity)"), ("cover", "Interest cover"),
           ("ocf_pat", "Cash from operations / profit"), ("fscore", "Piotroski F-score"),
           ("mom12", "12-month momentum (skip last month)"), ("dd5", "Near the 5-year high (vs deep below)"),
           ("neg_vol", "Low volatility"), ("lmcap", "Size (market value)"), ("ebit_ev", "EBIT / EV"),
           ("magic", "Magic formula (EBIT/EV + ROCE)"), ("qv", "Quality + value + yield (ROE5, E/P, D/P)"),
           ("qvm", "Quality + value + yield + momentum"), ("qual", "Quality only (ROE5, steadiness, cash, low debt)")]


def quint(c):
    x = S.dropna(subset=[c]).copy()
    x["q"] = x.groupby("yr")[c].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) + 1)
    return x


print(f"samples {len(S)}  cohorts {S['yr'].nunique()}  top-20% base 20%  3x+ base {S['x3'].mean()*100:.0f}%")
print(f"{'factor':52s} {'Q1 (low)':>9s} {'Q2':>7s} {'Q3':>7s} {'Q4':>7s} {'Q5 (high)':>9s} | "
      f"{'top20 Q1/Q5':>12s} | {'3x Q1/Q5':>9s} | Q5>Q1 cohorts | halves Q5-Q1")
for c, name in FACTORS:
    x = quint(c)
    if len(x) < 300:
        continue
    m = x.groupby("q")["rel"].mean()
    ex = (np.exp(m) - 1) * 100
    t20 = x.groupby("q")["top20"].mean() * 100
    t3 = x.groupby("q")["x3"].mean() * 100
    per = x.groupby(["yr", "q"])["rel"].mean().unstack()
    win = (per[5] > per[1]).sum()
    h1 = per.loc[per.index <= 2015]
    h2 = per.loc[per.index > 2015]
    d1 = (np.exp((h1[5] - h1[1]).mean()) - 1) * 100
    d2 = (np.exp((h2[5] - h2[1]).mean()) - 1) * 100
    print(f"{name:52s} {ex[1]:+8.0f}% {ex[2]:+6.0f}% {ex[3]:+6.0f}% {ex[4]:+6.0f}% {ex[5]:+8.0f}% | "
          f"{t20[1]:5.0f}/{t20[5]:3.0f}%   | {t3[1]:3.0f}/{t3[5]:3.0f}% | {win:2d}/{len(per)}         | "
          f"{d1:+5.0f}% / {d2:+5.0f}%")

# combined: what share of each cohort's top-20% winners came from the best fifth of the combined scores
print()
for c in ("qv", "qvm", "magic", "qual"):
    x = quint(c)
    w = x[x["top20"]]
    print(f"{c}: of {len(w)} winners, {(w['q'] == 5).mean()*100:.0f}% were in its best fifth, "
          f"{(w['q'] == 1).mean()*100:.0f}% in its worst fifth")

# loss-makers and expensive
print()
for name, m in [("loss-making at the start", S["pat"] < 0), ("P/E above 25", S["pe"] > 25),
                ("P/E below 6", S["pe"] < 6), ("dividend yield 8%+", S["dy"] >= 0.08),
                ("ROE5 20%+ and P/E < 8", (S["roe5"] >= 0.2) & (S["pe"] < 8)),
                ("ROE5 20%+ and P/E < 8 and yield 6%+", (S["roe5"] >= 0.2) & (S["pe"] < 8) & (S["dy"] >= 0.06)),
                ("ROE5 15%+, no loss in 5y, P/E < 10", (S["roe5"] >= 0.15) & (S["loss_yrs5"] == 0) & (S["pe"] < 10)),
                ("everyone", S["R5"] > 0)]:
    x = S[m]
    per = x.groupby("yr")["rel"].mean()
    print(f"{name:42s} n {len(x):4d}  vs median stock {(np.exp(x['rel'].mean())-1)*100:+5.0f}%  "
          f"median multiple {x['R5'].median():4.2f}x  top20 {x['top20'].mean()*100:3.0f}%  3x+ {x['x3'].mean()*100:3.0f}%  "
          f"halved {(x['R5'] < 0.5).mean()*100:3.0f}%  cohorts + {(per > 0).sum()}/{len(per)}")

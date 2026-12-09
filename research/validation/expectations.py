"""What to expect from the Momentum 8 + 10-month filter as real money (9 Dec 2026): the daily curve of
research/money_study/mom8_curves.csv (2010-2026, costs in, dividends in, point in time, survivorship NOT corrected)
read three ways: calendar years and rolling windows as they happened; a block bootstrap of 3-year futures; the same
futures after taking away part of the return (survivorship and the 2023-25 boom are inside the history).
Run: python research/validation/expectations.py"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
c = pd.read_csv(os.path.join(ROOT, "research", "money_study", "mom8_curves.csv"), index_col=0, parse_dates=True)
rng = np.random.default_rng(7)
out = []


def cagr(v):
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    return (v.iloc[-1] / v.iloc[0]) ** (1 / yrs) - 1


def mdd(v):
    return (v / v.cummax() - 1).min()


def block(title):
    out.append("\n" + title)


for col in ("mom8_filter", "mom8_nofilter", "tbill"):
    v = c[col]
    block(f"== {col}: CAGR {cagr(v) * 100:.1f}%, worst fall {mdd(v) * 100:.0f}%")
    ye = v.resample("YE").last()
    yr = ye.pct_change()
    yr.iloc[0] = ye.iloc[0] / v.iloc[0] - 1
    out.append("calendar years: " + ", ".join(f"{d.year} {x * 100:+.0f}%" for d, x in yr.items()))
    out.append(f"years negative: {(yr < 0).sum()} of {len(yr)}; worst {yr.min() * 100:+.0f}%, best {yr.max() * 100:+.0f}%")
    for a, b in (("2010", "2017"), ("2018", "2022"), ("2023", "2026")):
        s = v[a:b]
        out.append(f"  {a}-{b}: CAGR {cagr(s) * 100:.1f}%, worst fall {mdd(s) * 100:.0f}%")
    for m in (12, 36):
        r = (v / v.shift(21 * m) - 1).dropna()
        out.append(f"rolling {m} months: median {r.median() * 100:+.0f}%, 10th pct {r.quantile(0.1) * 100:+.0f}%, "
                   f"worst {r.min() * 100:+.0f}%, share negative {(r < 0).mean() * 100:.0f}%, share below T-bills "
                   f"{(r < (c['tbill'] / c['tbill'].shift(21 * m) - 1).reindex(r.index)).mean() * 100:.0f}%")
    dd = v / v.cummax() - 1
    under = (dd < -0.2)
    out.append(f"days more than 20% below the last peak: {under.mean() * 100:.0f}% of all days; longest stretch below the "
               f"previous peak: {(dd.lt(0).astype(int).groupby((dd.eq(0)).cumsum()).cumsum().max()) / 252:.1f} years")

# bootstrap of 3-year futures from the filter curve, with a return haircut
r = np.log(c["mom8_filter"]).diff().dropna().values
base = r.mean() * 252
block("== bootstrap, 3 years, block 63 days, 5,000 paths (Momentum 8 + filter)")
for label, target in (("history as it was", None), ("25% a year (planning figure in the study)", 0.25),
                      ("17% a year (forward guess after the boom and survivorship)", 0.17),
                      ("10% a year (just the T-bill rate, no edge left)", 0.10)):
    rr = r if target is None else r - base / 252 + np.log(1 + target) / 252
    n = 252 * 3
    fin, dds = [], []
    for _ in range(5000):
        path = []
        while len(path) < n:
            i = rng.integers(0, len(rr) - 63)
            path.extend(rr[i:i + 63])
        p = np.exp(np.cumsum(path[:n]))
        fin.append(p[-1])
        dds.append((p / np.maximum.accumulate(p) - 1).min())
    fin, dds = np.array(fin), np.array(dds)
    out.append(f"{label}: 3-year multiple median {np.median(fin):.2f}x, 10th pct {np.quantile(fin, .1):.2f}x, 90th pct "
               f"{np.quantile(fin, .9):.2f}x; lose money {np.mean(fin < 1) * 100:.0f}%; end below inflation (1.33x) "
               f"{np.mean(fin < 1.33) * 100:.0f}%; fall of 30%+ at some point {np.mean(dds < -.3) * 100:.0f}%, 40%+ "
               f"{np.mean(dds < -.4) * 100:.0f}%")
text = "\n".join(out)
print(text)
open(os.path.join(HERE, "expectations.out"), "w").write(text)

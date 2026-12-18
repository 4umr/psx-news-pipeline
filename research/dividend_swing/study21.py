"""Plan (two engines 80% + T-bills 20%) by calendar year and through Pakistan's boom-bust cycles, and how its 5-year
result has moved with the KSE-100's (Umer, 18 Dec 2026). Reuses study20's live-rule engines."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
src = (HERE / "study20.py").read_text().split("g0, g2 = growth(), growth(2)")[0]
exec(compile(src, "study20", "exec"))
plan = combine(growth(), 0.8)
u = h.drop_duplicates("date")[["m", "uni_cw"]]
kse_ = u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1).reindex(plan.index)
tb = pd.Series({m: study5.rf_month(m) for m in plan.index})
print("calendar years: plan | KSE-100 (total return) | T-bills")
for y in range(2015, 2027):
    f = lambda s: (1 + s[s.index.str.startswith(str(y))]).prod() - 1  # noqa: E731
    print(f"  {y}: {f(plan)*100:+6.1f}% | {f(kse_)*100:+6.1f}% | {f(tb)*100:+5.1f}%")
cyc = [("2015-02", "2016-12", "Boom: CPEC, MSCI upgrade"), ("2017-06", "2019-12", "Bust: deficits, rupee crash, rates 13.25%, IMF"),
       ("2020-01", "2020-06", "COVID crash and rebound"), ("2020-07", "2021-06", "Recovery: rates 7%"),
       ("2021-07", "2023-06", "Bust: political crisis, rates 22%, default fears"), ("2023-07", "2025-12", "Boom: IMF deal, rate cuts 22% -> 10.5%"),
       ("2026-01", "2026-11", "2026: war sell-off, rate hike to 12%")]
print("\ncycles: plan | KSE-100 | T-bills")
for a, b, lab in cyc:
    f = lambda s: (1 + s[(s.index >= a) & (s.index <= b)]).prod() - 1  # noqa: E731
    print(f"  {a}..{b} {lab:45s} {f(plan)*100:+7.1f}% | {f(kse_)*100:+7.1f}% | {f(tb)*100:+6.1f}%")
pw = np.array([(1 + plan.iloc[i:i + 60]).prod() for i in range(len(plan) - 59)])
kw = np.array([(1 + kse_.iloc[i:i + 60]).prod() for i in range(len(plan) - 59)])
b, a = np.polyfit(np.log(kw), np.log(pw), 1)
print(f"\n5-year windows {len(pw)}: log(plan) = {a:.3f} + {b:.3f} x log(KSE-100 total return); corr {np.corrcoef(np.log(kw), np.log(pw))[0,1]:.2f}")
res = np.log(pw) - (a + b * np.log(kw)); print(f"  residual spread (1 sd) {res.std():.3f}")
for m in (0.8, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0):
    est = np.exp(a + b * np.log(m))
    print(f"  KSE-100 total return x{m:.2f} in 5 years -> plan x{est:.2f} (range x{est*np.exp(-res.std()):.2f}..x{est*np.exp(res.std()):.2f})")

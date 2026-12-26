"""The KSE-100 is a TOTAL RETURN index: PSX adjusts it for cash dividends (the price-only version is KSE100PR, since 30 June 2025).
Until 26 Dec 2026 our notes called it a price index, and some tables added dividends on top. This script gives the right yardsticks.
Index closes: scstrade history. Member basket = our market-value-weighted KSE-100 proxy, dividends in (research/swing_finder/engine.py).
Run: python research/index_check.py"""
import sys, logging, warnings; warnings.filterwarnings("ignore"); logging.disable(50)
from pathlib import Path
from datetime import datetime
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R / "research/public_calls"), str(R / "research/swing_finder")]
import numpy as np, pandas as pd
from pipeline.pf.data import index_series, clean_index
k = clean_index(index_series(datetime(2026, 12, 26))); k.index = pd.to_datetime(k.index)
T = pd.Timestamp
def per(a, z):
    s = pd.concat([pd.Series({T(a): k.asof(T(a))}), k[(k.index > a) & (k.index <= z)]]); y = (T(z) - T(a)).days / 365.25; x = s.iloc[-1] / s.iloc[0]
    return x, x ** (1 / y) - 1, (s / s.cummax() - 1).min()
from final import public, P10, P5, CW, DA, lev, rf_d
import final
def bask(a, z): i, j = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right") - 1; return lev.values[j] / lev.values[i]
print("PROOF: index against its own members, with dividends")
for a, z in (("2012-01-02", "2019-12-31"), ("2019-12-31", "2026-12-15"), ("2016-12-15", "2026-12-15")):
    x, c, f = per(a, z); y = (T(z) - T(a)).days / 365.25; print(f"  {a} to {z}: index {c:.1%} a year, member basket with dividends {bask(a, z) ** (1 / y) - 1:.1%}")
print("\nPERIODS (index as published = dividends in)")
for nm, a, z in (("swing 2012-19", "2012-01-02", "2019-12-31"), ("swing 2020-26", "2019-12-31", "2026-12-15"), ("swing 2012-26", "2012-01-02", "2026-12-15"), ("10 years", "2016-12-15", "2026-12-15"), ("engines 2015-26", "2015-01-30", "2026-12-15"),
                 ("3 years real money", "2023-12-15", "2026-12-15"), ("2024", "2023-12-29", "2024-12-31"), ("2025", "2024-12-31", "2025-12-31"), ("2026", "2025-12-31", "2026-12-15"), ("AHL 1", "2024-11-14", "2025-12-23"), ("AHL 2", "2025-12-23", "2026-12-24"), ("AHL all", "2024-11-14", "2026-12-24"), ("since 2008", "2008-01-01", "2026-12-24")):
    x, c, f = per(a, z); print(f"  {nm:20s} x{x:.2f}  {x - 1:+.1%}  {c:.1%} a year  worst fall {f:.0%}")
print("\nMONEY SYSTEM TABLE (4 Jan 2010 to 4 Dec 2026)")
x, c, f = per("2010-01-04", "2026-12-04"); s = k["2010-01-04":"2026-12-04"]; y = s.resample("YE").last(); yr = pd.concat([s.iloc[:1], y]).pct_change().dropna(); r3 = (s / s.shift(745)).dropna() ** (1 / 3) - 1; n = (T("2026-12-04") - T("2010-01-04")).days / 365.25
print(f"  {c:.1%} a year, worst fall {f:.1%}, worst year {yr.min():.1%}, worst 3 years {r3.min():.1%} a year, Rs 1m -> {x:.1f}m, after 15% tax at the end {(1 + .85 * (x - 1)) ** (1 / n) - 1:.1%}")
print("  from " + ", ".join(f"{b}: {per(f'{b-1}-12-31', '2026-12-04')[1]:.1%}" for b in (2012, 2014, 2016, 2018, 2020, 2022)))
print("\nPUBLIC SWING CALLS: index over the same days (entry close to exit close)")
KI = k.reindex(pd.to_datetime(DA), method="ffill").values
t, _, _ = public(); ix = {d: i for i, d in enumerate(DA)}; t["k100"] = [KI[ix[d] + n] / KI[ix[d]] - 1 for d, n in zip(t.d, t.k)]; t["x"] = t.r - t.k100
for nm, u in (("10 years", t[t.d >= P10]), ("5 years", t[t.d >= P5]), ("2016-21", t[(t.d >= P10) & (t.d < P5)])):
    print(f"  {nm:9s} {len(u)} calls, average {u.r.mean():+.1%}, KSE-100 {u.k100.mean():+.1%} (basket {u.cw.mean():+.1%}), call better in {(u.x > 0).mean():.0%}")
print("\nREAL MONEY, Rs 2 lac: 15 Dec 2023 to 15 Dec 2026"); x, c, f = per("2023-12-15", "2026-12-15"); print(f"  KSE-100 Rs {2e5 * x:,.0f}, after 15% tax on the gain Rs {2e5 + .85 * 2e5 * (x - 1):,.0f}")
from real_money import money
o = []
for d in pd.date_range("2012-01-31", "2023-12-31", freq="ME"):
    e = d + pd.DateOffset(years=3)
    if e > T("2026-12-15"): continue
    o.append((d.year, money(str(d)[:10], str(e)[:10])[0].iloc[-1], 2e5 * per(str(d)[:10], str(e)[:10])[0]))
o = pd.DataFrame(o, columns=["y", "s", "k"]); print(f"  3-year stretches {len(o)}: calls median {o.s.median():,.0f} worst {o.s.min():,.0f}; KSE-100 median {o.k.median():,.0f} worst {o.k.min():,.0f} best {o.k.max():,.0f} lost money {(o.k < 2e5).mean():.0%}; calls ahead (their tax paid, index untaxed) {(o.s > o.k).mean():.0%}; starts 2012-18 KSE-100 {o[o.y <= 2018].k.median():,.0f}")
m = pd.Series(KI, index=DA)[P10:]
print("  KSE-100, 10 years, share of windows that lost money:", {n: f"{((m / m.shift(n)).dropna() < 1).mean():.0%}" for n in (21, 63, 126, 248, 496)})

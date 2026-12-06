"""Money study, part D: is the trend filter + results overlay robust? Average lengths, start years, the 2008 crash
(KSE-100 only, data from 2008), switches per year, and after-tax (15% CGT on gains realised every year for the
active systems; buy-and-hold index fund taxed once at the end; T-bill profit taxed 15%)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "m_combo.py"), encoding="utf-8").read().split('A = ev[ev["A"]]')[0]
exec(src)
CONF_ALL = ev[ev["confirm"]]

print("\n== trend filter length (Core growth + results signals)")
base_kse = D["kse"]
for n in (100, 150, 200, 250):
    kse200[:] = (base_kse > base_kse.rolling(n).mean()).shift(1).fillna(True).values
    v = system("core_growth", 10, CONF_ALL, trend=True)
    sw = int(np.abs(np.diff(kse200[dates.searchsorted(pd.Timestamp('2010-01-04')):].astype(int))).sum())
    s = stats(v, f"{n}-day")
    print(f"{n:3d}-day: CAGR {s['CAGR%']}% max fall {s['max fall%']}% worst yr {s['worst yr%']}% worst 3y {s['worst 3y %/yr']}% "
          f"| 2010-17 {s['2010-17%']} 2018-26 {s['2018-26%']} | switches {sw} ({sw / 17:.1f}/yr)")
# month-end check only (fewer switches): 10-month average on month-end closes
me = base_kse.resample("ME").last()
sig = (me > me.rolling(10).mean()).reindex(dates, method="ffill").shift(1).fillna(True)
kse200[:] = sig.values
v = system("core_growth", 10, CONF_ALL, trend=True)
sw = int(np.abs(np.diff(kse200.astype(int))).sum())
s = stats(v, "10-month")
print(f"10-month (month-end): CAGR {s['CAGR%']}% max fall {s['max fall%']}% worst yr {s['worst yr%']}% worst 3y {s['worst 3y %/yr']}% "
      f"| 2010-17 {s['2010-17%']} 2018-26 {s['2018-26%']} | switches {sw}")
kse200[:] = (base_kse > base_kse.rolling(200).mean()).shift(1).fillna(True).values

print("\n== start year (CAGR to Dec 2026): no filter / 200-day filter / index fund")
for y in (2010, 2012, 2014, 2016, 2018, 2020, 2022):
    st_ = f"{y}-01-03"
    a = system("core_growth", 10, CONF_ALL, start=st_)
    b = system("core_growth", 10, CONF_ALL, trend=True, start=st_)
    k = D["kse_tr"].loc[st_:] / D["kse_tr"].loc[st_:].iloc[0]
    cg = lambda s_: ((s_.iloc[-1] / s_.iloc[0]) ** (365.25 / (s_.index[-1] - s_.index[0]).days) - 1) * 100
    print(f"from {y}: system {cg(a):5.1f}% (max fall {(a / a.cummax() - 1).min() * 100:5.1f}) | with filter {cg(b):5.1f}% "
          f"(max fall {(b / b.cummax() - 1).min() * 100:5.1f}) | index fund {cg(k):5.1f}% (max fall {(k / k.cummax() - 1).min() * 100:5.1f})")

print("\n== KSE-100 from 2008 (includes the 2008 crash): buy and hold vs 200-day filter (T-bills when below)")
kfull = pfd.clean_index(pfd.index_series(pd.Timestamp("2026-12-06").to_pydatetime()))
kfull = kfull[~kfull.index.duplicated()].sort_index()
r = kfull.pct_change().fillna(0)
rfk = pfd.rf_daily(kfull.index, 250, pfd.POLICY)
on = (kfull > kfull.rolling(200).mean()).shift(1).fillna(True)
sw_cost = on.astype(int).diff().abs().fillna(0) * 0.004
tf = (1 + np.where(on, r, rfk) - sw_cost).cumprod()
bh = (1 + r).cumprod()
for nm, s_ in (("buy and hold (price)", bh), ("200-day filter", pd.Series(tf, index=kfull.index))):
    s_ = s_[s_.index >= "2008-01-01"]
    yrs = (s_.index[-1] - s_.index[0]).days / 365.25
    print(f"{nm:22s} {((s_.iloc[-1] / s_.iloc[0]) ** (1 / yrs) - 1) * 100:5.1f}%/yr  max fall {(s_ / s_.cummax() - 1).min() * 100:6.1f}%  "
          f"2008: {(s_[s_.index.year == 2008].iloc[-1] / s_.iloc[0] - 1) * 100:6.1f}%")

print("\n== after tax (approximate)")
def after_tax_active(v, rate=0.15):
    y = v.resample("YE").last()
    y = pd.concat([pd.Series([v.iloc[0]], index=[v.index[0]]), y])
    g = y.pct_change().dropna()
    net = (1 + g.where(g <= 0, g * (1 - rate))).prod()
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    return (net ** (1 / yrs) - 1) * 100
def after_tax_hold(v, rate=0.15):
    x = v.iloc[-1] / v.iloc[0]
    x = 1 + (x - 1) * (1 - rate)
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    return (x ** (1 / yrs) - 1) * 100
cur = pd.read_csv(os.path.join(HERE, "curves.csv"), index_col=0, parse_dates=True)
for c in ("T-bills only", "KSE-100 with dividends (index fund)", "Core growth alone", "Core growth + results signals (10 slots)",
          "Core growth + results + trend filter", "Core defensive + results + trend filter"):
    v = cur[c].dropna()
    f = after_tax_hold if "index fund" in c else after_tax_active
    print(f"{c:45s} before tax {((v.iloc[-1] / v.iloc[0]) ** (365.25 / (v.index[-1] - v.index[0]).days) - 1) * 100:5.1f}%  after tax ~{f(v):5.1f}%")

"""Money study, part C: one system. Money waits in a base (Core growth, Core defensive or T-bills); a results
signal takes a slot (1/N of the portfolio) funded from the base (0.4% switching cost) and returns to the base
after 60 sessions. Optional trend filter: base moves to T-bills while the KSE-100 is below its 200-day average
(checked at each close, acted at the next session). Reports CAGR, volatility, max fall, worst year, years
beating KSE-100 (with estimated dividends), both halves, rolling 3-year and 5-year outcomes."""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:\Users\umera\Documents\new pipeline")
import numpy as np
import pandas as pd

from pipeline import prices
from pipeline.backtest import DEFAULT_COST
from pipeline.pf import data as pfd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"C:\Users\umera\Documents\new pipeline"
H = 60
D = pd.read_csv(os.path.join(HERE, "daily.csv"), index_col=0, parse_dates=True)
ev = pd.read_csv(os.path.join(HERE, "events.csv"), index_col=0, parse_dates=["date"])
raw = pd.read_csv(ROOT + r"\data\history_long.csv.gz", parse_dates=["date"])
raw = raw[raw.date >= "2009-01-01"]
adj = prices.adjust(raw)
AC = adj.pivot(index="date", columns="sym", values="ac").sort_index()
AO = adj.pivot(index="date", columns="sym", values="ao").reindex_like(AC)
VAL = adj.pivot(index="date", columns="sym", values="val").reindex_like(AC)
ADV = VAL.rolling(20).mean()
dates = D.index
AC, AO, ADV = AC.reindex(dates), AO.reindex(dates), ADV.reindex(dates)
ACv, AOv, ADVv = AC.values, AO.values, ADV.values
col = {s: i for i, s in enumerate(AC.columns)}
DIX = {d: i for i, d in enumerate(dates)}
rf = pfd.rf_daily(dates, 250, pfd.POLICY).values

# KSE-100 with estimated dividends: yearly dividend yield of the 40 most traded stocks (value-weighted)
adj["yr"] = adj["date"].dt.year
div = adj[(adj["exf"] < 0.997) & (adj["exf"] > 0.88)].assign(dy=lambda x: 1 - x["exf"])
dmap = {}
for y, gg in adj.groupby("yr"):
    top = gg.groupby("sym")["val"].sum().nlargest(40)
    d = div[(div["yr"] == y) & div["sym"].isin(top.index)].groupby("sym")["dy"].sum().reindex(top.index).fillna(0)
    dmap[y] = float((d * top).sum() / top.sum())
kr = D["kse"].pct_change().fillna(0) + pd.Series([dmap.get(d.year, 0.05) / 250 for d in dates], index=dates)
D["kse_tr"] = (1 + kr).cumprod()
print("dividend yield by year:", {k: round(v * 100, 1) for k, v in dmap.items() if k >= 2010})
kse200 = (D["kse"] > D["kse"].rolling(200).mean()).shift(1).fillna(True).values


def system(base: str, slots: int, sel: pd.DataFrame | None, trend: bool = False, switch=0.004, cap=10e6,
           start="2010-01-04", trend_signals=True):
    br = D[base].pct_change().fillna(0).values if base != "tbill" else rf
    by_day = {}
    if sel is not None:
        for e in sel.sort_values(["date", "prio", "chg"], ascending=[True, True, False]).itertuples():
            if e.no_fill:
                continue
            i = DIX.get(e.date)
            if i is not None and i + 1 < len(dates):
                by_day.setdefault(i + 1, []).append(e)
    i0 = dates.searchsorted(pd.Timestamp(start))
    basev, pos, vals, in_mkt = cap, [], [], True
    for i in range(i0, len(dates)):
        want = kse200[i] if trend else True
        if want != in_mkt:
            basev *= 1 - switch
            in_mkt = want
        basev *= 1 + (br[i] if in_mkt else rf[i])
        keep = []
        for p in pos:
            px = ACv[i, p["c"]]
            if np.isfinite(px):
                p["last"] = px
            if i >= p["exit_i"]:
                basev += p["units"] * p["last"] * (1 - switch)
            else:
                keep.append(p)
        pos = keep
        nav = basev + sum(p["units"] * p["last"] for p in pos)
        held = {p["sym"] for p in pos}
        for e in by_day.get(i, []):
            if len(pos) >= slots or e.sym in held or (trend and not trend_signals and not kse200[i]):
                continue
            c = col.get(e.sym)
            if c is None or not np.isfinite(AOv[i, c]) or AOv[i, c] <= 0:
                continue
            adv = ADVv[i - 1, c] if np.isfinite(ADVv[i - 1, c]) else 0
            size = min(nav / slots, basev, 0.10 * adv)
            if size < 0.25 * nav / slots:
                continue
            basev -= size
            cost = DEFAULT_COST.get(e.tier, 0.013) + (switch if in_mkt and base != "tbill" else 0)
            pos.append({"sym": e.sym, "c": c, "units": size * (1 - cost) / AOv[i, c], "last": AOv[i, c],
                        "exit_i": min(i + H - 1, len(dates) - 1)})
            held.add(e.sym)
        vals.append(basev + sum(p["units"] * p["last"] for p in pos))
    return pd.Series(vals, index=dates[i0:]) / cap


def stats(v: pd.Series, name: str) -> dict:
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    r = v.pct_change().dropna()
    yr = v.resample("YE").last().pct_change()
    yr.iloc[0] = v.resample("YE").last().iloc[0] / v.iloc[0] - 1
    k = D["kse_tr"].reindex(v.index)
    ky = k.resample("YE").last().pct_change()
    ky.iloc[0] = k.resample("YE").last().iloc[0] / k.iloc[0] - 1
    m = v.resample("ME").last()
    r3 = (m / m.shift(36)) ** (1 / 3) - 1
    r5 = m / m.shift(60)
    h1 = v[v.index < "2018-01-01"]
    h2 = v[v.index >= "2018-01-01"]
    cg = lambda s: (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1
    return {"system": name, "CAGR%": round(cg(v) * 100, 1), "vol%": round(r.std() * np.sqrt(250) * 100, 1),
            "max fall%": round((v / v.cummax() - 1).min() * 100, 1), "worst yr%": round(yr.min() * 100, 1),
            "best yr%": round(yr.max() * 100, 1), "beat KSE yrs": f"{int((yr > ky).sum())}/{len(yr)}",
            "2010-17%": round(cg(h1) * 100, 1), "2018-26%": round(cg(h2) * 100, 1),
            "worst 3y %/yr": round(r3.min() * 100, 1), "5y x (median)": round(r5.median(), 2),
            "5y x (worst)": round(r5.min(), 2), "Rs 1m -> (end)": round(v.iloc[-1], 1)}


A = ev[ev["A"]]
CONF = ev[ev["confirm"] & ev["tier"].isin(["Mid", "Small"])]
CONF_ALL = ev[ev["confirm"]]
rows, curves = [], {}


def add(name, v):
    curves[name] = v
    rows.append(stats(v, name))


s0 = dates[dates.searchsorted(pd.Timestamp("2010-01-04"))]
for c in ("tbill", "kse_tr", "ew_liquid", "core_growth", "core_defensive"):
    add({"tbill": "T-bills only", "kse_tr": "KSE-100 with dividends (index fund)", "ew_liquid": "Equal-weight liquid stocks",
         "core_growth": "Core growth alone", "core_defensive": "Core defensive alone"}[c], D[c].loc[s0:] / D[c].loc[s0])
add("Results signals, cash in T-bills (10 slots)", system("tbill", 10, CONF_ALL))
add("Core growth + results signals (10 slots)", system("core_growth", 10, CONF_ALL))
add("Core growth + results signals, mid/small confirmed", system("core_growth", 10, CONF))
add("Core growth + A only (5 slots of 10%)", system("core_growth", 10, A))
add("Core growth + trend filter", system("core_growth", 10, None, trend=True))
add("Core growth + results + trend filter", system("core_growth", 10, CONF_ALL, trend=True))
add("Core defensive + results signals", system("core_defensive", 10, CONF_ALL))
add("Core defensive + results + trend filter", system("core_defensive", 10, CONF_ALL, trend=True))
add("KSE index fund + trend filter", system("kse_tr", 10, None, trend=True))
# capacity
for cap in (1e6, 50e6, 200e6):
    add(f"Core growth + results signals, Rs {cap / 1e6:.0f}m", system("core_growth", 10, CONF_ALL, cap=cap))
# mixes with T-bills (lower risk)
mix = lambda a, b, w: (w * curves[a].pct_change().fillna(0) + (1 - w) * curves[b].pct_change().fillna(0)).add(1).cumprod()
add("60% Core growth+results, 40% T-bills (yearly reset ~ daily)", mix("Core growth + results signals (10 slots)", "T-bills only", 0.6))
T = pd.DataFrame(rows)
pd.set_option("display.width", 300)
pd.set_option("display.max_columns", 30)
print(T.to_string(index=False))
T.to_csv(os.path.join(HERE, "systems.csv"), index=False)
pd.DataFrame(curves).to_csv(os.path.join(HERE, "curves.csv"))
yr = pd.DataFrame({k: v.resample("YE").last() for k, v in curves.items()})
yr = yr.pct_change()
print("\nCalendar years %:")
print((yr[["T-bills only", "KSE-100 with dividends (index fund)", "Core growth alone", "Core growth + results signals (10 slots)",
           "Core growth + results + trend filter", "Core defensive + results + trend filter"]] * 100).round(0).to_string())

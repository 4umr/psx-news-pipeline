"""Money study, part B: the results-signal portfolio as real money. Events = GOOD result (EPS +50% or back to
profit) + up 3%+ on the reaction day, liquid. Buy at the next open (skip if locked up all day), hold 60 sessions,
sell at the close. N equal slots of the current portfolio value; idle cash earns the policy rate (T-bills);
tier round-trip cost at entry; position <= 10% of the stock's 20-day average value traded (capacity).
Grades: A (react >= 5%, stage 2 or RS >= 0.7, run-up <= 15%), C1 (chart confirms), all.
Saves results_daily.csv (one column per variant) and results_trades.csv."""
import json
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:\Users\umera\Documents\new pipeline")
import numpy as np
import pandas as pd

from pipeline import earnings, prices, ta
from pipeline.backtest import DEFAULT_COST
from pipeline.pf import data as pfd
from pipeline.signals import features

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"C:\Users\umera\Documents\new pipeline"
H = 60
T0 = time.time()
meta = json.load(open(ROOT + r"\state\meta.json"))
df = pd.read_csv(ROOT + r"\data\history_long.csv.gz", parse_dates=["date"])
df = df[df.date >= "2009-01-01"]
df = ta.features(features(prices.adjust(df), meta))
res = earnings.classify(pd.read_csv(ROOT + r"\data\results.csv.gz"))
g = df.groupby("sym", sort=False)
n_o, n_h, n_l = g["o"].shift(-1), g["h"].shift(-1), g["l"].shift(-1)
n_ref, n_lim = g["c"].shift(-1) / (1 + g["chg"].shift(-1)), g["limit"].shift(-1)
df["no_fill"] = (n_o >= n_ref * (1 + n_lim - 0.006)) & (n_h <= n_l)
df["r10b"] = df["ac"] / g["ac"].shift(10) - 1
print("features", round(time.time() - T0), "s")
ev = earnings.event_rows(res, df, 2e6, rules={"good3": res["cls"].isin(earnings.GOOD)}, react_min={"good3": 0.03})
ev = ev.join(df[["stage2", "stage4", "rs_rank", "r10b", "no_fill", "tier", "adtv20", "chg"]], rsuffix="_f")
ev = ev[ev["tier"].isin(["Large", "Mid", "Small", "Micro"])]
ev["confirm"] = ev["stage2"].astype(bool) | (ev["rs_rank"] >= 0.7)
ev["A"] = ev["confirm"] & (ev["chg"] >= 0.05) & (ev["r10b"] <= 0.15) & ev["tier"].isin(["Mid", "Small"])
ev["prio"] = np.where(ev["A"], 0, np.where(ev["confirm"], 1, 2))
ev.to_csv(os.path.join(HERE, "events.csv"))
print("events", len(ev), "A", int(ev["A"].sum()))

AC = df.pivot(index="date", columns="sym", values="ac").sort_index()
AO = df.pivot(index="date", columns="sym", values="ao").reindex_like(AC)
ADV = df.pivot(index="date", columns="sym", values="adtv20").reindex_like(AC)
dates = AC.index
rf = pfd.rf_daily(dates, 250, pfd.POLICY).values
ACv, AOv, ADVv = AC.values, AO.values, ADV.values
col = {s: i for i, s in enumerate(AC.columns)}
DIX = {d: i for i, d in enumerate(dates)}


def simulate(sel: pd.DataFrame, slots: int, capital: float, start="2010-01-01", cap_share=0.10):
    """Daily value. sel: events with date (reaction session), sym, tier, prio."""
    by_day = {}
    for e in sel.sort_values(["date", "prio", "chg"], ascending=[True, True, False]).itertuples():
        if e.no_fill:
            continue
        i = DIX.get(e.date)
        if i is None or i + 1 >= len(dates):
            continue
        by_day.setdefault(i + 1, []).append(e)
    cash, pos, vals, trades = capital, [], [], []
    i0 = dates.searchsorted(pd.Timestamp(start))
    for i in range(i0, len(dates)):
        cash *= 1 + rf[i]
        # exits at today's close
        keep = []
        for p in pos:
            if i >= p["exit_i"]:
                px = ACv[i, p["c"]]
                if not np.isfinite(px):
                    px = p["last"]
                cash += p["units"] * px
                trades.append({**p["info"], "exit": dates[i], "ret": px / p["entry"] - 1 - p["cost"]})
            else:
                px = ACv[i, p["c"]]
                if np.isfinite(px):
                    p["last"] = px
                keep.append(p)
        pos = keep
        nav_open = cash + sum(p["units"] * p["last"] for p in pos)
        held = {p["sym"] for p in pos}
        for e in by_day.get(i, []):
            if len(pos) >= slots or e.sym in held:
                continue
            c = col.get(e.sym)
            if c is None:
                continue
            o = AOv[i, c]
            if not np.isfinite(o) or o <= 0:
                continue
            size = min(nav_open / slots, cash, cap_share * (ADVv[i - 1, c] if np.isfinite(ADVv[i - 1, c]) else 0))
            if size < 0.25 * nav_open / slots:
                continue  # too illiquid for this capital
            cost = DEFAULT_COST.get(e.tier, 0.013)
            cash -= size
            units = size / o
            pos.append({"sym": e.sym, "c": c, "units": units, "entry": o, "last": o, "cost": cost,
                        "exit_i": min(i + H - 1, len(dates) - 1),
                        "info": {"sym": e.sym, "entry_date": dates[i], "prio": e.prio, "tier": e.tier, "size": size}})
            held.add(e.sym)
            # cost: taken from the position value on entry
            pos[-1]["units"] *= (1 - cost)
        vals.append(cash + sum(p["units"] * (ACv[i, p["c"]] if np.isfinite(ACv[i, p["c"]]) else p["last"]) for p in pos))
    return pd.Series(vals, index=dates[i0:]), pd.DataFrame(trades)


VARIANTS = {
    "A only, 5 slots": (ev[ev["A"]], 5),
    "A+confirmed, mid/small, 10 slots": (ev[ev["confirm"] & ev["tier"].isin(["Mid", "Small"])], 10),
    "all GOOD+3%, mid/small, 10 slots": (ev[ev["tier"].isin(["Mid", "Small"])], 10),
    "all GOOD+3%, all tiers, 10 slots": (ev, 10),
    "confirmed, all tiers, 10 slots": (ev[ev["confirm"]], 10),
}
out, tr_all = {}, []
for cap in (1e6, 10e6, 50e6):
    for name, (sel, slots) in VARIANTS.items():
        if cap != 10e6 and name not in ("A+confirmed, mid/small, 10 slots", "confirmed, all tiers, 10 slots"):
            continue
        v, tr = simulate(sel, slots, cap)
        key = f"{name} | Rs {cap / 1e6:.0f}m"
        out[key] = v / cap
        if len(tr):
            tr["variant"] = key
            tr_all.append(tr)
        yrs = (v.index[-1] - v.index[0]).days / 365.25
        inv = None
        print(f"{key:52s} {((v.iloc[-1] / cap) ** (1 / yrs) - 1) * 100:5.1f}%/yr max fall {(v / v.cummax() - 1).min() * 100:6.1f}% "
              f"trades {len(tr)} win {((tr.ret > 0).mean() * 100 if len(tr) else 0):.0f}% avg {tr.ret.mean() * 100 if len(tr) else 0:+.1f}%")
pd.DataFrame(out).to_csv(os.path.join(HERE, "results_daily.csv"))
pd.concat(tr_all).to_csv(os.path.join(HERE, "results_trades.csv"), index=False)
print("done", round(time.time() - T0), "s")

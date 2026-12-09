"""Out-of-sample check of the live results rules (9 Dec 2026).

The rules were designed and first tested on 2018-2026 (pipeline/swing_stats.json). This re-runs them on 2011-2026 with
the same code (prices.adjust, signals.features, backtest.forward, earnings.event_rows), so 2011-2017 is data the
rules never saw. Entry = next open (skipped if locked at the limit), exit = close after 60 sessions, costs by size
group, edge = net return minus the average of all liquid stocks of the same size group bought the same day.
Reports: n, mean edge, median, share beating the baseline, t on daily means AND on calendar months (overlapping
60-session windows make the daily t too generous), sub-periods, the best five trades removed, losing years.
Needs data/history_2010.csv.gz and data/results.csv.gz (local, gitignored). Run: python research/validation/results_rules.py
"""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import numpy as np
import pandas as pd

from pipeline import backtest, earnings, prices, research, ta
from pipeline.signals import features
from pipeline.sources import psx

H = 60
META = os.path.join(HERE, "meta_shares.json")
if not os.path.exists(META):
    t = psx.index_table("ALLSHR")
    json.dump({r["sym"]: {"shares": (r.get("shares_m") or 0) * 1e6} for r in t}, open(META, "w"))
meta = json.load(open(META))
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
raw = raw[raw.date >= "2010-06-01"]
sectors = {s: v for s, v in json.load(open(os.path.join(ROOT, "data", "history_2010.sectors.json"))).items()}
print("rows", len(raw), "stocks", raw.sym.nunique(), raw.date.min().date(), raw.date.max().date(), flush=True)
df = ta.features(features(prices.adjust(raw), meta))
dates = pd.Series(1.0, index=pd.DatetimeIndex(sorted(df.date.unique())))
res = earnings.classify(pd.read_csv(os.path.join(ROOT, "data", "results.csv.gz"), parse_dates=["date"]))
print("features done; results", len(res), flush=True)
out = []
for adtv in (10e6, 2e6):
    d = backtest.forward(df.copy(), dates, adtv, backtest.DEFAULT_COST)
    g = d.groupby("sym", sort=False)
    d["r10b"] = d["ac"] / g["ac"].shift(10) - 1
    ev = earnings.event_rows(res, d, adtv)
    try:
        ex = research.events(d, res, sectors, adtv, None)
        ev = pd.concat([ev, ex[ex["signal"] == "earn_accel"]])
    except Exception as e:  # noqa: BLE001
        print("earn_accel skipped:", e)
    good3 = res["cls"].isin(earnings.GOOD)
    ca = earnings.event_rows(res, d, adtv, rules={"A": good3}, react_min={"A": 0.05})
    ca = ca.join(d[["stage2", "rs_rank", "r10b"]], rsuffix="_f")
    ca = ca[ca["tier"].isin(["Mid", "Small"]) & (ca["stage2"].astype(bool) | (ca["rs_rank"] >= 0.7)) & (ca["r10b"] <= 0.15)]
    ca["signal"] = "conviction_A"
    ev = pd.concat([ev[ev["signal"].isin(["results_momentum", "results_reaction", "earn_accel"])], ca])
    cols = ["no_fill", "cost", f"ret{H}", f"bad{H}", f"base{H}"]
    ev = ev.join(d[cols])
    ev = ev[ev[f"ret{H}"].notna() & ~ev[f"bad{H}"] & ~ev["no_fill"] & ev[f"base{H}"].notna()].copy()
    ev["edge"] = ev[f"ret{H}"] - ev["cost"] - ev[f"base{H}"]
    ev["adtv"] = adtv
    out.append(ev[["signal", "date", "sym", "tier", "edge", "adtv"]])
ev = pd.concat(out)
ev.to_csv(os.path.join(HERE, "results_rules_trades.csv"), index=False)


def t_of(x):
    return float(x.mean() / (x.std() / np.sqrt(len(x)))) if len(x) > 4 and x.std() > 0 else float("nan")


lines = []
for adtv in (10e6, 2e6):
    lines.append(f"\n=== liquidity floor Rs {adtv / 1e6:.0f}m a day, 60 sessions, after costs, vs same-size liquid stocks ===")
    lines.append(f"{'rule':20s} {'period':10s} {'n':>5s} {'edge':>7s} {'median':>7s} {'beat':>5s} {'t day':>6s} {'t month':>7s} {'no top5':>8s} {'yrs+':>6s}")
    for name in ("results_momentum", "results_reaction", "earn_accel", "conviction_A"):
        e0 = ev[(ev.signal == name) & (ev.adtv == adtv)]
        for label, a, b in (("2011-17 OOS", "2011-01-01", "2018-01-01"), ("2018-22", "2018-01-01", "2023-01-01"),
                            ("2023-26", "2023-01-01", "2027-01-01"), ("ALL", "2011-01-01", "2027-01-01")):
            e = e0[(e0.date >= a) & (e0.date < b)]
            if len(e) < 8:
                lines.append(f"{name:20s} {label:10s} {len(e):5d}  (too few)")
                continue
            daily = e.groupby("date")["edge"].mean()
            month = e.groupby(e.date.dt.to_period("M"))["edge"].mean()
            trim = e.sort_values("edge", ascending=False).iloc[5:]["edge"].mean()
            yrs = e.groupby(e.date.dt.year)["edge"].mean()
            lines.append(f"{name:20s} {label:10s} {len(e):5d} {e.edge.mean() * 100:6.1f}% {e.edge.median() * 100:6.1f}% "
                         f"{(e.edge > 0).mean() * 100:4.0f}% {t_of(daily):6.2f} {t_of(month):7.2f} {trim * 100:7.1f}% "
                         f"{(yrs > 0).sum():2d}/{len(yrs):2d}")
text = "\n".join(lines)
print(text)
open(os.path.join(HERE, "results_rules.out"), "w").write(text)

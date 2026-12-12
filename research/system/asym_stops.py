"""Exit rules on the best setup from asym_setups.py (strong result + reaction >= 5% + run-up <= 15% + stock above its
200-day + KSE-100 above its 200-day). Entry = next open after the reaction session (adjusted open), costs 1.2% round
trip. Exits tested on CLOSES: hold 60 sessions; stop at -8 / -10 / -12% from entry; stop under the reaction-day low;
trailing stop (close 15% under the highest close since entry); market-trend exit (KSE-100 closes under its 200-day).
Run: python research/system/asym_stops.py (after asym_setups.py)
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices
from pipeline.sources import scs
ev = pd.read_csv(os.path.join(HERE, "asym_events.csv.gz"), parse_dates=["date"])
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index(); AC = AC[AC.index.weekday < 5]
AO = px.pivot(index="date", columns="sym", values="ao").reindex(AC.index)
AL = px.pivot(index="date", columns="sym", values="al").reindex(AC.index)
D = AC.index
idx = pd.DataFrame(scs.index_history(days=6000)); idx["date"] = pd.to_datetime(idx["date"]).dt.tz_localize(None).dt.normalize()
K = idx.set_index("date")["kse_index_close"].astype(float).sort_index(); K = K[~K.index.duplicated()].reindex(D).ffill()
K200 = K.rolling(200).mean()
liq = ev.adtv20 >= 2e6
sel = ev[liq & ev.good & (ev.ear >= 0.05) & (ev.runup <= 0.15) & (ev.own == 1) & (ev.mkt == 1)].copy()
wide = ev[liq & ev.good & (ev.ear >= 0.03) & (ev.mkt == 1)].copy()
COST = 0.012
def paths(x):
    out = []
    for s, dt, ah in zip(x.sym, x.date, x.after_hours.astype(bool)):
        i = D.searchsorted(dt + (pd.Timedelta(days=1) if ah else pd.Timedelta(0)))
        if i + 61 >= len(D): continue
        e = AO[s].iloc[i + 1]
        if not (e > 0): continue
        c = AC[s].iloc[i + 1:i + 61].ffill().values / e
        if np.isnan(c).any(): continue
        out.append({"c": c, "rlow": AL[s].iloc[i] / e, "kup": (K.iloc[i + 1:i + 61] > K200.iloc[i + 1:i + 61]).values, "y": D[i].year})
    return out
def sim(P, rule):
    r = []
    for p in P:
        c = p["c"]; ex = c[-1]; hi = 0
        for j, v in enumerate(c):
            hi = max(hi, v)
            if rule == "hold": continue
            if rule[4:].isdigit() and v < 1 - int(rule[4:]) / 100: ex = v; break
            if rule == "rlow" and v < p["rlow"]: ex = v; break
            if rule == "trail15" and v < hi * 0.85: ex = v; break
            if rule == "mkt" and not p["kup"][j]: ex = v; break
            if rule == "stop10+mkt" and (v < 0.90 or not p["kup"][j]): ex = v; break
        r.append(ex - 1 - COST)
    r = np.array(r)
    win, loss = r[r > 0], r[r <= 0]
    return (f"n {len(r)} avg {r.mean()*100:+5.1f}% med {np.median(r)*100:+5.1f}% lose10+ {(r < -0.10).mean()*100:3.0f}% "
            f"worst {r.min()*100:+5.1f}% p10 {np.quantile(r,.1)*100:+5.1f}% win {len(win)/len(r)*100:3.0f}% W/L {win.mean()/-loss.mean():.2f}")
for name, x in (("BEST SETUP", sel), ("Results momentum + market up", wide)):
    P = paths(x); print(name)
    for rule in ("hold", "stop8", "stop10", "stop12", "rlow", "trail15", "mkt", "stop10+mkt"):
        print(f"  {rule:11s}", sim(P, rule))

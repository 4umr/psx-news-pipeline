"""Short-term setups with a small downside and a good upside (12 Dec 2026).

Events: every result 2011-2026 (research/edge/pead_events.csv.gz: buy the next open after the reaction session,
skipped if locked up, hold 20 / 60 sessions, tier costs; base = same-tier liquid stocks bought the same day).
Filters tested, all point in time: market trend (KSE-100 above its 200-day average), stock above its own 200-day,
run-up before the reaction (10 sessions), surprise rank within the year, reaction size, liquidity.
Downside measures that matter to a trader: share of trades losing 10%+ (absolute, after costs), worst tenth,
median, average win / average loss, plus the excess over similar stocks and t on calendar months.
Run: python research/system/asym_setups.py
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices
from pipeline.sources import scs

ev = pd.read_csv(os.path.join(ROOT, "research", "edge", "pead_events.csv.gz"), parse_dates=["date"])
ev = ev[~ev.no_fill.astype(bool)].dropna(subset=["ret60", "ear", "sue"])
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index(); AC = AC[AC.index.weekday < 5]
S200 = AC.rolling(200, min_periods=150).mean()
D = AC.index
idx = pd.DataFrame(scs.index_history(days=6000)); idx["date"] = pd.to_datetime(idx["date"]).dt.tz_localize(None).dt.normalize()
K = idx.set_index("date")["kse_index_close"].astype(float).sort_index(); K = K[~K.index.duplicated()]
K200 = K.rolling(200).mean(); Kme = K.groupby(K.index.to_period("M")).last(); K10 = Kme.rolling(10).mean()

def react_day(dt, ah):
    i = D.searchsorted(dt + (pd.Timedelta(days=1) if ah else pd.Timedelta(0)))
    return D[i] if i < len(D) else None
rd, mkt, mkt10, own, runup = [], [], [], [], []
for s, dt, ah in zip(ev.sym, ev.date, ev.after_hours.astype(bool)):
    t = react_day(dt, ah); rd.append(t)
    if t is None or s not in AC: mkt.append(np.nan); mkt10.append(np.nan); own.append(np.nan); runup.append(np.nan); continue
    k = K[:t]; mkt.append(float(k.iloc[-1] > K200[:t].iloc[-1]) if len(k) > 200 else np.nan)
    pm = (t.to_period("M") - 1)
    mkt10.append(float(Kme.get(pm, np.nan) >= K10.get(pm, np.nan)) if pm in K10.index and not np.isnan(K10.get(pm, np.nan)) else np.nan)
    a, b = AC.at[t, s], S200.at[t, s]; own.append(float(a > b) if pd.notna(a) and pd.notna(b) else np.nan)
    i = D.get_loc(t); p0 = AC[s].iloc[max(0, i - 10)]
    runup.append(a / p0 - 1 if pd.notna(a) and pd.notna(p0) and p0 > 0 else np.nan)
ev["mkt"], ev["mkt10"], ev["own"], ev["runup"] = mkt, mkt10, own, runup
ev["year"] = ev.date.dt.year
ev["sue_r"] = ev.groupby("year")["sue"].rank(pct=True)
ev["good"] = ev.cls.isin(["big_up", "turnaround"])

def rep(name, x, h=60):
    r = x[f"ret{h}"]; e = x[f"e{h}"]
    if len(x) < 15: print(f"{name:52s} n {len(x):4d} (too few)"); return
    win, loss = r[r > 0], r[r <= 0]
    mo = e.groupby(x.date.dt.to_period("M")).mean(); t = mo.mean() / mo.std() * np.sqrt(len(mo)) if len(mo) > 2 else np.nan
    yrs = e.groupby(x.year).mean(); h1 = e[x.year <= 2018].mean(); h2 = e[x.year >= 2019].mean()
    print(f"{name:52s} n {len(x):4d}  avg {r.mean()*100:+5.1f}% med {r.median()*100:+5.1f}%  lose10+ {(r<-0.10).mean()*100:4.0f}%  "
          f"p10 {r.quantile(.1)*100:+6.1f}%  win {len(win)/len(r)*100:3.0f}%  W/L {win.mean()/-loss.mean() if len(loss) else 0:4.2f}  "
          f"excess {e.mean()*100:+5.1f}% t {t:4.1f}  yrs+ {(yrs>0).sum()}/{len(yrs)}  halves {h1*100:+5.1f}/{h2*100:+5.1f}")

liq = ev.adtv20 >= 2e6
print("60 sessions (absolute returns after costs; excess = vs same-tier liquid stocks)")
rep("All results, liquid", ev[liq])
rep("Market up (KSE > 200-day), all results", ev[liq & (ev.mkt == 1)])
rep("Market down, all results", ev[liq & (ev.mkt == 0)])
b = liq & ev.good & (ev.ear >= 0.03)
rep("Strong result + up 3% (results momentum)", ev[b])
rep("  + market up (200-day)", ev[b & (ev.mkt == 1)])
rep("  + market up (10-month, month before)", ev[b & (ev.mkt10 == 1)])
rep("  + market down", ev[b & (ev.mkt == 0)])
rep("  + stock above own 200-day", ev[b & (ev.own == 1)])
rep("  + market up + own 200-day", ev[b & (ev.mkt == 1) & (ev.own == 1)])
rep("  + market up + run-up <= 15%", ev[b & (ev.mkt == 1) & (ev.runup <= 0.15)])
rep("  + market up + own 200 + run-up <= 15%", ev[b & (ev.mkt == 1) & (ev.own == 1) & (ev.runup <= 0.15)])
c = liq & ev.good & (ev.ear >= 0.05) & (ev.runup <= 0.15)
rep("Strong + up 5% + run-up <= 15%", ev[c])
rep("  + own 200-day (close to Conviction A)", ev[c & (ev.own == 1)])
rep("  + own 200 + market up", ev[c & (ev.own == 1) & (ev.mkt == 1)])
rep("  + own 200 + market down", ev[c & (ev.own == 1) & (ev.mkt == 0)])
s = liq & (ev.sue_r >= 0.8) & (ev.ear >= 0.03)
rep("Top-fifth surprise + up 3%", ev[s])
rep("  + market up + own 200", ev[s & (ev.mkt == 1) & (ev.own == 1)])
rep("Weak or loss result (warning check)", ev[liq & ev.cls.isin(["big_down", "to_loss"])])
rep("  + stock below own 200-day", ev[liq & ev.cls.isin(["big_down", "to_loss"]) & (ev.own == 0)])
print("\n20 sessions")
rep("Strong + up 3%", ev[b], 20)
rep("  + market up + own 200", ev[b & (ev.mkt == 1) & (ev.own == 1)], 20)
rep("Strong + up 5% + run-up <= 15% + own 200", ev[c & (ev.own == 1)], 20)
ev.to_csv(os.path.join(HERE, "asym_events.csv.gz"), index=False)

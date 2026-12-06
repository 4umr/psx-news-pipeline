"""Money study, part A: daily value of the base portfolios (Core growth / Core defensive, 20 stocks, max 2 a sector,
rebuilt every 3 months, 0.4% cost a side, dividends included) + benchmarks (KSE-100 price, equal-weight liquid,
T-bills at the policy rate). 2010-2026, point in time. Saves daily.csv."""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:\Users\umera\Documents\new pipeline")
import numpy as np
import pandas as pd

from pipeline import earnings, prices
from pipeline.pf import data as pfd
from pipeline.sources import scs

HERE = os.path.dirname(os.path.abspath(__file__))
COST, N, UNIV = 0.004, 20, 120
act = {r["company_code"].strip(): (r.get("sector_name") or "").strip().title() for r in scs.daily_activity()
       if r.get("company_code")}
df = pd.read_csv(r"C:\Users\umera\Documents\new pipeline\data\history_long.csv.gz", parse_dates=["date"])
df = df[~df["sym"].astype(str).str.upper().str.endswith("ETF") & ~df["sym"].astype(str).str.startswith("SPAC")]
df = prices.adjust(df)
AC = df.pivot(index="date", columns="sym", values="ac").sort_index()
AC = AC[(AC.index.weekday < 5) & (AC.notna().sum(axis=1) >= 50)]
dates = AC.index
VAL = df.pivot(index="date", columns="sym", values="val").reindex(dates)
C = df.pivot(index="date", columns="sym", values="c").reindex(dates)
EXF = df.pivot(index="date", columns="sym", values="exf").reindex(dates).fillna(1.0)
R = AC.pct_change(fill_method=None)
res = earnings.classify(pd.read_csv(r"C:\Users\umera\Documents\new pipeline\data\results.csv.gz"))
res["date"] = pd.to_datetime(res["date"], errors="coerce")
res["last_yoy"] = res["yoy_cum"].where(res["kind"].isin(["FY", "CY"]), res["yoy_q"])
res = res.dropna(subset=["date"]).sort_values("date")


def z(s):
    r = s.rank(pct=True)
    return (r - r.mean()) / r.std()


def scores(t):
    loc = dates.get_loc(t)
    adv = VAL.iloc[loc - 59:loc + 1].median()
    hist = AC.iloc[:loc + 1].notna().sum()
    px = C.iloc[:loc + 1].ffill().iloc[-1]
    live = AC.iloc[loc].notna()
    ok = [s for s in adv.dropna().index if hist[s] >= 260 and px.get(s, 0) >= 5 and live[s]]
    elig = adv[ok].nlargest(UNIV).index
    mom = AC.iloc[loc - 21][elig] / AC.iloc[loc - 252][elig] - 1
    vol = R.iloc[loc - 251:loc + 1][elig].std() * np.sqrt(250)
    e = EXF.iloc[loc - 251:loc + 1][elig]
    dy = 1 - np.exp(np.log(e.where((e >= 0.93) & (e < 0.997), 1.0)).sum())
    known = res[(res["date"] < t) & res["sym"].isin(elig)].groupby("sym").last()
    fresh = known[(t - known["date"]).dt.days <= 200]
    u = pd.DataFrame({"mom": mom, "vol": vol, "dy": dy, "gro": fresh["last_yoy"].reindex(elig).astype(float),
                      "ttm": known["ttm"].reindex(elig).astype(float), "adv": adv[elig]})
    u = u[~(u["ttm"] < 0)]
    u["z_gro"], u["z_mom"], u["z_lowvol"], u["z_dy"] = z(u["gro"]), z(u["mom"]), -z(u["vol"]), z(u["dy"])
    u["sector"] = [act.get(s, "Unknown") for s in u.index]
    return u


STYLES = {"growth": ["z_gro", "z_mom", "z_lowvol"], "defensive": ["z_gro", "z_lowvol", "z_dy"]}


def choose(u, style, per_sector=2):
    sc = u[STYLES[style]].mean(axis=1, skipna=True).sort_values(ascending=False)
    picks, cnt = [], {}
    for s in sc.index:
        sec = u.loc[s, "sector"]
        if cnt.get(sec, 0) >= per_sector:
            continue
        picks.append(s)
        cnt[sec] = cnt.get(sec, 0) + 1
        if len(picks) == N:
            break
    return picks


me = pd.Series(dates, index=dates).groupby(dates.to_period("M")).last()
rebal = [pd.Timestamp(x) for x in me[me >= pd.Timestamp("2009-12-31")].values[::3]]
SC = {t: scores(t) for t in rebal}
out = {}
minadv = {}
for style in STYLES:
    v, w_old, val, mins = 1.0, {}, {}, []
    for i, t in enumerate(rebal):
        u = SC[t]
        p = choose(u, style)
        mins.append((t, float(u.loc[p, "adv"].min()), float(u.loc[p, "adv"].median())))
        end = rebal[i + 1] if i + 1 < len(rebal) else dates[-1]
        w_new = {s: 1 / len(p) for s in p}
        v *= 1 - COST * sum(abs(w_new.get(s, 0) - w_old.get(s, 0)) for s in set(w_new) | set(w_old))
        seg = AC.loc[t:end]
        rel = (seg[p].ffill() / seg[p].iloc[0]).fillna(1.0)
        path = rel.mean(axis=1)
        for d in seg.index[1:]:
            val[d] = v * path[d]
        last = rel.iloc[-1]
        w_old = (last / last.sum()).to_dict()
        v *= path.iloc[-1]
    out[f"core_{style}"] = pd.Series(val).sort_index()
    minadv[style] = mins
kse = pfd.clean_index(pfd.index_series(pd.Timestamp("2026-12-06").to_pydatetime()))
kse = kse[~kse.index.duplicated()].sort_index()
D = pd.DataFrame(out)
D = D[D.index >= rebal[0]]
D["kse"] = kse.reindex(D.index).ffill()
liq = (VAL.rolling(60).median() >= 5e6).shift(1)
ew = R.where(liq).clip(-0.5, 1).mean(axis=1).reindex(D.index).fillna(0)
D["ew_liquid"] = (1 + ew).cumprod()
rf = pfd.rf_daily(D.index, 250, pfd.POLICY)
D["tbill"] = (1 + rf).cumprod()
D.to_csv(os.path.join(HERE, "daily.csv"))
pd.DataFrame([(s, t.date(), a, b) for s, m in minadv.items() for t, a, b in m],
             columns=["style", "date", "min_adv", "median_adv"]).to_csv(os.path.join(HERE, "core_liquidity.csv"), index=False)
yrs = (D.index[-1] - D.index[0]).days / 365.25
for c in D.columns:
    s = D[c].dropna()
    print(f"{c:15s} {((s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1) * 100:5.1f}%/yr  max fall {(s / s.cummax() - 1).min() * 100:6.1f}%")

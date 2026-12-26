"""Long-term core portfolio test (12 Dec 2026): the tested prediction model's top stocks held monthly, with and
without the KSE-100 trend filter, against the KSE-100, the equal-weight universe and T-bills.

Score = walk-forward lite ridge (the live predict model's 8 inputs), trained only on months before each test year,
tested 2016-2026 out of sample. Each month-end: the 150 most traded stocks (combined_panel). Portfolio = top N
equal weight, adjusted closes (dividends in), 0.4% cost a side on what changes. Trend filter: if the KSE-100's
month-end close is below its 10-month average, the month is in T-bills (SBP policy rate in force / 12).
Reports CAGR, worst fall (monthly), worst 12 months, share of losing years, years beating the KSE-100, halves.
Run: python research/system/core_portfolio.py  (needs research/edge/combined_panel.csv.gz, data/history_2010.csv.gz)
"""
import os, sys, warnings, json
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices
from pipeline.pf.data import POLICY
from pipeline.sources import scs

LITE = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas"]
P = pd.read_csv(os.path.join(ROOT, "research", "edge", "combined_panel.csv.gz"))
P["m"] = pd.PeriodIndex(P["m"], freq="M"); P["year"] = P["m"].dt.year
def fit(tr):
    X = tr[LITE].values - 0.5; y = tr["y"].clip(-0.5, 0.5).values
    return np.linalg.solve(X.T @ X + 50.0 * len(X) / 1000 * np.eye(len(LITE)), X.T @ y)
P["s"] = np.nan
for Y in range(2016, int(P.year.max()) + 1):
    te = P[P.year == Y]; P.loc[te.index, "s"] = (te[LITE].values - 0.5) @ fit(P[P.year < Y])
T = P[P.year >= 2016].copy()

raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index()
AC = AC[AC.index.weekday < 5]
me = AC.groupby(AC.index.to_period("M")).tail(1).index
ME = pd.Series(me, index=me.to_period("M"))
sma200 = AC.rolling(200, min_periods=150).mean()
sect = json.load(open(os.path.join(ROOT, "data", "history_2010.sectors.json")))

idx = pd.DataFrame(scs.index_history(days=6000))
idx["date"] = pd.to_datetime(idx["date"]); idx = idx.set_index("date")["kse_index_close"].astype(float).sort_index()
idx = idx[~idx.index.duplicated()]
kme = idx.groupby(idx.index.to_period("M")).last()
k10 = kme.rolling(10).mean()
pol = sorted((pd.Timestamp(d), r) for d, r in POLICY)
def rate(t):
    r = pol[0][1]
    for d, v in pol:
        if d <= t: r = v
    return r / 100

def run(n=20, filt=False, half=False, own200=False, sector_cap=None, cost=0.004):
    rows, prev = [], {}
    for m, x in T.groupby("m"):
        if m + 1 not in ME.index or m not in ME.index: continue
        a, b = ME[m], ME[m + 1]
        r = (AC.loc[b] / AC.loc[a] - 1).reindex(x.sym).clip(-0.6, 2.0)
        x = x.assign(r=r.values).dropna(subset=["r", "s"])
        if len(x) < 60: continue
        uni = x.r.mean()
        cand = x.sort_values("s", ascending=False)
        if own200:
            ok = [s for s in cand.sym if AC.loc[a].get(s, np.nan) > sma200.loc[a].get(s, np.nan)]
            cand = cand[cand.sym.isin(ok)]
        pick = []
        cnt = {}
        for s in cand.sym:
            sc = sect.get(s, "?")
            if sector_cap and cnt.get(sc, 0) >= sector_cap: continue
            pick.append(s); cnt[sc] = cnt.get(sc, 0) + 1
            if len(pick) >= n: break
        risk_on = True
        if filt and m in kme.index and not np.isnan(k10.get(m, np.nan)):
            risk_on = kme[m] >= k10[m]
        eq_share = 1.0 if risk_on else (0.5 if half else 0.0)
        w = {s: eq_share / len(pick) for s in pick}
        turn = sum(abs(w.get(k, 0) - prev.get(k, 0)) for k in set(w) | set(prev))
        tb = rate(b) / 12
        ret = sum(w[s] * x.set_index("sym").r[s] for s in pick) + (1 - eq_share) * tb - turn * cost
        prev = w
        kr = kme.get(m + 1, np.nan) / kme.get(m, np.nan) - 1
        rows.append({"m": m + 1, "p": ret, "uni": uni, "kse": kr, "tb": tb})
    return pd.DataFrame(rows).set_index("m")

def rep(name, d, col="p"):
    s = d[col]; v = (1 + s).cumprod(); n = len(s)
    cagr = v.iloc[-1] ** (12 / n) - 1
    dd = (v / v.cummax() - 1).min()
    r12 = (1 + s).rolling(12).apply(np.prod, raw=True) - 1
    yrs = (1 + d).groupby(d.index.year).prod() - 1
    lose = (yrs[col] < 0).sum()
    beat = (yrs[col] > yrs["kse"]).sum()
    h1 = (1 + s[s.index.year <= 2020]).prod() ** (12 / max(1, (s.index.year <= 2020).sum())) - 1
    h2 = (1 + s[s.index.year >= 2021]).prod() ** (12 / max(1, (s.index.year >= 2021).sum())) - 1
    vol = s.std() * np.sqrt(12)
    print(f"{name:34s} CAGR {cagr*100:5.1f}%  vol {vol*100:4.1f}%  worst fall {dd*100:6.1f}%  worst 12m {r12.min()*100:6.1f}%  "
          f"losing yrs {lose}/{len(yrs)}  beat KSE {beat}/{len(yrs)}  2016-20 {h1*100:5.1f}%  2021-26 {h2*100:5.1f}%")
    return yrs[col]

base = run()
print(f"Months {len(base)} ({base.index.min()} to {base.index.max()})")
rep("KSE-100 (dividends in)", base, "kse")
rep("Equal-weight 150 traded", base, "uni")
rep("T-bills", base, "tb")
out = {}
for name, kw in [("Top 20", {}), ("Top 20 + trend filter", {"filt": True}), ("Top 20 + half filter", {"filt": True, "half": True}),
                 ("Top 20 + own 200-day", {"own200": True}), ("Top 20 + filter + own 200", {"filt": True, "own200": True}),
                 ("Top 20 max 3/sector + filter", {"filt": True, "sector_cap": 3}), ("Top 30 + filter", {"n": 30, "filt": True}),
                 ("Top 10 + filter", {"n": 10, "filt": True}), ("Top 20 + filter, cost 0.8%", {"filt": True, "cost": 0.008})]:
    d = run(**kw); out[name] = rep(name, d)
pd.DataFrame(out).to_csv(os.path.join(HERE, "core_years.csv"))
d = run(filt=True); y = (1 + d).groupby(d.index.year).prod() - 1
print("\nYear by year, Top 20 + trend filter vs KSE-100:")
for yr, r in y.iterrows(): print(f"  {yr}: {r.p*100:+6.1f}%  KSE {r.kse*100:+6.1f}%  T-bill {r.tb*100:5.1f}%")

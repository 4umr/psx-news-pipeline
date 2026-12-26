"""How PSX moves (market / sector / company) and what wins when the KSE-100 goes nowhere. python phases.py"""
import pickle, json, warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, "."); from datetime import datetime; from pipeline.pf.data import index_series; k = index_series(datetime(2026, 12, 26)); k.index = pd.to_datetime(k.index);
m_ = pickle.load(open(R / "data/swing_mats.pkl", "rb")); P = m_["tri"].copy(); V = m_["adtv"].copy(); sec = m_["sector"].to_dict()
for T in (P, V): T.index = pd.to_datetime(T.index)
P = P.where(P > 0)
M = P.resample("ME").last(); VM = V.resample("ME").last(); km = k.resample("ME").last()
r = np.log(M / M.shift(1)).where(VM.shift(1) >= 5e6)
print("== 1. what moves a share in a month (liquid shares, Rs 5m+ a day), share of all variation")
x = r.stack().rename("r").reset_index(); x.columns = ["d", "s", "r"]; x["g"] = x.s.map(sec); x["r"] = x.r.clip(-.7, .7); x = x[x.d >= "2011-01"]
def dec(x):
    t = ((x.r - x.r.mean()) ** 2).sum(); mk = x.groupby("d").r.transform("mean"); n = x.groupby(["d", "g"]).r.transform("size"); sm = x.groupby(["d", "g"]).r.transform("sum")
    sec_o = ((sm - x.r) / (n - 1) - mk).where(n >= 3)         # peers only, so a share does not explain itself
    a = 1 - ((x.r - mk) ** 2).sum() / t; q = x.assign(e=x.r - mk, s=sec_o).dropna(subset=["s"]); b = np.corrcoef(q.e, q.s)[0, 1] ** 2 * (1 - a); return a, b, 1 - a - b
for n, q in (("all 2011-26", x), ("2017-05..2023-06", x[(x.d >= "2017-06") & (x.d <= "2023-06")]), ("2023-07..2025-12", x[(x.d >= "2023-07") & (x.d <= "2025-12")]), ("2026", x[x.d >= "2026"])): a, b, e = dec(q); print(f"  {n:18s} market {a:.0%}  sector {b:.0%}  company {e:.0%}")
PH = {"flat 2017-05-24..2023-06-23": ("2017-05-24", "2023-06-23"), "flat A 2017-05..2019-08": ("2017-05-24", "2019-08-16"), "flat B 2021-06..2023-06": ("2021-06-14", "2023-06-23"), "boom 2023-06..2026-01": ("2023-06-23", "2026-01-23"), "now 2026-01..2026-12": ("2026-01-23", "2026-12-24"), "2015": ("2014-12-31", "2015-12-31")}
at = lambda T, d: T[:d].ffill(limit=15).iloc[-1]
print("\n== 2. phases: total return, dividends in")
for n, (a, b) in PH.items():
    liq = at(V, a) >= 5e6; q = (at(P, b) / at(P, a) - 1)[liq].dropna(); kr = k[:b].iloc[-1] / k[:a].iloc[-1] - 1; yrs = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
    g = q.groupby(q.index.map(sec)).agg(["median", "size"]); g = g[g["size"] >= 3].sort_values("median", ascending=False)
    print(f"\n{n}: KSE-100 {kr:+.0%} ({yrs:.1f} yrs); shares {len(q)}, median {q.median():+.0%}, made money {(q>0).mean():.0%}, beat KSE {(q>kr).mean():.0%}, +50% or more {(q>.5).mean():.0%}")
    print("  best sectors :", "; ".join(f"{i[:26]} {v['median']:+.0%} ({int(v['size'])})" for i, v in g.head(6).iterrows())); print("  worst sectors:", "; ".join(f"{i[:26]} {v['median']:+.0%} ({int(v['size'])})" for i, v in g.tail(5).iterrows()))
    print("  best shares  :", ", ".join(f"{s} {v:+.0%}" for s, v in q.sort_values(ascending=False).head(14).items()))
    if "DCR" in P: d0 = P["DCR"][:a].dropna(); print("  DCR", f"{at(P,b)['DCR']/at(P,a)['DCR']-1:+.0%}" if len(d0) else "not listed")
print("\n== 3. sector rotation: does the best sector keep leading? (12-month winners, next 12 months)")
S = x.groupby(["d", "g"]).r.agg(["mean", "size"]); S = S[S["size"] >= 3]["mean"].unstack(); S12 = S.rolling(12, min_periods=12).sum(); F12 = S12.shift(-12); 
rk = S12.rank(axis=1, pct=True); ex = F12.sub(F12.mean(axis=1), axis=0); 
for l, mk in (("top third last year", rk > .667), ("middle", (rk > .333) & (rk <= .667)), ("bottom third", rk <= .333)): v = ex.where(mk).stack(); print(f"  {l:20s} next 12m vs average sector {v.mean():+.1%} (beat {(v>0).mean():.0%}, n {len(v)})")
sp = (S12.quantile(.9, axis=1) - S12.quantile(.1, axis=1)); print("  gap between best and worst sectors in a year (median)", f"{np.exp(sp.median())-1:.0%}")

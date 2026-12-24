"""Trying to break D4 (10x dividend + profit not falling + above own 200-day). Run: python research/swing_finder/robust.py"""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as G
import numpy as np, pandas as pd
from engine import *
A0 = ("2012-01-01", "2026-12-15"); A1, A2 = ("2012-01-01", "2019-12-31"), ("2020-01-01", "2026-12-15"); base = SET["D4 value + above own 200-day"]; BX = (120, .15, .15, 0, 0)
def two(lab, sig, ex=BX, **k): print(f"{lab:46s} 12-19 {fm(st(*sim(sig, ex, *A1, **k)))}\n{'':46s} 20-26 {fm(st(*sim(sig, ex, *A2, **k)))}")
two("BASE: target 15%, stop 15%, 120 sessions", base)
print("\nother exits"); [two(n, base, e) for n, e in {"target 10%, stop 15%": (120, .15, .10, 0, 0), "target 20%, stop 15%": (120, .15, .20, 0, 0), "target 25%, stop 15%": (120, .15, .25, 0, 0), "target 15%, stop 10%": (120, .10, .15, 0, 0), "target 15%, stop 20%": (120, .20, .15, 0, 0), "target 15%, no stop": (120, 0, .15, 0, 0), "target 15%, stop 15%, 60 sessions": (60, .15, .15, 0, 0), "no target, stop 15%, 120": (120, .15, 0, 0, 0)}.items()]
print("\nother rules"); two("without the profit check", mem & v2 & ab); two("without the 200-day check", val); two("without the dividend rule (profit up, above 200d)", mem & pup & ab)
two("yield 8%+", mem & cons & (y >= .08) & pup & ab); two("yield 12%+", mem & v2 & (y >= .12) & pup & ab); two("+ market above 200-day", base & up2); two("+ dividend raised", base & b("raised"))
print("\nhandling"); two("bought one session late", shift(base, 1)); two("1% a side", base, side=.01); two("5 slots", base, slots=5); two("12 slots", base, slots=12)
rr = [(st(*sim(base, BX, *A1, seed=q)), st(*sim(base, BX, *A2, seed=q))) for q in range(12)]
for nm, i in (("12-19", 0), ("20-26", 1)): print(f"random order of picks, 12 tries {nm}: a year {min(r[i]['cagr'] for r in rr):.1%} to {max(r[i]['cagr'] for r in rr):.1%}, win {min(r[i]['win'] for r in rr):.0%} to {max(r[i]['win'] for r in rr):.0%}, worst fall {min(r[i]['dd'] for r in rr):.0%}")
nv, t = sim(base, BX, *A0); t["yr"] = t.d.str[:4]; k = lev.copy(); k.index = D
print("\nyear by year: account | KSE-100 with dividends | T-bills | calls bought, share that made money, average")
yr = nv.index.str[:4]
for q in sorted(set(yr)):
    e = nv[yr == q]; p0 = nv[nv.index < e.index[0]]; r = e.iloc[-1] / (p0.iloc[-1] if len(p0) else 1) - 1; ks = k[k.index.str[:4] == q]; kp = k[k.index < ks.index[0]].iloc[-1]; g = t[t.yr == q]; print(f"   {q}: {r:+6.1%} | {ks.iloc[-1]/kp-1:+6.1%} | {np.prod(1+rf_d[[d[:4]==q for d in D]])-1:+5.1%} | {len(g):3d} {(g.r>0).mean() if len(g) else 0:4.0%} {g.r.mean() if len(g) else 0:+6.1%}")
print("\nstocks:", t.groupby("s").r.agg(["size", "mean"]).sort_values("size", ascending=False).head(14).round(2).T.to_string()); print("sectors:", t.s.map(Mx["sector"]).value_counts().head(8).to_dict())
b5 = t.r.sort_values(ascending=False); print(f"\nall {len(t)} calls: win {(t.r>0).mean():.0%} avg {t.r.mean():+.1%}; without the best 10: {b5.iloc[10:].mean():+.1%}; losing calls in a row, worst: {max(len(list(g)) for v, g in __import__('itertools').groupby(t.sort_values('d').r <= 0) if v)}")
idle = 1 - np.mean([1]); m = t.groupby(t.d.str[:7]).r.mean(); print("months with a call", len(m), "of 180; average month's calls t", f"{m.mean()/m.std()*len(m)**.5:.1f}")
i = nD - 1; print("\nqualify", D[i], [S[j] for j in np.where(base[i])[0]], "| value without the 200-day:", [S[j] for j in np.where(val[i])[0]], "| last buys", t.tail(8)[["d", "s", "r", "k"]].values.tolist())

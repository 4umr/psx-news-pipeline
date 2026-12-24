"""Do calls get more accurate when independent proven signals agree? Six yes/no checks fixed in advance (each proven alone in
earlier studies), counted at every month-end for every KSE-100 member; bought at the next open. Also the reverse (avoid)."""
import pickle, sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
import numpy as np, pandas as pd
D = pickle.load(open(ROOT / "data/model2_v2.pkl", "rb")); A = D["A"]; A["s"] = D["Aold"]; A["n"] = D["Anew"]
h = pickle.load(open(ROOT / "data/kse_cache.pkl", "rb"))["h"]
T = h.pivot(index="date", columns="sym", values="tri").sort_index().ffill(); AO = h.pivot(index="date", columns="sym", values="adj_o").sort_index(); AC = h.pivot(index="date", columns="sym", values="adj_c").sort_index()
ix = {d: i for i, d in enumerate(T.index)}; co = {s: j for j, s in enumerate(T.columns)}; tv, ov, cv = T.values, AO.values, AC.values
i_, j_ = A.date.map(ix).values, A.sym.map(co).values
for k in (21, 63, 126, 252):
    ok = i_ + k < len(T); r = np.full(len(A), np.nan); a, b = i_[ok], j_[ok]
    g = np.where((ov[a + 1, b] > 0) & (cv[a + 1, b] > 0), ov[a + 1, b] / cv[a + 1, b], 1.0); r[ok] = tv[a + k, b] / (tv[a + 1, b] * g) - 1 - .01
    A[f"r{k}"] = r; A[f"e{k}"] = A[f"r{k}"] - A.groupby("m")[f"r{k}"].transform("mean"); A[f"b{k}"] = A[f"r{k}"] - A.groupby("m")[f"r{k}"].transform("median")
Z = A[A.s.notna()].copy(); pc = lambda c: Z.groupby("m")[c].rank(pct=True)
Z["dec"] = pc("s")
CH = {"model top fifth": Z.dec > .8, "dividend rule (10x)": Z.v2.astype(bool), "strong last result": (Z.good == 1) & (Z.ear > 0),
      "sector ahead (top third)": pc("sec3") > .67, "above 200-day average": Z.above200 == 1, "calm (own volatility below half)": pc("ivol") < .5}
Z["k"] = sum(v.astype(int) for v in CH.values())
def line(n, q):
    if len(q) < 30: print(f"{n:44s} n {len(q)}"); return
    s = f"{n:44s} n {len(q):5d}"
    for k in (21, 63, 126, 252):
        x = q[[f"r{k}", f"e{k}", f"b{k}", "m"]].dropna(); y = x.groupby(x.m.str[:4])[f"e{k}"].mean()
        s += f" | {(x[f'r{k}']>0).mean():.0%} {(x[f'b{k}']>0).mean():.0%} {x[f'e{k}'].mean():+.1%} {int((y>0).sum())}/{len(y)}"
    print(s)
print("each block (1, 3, 6, 12 months): made money | beat the middle KSE-100 stock | extra vs average | years ahead\n")
line("all members", Z)
for n, v in CH.items(): line(n, Z[v])
print()
for k in range(7): line(f"{k} of 6 agree", Z[Z.k == k])
line("4+ of 6", Z[Z.k >= 4]); line("5+ of 6", Z[Z.k >= 5])
for lo, hi in (("2015", "2020"), ("2021", "2026")): line(f"   4+ of 6, {lo}-{hi}", Z[(Z.k >= 4) & Z.m.str[:4].between(lo, hi)])
print("\ntwo engines agree: model top fifth AND dividend rule"); q = Z[CH["model top fifth"] & CH["dividend rule (10x)"]]; line("   both", q)
for lo, hi in (("2015", "2020"), ("2021", "2026")): line(f"   both, {lo}-{hi}", q[q.m.str[:4].between(lo, hi)])
print("\nAVOID side"); av = Z.dec <= .2
line("model bottom fifth", Z[av]); line("bottom fifth, below 200-day", Z[av & (Z.above200 == 0)]); line("0 of 6 agree + model bottom fifth", Z[av & (Z.k == 0)])
kc = h.drop_duplicates("date").set_index("date")["uni_cw"]; lev = (1 + kc).cumprod(); up = (lev > lev.rolling(200).mean()); Z["mk"] = Z.date.map(up)
print("\nmarket state"); line("4+ of 6, market above 200-day", Z[(Z.k >= 4) & Z.mk]); line("4+ of 6, market below 200-day", Z[(Z.k >= 4) & ~Z.mk.astype(bool)])
per = Z[Z.k >= 4].groupby("m").size(); print("4+ of 6: stocks a month, median", per.median(), "| months with none", Z.m.nunique() - len(per))
print("latest month", Z.m.max(), Z[(Z.m == Z.m.max()) & (Z.k >= 4)].sort_values("k", ascending=False)[["sym", "k"]].values.tolist())

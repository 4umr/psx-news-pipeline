"""Robustness of the wide straight-line model (models.py): penalty, inputs left out, number held, year by year, and the
effect inside the two-engine plan. Run: PYTHONWARNINGS=ignore python research/model2/robust.py"""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "research/dividend_swing")]
import numpy as np, pandas as pd
import models as M
P, W, L8, A15, PX = M.P, M.W, M.L8, M.A15, M.PX
STAT = ["ep", "bp", "fscore", "roe5", "ep_sr", "bp_sr"]; YLD = ["y", "y_sr", "divnear"]; RISK = ["vol", "ivol", "beta", "max5", "volch"]
RES = ["sue", "ear", "good", "eg", "since_res", "ear_fresh", "sue_fresh"]
NOSTAT_F = [c for c in W if c not in ("fscore", "roe5")]
def sc(cols, lam, tgt="kx21"): return pd.concat([M.one(f"ridge{lam}", cols, tgt, t) for t in range(2015, 2027)]).reindex(P.index)
V = {"LIVE 8": (L8, 5), "wide lam 5": (W, 5), "wide lam 20": (W, 20), "wide lam 100": (W, 100), "no yield inputs": ([c for c in W if c not in YLD], 20),
     "no risk inputs": ([c for c in W if c not in RISK], 20), "no results inputs": ([c for c in W if c not in RES], 20), "no statements": (PX, 20),
     "no F-score / ROE": (NOSTAT_F, 20), "live 8 + yield + ivol": (L8 + ["y", "y_sr", "ivol"], 5),
     "live 8 + ivol resmom rev_sr max5 sec3 y y_sr": (L8 + ["ivol", "resmom", "rev_sr", "max5", "sec3", "y", "y_sr"], 5)}
S = {n: sc(*a) for n, a in V.items()}
rk = lambda s: s.groupby(P["m"]).rank(pct=True)
a3 = sc(W, 20, "kx63"); S["wide 1m + 3m targets"] = rk(S["wide lam 20"]) + rk(a3)
S["wide + live 8 average"] = rk(S["wide lam 20"]) + rk(S["LIVE 8"])
src = open(ROOT / "research/dividend_swing/study20.py").read().split("def growth")[0].replace("Path(__file__).resolve().parent", f'Path("{ROOT}/research/dividend_swing")')
ns = {}; exec(src, ns); inc_w, mr = ns["inc_w"], ns["mr"]
import study5
def inc(side=.005):
    out, wp = {}, {}
    for m, n in M.nx.items():
        if m < "2015-01" or m not in inc_w: continue
        w = inc_w[m]; r = (1 - sum(w.values())) * study5.rf_month(n)
        for x, v in w.items():
            y = np.nan_to_num(M.mr.at[x, n]) if x in M.mr.index else 0; new = max(v - wp.get(x, 0), 0)
            r += new * ((1 + y) / (1 + M.GAP.get((x, n), 0)) - 1) + (v - new) * y
        for x, v in wp.items(): r += max(v - w.get(x, 0), 0) * M.GAP.get((x, n), 0)
        out[n] = r - side * sum(abs(w.get(x, 0) - wp.get(x, 0)) for x in set(w) | set(wp)); wp = w
    r = pd.Series(out); return r[r.index <= "2026-11"]
I = inc(); c = lambda x: ((1 + x).prod() ** (12 / len(x)) - 1) * 100; dd = lambda r: ((1 + r).cumprod() / (1 + r).cumprod().cummax() - 1).min() * 100
print(f"income half alone {c(I):.1f} worst {dd(I):.1f}")
base = M.port(S["LIVE 8"]); b2 = (base + I) / 2
def ln(n, r, b): e = (r - b).dropna(); y = e.groupby(e.index.str[:4]).sum(); return f"{c(r):5.1f} worst {dd(r):6.1f} 15-20 {c(r[r.index<'2021']):5.1f} 21-26 {c(r[r.index>='2021']):5.1f} extra {e.mean()*1200:+5.1f} (t {e.mean()/(e.std() or 1)*len(e)**.5:+.1f}, yrs {int((y>0).sum())}/{len(y)})"
PR = {n: M.port(s) for n, s in S.items()}
for n, r in PR.items():
    d = P.assign(s=S[n]).dropna(subset=["s", "x21"]); ic = d.groupby("m").apply(lambda g: g.s.corr(g.x21, method="spearman"))
    print(f"{n:46s} IC {ic.mean():.3f} ({ic[ic.index<'2021'].mean():.3f}/{ic[ic.index>='2021'].mean():.3f}) growth {ln(n, r, base)}\n{'':46s} two-engine      {ln(n, (r+I)/2, b2)}")
for t in ((5, 10), (15, 30), (20, 40)):
    x, y = M.port(S["wide lam 20"], *t), M.port(S["LIVE 8"], *t); print("hold", t, "wide", ln("", x, y))
x = PR["wide lam 20"]; print("by year wide / live8 / average:", {y: tuple(round(((1 + q[q.index.str[:4] == y]).prod() - 1) * 100) for q in (x, base, M.EW)) for y in sorted(set(x.index.str[:4]))})
X = M.R[W].values; k = P["kx21"].notna(); w = np.linalg.solve(X[k].T @ X[k] + 20 * k.sum() / 100 * np.eye(len(W)), X[k].T @ P.loc[k, "kx21"])
print("weights:", ", ".join(f"{a} {b*100:+.1f}" for a, b in sorted(zip(W, w), key=lambda t: -abs(t[1]))[:22]))

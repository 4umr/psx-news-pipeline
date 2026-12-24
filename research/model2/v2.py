"""Model v2 = the live 8 inputs + pipeline/factors.EXTRA, tested on two universes with the SAME function the live system
uses. A: KSE-100 members (kse_panel11, growth engine). B: the 150 most traded (combined_panel, /predict cards).
Also an honest input choice: extras picked on 2011-2018 only, judged on 2019-2026."""
import pickle, sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; sys.path[:0] = [str(HERE), str(ROOT)]
import numpy as np, pandas as pd
from pipeline.factors import extra, EXTRA
import models as M
L8 = M.L8; h = pickle.load(open(ROOT / "data/kse_cache.pkl", "rb"))["h"]
TRI = h.pivot(index="date", columns="sym", values="tri").sort_index(); Y = h.pivot(index="date", columns="sym", values="y").sort_index()
sec = h.drop_duplicates("sym", keep="last").set_index("sym")["sector"].to_dict()
def add(p, d):
    out = []
    for m, g in p.groupby("m"):
        dt = d[m]; e = extra(TRI, dt, list(g.sym), sec, Y.loc[dt]); out.append(e.reindex(g.sym).set_index(g.index))
    return pd.concat(out).reindex(p.index)
last = {m: g.max() for m, g in pd.Series(TRI.index, index=[x[:7] for x in TRI.index]).groupby(level=0)}
def fit_w(X, Yy, lam=5): return np.linalg.solve(X.T @ X + lam * len(X) / 100 * np.eye(X.shape[1]), X.T @ Yy)
def wf(p, cols, tgt, first=2015, lam=5):
    R = p.groupby("m")[cols].rank(pct=True).fillna(.5) - .5; k = p.groupby("m")[tgt].rank(pct=True) - .5; yy = p.m.str[:4].astype(int); s = pd.Series(np.nan, index=p.index)
    for t in range(first, 2027):
        tr = (p.m <= f"{t-1}-11") & k.notna(); s[yy == t] = R[yy == t].values @ fit_w(R[tr].values, k[tr].values, lam)
    return s
ic = lambda p, s, t: p.assign(s=s).dropna(subset=["s", t]).groupby("m").apply(lambda g: g.s.corr(g[t], method="spearman"))
tt = lambda x: x.mean() / x.std() * len(x) ** .5
def cmp(p, a, b, t, lab):
    x, y = ic(p, a, t), ic(p, b, t); d = (y - x).dropna()
    dec = lambda s: p.assign(s=s)[s.notna()].groupby("m")["s"].rank(pct=True)
    f = lambda s: (lambda q: f"top tenth beat {(p.loc[q[q>.9].index, t].dropna()>0).mean():.1%} avg {p.loc[q[q>.9].index, t].mean():+.2%} | bottom beat {(p.loc[q[q<=.1].index, t].dropna()>0).mean():.1%} avg {p.loc[q[q<=.1].index, t].mean():+.2%}")(dec(s))
    print(f"{lab}: IC old {x.mean():.3f} new {y.mean():.3f}, gain {d.mean():+.4f} t {tt(d):.1f}, months better {(d>0).mean():.0%}, yrs {int((d.groupby(d.index.str[:4]).mean()>0).sum())}/{d.index.str[:4].nunique()}\n   old {f(a)}\n   new {f(b)}")
if __name__ == "__main__":
    A = M.P.copy(); E = add(A, last); 
    for c in EXTRA: A[c] = E[c]
    M.P = A; old, new = wf(A, L8, "x21"), wf(A, L8 + EXTRA, "x21")
    print("A. KSE-100 members"); cmp(A, old, new, "x21", "1 month"); cmp(A, old, new, "x63", "3 months")
    po, pn = M.port(old), M.port(new); c = lambda x: ((1 + x).prod() ** (12 / len(x)) - 1) * 100; e = pn - po
    print(f"growth top 10: old {c(po):.1f} new {c(pn):.1f} extra {e.mean()*1200:+.1f}/yr t {tt(e):.1f}; worst {((1+po).cumprod()/(1+po).cumprod().cummax()-1).min():.0%} / {((1+pn).cumprod()/(1+pn).cumprod().cummax()-1).min():.0%}")
    # honest choice: every price / yield / results input judged on 2011-2018 only, |t| >= 3
    pool = [x for x in M.PX if x not in L8]; q = A[A.m <= "2018-11"]
    T1 = {x: tt(q.dropna(subset=[x, "x21"]).groupby("m").apply(lambda g: g[x].corr(g.x21, method="spearman") if len(g) > 25 else np.nan).dropna()) for x in pool}
    pick = [x for x in pool if abs(T1[x]) >= 3]; hon = wf(A, L8 + pick, "x21", first=2019)
    print("chosen on 2011-18 only:", pick); z = A.m >= "2019"
    cmp(A, old.where(z), hon.where(z), "x21", "honest choice, 2019-26"); r1, r0 = M.port(hon), M.port(old.where(z)); e = r1 - r0
    print(f"   growth 2019-26: old {c(r0):.1f} honest {c(r1):.1f} v2 {c(M.port(new.where(z))):.1f}; honest extra t {tt(e):.1f}")
    B = pd.read_csv(ROOT / "research/edge/combined_panel.csv.gz"); B["m"] = B["m"].astype(str)
    prev = dict(zip(sorted(last)[1:], sorted(last)))   # combined_panel's month = the month that is predicted
    # find the panel's convention: does y belong to month m or m+1?
    mret = h.assign(g=1 + h.tr.fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1); k0 = pd.Series([mret.get((s, m), np.nan) for s, m in zip(B.sym, B.m)], index=B.index)
    print("B: corr of y with the same month's return", round(B.y.corr(k0), 2))
    dd = {m: last[prev[m]] for m in B.m.unique() if m in prev}; B = B[B.m.isin(dd)].reset_index(drop=True)
    E = add(B.drop(columns=[x for x in EXTRA if x in B]), dd); B["ymret"] = B["y"]; 
    for x in EXTRA: B[x] = E[x]
    y3 = B.set_index(["sym", "m"])["ymret"]; nm = {a: b for b, a in prev.items()}
    B["y3"] = [sum(y3.get((s, q_), np.nan) for q_ in (m, nm.get(m), nm.get(nm.get(m)))) for s, m in zip(B.sym, B.m)]
    o, n = wf(B, L8, "ymret"), wf(B, L8 + EXTRA, "ymret"); print("B. 150 most traded"); cmp(B, o, n, "ymret", "1 month"); cmp(B, o, n, "y3", "3 months")
    pickle.dump({"A": A, "B": B, "Anew": new, "Bnew": n, "Aold": old, "Bold": o}, open(ROOT / "data/model2_v2.pkl", "wb"))

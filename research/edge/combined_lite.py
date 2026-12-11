"""Walk-forward ridge with feature subsets (from combined_panel.csv.gz): how much do statement-based features add?"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
P = pd.read_csv(os.path.join(HERE, "combined_panel.csv.gz"))
P["m"] = pd.PeriodIndex(P["m"], freq="M"); P["year"] = P["m"].dt.year
ALL = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas", "fscore", "pb", "dy", "du"]
LITE = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas"]
def run(feats, name, lam_k=50.0):
    P["s"] = np.nan; W = {}
    for Y in range(2016, int(P.year.max()) + 1):
        tr, te = P[P.year < Y], P[P.year == Y]
        X = tr[feats].values - 0.5; y = tr["y"].clip(-0.5, 0.5).values
        w = np.linalg.solve(X.T @ X + lam_k * len(X) / 1000 * np.eye(len(feats)), X.T @ y); W[Y] = w
        P.loc[te.index, "s"] = (te[feats].values - 0.5) @ w
    T = P[P.year >= 2016]
    ic = T.groupby("m").apply(lambda x: x["s"].corr(x["y"], method="spearman"))
    pw, rows = {}, []
    for m, x in T.groupby("m"):
        top = x.nlargest(20, "s"); w = dict(zip(top.sym, [0.05] * 20))
        turn = sum(abs(w.get(k, 0) - pw.get(k, 0)) for k in set(w) | set(pw)) / 2; pw = w
        rows.append((m, top.y.mean() - turn * 0.008, x.nsmallest(20, "s").y.mean()))
    pt = pd.DataFrame(rows, columns=["m", "top", "bot"]).set_index("m")
    yrs = pt.top.groupby(pt.index.year).sum()
    print(f"{name:12s} IC {ic.mean():+.3f} t {ic.mean()/ic.std()*np.sqrt(len(ic)):.1f} | top-20 {pt.top.mean()*1200:+5.1f}%/yr "
          f"t {pt.top.mean()/pt.top.std()*np.sqrt(len(pt)):.2f} yrs+ {(yrs>0).sum()}/{len(yrs)} | bottom-20 {pt.bot.mean()*1200:+5.1f}%/yr")
    return W
run(ALL, "all 12"); W = run(LITE, "lite 8")
for lam in (10.0, 200.0): run(LITE, f"lite lam{int(lam)}", lam)
print("lite weights fitted on 2011-2025 (for 2026):", {f: round(v, 4) for f, v in zip(LITE, W[max(W)])})

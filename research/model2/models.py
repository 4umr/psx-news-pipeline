"""Model contest on the panel (panel.py). Each test year 2015-2026 is scored by a model fitted only on months whose
outcome was known before the year began. Inputs = ranks within the month. Portfolio: top 10, kept while in the top 20,
equal weight, bought at the next session's open, 0.5% a side; yardstick = the equal-weight average member.
Run: python research/model2/models.py   (scikit-learn + lightgbm on PYTHONPATH; research only)"""
import sys, warnings, pickle, os
from pathlib import Path
import numpy as np, pandas as pd
from joblib import Parallel, delayed
warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
P = pd.read_pickle(ROOT / "data/model2_panel.pkl").reset_index(drop=True)
NEW = P.attrs.get("new") or []
L8 = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas"]
A15 = L8 + ["y", "ep", "bp", "fscore", "roe5", "sec3", "eg"]
W = A15 + NEW
PX = [c for c in W if c not in ("ep", "bp", "fscore", "roe5", "ep_sr", "bp_sr")]   # no company statements needed
R = P.groupby("m")[W].rank(pct=True).fillna(.5) - .5
for t in ("x21", "x63"): P["k" + t] = P.groupby("m")[t].rank(pct=True) - .5
yr = P["date"].str[:4].astype(int)
def ridge(X, Y, Z, lam): return Z @ np.linalg.solve(X.T @ X + lam * len(X) / 100 * np.eye(X.shape[1]), X.T @ Y)
def one(kind, cols, tgt, t):
    cut = f"{t-1}-11-30" if tgt == "kx21" else f"{t-1}-09-30"
    tr = (P["date"] <= cut) & P[tgt].notna(); te = yr == t
    X, Y, Z = R.loc[tr, cols].values, P.loc[tr, tgt].values, R.loc[te, cols].values
    if kind.startswith("ridge"): s = ridge(X, Y, Z, float(kind[5:] or 5))
    elif kind == "lgbm":
        import lightgbm as lgb
        s = np.mean([lgb.LGBMRegressor(n_estimators=250, learning_rate=.02, num_leaves=8, min_child_samples=150, subsample=.7, subsample_freq=1,
              colsample_bytree=.4, reg_lambda=20, random_state=k, n_jobs=1, verbose=-1).fit(X, Y).predict(Z) for k in range(3)], axis=0)
    elif kind == "trees":
        from sklearn.ensemble import ExtraTreesRegressor
        s = ExtraTreesRegressor(300, max_depth=7, min_samples_leaf=40, max_features=.3, random_state=1, n_jobs=1).fit(X, Y).predict(Z)
    elif kind == "vote":   # inputs whose monthly IC was |t| >= 2 with one sign in both past halves; equal votes
        d = pd.DataFrame(X, columns=cols); d["m"], d["Y"] = P.loc[tr, "m"].values, Y
        ic = d.groupby("m").apply(lambda g: g[cols].corrwith(g["Y"])).dropna(how="all"); h_ = len(ic) // 2
        tt = ic.mean() / ic.std() * np.sqrt(ic.notna().sum()); ok = (tt.abs() >= 2) & (np.sign(ic[:h_].mean()) == np.sign(ic[h_:].mean()))
        s = Z @ (np.sign(tt) * ok).fillna(0).values
    return pd.Series(s, index=P.index[te])
SPEC = {"LIVE 8 inputs, ridge": ("ridge5", L8, "kx21"), "15 inputs, ridge": ("ridge5", A15, "kx21"),
        "wide, ridge": ("ridge20", W, "kx21"), "wide no statements, ridge": ("ridge20", PX, "kx21"), "wide, ridge 3m target": ("ridge20", W, "kx63"),
        "wide, boosted trees": ("lgbm", W, "kx21"), "wide, random trees": ("trees", W, "kx21"), "wide no statements, trees": ("trees", PX, "kx21"),
        "proven inputs, equal vote": ("vote", W, "kx21"), "8 inputs, random trees": ("trees", L8, "kx21")}
h = pickle.load(open(ROOT / "data/kse_cache.pkl", "rb"))["h"]
h = h[h.m >= "2014-12"]; mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
f = h.sort_values("date").groupby(["sym", "m"]).head(1); g_ = (f.o / (f.c / (1 + f.tr.fillna(0))) - 1).clip(-.12, .12).fillna(0)
GAP = dict(zip(zip(f.sym, f.m), g_)); LOCK = {(s, m) for s, m, a, b, q in zip(f.sym, f.m, f.h, f.l, g_) if a == b and q > .045}
EW = h.drop_duplicates("date").groupby("m")["uni_ew"].apply(lambda s: (1 + s).prod() - 1)
months = sorted(mr.columns); nx = dict(zip(months, months[1:]))
def port(s, top=10, keep=20, side=.005):
    held, wp, out = set(), {}, {}
    q = P.assign(s=s)[s.notna()]
    for m, g in q.groupby("m"):
        if m not in nx: continue
        n = nx[m]; o = g.sort_values("s", ascending=False)["sym"].tolist(); r_ = {x: i for i, x in enumerate(o)}
        held = {x for x in held if r_.get(x, 999) < keep} | {x for x in o[:top] if (x, n) not in LOCK}
        held = set(sorted(held, key=lambda x: r_[x])[:keep]); w = {x: 1 / len(held) for x in held}; r = 0
        for x, v in w.items():
            y = np.nan_to_num(mr.at[x, n]) if x in mr.index else 0; new = max(v - wp.get(x, 0), 0); r += new * ((1 + y) / (1 + GAP.get((x, n), 0)) - 1) + (v - new) * y
        for x, v in wp.items(): r += max(v - w.get(x, 0), 0) * GAP.get((x, n), 0)
        out[n] = r - side * sum(abs(w.get(x, 0) - wp.get(x, 0)) for x in set(w) | set(wp)); wp = w
    r = pd.Series(out); return r[r.index <= "2026-11"]
if __name__ == "__main__":
    jobs = [(n, *SPEC[n], t) for n in SPEC for t in range(2015, 2027)]
    res = Parallel(n_jobs=4)(delayed(one)(k, c, g, t) for n, k, c, g, t in jobs)
    S = {n: pd.concat([r for r, j in zip(res, jobs) if j[0] == n]).reindex(P.index) for n in SPEC}
    rk = lambda s: s.groupby(P["m"]).rank(pct=True)
    S["BLEND ridge + boosted + random"] = rk(S["wide, ridge"]) + rk(S["wide, boosted trees"]) + rk(S["wide, random trees"])
    S["BLEND live 8 + wide three"] = S["BLEND ridge + boosted + random"] + rk(S["LIVE 8 inputs, ridge"])
    S["BLEND no statements (ridge + trees)"] = rk(S["wide no statements, ridge"]) + rk(S["wide no statements, trees"])
    pickle.dump({"S": S, "P": P[["sym", "date", "m", "x21", "x63", "r21", "sector", "lock"]]}, open(ROOT / "data/model2_scores.pkl", "wb"))
    c = lambda x: ((1 + x).prod() ** (12 / len(x)) - 1) * 100
    base = port(S["LIVE 8 inputs, ridge"])
    print(f"{'model':38s} IC (t)       | top tenth beat 1m/3m, bottom tenth | portfolio %/yr worst | 15-20 21-26 | extra vs live8 (t)")
    out = []
    for n, s in S.items():
        d = P.assign(s=s)[s.notna()]; ic = d.dropna(subset=["x21"]).groupby("m").apply(lambda g: g.s.corr(g.x21, method="spearman")).dropna()
        dec = d.groupby("m")["s"].rank(pct=True); hi, lo = d[dec > .9], d[dec <= .1]
        b = lambda x, k: (x[k].dropna() > 0).mean() * 100
        r = port(s); v = (1 + r).cumprod(); e = (r - base).dropna(); te = e.mean() / e.std() * len(e) ** .5 if e.std() > 0 else 0
        print(f"{n:38s} {ic.mean():+.3f} ({ic.mean()/ic.std()*len(ic)**.5:.1f}) | {b(hi,'x21'):.0f}% / {b(hi,'x63'):.0f}%  low {b(lo,'x21'):.0f}% / {b(lo,'x63'):.0f}% | {c(r):5.1f} {(v/v.cummax()-1).min()*100:6.1f} | {c(r[r.index<='2020-12']):5.1f} {c(r[r.index>='2021-01']):5.1f} | {e.mean()*1200:+.1f} ({te:+.1f})")
    print("average member", round(c(EW[(EW.index >= '2015-02') & (EW.index <= '2026-11')]), 1))

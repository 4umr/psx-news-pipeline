"""Do PSX stocks follow financial rules, and over what time? KSE-100 members (point-in-time proxy), month-ends 2011-2026.
1 what moved the return (profit, P/E, dividends) by holding time; 2 perfect knowledge of next year's profit; 3 can profit growth be
known in advance; 4 single call vs basket vs holding time for each proven rule. Run: python research/why_calls_fail/rules.py"""
import pickle, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
A = pickle.load(open(ROOT / "data/model2_v2.pkl", "rb"))["A"].sort_values(["sym", "date"]).copy()
h = pickle.load(open(ROOT / "data/kse_cache.pkl", "rb"))["h"]
pv = lambda c: h.pivot(index="date", columns="sym", values=c).sort_index()
T, AO, AC = pv("tri").ffill(), pv("adj_o"), pv("adj_c"); ACf = AC.ffill()
ix, co = {d: i for i, d in enumerate(T.index)}, {s: j for j, s in enumerate(T.columns)}
i_, j_ = A.date.map(ix).values, A.sym.map(co).values; n = len(T); tv, pvv, ov, cv = T.values, ACf.values, AO.values, AC.values
A["px"] = pvv[i_, j_]
# trailing 12-month profit a share from the announced results (point in time; later bonus issues / splits taken out with F)
Fv = pv("F").ffill(); fv, fi, fc = Fv.values, Fv.index, {x: q for q, x in enumerate(Fv.columns)}
R_ = pd.read_csv(ROOT / "data/results.csv.gz"); R_ = R_[R_.sym.isin(fc) & R_.eps_cum.notna() & R_.kind.isin(["1Q", "HY", "3Q", "FY", "CY"])].sort_values(["sym", "date"])
didx = [str(d)[:10] for d in fi]; import bisect
rows = []
for s_, g in R_.groupby("sym"):
    seen = {}; fy = None
    for r in g.itertuples():
        q = min(bisect.bisect_left(didx, r.date), len(didx) - 1); f = fv[q, fc[s_]]; e = r.eps_cum * (f if f == f else 1.0); full = r.kind in ("FY", "CY")
        if full: ttm = e; fy = (e, r.date)
        else:
            py = seen.get((r.kind, r.yy - 1)); ttm = fy[0] + e - py if fy and py is not None and (pd.Timestamp(r.date) - pd.Timestamp(fy[1])).days < 420 else np.nan
        seen[(r.kind, r.yy)] = e; rows.append((s_, r.date, ttm))
tt = pd.DataFrame(rows, columns=["sym", "rd", "eps"]).dropna(); tt["rd"] = pd.to_datetime(tt.rd); A["_d"] = pd.to_datetime(A.date.astype(str).str[:10])
A = pd.merge_asof(A.sort_values("_d"), tt.sort_values("rd"), left_on="_d", right_on="rd", by="sym", allow_exact_matches=False).sort_values(["sym", "date"]).reset_index(drop=True)
A.loc[(A._d - A.rd).dt.days > 200, "eps"] = np.nan; A["ep"] = A.eps / A.px
i_, j_ = A.date.map(ix).values, A.sym.map(co).values; A["px"] = pvv[i_, j_]
print("profit coverage", f"{A.eps.notna().mean():.0%}, median P/E {(1 / A.ep[A.ep > 0]).median():.1f}; FFC", A[A.sym == "FFC"][["m", "px", "eps"]].tail(2).round(1).values.tolist(), "LUCK", A[A.sym == "LUCK"][["m", "px", "eps"]].tail(1).round(1).values.tolist())
K = (5, 21, 63, 126, 252, 504, 756, 1260)
for k in K:
    ok = i_ + k < n; a, b = i_[ok], j_[ok]; r = np.full(len(A), np.nan); p = r.copy()
    g = np.where((ov[a + 1, b] > 0) & (cv[a + 1, b] > 0), ov[a + 1, b] / cv[a + 1, b], 1.0)
    r[ok] = tv[a + k, b] / (tv[a + 1, b] * g) - 1 - .01; p[ok] = pvv[a + k, b] / pvv[a, b]
    A[f"r{k}"], A[f"p{k}"] = r, p; A[f"b{k}"] = A[f"r{k}"] - A.groupby("m")[f"r{k}"].transform("median"); A[f"e{k}"] = A[f"r{k}"] - A.groupby("m")[f"r{k}"].transform("mean")
print("1. WHAT MOVED PRICES (stocks with a profit at both ends; differences between stocks in the same month)")
E = A.pivot_table(index="m", columns="sym", values="eps"); ms = sorted(E.index); mi = {m: q for q, m in enumerate(ms)}; Ev = E.values; ec = {s: q for q, s in enumerate(E.columns)}
def fut(col_k):
    out = np.full(len(A), np.nan)
    for q, (m, s) in enumerate(zip(A.m, A.sym)):
        a = mi.get(m); b = ec.get(s)
        if a is not None and b is not None and a + col_k < len(ms): out[q] = Ev[a + col_k, b]
    return out
for k, mo in ((21, 1), (63, 3), (252, 12), (756, 36), (1260, 60)):
    A[f"E{mo}"] = fut(mo); q = A[(A.eps > 0) & (A[f"E{mo}"] > 0) & A[f"r{k}"].notna()].copy()
    q["g"], q["R"] = np.log(q[f"E{mo}"] / q.eps).clip(-2.5, 2.5), np.log(1 + q[f"r{k}"].clip(-.95)); q["P"] = np.log(q[f"p{k}"]); q["d"] = q.R - q.P; q["v"] = q.P - q.g
    for c in ("g", "R", "v", "d"): q[c + "x"] = q[c] - q.groupby("m")[c].transform("mean")
    vR = (q.Rx ** 2).mean(); rc = q.groupby("m").apply(lambda z: z.g.corr(z.R, method="spearman")).mean()
    print(f"   {mo:3d} months n {len(q):5d}: rank link of profit growth with return {rc:+.2f}; R2 {np.corrcoef(q.gx, q.Rx)[0,1]**2:.0%}; stocks with rising profit beat the middle stock {(q[q.g>.0][f'b{k}']>0).mean():.0%}, falling profit {(q[q.g<0][f'b{k}']>0).mean():.0%}")
print("\n2. PERFECT KNOWLEDGE: if we already KNEW each stock's profit 12 months ahead")
q = A[(A.eps > 0) & A.E12.notna() & A.r252.notna()].copy(); q["g"] = q.E12 / q.eps - 1; q["rk"] = q.groupby("m")["g"].rank(pct=True); q["gp"] = q.eg; q["rkp"] = q.groupby("m")["gp"].rank(pct=True)
for nme, z in (("top fifth of NEXT year's profit growth (known)", q[q.rk > .8]), ("bottom fifth (known)", q[q.rk <= .2]), ("top fifth of LAST quarter's growth (what we can see)", q[q.rkp > .8]), ("known growth top fifth + 10% dividend rule", q[(q.rk > .8) & q.v2.astype(bool)])):
    print(f"   {nme:52s} n {len(z):5d} made money {(z.r252>0).mean():.0%}, beat middle stock {(z.b252>0).mean():.0%}, extra {z.e252.mean():+.0%}; first month only: beat {(z.b21>0).mean():.0%}")
print("\n3. CAN PROFIT GROWTH BE KNOWN IN ADVANCE? rank link with next 12 months' profit growth, average by month")
q["g1"] = q.g; 
q["ep_"] = q.ep
for c, t in (("eg", "last quarter's growth"), ("roe5", "5-year return on equity"), ("ep", "cheap P/E (market expects a fall)"), ("mom", "12-month price trend"), ("ear", "reaction on results day"), ("y", "dividend yield")):
    print(f"   {t:38s} {q.dropna(subset=[c]).groupby('m').apply(lambda z: z[c].corr(z.g1, method='spearman')).mean():+.2f}")
rf = .10
print("\n4. ONE CALL AGAINST A BASKET, BY HOLDING TIME (after 1% round trip, dividends included)")
A["v2"] = A.v2.astype(bool); A["dec"] = A.groupby("m")["pred"].rank(pct=True)
RULES = {"any KSE-100 stock": A.v2 | True, "strong last result": (A.good == 1) & (A.ear > 0), "model top fifth": A.dec > .8, "income: dividend 10x": A.v2,
         "income + profit not falling": A.v2 & (A.eg >= 0), "income + above 200-day": A.v2 & (A.above200 == 1), "income + ROE 15%+ (5 years)": A.v2 & (A.roe5 >= 15), "income + raised": A.v2 & A.raised.astype(bool)}
for nme, mk in RULES.items():
    z = A[mk & (A.m >= "2012-01")]
    print(f"   {nme} ({len(z)} calls, {z.m.nunique()} months, median {z.groupby('m').size().median():.0f} a month)")
    for k in (5, 21, 63, 126, 252, 504, 756):
        x = z.dropna(subset=[f"r{k}"]); g = x.groupby("m")[[f"r{k}", f"e{k}"]].mean(); cnt = x.groupby("m").size(); g = g[cnt >= 5]
        t = (1 + rf) ** (k / 252) - 1; y = x.groupby(x.m.str[:4])[f"e{k}"].mean(); sn = x[f"e{k}"].mean() / x[f"e{k}"].std()
        print(f"      {k:4d} sessions: one call made money {(x[f'r{k}']>0).mean():.0%}, beat middle stock {(x[f'b{k}']>0).mean():.0%}, extra {x[f'e{k}'].mean():+.1%}, edge/noise {sn:+.2f} | basket of 5+ made money {(g[f'r{k}']>0).mean():.0%}, beat 10% a year {(g[f'r{k}']>t).mean():.0%}, beat average stock {(g[f'e{k}']>0).mean():.0%}, worst {g[f'r{k}'].min():+.0%} | years ahead {(y>0).sum()}/{len(y)}")
for a, b in (("2012", "2018"), ("2019", "2026")):
    for nme in ("income: dividend 10x", "income + profit not falling", "income + ROE 15%+ (5 years)"):
        x = A[RULES[nme] & A.m.str[:4].between(a, b)].dropna(subset=["r252"]); g = x.groupby("m")[["r252", "e252"]].mean(); print(f"   {a}-{b} {nme:30s} 12 months: one call beat {(x.b252>0).mean():.0%}, extra {x.e252.mean():+.1%}; basket made money {(g.r252>0).mean():.0%}, beat average {(g.e252>0).mean():.0%}")

print("\n5. THE STRICTEST CALLS: income rule plus checks (12 months unless said)")
g_ = (A.eg >= 0); r15 = A.roe5 >= 15; a2 = A.above200 == 1
S5 = {"income": A.v2, "income + profit up": A.v2 & g_, "income + profit up + ROE 15%+": A.v2 & g_ & r15, "income + profit up + above 200-day": A.v2 & g_ & a2, "all four": A.v2 & g_ & r15 & a2, "profit up + ROE 15%+, NO dividend rule": ~A.v2 & g_ & r15}
for nme, mk in S5.items():
    for a, b in (("2012", "2026"), ("2012", "2018"), ("2019", "2026")):
        x = A[mk & A.m.str[:4].between(a, b)]; o = []
        for k in (63, 126, 252):
            z = x.dropna(subset=[f"r{k}"]); g = z.groupby("m")[[f"r{k}", f"e{k}"]].mean(); g = g[z.groupby("m").size() >= 4]
            o.append(f"{k}: made money {(z[f'r{k}']>0).mean():.0%} avg {z[f'r{k}'].mean():+.0%}, beat {(z[f'b{k}']>0).mean():.0%} extra {z[f'e{k}'].mean():+.0%}, lost 15%+ {(z[f'r{k}']<-.15).mean():.0%}, basket 4+ up {(g[f'r{k}']>0).mean():.0%} of {len(g)}")
        print(f"   {nme:40s} {a}-{b[2:]} n {len(x):4d} | " + " | ".join(o))
l = A[(A.m == A.m.max()) & A.v2]; print("\nqualified at the last month end", A.m.max()); print(l[["sym", "px", "y", "eg", "roe5", "above200", "raised", "eps"]].round(2).to_string(index=False))

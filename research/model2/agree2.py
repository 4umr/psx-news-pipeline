"""Second look at the agreement score: (1) month-by-month t-statistics and halves, (2) each check left out, (3) the same rule on
liquid stocks OUTSIDE the KSE-100 proxy, (4) as money: hold every 4+ / 5+ stock, monthly, next open, 0.5% a side."""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "research/model2"), str(ROOT)]
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(ROOT / "research/model2/agree.py").read().replace("Path(__file__).resolve().parents[2]", f'Path("{ROOT}")'))
import models as M
tt = lambda x: x.mean() / x.std() * len(x) ** .5
def mt(mask, k): x = Z[mask].groupby("m")[f"e{k}"].mean().dropna(); return x.iloc[::max(1, k // 21)]
for lab, mk in (("4+", Z.k >= 4), ("5+", Z.k >= 5), ("0", Z.k == 0)):
    print(lab, " | ".join(f"{k}d: {mt(mk,k).mean():+.2%} t {tt(mt(mk,k)):.1f}" for k in (21, 63, 126)))
for lo, hi in (("2015", "2020"), ("2021", "2026")):
    y = Z.m.str[:4].between(lo, hi); line(f"5+ {lo}-{hi}", Z[(Z.k >= 5) & y]); line(f"0  {lo}-{hi}", Z[(Z.k == 0) & y])
print("\nleave one check out, 4+ of 5:")
for n in CH: k = Z.k - CH[n].astype(int); line("  without " + n[:30], Z[k >= 4])
print("\nmoney:"); 
c = lambda x: ((1 + x).prod() ** (12 / len(x)) - 1) * 100
def pf(sel, side=.005):
    w0, out = {}, {}
    for m, n in M.nx.items():
        g = Z[(Z.m == m) & sel.reindex(Z.index)]
        if m < "2015-01": continue
        w = {s: min(.1, 1 / len(g)) for s in g.sym if (s, n) not in M.LOCK} if len(g) else {}; r = (1 - sum(w.values())) * .009
        for s, v in w.items(): y = np.nan_to_num(M.mr.at[s, n]); new = max(v - w0.get(s, 0), 0); r += new * ((1 + y) / (1 + M.GAP.get((s, n), 0)) - 1) + (v - new) * y
        for s, v in w0.items(): r += max(v - w.get(s, 0), 0) * M.GAP.get((s, n), 0)
        out[n] = r - side * sum(abs(w.get(s, 0) - w0.get(s, 0)) for s in set(w) | set(w0)); w0 = w
    r = pd.Series(out); return r[r.index <= "2026-11"]
for lab, s in (("all 4+", Z.k >= 4), ("all 3+", Z.k >= 3), ("0 of 6", Z.k == 0)):
    r = pf(s); e = (r - M.EW.reindex(r.index)); print(f"  {lab:8s} {c(r):5.1f}%/yr worst {((1+r).cumprod()/(1+r).cumprod().cummax()-1).min():.0%} | 15-20 {c(r[r.index<'2021']):.1f} 21-26 {c(r[r.index>='2021']):.1f} | extra {e.mean()*1200:+.1f} t {tt(e):.1f}")
# outside the KSE-100: 150 most traded minus members
B = D["B"].copy(); B["s"] = D["Bold"]; ms = sorted(set(h.m)); pm = dict(zip(ms[1:], ms)); B["pm"] = B.m.map(pm)
last = h.groupby("m")["date"].max(); B["date"] = B.pm.map(last); mem = set(zip(A.sym, A.m)); B = B[[(s, m) not in mem for s, m in zip(B.sym, B.pm)] & B.s.notna()].copy()
hh = h.set_index(["sym", "date"]); ky = pd.MultiIndex.from_arrays([B.sym, B.date]); B["v2"] = hh.v2.reindex(ky).fillna(False).values.astype(bool)
MA = AC.rolling(200, min_periods=150).mean(); up = (AC > MA); B["a200"] = [bool(up.at[d, s]) for d, s in zip(B.date, B.sym)]
q = D["B"].assign(s=D["Bold"]); q = q[q.s.notna()]; r_ = lambda c: q.groupby("m")[c].rank(pct=True).reindex(B.index)
print("\ngood values in B:", sorted(D["B"].good.round(2).unique())[:3], D["B"].good.round(2).max())
B["k"] = (r_("s") > .8).astype(int) + B.v2 + ((B.good > B.groupby("m").good.transform("median")) & (B.ear > .5)) + (r_("sec3") > .67) + B.a200 + (r_("ivol") < .5)
i_, j_ = B.date.map(ix).values, B.sym.map(co).values
for k in (21, 63, 126, 252):
    ok = i_ + k < len(T); r = np.full(len(B), np.nan); a, b = i_[ok], j_[ok]; g = np.where((ov[a+1, b] > 0) & (cv[a+1, b] > 0), ov[a+1, b] / cv[a+1, b], 1.0)
    r[ok] = tv[a+k, b] / (tv[a+1, b] * g) - 1 - .01; B[f"r{k}"] = np.clip(r, -.9, 3); B[f"e{k}"] = B[f"r{k}"] - B.groupby("m")[f"r{k}"].transform("mean"); B[f"b{k}"] = B[f"r{k}"] - B.groupby("m")[f"r{k}"].transform("median")
print("OUTSIDE the KSE-100 (other liquid stocks)")
for k in range(5): line(f"  {k} of 6", B[B.k == k])
line("  4+ of 6", B[B.k >= 4])

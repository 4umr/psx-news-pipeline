"""Do the cheapest blue chips give 1 or 2 multi-baggers in 5 years? Umer, 25 Dec 2026.
Every month end from Jun 2011 whose 5-year window has finished: the 36 largest KSE-100 members (point in time), bought
equal weight and held 5 years, dividends included. Cheapest = highest earnings yield (losses out) or highest dividend yield.
Run: python research/five_year/cheap_blue_chips.py"""
import pickle, sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np, pandas as pd
R_ = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R_), str(R_ / "research/dividend_swing")]
from study5 import rf_month
h = pickle.load(open(R_ / "data/kse_cache.pkl", "rb"))["h"]; h = h.assign(date=h.date.astype(str).str[:10])
last = h.sort_values("date").groupby(["m", "sym"]).tail(1); last = last[last.date >= last.groupby("m").date.transform("max")]
A = pickle.load(open(R_ / "data/model2_v2.pkl", "rb"))["A"][["m", "sym", "ep", "roe5", "loss_any"]]; A["m"] = A.m.astype(str)
X = last[last.member.fillna(False).astype(bool)][["m", "date", "sym", "sector", "mcap", "y"]].merge(A, on=["m", "sym"], how="left")
X = X[X.groupby("m").mcap.rank(ascending=False) <= 36]
T = h.pivot_table(index="date", columns="sym", values="tri").ffill(); g = h.drop_duplicates("date").set_index("date").sort_index().uni_cw.fillna(0); K = (1 + g).cumprod()
days = np.array(T.index); rows = []
for (m, d), q in X.groupby(["m", "date"]):
    e = str(int(d[:4]) + 5) + d[4:]
    if e > days[-1]: continue
    e = days[np.searchsorted(days, e, side="right") - 1]
    rows.append(q.assign(end=e, x=[T.at[e, s] / T.at[d, s] for s in q.sym], k=K[e] / K[d], tb=np.prod([1 + rf_month(str(p)) for p in pd.period_range(m, periods=60, freq="M") + 1])))
P = pd.concat(rows).dropna(subset=["x"]); P = P[P.m >= "2011-06"]
print(f"{P.m.nunique()} monthly starts {P.m.min()} to {P.m.max()}, {P.sym.nunique()} companies; earnings yield known for {P.ep.notna().mean():.0%}; T-bills {P.groupby('m').tb.first().median():.2f}x, KSE-100+div {P.groupby('m').k.first().median():.2f}x (middle)")
rng = np.random.default_rng(1)
def pick(kind, n):
    c = P[P.ep > 0] if kind != "yield" else P[P.y > 0]
    if kind == "pe": c = c.sort_values("ep", ascending=False)
    elif kind == "yield": c = c.sort_values("y", ascending=False)
    elif kind == "dear": c = c.sort_values("ep")
    elif kind == "qv": c = c.assign(s=c.groupby("m").ep.rank(pct=True) + c.groupby("m").y.rank(pct=True) + c.groupby("m").roe5.rank(pct=True)).sort_values("s", ascending=False)
    return c.groupby("m").head(n)
def show(nm, c, per=None):
    a = c.groupby("m").agg(n2=("x", lambda v: (v >= 2).sum()), n3=("x", lambda v: (v >= 3).sum()), n5=("x", lambda v: (v >= 5).sum()), av=("x", "mean"), mn=("x", "min"), k=("k", "first"), tb=("tb", "first"))
    print(f"{nm:32s} stocks: 2x {(c.x>=2).mean():3.0%} 3x {(c.x>=3).mean():3.0%} 5x {(c.x>=5).mean():3.0%} lost {(c.x<1).mean():3.0%} below T-bills {(c.x<c.tb).mean():3.0%} | basket: 1+ at 3x {(a.n3>=1).mean():3.0%}, 2+ {(a.n3>=2).mean():3.0%}, 1+ at 5x {(a.n5>=1).mean():3.0%}, avg count 3x {a.n3.mean():.1f} | basket worth middle {a.av.median():.2f}x worst {a.av.min():.2f}x beat KSE {(a.av>a.k).mean():3.0%}")
    return a
def allsets(lab, m0, m1):
    global P; full = P; P = full[(full.m >= m0) & (full.m <= m1)]; print(f"\n{lab}: {P.m.nunique()} starts; KSE-100+div middle {P.groupby('m').k.first().median():.2f}x worst {P.groupby('m').k.first().min():.2f}x, T-bills {P.groupby('m').tb.first().median():.2f}x")
    show("all 36 blue chips", P)
    for n in (5, 10):
        for k, nm in (("pe", "lowest P/E"), ("yield", "highest dividend yield"), ("qv", "cheap + dividend + ROE"), ("dear", "highest P/E")): show(f"{n} {nm}", pick(k, n))
        r = pd.concat([P[P.ep > 0].groupby("m").sample(n, random_state=int(s)) .assign(m=lambda q: q.m + f"_{s}") for s in range(40)]); show(f"{n} picked at random", r)
    P = full
allsets("ALL", "2011", "2022"); allsets("bought Jun 2011 - Dec 2015", "2011", "2015-12"); allsets("bought 2016 - 2018", "2016", "2018-12"); allsets("bought 2019 - 2021", "2019", "2022")
c = pick("pe", 5)
print("\n5 lowest P/E, bought at each December")
for m in sorted(c.m.unique()):
    if m.endswith("-12"): q = c[c.m == m]; print("  ", m, f"KSE {q.k.iloc[0]:.1f}x |", "  ".join(f"{s} {x:.1f}x" for s, x in zip(q.sym, q.x)))

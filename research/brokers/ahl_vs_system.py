"""AHL's published Buy lists against our own rules on the same days (owner's question, 24 Dec 2026).
Ours = the two-engine rules replayed: income = dividend at 10x or less + trap rule, sold at last year's high without a raise / yield
8% / dividend stop; growth = walk-forward 8-input model, top 10 in, kept while top 20 ("model order"), and the live order since
24 Dec 2026 (agreement score first). All returns with dividends, from the first open after AHL's date.
Needs data/kse_cache.pkl, data/model2_v2.pkl, state/prices.csv.gz. Run: PYTHONWARNINGS=ignore python research/brokers/ahl_vs_system.py"""
import contextlib, io, math, sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "research/dividend_swing")]
import numpy as np, pandas as pd
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(ROOT / "research/model2/agree.py").read().replace("Path(__file__).resolve().parents[2]", f'Path("{ROOT}")').split("def line(")[0])
    src = open(ROOT / "research/dividend_swing/study20.py").read().split("def growth")[0].replace("Path(__file__).resolve().parent", f'Path("{ROOT}/research/dividend_swing")')
    ns = {}; exec(src, ns)
import study5
inc_w = ns["inc_w"]; Z = Z.sort_values("m")
def growth(col, top=10, keep=20):
    held, out = set(), {}
    for m, g in Z.groupby("m"):
        o = g.sort_values(col, ascending=False)["sym"].tolist(); r = {x: i for i, x in enumerate(o)}
        held = {x for x in held if r.get(x, 999) < keep} | set(o[:top]); held = set(sorted(held, key=r.get)[:keep]); out[m] = {x: 1 / len(held) for x in held}
    return out
Z["ag"] = Z["k"] + Z.groupby("m")["s"].rank(pct=True); G1, G2 = growth("s"), growth("ag")
# daily total returns, extended to today with the live price file
lp = pd.read_csv(ROOT / "state/prices.csv.gz"); last = str(h["date"].max())[:10]
a = h.loc[h["date"] >= "2024-06", ["date", "sym", "o", "c", "tr", "F", "div"]].copy(); a["date"] = a["date"].astype(str).str[:10]
x = lp[lp["date"] > last].copy(); x["tr"] = x["c"] / x["ref"] - 1; x = x[["date", "sym", "o", "c", "tr"]]
a = pd.concat([a, x], ignore_index=True)
R = a.pivot(index="date", columns="sym", values="tr").fillna(0); Oo = a.pivot(index="date", columns="sym", values="o"); Cc = a.pivot(index="date", columns="sym", values="c")
intr = (Cc / Oo.where(Oo > 0) - 1).fillna(0); days = list(R.index)      # open to close on the day of buying
def hold(syms, start, end=None, w=None):
    """Bought at the first open after `start`, never touched: per-stock return."""
    i = next(k for k, d in enumerate(days) if d > start); s = [q for q in syms if q in R.columns]
    e = days[-1] if end is None else max(d for d in days if d <= end)
    r = (1 + intr.iloc[i][s]) * (1 + R.loc[days[i + 1]:e, s]).prod() if i + 1 < len(days) else 1 + intr.iloc[i][s]
    return r - 1
kse = pd.read_pickle(sys.argv[1]) if len(sys.argv) > 1 else None
from pipeline import brokercalls as B
calls = B.load(); T_ = calls[(calls.kind == "target") & (calls.b == "AHL")]
L = {d: g[g.call == "buy"].s.unique().tolist() for d, g in T_.groupby("d") if (g.call == "buy").sum() >= 10}
if kse is None:
    _, C, O = B._market(); kse = C; C.to_pickle("/tmp/claude-0/s/835112288022/scratchpad/kc.pkl")
kse.index = pd.to_datetime(kse.index)
mem = h[["m", "sym", "member"]][h["member"].astype(bool)].drop_duplicates()
memb = lambda m: mem[mem.m == m].sym.tolist()
def fwd(start, n):
    i = next(k for k, d in enumerate(days) if d > start) + n - 1; return days[i] if i < len(days) else None
print(f"prices to {days[-1]}; lists {[(d, len(v)) for d, v in L.items()]}\n")
print("A. SAME DAY, BUY AND HOLD (dividends included, equal weight): average | share of picks that beat the average KSE-100 stock's return | median")
pool = []
for d, buys in L.items():
    m = max(q for q in G1 if q < d[:7]); inc = inc_w.get(m, {})
    sets = {"AHL buys": buys, "ours: income": list(inc), "ours: growth (model order)": list(G1[m]), "ours: growth (agreement)": list(G2[m]),
            "ours: both halves": None, "both AHL and ours": [s for s in buys if s in set(inc) | set(G1[m])], "average KSE-100 stock": memb(d[:7])}
    print(f"\n{d} (our list of {m} month end)")
    ends = [(f"{n} sessions", fwd(d, n)) for n in (21, 63, 126)] + [("to today", days[-1])]
    ks = " ".join(f"{q}: {kse.asof(pd.Timestamp(e)) / kse.asof(pd.Timestamp(d)) - 1:+.1%}" for q, e in ends if e); print("   KSE-100 (price only)      ", ks)
    ew = {q: hold(sets["average KSE-100 stock"], d, e).mean() for q, e in ends if e}
    for n, s in sets.items():
        t = ""
        for q, e in ends:
            if not e: t += f" | {'-':>18s}"; continue
            if n == "ours: both halves":
                gi = hold(list(inc), d, e) if inc else pd.Series(dtype=float); gg = hold(list(G1[m]), d, e)
                iw = pd.Series(inc); r = .5 * float((gi * iw.reindex(gi.index)).sum()) + .5 * gg.mean(); t += f" | {r:+7.1%} (income half {sum(inc.values()):.0%} in stocks)"; continue
            r = hold(s, d, e); t += f" | {r.mean():+7.1%} {(r > ew[q]).mean():4.0%} {r.median():+6.1%}"
            pool.append((n, q, d, r.mean() - ew[q], (r > ew[q]).sum(), len(r)))
        print(f"   {n:28s} {len(s) if s is not None else '':>3}{t}")
    print("   ours:", "income", sorted(inc), "| growth", sorted(G1[m]))
print("\nB. AS A REAL ACCOUNT: Rs 1 lac, 0.25% a side, dividends reinvested, no tax")
def account(dec, start, end=None):
    """dec: trade day -> weights (rest in T-bills)."""
    v, w, out = 1.0, {}, {}
    for d in [q for q in days if q > start and (end is None or q <= end)]:
        rf = (1 + study5.rf_month(d[:7])) ** (1 / 21) - 1
        if d in dec:
            new = dec[d]; gap = {s: (1 + R.at[d, s]) / (1 + intr.at[d, s]) - 1 if s in R.columns else 0 for s in set(w) | set(new)}
            v *= 1 + sum(w.get(s, 0) * gap[s] for s in w); v *= 1 - .0025 * sum(abs(new.get(s, 0) - w.get(s, 0)) for s in set(w) | set(new))
            w = dict(new); r = {s: intr.at[d, s] if s in R.columns else 0 for s in w}
        else: r = {s: R.at[d, s] if s in R.columns else 0 for s in w}
        g = 1 + sum(w[s] * r[s] for s in w) + (1 - sum(w.values())) * rf; w = {s: w[s] * (1 + r[s]) / g for s in w}; v *= g; out[d] = v
    return pd.Series(out)
first = lambda d: next(q for q in days if q > d); EW = lambda s: {q: 1 / len(s) for q in s if q in R.columns}
def ours(G, start, wi=.5, wg=.5):
    dec = {}
    for i, m in enumerate(sorted(G)):
        t = next((q for q in days if q[:7] > m), None)
        if not t: continue
        w = {}
        for src_, z in ((inc_w.get(m, {}), wi), (G[m], wg)):
            for s, q in src_.items(): w[s] = w.get(s, 0) + z * q
        if t <= first(start): dec = {first(start): w}
        else: dec[t] = w
    return dec
Ld = sorted(L); chain = {first(d): EW(L[d]) for d in Ld}
for st_, en in (("2024-11-14", None), ("2024-11-14", "2025-12-23"), ("2025-12-23", None)):
    print(f"\nfrom {st_} to {en or days[-1]}")
    rows = {"AHL: newest list each time": {k: v for k, v in chain.items() if k > st_}, "AHL: year-end lists only": {first(d): EW(L[d]) for d in ("2024-11-14", "2025-12-23") if d >= st_},
            "ours: two engines (model order)": ours(G1, st_), "ours: two engines (agreement)": ours(G2, st_), "ours: income only": ours(G1, st_, 1, 0), "ours: growth only": ours(G1, st_, 0, 1), "T-bills": {}}
    for n, dec in rows.items():
        s = account(dec, st_, en); mdd = (s / s.cummax().clip(lower=1) - 1).min(); print(f"   {n:34s} {s.iloc[-1] - 1:+7.1%}  worst fall {mdd:6.1%}")
    k_ = kse[(kse.index >= st_) & (kse.index <= (en or days[-1]))]; print(f"   {'KSE-100 (price only)':34s} {k_.iloc[-1] / k_.iloc[0] - 1:+7.1%}  worst fall {(k_ / k_.cummax() - 1).min():6.1%}")
print("\nC. SINCE OUR PAPER RECORD STARTED: AHL's Buys from 14 Dec 2026")
for d in Ld[-2:]: print("  ", d, f"{hold(L[d], '2026-12-14').mean():+.2%}")
print("\nD. CHECKS")
u = h[h["member"].astype(bool) & (h["date"].astype(str) > "2024-11-01")][["date", "sym", "adj_c", "tr", "mcap"]].sort_values(["sym", "date"]).copy()
u["pr"] = u.groupby("sym")["adj_c"].pct_change(); u["w"] = u.groupby("sym")["mcap"].shift(); u = u.dropna(subset=["pr", "w", "tr"]); u["date"] = u["date"].astype(str).str[:10]
dv = u.groupby("date").apply(lambda g: np.average((g.tr - g.pr).clip(-.02, .3), weights=g.w))
def ktr(st_, en=None):
    k_ = kse[(kse.index >= st_) & (kse.index <= (en or days[-1]))]; q = dv[(dv.index > st_) & (dv.index <= (en or days[-1]))]; r = k_.iloc[-1] / k_.iloc[0]
    return r - 1, r * np.exp(q.sum()) - 1
pr_ = a[["date", "sym", "o", "c", "F"]].copy()
raw, C_, O_ = None, None, None
for st_, en in (("2024-11-14", None), ("2024-11-14", "2025-12-23"), ("2025-12-23", None)):
    p_, t_ = ktr(st_, en); print(f"   KSE-100 {st_} to {en or days[-1]}: price {p_:+.1%}, with dividends about {t_:+.1%}")
A1, B1 = account({k: v for k, v in chain.items()}, "2024-11-14"), account(ours(G1, "2024-11-14"), "2024-11-14")
mo = lambda s: s.groupby(s.index.str[:7]).last().pct_change().dropna(); df = mo(B1) - mo(A1); print(f"   ours minus AHL by month: avg {df.mean():+.2%}, ahead in {(df > 0).sum()} of {len(df)}, t {df.mean() / df.std() * len(df) ** .5:.1f}")
q_ = pd.DataFrame(pool, columns=["n", "h", "d", "ex", "k", "N"])
for n, g in q_.groupby("n"):
    print(f"   {n:28s}", " | ".join(f"{hh}: beat {g[g.h == hh].k.sum()}/{g[g.h == hh].N.sum()} = {g[g.h == hh].k.sum() / g[g.h == hh].N.sum():.0%}, avg extra {np.average(g[g.h == hh].ex, weights=g[g.h == hh].N):+.1%}" for hh in ("63 sessions", "126 sessions")))
for d in ("2024-11-14", "2025-12-23"):
    m = max(q for q in G1 if q < d[:7]); e = "2025-12-23" if d < "2025" else days[-1]
    for n, s in (("AHL", L[d]), ("income", list(inc_w[m])), ("growth", list(G1[m]))): r = hold(s, d, e); print(f"   {d} to {e} {n:7s} made money {(r > 0).sum()}/{len(r)}, avg {r.mean():+.1%}")

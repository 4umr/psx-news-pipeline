"""Swing setups x exits as a real 8-slot account (12.5% a slot, idle cash in T-bills, next open, 0.5% a side, dividends included).
The winner is chosen on 2012-2019 only and then read on 2020-2026. Run: python research/swing_finder/engine.py"""
import pickle, sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "research/dividend_swing")]
from study5 import rf_month
C_ = ROOT / "data/swing_mats.pkl"
if C_.exists(): Mx = pickle.load(open(C_, "rb"))
else:
    h = pickle.load(open(ROOT / "data/kse_cache.pkl", "rb"))["h"]; h = h[h.date.astype(str) >= "2010-06"]
    Mx = {c: h.pivot(index="date", columns="sym", values=c).sort_index() for c in ("o", "h", "l", "c", "F", "tri", "adtv", "y", "dps12", "div", "gap", "cons", "raised", "v2", "member")}
    Mx["sector"] = h.drop_duplicates("sym").set_index("sym")["sector"]; g = h.drop_duplicates("date").set_index("date").sort_index(); Mx["cw"], Mx["ew"] = g["uni_cw"], g["uni_ew"]
    pickle.dump(Mx, open(C_, "wb"))
D = Mx["tri"].index.astype(str).str[:10]; S = Mx["tri"].columns; nD, nS = len(D), len(S); si = {s: j for j, s in enumerate(S)}
f = lambda k: Mx[k].values.astype(float); b = lambda k: Mx[k].fillna(False).values.astype(bool)
F = Mx["F"].ffill().values; T = Mx["tri"].ffill().values; O, H, L, C = (f(k) for k in "ohlc"); AC = pd.DataFrame(C * F).ffill(); P = AC.values
ma = lambda n: AC.rolling(n, min_periods=int(n * .8)).mean().values
MA5, MA20, MA200 = ma(5), ma(20), ma(200); hi20, hi250 = AC.rolling(20).max().values, AC.rolling(250, min_periods=200).max().values
lev = (1 + Mx["cw"].fillna(0)).cumprod(); UP = (lev > lev.rolling(200).mean()).values
mem = b("member") & (np.nan_to_num(f("adtv")) >= 5e6); v2, cons = b("v2"), b("cons"); y = np.nan_to_num(f("y"))
A = pickle.load(open(ROOT / "data/model2_v2.pkl", "rb"))["A"]; EG = A.pivot_table(index="m", columns="sym", values="eg"); EG.index = [str(pd.Period(m) + 1) for m in EG.index]
SEC = A.assign(r=A.groupby("m")["sec3"].rank(pct=True)).pivot_table(index="m", columns="sym", values="r"); SEC.index = [str(pd.Period(m) + 1) for m in SEC.index]
eg = EG.reindex([d[:7] for d in D]).reindex(columns=S).values; sec = SEC.reindex([d[:7] for d in D]).reindex(columns=S).values; pup = eg >= 0
prevd = lambda m: np.vstack([np.zeros((1, nS), bool), m[:-1]]); up2 = UP[:, None]
d1 = AC.diff(); rsi2 = (100 - 100 / (1 + d1.clip(lower=0).ewm(alpha=.5).mean() / (-d1.clip(upper=0)).ewm(alpha=.5).mean())).values
E = pd.read_csv(ROOT / "research/system/asym_events.csv.gz")
Z = np.zeros((nD, nS), bool)
def ev(q):
    m = Z.copy(); pos = {d: i for i, d in enumerate(D)}
    for d, s in zip(q.date.astype(str).str[:10], q.sym):
        if d in pos and s in si: m[pos[d], si[s]] = True
    return m
def shift(m, k): o = Z.copy(); o[k:] = m[:-k]; return o
exd = (np.nan_to_num(f("div")) > 0); ann = Z.copy(); ann[252 - 45:] = exd[:-(252 - 45)]
val = mem & v2 & pup; ab = P > MA200
def ev2(q):
    m = Z.copy(); ds = np.array(D)
    for d, s, a in zip(q.date.astype(str).str[:10], q.sym, q.after_hours):
        i = np.searchsorted(ds, d) + (1 if a else 0)
        if i < nD and s in si: m[i, si[s]] = True
    return m
gd = E.good.astype(bool); o2 = E.own == 1; E["liq5"] = E.adtv20 >= 5e6; q5 = E.liq5
SET = {
 "D1 value (10x div, profit up), closes back above 20-day": val & (P > MA20) & prevd(P <= MA20),
 "D2 value, 5%+ below its 20-day high and turning up": val & (P <= .95 * hi20) & (d1.values > 0),
 "D3 value, buy whenever a slot is free": val,
 "D4 value + above own 200-day": val & ab,
 "D5 value + market above 200-day": val & up2,
 "D6 value, 5 sessions after a cash ex-date": shift(mem & exd & cons, 5) & (y >= .08) & pup,
 "D7 value, 45 sessions before last year's ex-date comes round": ann & val,
 "R1 strong result, up 5%+, run-up <= 15%, own 200-day": ev2(E[gd & (E.ear >= .05) & (E.runup <= .15) & o2 & q5]),
 "R2 = R1 + market above 200-day": ev2(E[gd & (E.ear >= .05) & (E.runup <= .15) & o2 & q5]) & up2,
 "R3 strong result, up 3%+, market above 200-day": ev2(E[gd & (E.ear >= .03) & q5]) & up2,
 "R4 strong result + 10x dividend": ev2(E[gd & q5]) & v2,
 "T1 sharp 2-day dip in an up-trend, market up": mem & ab & up2 & (rsi2 < 10),
 "T2 new 52-week high + profit up, market up": mem & pup & up2 & (P >= hi250) & prevd(P < hi250),
 "T3 leading sector + new 20-day high + profit up": mem & pup & ab & (sec > .67) & (P >= hi20) & prevd(P < hi20)}
SET["C1 = R2 or D4 (two proven sources)"] = SET["R2 = R1 + market above 200-day"] | SET["D4 value + above own 200-day"]
SET["C2 = R3 or D4"] = SET["R3 strong result, up 3%+, market above 200-day"] | SET["D4 value + above own 200-day"]
X = {"20 sessions": (20, 0, 0, 0, 0), "40 sessions": (40, 0, 0, 0, 0), "60 sessions": (60, 0, 0, 0, 0), "120 sessions": (120, 0, 0, 0, 0), "60, out if market breaks 200-day": (60, 0, 0, 0, 1),
     "60, stop 15%": (60, .15, 0, 0, 0), "target 10%, stop 7%, 40": (40, .07, .10, 0, 0), "target 10%, no stop, 120": (120, 0, .10, 0, 0), "target 15%, stop 15%, 120": (120, .15, .15, 0, 0), "trail 15%, 120": (120, 0, 0, .15, 0)}
rf_d = np.array([(1 + rf_month(d[:7])) ** (1 / 21) - 1 for d in D]); sco = np.nan_to_num(y)
def sim(sig, ex, a, z, slots=8, side=.005, seed=None, full=False):
    hold, stop, tgt, trail, mk = ex; i0, i1 = np.searchsorted(np.array(D), a), np.searchsorted(np.array(D), z, side="right"); rng = np.random.default_rng(seed) if seed is not None else None
    pos, cash, nav, tr = {}, 1.0, [], []; pend_out = []
    for i in range(i0, i1):
        # sells decided yesterday, at today's open; then buys
        for j in pend_out:
            if j in pos and O[i, j] > 0:
                p = pos.pop(j); g = O[i, j] * F[i, j] / P[i - 1, j]; v = p["v"] * g * (1 - side); cash += v; tr.append((D[p["i"]], S[j], v / p["c"] - 1, i - p["i"]))
        pend_out = [j for j in pend_out if j in pos]
        eq = cash + sum(p["v"] for p in pos.values()); new = set()
        if i > i0 and len(pos) < slots:
            js = [j for j in np.where(sig[i - 1])[0] if j not in pos and O[i, j] > 0 and C[i, j] > 0 and not (H[i, j] == L[i, j] and C[i, j] * F[i, j] > P[i - 1, j] * 1.04)]
            js = list(rng.permutation(js)) if rng is not None else sorted(js, key=lambda j: -sco[i - 1, j])
            for j in js[:slots - len(pos)]:
                v = min(eq / slots, cash)
                if v < eq / slots * .5: break
                cash -= v; pos[j] = {"i": i, "c": v, "v": v * (1 - side) * C[i, j] / O[i, j], "e": O[i, j] * F[i, j], "hi": P[i, j]}; new.add(j)
        cash *= 1 + rf_d[i]
        for j, p in pos.items():
            if j not in new: p["v"] *= T[i, j] / T[i - 1, j] if T[i - 1, j] > 0 and T[i, j] > 0 and j not in pend_out else (T[i, j] / T[i - 1, j] if T[i - 1, j] > 0 else 1)
            p["hi"] = max(p["hi"], P[i, j]); r = P[i, j] / p["e"] - 1
            if j not in pend_out and (i - p["i"] + 1 >= hold or (stop and r <= -stop) or (tgt and r >= tgt) or (trail and P[i, j] <= p["hi"] * (1 - trail)) or (mk and not UP[i])): pend_out.append(j)
        nav.append(cash + sum(p["v"] for p in pos.values()))
    nv = pd.Series(nav, index=D[i0:i1]); yrs = len(nv) / 248; t = pd.DataFrame(tr, columns=["d", "s", "r", "k"])
    return nv, t
def st(nv, t):
    w = t.r > 0; dd = (nv / nv.cummax() - 1).min(); r12 = (nv / nv.shift(248) - 1).dropna()
    return dict(cagr=nv.iloc[-1] ** (248 / len(nv)) - 1, dd=dd, n=len(t) / (len(nv) / 248), win=w.mean(), avg=t.r.mean(), med=t.r.median(), W=t.r[w].mean(), Ls=t.r[~w].mean(), bad=(t.r < -.15).mean(), days=t.k.mean(), y12=(r12 > 0).mean(), w12=r12.min())
fm = lambda s: f"{s['cagr']:+6.1%} fall {s['dd']:5.0%} | {s['n']:4.0f} trades/yr win {s['win']:3.0%} avg {s['avg']:+5.1%} (win {s['W']:+4.0%} loss {s['Ls']:+4.0%}) lost15+ {s['bad']:3.0%} days {s['days']:3.0f} | 12m up {s['y12']:3.0%} worst {s['w12']:+4.0%}"
if __name__ == "__main__":
    from joblib import Parallel, delayed
    A1, A2 = ("2012-01-01", "2019-12-31"), ("2020-01-01", "2026-12-15")
    job = lambda n, x: (n, x, st(*sim(SET[n], X[x], *A1)), st(*sim(SET[n], X[x], *A2)))
    res = Parallel(n_jobs=4, backend="threading")(delayed(job)(n, x) for n in SET for x in X)
    for nm, (a, z) in (("2012-2019", A1), ("2020-2026", A2)):
        i0, i1 = np.searchsorted(np.array(D), a), np.searchsorted(np.array(D), z, side="right"); q = lev.values[i0:i1]; print(nm, f"KSE-100 with dividends {(q[-1]/q[0])**(248/len(q))-1:+.1%} fall {(q/np.maximum.accumulate(q)-1).min():.0%}; T-bills {np.prod(1+rf_d[i0:i1])**(248/(i1-i0))-1:+.1%}")
    R = pd.DataFrame([dict(setup=n, exit=x, **{f"a_{k}": v for k, v in p.items()}, **{f"b_{k}": v for k, v in q.items()}) for n, x, p, q in res]); R["calmar"] = R.a_cagr / -R.a_dd; R.to_csv(ROOT / "research/swing_finder/results.csv", index=False)
    print(f"\n{len(R)} combinations. For each setup the exit that was best on 2012-2019 (return per unit of worst fall), then 2020-2026")
    byk = {(n, x): (p, q) for n, x, p, q in res}
    for n in SET:
        r = R[R.setup == n].sort_values("calmar", ascending=False).iloc[0]; p, q = byk[(n, r.exit)]; print(f"\n{n}\n   exit: {r.exit}\n   12-19 {fm(p)}\n   20-26 {fm(q)}")
    print("\nDo the good ones of 2012-2019 stay good? rank link of return", f"{R.a_cagr.corr(R.b_cagr, method='spearman'):+.2f}", "of win rate", f"{R.a_win.corr(R.b_win, method='spearman'):+.2f}")
    print("\nExits, averaged over all setups"); print(R.groupby("exit")[["a_cagr", "a_dd", "a_win", "b_cagr", "b_dd", "b_win", "b_avg", "b_bad"]].mean().sort_values("a_cagr").round(3).to_string())

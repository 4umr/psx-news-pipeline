"""Dividend model v2, part 2: the 10x-dividend rule and its improvements run as money (monthly, 2012-02 .. 2026-11).

Uses panel4.csv.gz (study4.py). Every variant: decided at a month-end close, held the next month, equal weight with a 20%
cap a stock, idle money at the SBP policy rate, 0.25% cost a side on turnover, dividends included (total return).
Benchmarks: KSE-100 (price only), the 30 most traded stocks equal weight (total return: the fair big-cap yardstick
with dividends), all liquid stocks equal weight (total return), T-bills.
Also: a walk-forward score (ridge on monthly ranks, trained only on rows whose 12-month outcome was known), block
bootstrap of the best variant's excess over the big-cap yardstick, where the money came from (dividends, profit growth,
re-rating) by period, and how much money the rule can take (days to build a position at 10% of value traded).
Run: python research/dividend_swing/study5.py   (about 6-10 minutes)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import study  # noqa: E402
import study2  # noqa: E402
from pipeline.pf.data import POLICY, index_series  # noqa: E402

SIDE = 0.0025
START, END = "2012-02", "2026-11"
FEATURES = ["y", "y_rank", "raised", "g3", "streak", "cut3", "cover", "eps_g", "res_yoy", "ep", "roe5", "pb", "mom12_1",
            "above200", "dd_hi", "vol60", "gapy", "adtv", "bank", "n_pay12"]


def rf_month(m: str) -> float:
    pol = pd.DataFrame(POLICY, columns=["d", "r"])
    return pol["r"].values[np.searchsorted(pol["d"].values, m + "-01", side="right") - 1] / 1200


def kse_trend() -> dict[str, bool]:
    k = index_series(datetime(2026, 12, 14))
    k.index = pd.to_datetime(k.index)
    km = k.resample("ME").last()
    up = km > km.rolling(10).mean()
    return {d.strftime("%Y-%m"): bool(v) for d, v in up.items()}


def run(p: pd.DataFrame, mr: pd.DataFrame, buy: str, sell: str, cap: float = 0.20, bank_cap: float | None = None,
        trend: dict | None = None, score: str | None = None, top_n: int = 10, keep_n: int = 20,
        log: list | None = None) -> pd.Series:
    """buy / sell = boolean columns of p. With `score`: hold the top_n by score among rows where `buy` is true, keep a
    holding while it stays in the top keep_n (fewer trades)."""
    months = sorted(mr.columns)
    by_m = {m: g.set_index("sym") for m, g in p.groupby("m")}
    held: set[str] = set()
    w_prev: dict[str, float] = {}
    out = {}
    for i, m in enumerate(months[:-1]):
        nxt = months[i + 1]
        g = by_m.get(m)
        if g is not None:
            if score:
                cand = g[g[buy]].sort_values(score, ascending=False)
                top = list(cand.index[:top_n])
                keep = set(cand.index[:keep_n])
                held = {s for s in held if s in keep} | set(top)
                if len(held) > keep_n:
                    held = set(sorted(held, key=lambda s: -cand.at[s, score])[:keep_n])
            else:
                for s in list(held):
                    if s not in g.index or bool(g.at[s, sell]):
                        held.discard(s)
                for s in g.index[g[buy].values]:
                    held.add(s)
        names = sorted(held)
        w = {s: min(cap, 1 / len(names)) for s in names} if names else {}
        if bank_cap is not None and g is not None and w:
            bw = sum(v for s, v in w.items() if s in g.index and bool(g.at[s, "bank"]))
            if bw > bank_cap:
                w = {s: (v * bank_cap / bw if (s in g.index and bool(g.at[s, "bank"])) else v) for s, v in w.items()}
        if trend is not None and not trend.get(m, True):
            w = {}
        cash = 1 - sum(w.values())
        ret = sum(v * np.nan_to_num(mr.at[s, nxt]) if s in mr.index else 0 for s, v in w.items()) + cash * rf_month(nxt)
        turn = sum(abs(w.get(s, 0) - w_prev.get(s, 0)) for s in set(w) | set(w_prev))
        out[nxt] = ret - turn * SIDE
        if log is not None:
            log.append((m, dict(w)))
        w_prev = w
    r = pd.Series(out)
    return r[(r.index >= START) & (r.index <= END)]


def stats(r: pd.Series, lab: str, bench: pd.Series | None = None) -> str:
    r = r.dropna()
    v = (1 + r).cumprod()
    cagr = v.iloc[-1] ** (12 / len(r)) - 1
    dd = (v / v.cummax() - 1).min()
    r12 = (v / v.shift(12) - 1).dropna()
    rf = pd.Series({m: rf_month(m) for m in r.index})
    sh = (r - rf).mean() / r.std() * np.sqrt(12)
    halves = []
    for lo, hi in (("2012-02", "2018-12"), ("2019-01", "2026-11")):
        x = r[(r.index >= lo) & (r.index <= hi)]
        halves.append(((1 + x).prod() ** (12 / len(x)) - 1) * 100)
    s = (f"{lab:52s} {cagr*100:6.1f}%  {r.std()*np.sqrt(12)*100:5.1f}%  {dd*100:6.1f}%  {sh:5.2f}  "
         f"{(r12 < 0).mean()*100:4.0f}%  {halves[0]:6.1f}% {halves[1]:6.1f}%")
    if bench is not None:
        e = (r - bench.reindex(r.index)).dropna()
        yrs = pd.Series(e.values, index=[x[:4] for x in e.index]).groupby(level=0).sum()
        s += f"  {(yrs > 0).sum():>2d}/{len(yrs)}"
    return s


def header() -> str:
    return (f"{'':52s} {'CAGR':>7s} {'vol':>6s} {'worst':>7s} {'Sharpe':>6s} {'12m<0':>5s} {'12-18':>7s} {'19-26':>7s} {'yrs>big':>7s}")


def benchmarks(h: pd.DataFrame, mr: pd.DataFrame) -> dict[str, pd.Series]:
    one = h[h["liq"]].drop_duplicates("date")[["date", "mkt"]]
    lm = one.assign(m=one["date"].str[:7]).groupby("m")["mkt"].apply(lambda s: np.prod(1 + s) - 1)
    me = h.assign(m=h["date"].str[:7]).groupby(["sym", "m"]).tail(1)
    months = sorted(mr.columns)
    big = {}
    for i, m in enumerate(months[:-1]):
        x = me[(me["m"] == m) & me["liq"]].nlargest(30, "adtv")
        nxt = months[i + 1]
        big[nxt] = np.nanmean([mr.at[s, nxt] for s in x["sym"] if s in mr.index])
    k = index_series(datetime(2026, 12, 14))
    k.index = pd.to_datetime(k.index)
    kse = k.resample("ME").last().pct_change()
    kse.index = kse.index.strftime("%Y-%m")
    cut = lambda s: s[(s.index >= START) & (s.index <= END)]  # noqa: E731
    return {"kse": cut(kse), "big30": cut(pd.Series(big)), "liq": cut(lm), "cash": pd.Series({m: rf_month(m) for m in cut(lm).index})}


def walk_forward(p: pd.DataFrame) -> pd.DataFrame:
    q = p.copy()
    for f in FEATURES:
        q[f] = q[f].astype(float)
    X = q.groupby("m")[FEATURES].rank(pct=True) - 0.5
    X = X.fillna(0.0)
    yv = (q.groupby("m")["f252"].rank(pct=True) - 0.5)
    q["score"] = np.nan
    coefs = {}
    for Y in range(2014, 2027):
        tr = (q["date"] < f"{Y - 1}-01-01") & yv.notna()
        te = q["date"].str[:4] == str(Y)
        if tr.sum() < 300 or te.sum() == 0:
            continue
        A = X[tr].values
        b = yv[tr].values
        lam = 5.0 * len(b) / 1000
        w = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ b)
        q.loc[te, "score"] = X[te].values @ w
        coefs[Y] = w
    last = max(coefs)
    print(f"\n  model weights trained on 2011-{last - 2} rows (rank units; + = higher score):")
    print("   " + "  ".join(f"{f} {v:+.3f}" for f, v in sorted(zip(FEATURES, coefs[last]), key=lambda t: -abs(t[1]))))
    t = q.dropna(subset=["score", "f252"])
    t["sq"] = t.groupby("m")["score"].rank(pct=True)
    d, d_hi = [], []
    for m, g in t.groupby("m"):
        a, b = g[g["sq"] >= 0.8]["f252"], g[g["sq"] < 0.2]["f252"]
        if len(a) >= 3 and len(b) >= 3:
            d.append(a.mean() - b.mean())
        z = g[g["y"] >= 0.10]
        if len(z) >= 4:
            zz = z["score"].rank(pct=True)
            d_hi.append(z[zz > 0.5]["f252"].mean() - z[zz <= 0.5]["f252"].mean())
    d, d_hi = np.array(d), np.array(d_hi)
    print(f"  out of sample 2014-2026: score top fifth minus bottom fifth {d.mean()*100:+.1f} points a year, t {d.mean()/(d.std(ddof=1)/np.sqrt(len(d)/12)):+.2f} ({len(d)} months)")
    print(f"  inside yield 10%+: score top half minus bottom half {d_hi.mean()*100:+.1f} points, t {d_hi.mean()/(d_hi.std(ddof=1)/np.sqrt(len(d_hi)/12)):+.2f} ({len(d_hi)} months)")
    for lo, hi in (("2014", "2018"), ("2019", "2026")):
        x = t[(t["date"] >= lo) & (t["date"] <= hi + "-12-31")]
        a, b = x[x["sq"] >= 0.8]["f252"].mean(), x[x["sq"] < 0.2]["f252"].mean()
        print(f"   {lo}-{hi}: top fifth {a*100:+.1f}%  bottom fifth {b*100:+.1f}%")
    return q


def bootstrap(e: pd.Series, n: int = 5000, block: int = 12) -> tuple[float, float, float, float]:
    rng = np.random.default_rng(11)
    x = e.dropna().values
    L = len(x)
    sims = []
    for _ in range(n):
        idx = []
        while len(idx) < L:
            s = rng.integers(0, L - block)
            idx.extend(range(s, s + block))
        sims.append(x[idx[:L]].mean() * 12)
    sims = np.array(sims)
    return x.mean() * 12, np.percentile(sims, 5), np.percentile(sims, 95), (sims > 0).mean()


def decompose(p: pd.DataFrame, log: list, h: pd.DataFrame, ev: pd.DataFrame, mr: pd.DataFrame) -> None:
    """Where the money came from in each holding spell: dividends, profit growth, change in P/E."""
    spells = {}
    open_ = {}
    for m, w in log:
        for s in w:
            open_.setdefault(s, m)
        for s in list(open_):
            if s not in w:
                spells.setdefault(s, []).append((open_[s], m))
                del open_[s]
    rows = []
    pidx = p.set_index(["sym", "m"])
    for s, sp in spells.items():
        for m0, m1 in sp:
            if (s, m0) not in pidx.index or (s, m1) not in pidx.index:
                continue
            r0, r1 = pidx.loc[(s, m0)], pidx.loc[(s, m1)]
            if not (r0["ttm"] > 0 and r1["ttm"] > 0):
                continue
            cols = [c for c in mr.columns if m0 < c <= m1]
            if not cols or s not in mr.index:
                continue
            tr = float(np.prod(1 + np.nan_to_num(mr.loc[s, cols].values)) - 1)
            e = ev[(ev["sym"] == s) & (ev["date"] > r0["date"]) & (ev["date"] <= r1["date"])]
            dv = float(np.prod(1 + e["dy"].values) - 1)
            pe0, pe1 = r0["c"] / r0["ttm"], r1["c"] / r1["ttm"]
            price = (1 + tr) / (1 + dv)
            rows.append(dict(sym=s, m0=m0, months=len(cols), tr=tr, div=dv, pe=pe1 / pe0 - 1, eps=price / (pe1 / pe0) - 1))
    t = pd.DataFrame(rows)
    if t.empty:
        return
    print(f"  holding spells with profit known at both ends: {len(t)}")
    for lo, hi in (("2012", "2018"), ("2019", "2026")):
        x = t[(t["m0"] >= lo) & (t["m0"] <= hi + "-12")]
        ann = lambda c: ((1 + x[c]).prod() ** (12 / x["months"].sum()) - 1) * 100  # noqa: E731
        print(f"   entries {lo}-{hi} (n {len(x)}): total {ann('tr'):+5.1f}%/yr = dividends {ann('div'):+5.1f}%  x  profit growth "
              f"{ann('eps'):+5.1f}%  x  P/E change {ann('pe'):+5.1f}%")


def capacity(log: list, h: pd.DataFrame) -> None:
    me = h.assign(m=h["date"].str[:7]).groupby(["sym", "m"]).tail(1).set_index(["sym", "m"])["adtv"]
    for size in (4e6, 40e6, 400e6):
        worst = []
        for m, w in log:
            if not w:
                continue
            d = [size * v / (0.10 * me.get((s, m), np.nan)) for s, v in w.items()]
            d = [x for x in d if np.isfinite(x)]
            if d:
                worst.append(max(d))
        worst = np.array(worst)
        print(f"   portfolio Rs {size/1e6:5.0f}m: days to build the slowest position at 10% of its value traded: median "
              f"{np.median(worst):5.1f}, 1 month in 10 over {np.percentile(worst, 90):5.1f}")


def main() -> None:
    h = study.load()
    ev = study.dividends(h)
    p = pd.read_csv(HERE / "panel4.csv.gz")
    p["m"] = p["date"].str[:7]
    for c in ("raised", "cut3", "bank", "soe", "above200", "kse_up", "at_high"):
        p[c] = p[c].astype(str).str.lower().isin(["true", "1", "1.0"])
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    p["sector"] = p["sym"].map(sec)
    mr = study2.monthly_returns(h)
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    B = benchmarks(h, mr)
    trend = kse_trend()

    # flags
    p["sell_base"] = (p["at_high"] & ~p["raised"]) | (p["y"] <= 0.08)
    p["sell_loose"] = (p["y"] <= 0.06)
    p["b10"] = p["y"] >= 0.10
    p["b12"] = p["y"] >= 0.12
    p["b15"] = p["y"] >= 0.15
    p["b10r"] = p["b10"] & p["raised"]
    p["b10q"] = p["b10"] & p["raised"] & (p["ttm"] > 0)
    p["b10big"] = p["b10"] & (p["adtv"] >= 30e6)
    p["brank"] = (p["y_rank"] >= 0.8) & (p["y"] >= 0.06)
    p["sell_rank"] = (p["y_rank"] < 0.6) | (p["at_high"] & ~p["raised"])
    p["b8"] = p["y"] >= 0.08
    p["all_"] = True

    print("=== 1. The 10x-dividend rule and its variants as money (2012-02 .. 2026-11) ===")
    print(header())
    for k, lab in (("kse", "KSE-100, price only (no dividends)"), ("big30", "30 most traded stocks, total return"),
                   ("liq", "all liquid stocks, total return"), ("cash", "T-bills (policy rate)")):
        print(stats(B[k], lab, B["big30"]))
    res, logs = {}, {}
    variants = [
        ("V0 base: yield >= 10%, sell at high w/o raise or yield <= 8%", dict(buy="b10", sell="sell_base")),
        ("V1 + dividend raised vs last year (buy filter)", dict(buy="b10r", sell="sell_base")),
        ("V2 + raised and trailing profit positive", dict(buy="b10q", sell="sell_base")),
        ("V3 yield >= 12%", dict(buy="b12", sell="sell_base")),
        ("V4 yield >= 15%", dict(buy="b15", sell="sell_base")),
        ("V5 top fifth by yield each month (relative), yield 6%+", dict(buy="brank", sell="sell_rank")),
        ("V6 base, value traded Rs 30m+ only", dict(buy="b10big", sell="sell_base")),
        ("V7 base, sell only at yield <= 6% (let it run)", dict(buy="b10", sell="sell_loose")),
        ("V8 base + banks capped at 40%", dict(buy="b10", sell="sell_base", bank_cap=0.40)),
        ("V9 base + KSE-100 trend filter (cash below 10-month avg)", dict(buy="b10", sell="sell_base", trend=trend)),
        ("V10 raised + banks capped at 40%", dict(buy="b10r", sell="sell_base", bank_cap=0.40)),
        ("V11 consistent payers, no rule (all)", dict(buy="all_", sell="all_")),
    ]
    for lab, kw in variants:
        lg: list = []
        if lab.startswith("V11"):
            r = run(p.assign(nosell=False), mr, "all_", "nosell", log=lg)
        else:
            r = run(p, mr, log=lg, **kw)
        res[lab], logs[lab] = r, lg
        print(stats(r, lab, B["big30"]))

    print("\n=== 2. Walk-forward score (all factors, trained only on the past) ===")
    q = walk_forward(p)
    q["score"] = q["score"].fillna(-9)
    q["b8"] = q["y"] >= 0.08
    q["b6"] = q["y"] >= 0.06
    for lab, kw in (("S1 score top 10 of all payers (keep while top 20)", dict(buy="all_", sell="all_", score="score")),
                    ("S2 score top 10 among yield 8%+ (keep while top 20)", dict(buy="b8", sell="all_", score="score")),
                    ("S3 score top 6 among yield 10%+ (keep while top 12)", dict(buy="b10", sell="all_", score="score", top_n=6, keep_n=12))):
        lg = []
        r = run(q[q["date"] >= "2014-01-01"], mr, log=lg, **kw)
        r = r[r.index >= "2014-02"]
        res[lab], logs[lab] = r, lg
        print(stats(r, lab + " (from 2014)", B["big30"]))
    b14 = {k: v[v.index >= "2014-02"] for k, v in B.items()}
    for k, lab in (("big30", "30 most traded, total return (from 2014)"), ("kse", "KSE-100 price (from 2014)")):
        print(stats(b14[k], lab, b14["big30"]))
    v0 = res[variants[0][0]]
    print(stats(v0[v0.index >= "2014-02"], "V0 base (from 2014)", b14["big30"]))

    print("\n=== 3. Calendar years ===")
    keys = [variants[0][0], variants[1][0], variants[3][0], variants[8][0]]
    print(f"   {'year':6s} " + " ".join(f"{k.split(':')[0].split(' ')[0]:>7s}" for k in keys) + f" {'big30':>7s} {'KSE':>7s} {'T-bill':>7s}")
    for y in range(2012, 2027):
        line = f"   {y:<6d} "
        for k in keys:
            x = res[k][res[k].index.str.startswith(str(y))]
            line += f"{((1 + x).prod() - 1)*100:7.1f} "
        for k in ("big30", "kse", "cash"):
            x = B[k][B[k].index.str.startswith(str(y))]
            line += f"{((1 + x).prod() - 1)*100:7.1f} "
        print(line)

    print("\n=== 4. How sure: block bootstrap (12-month blocks) of the yearly excess over the 30 most traded stocks (total return) ===")
    for k in keys + ["S2 score top 10 among yield 8%+ (keep while top 20)"]:
        e = res[k] - B["big30"].reindex(res[k].index)
        mean, lo, hi, pp = bootstrap(e)
        print(f"   {k[:60]:60s} excess {mean*100:+5.1f}%/yr  90% range {lo*100:+5.1f} .. {hi*100:+5.1f}  P(>0) {pp*100:4.0f}%")
        for a, b in (("2012-02", "2018-12"), ("2019-01", "2026-11")):
            ee = e[(e.index >= a) & (e.index <= b)]
            if len(ee) > 24:
                m2, l2, h2, p2 = bootstrap(ee)
                print(f"     {a[:4]}-{b[:4]}: {m2*100:+5.1f}%/yr  90% range {l2*100:+5.1f} .. {h2*100:+5.1f}  P(>0) {p2*100:4.0f}%")

    print("\n=== 5. Where the money came from (V0 base holdings) ===")
    decompose(p, logs[variants[0][0]], h, ev, mr)
    print("\n=== 6. How much money the rule can take (V0 base) ===")
    capacity(logs[variants[0][0]], h)
    n = [len(w) for _, w in logs[variants[0][0]]]
    print(f"   names held: median {np.median(n):.0f}, fewest {min(n)}, months with none {sum(1 for x in n if x == 0)}")


if __name__ == "__main__":
    main()

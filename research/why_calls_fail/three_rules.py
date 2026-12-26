"""The three safety rules of 26 Dec 2026 on the live two-engine plan, one at a time and together: 10% of the whole money in one
stock, new buys only at Rs 5m+ traded a day (median 45 days), income buys only when the last quarter is not below a year ago.
Holdings are not sold because of the last two. Same simulator as research/model2. Run: python research/why_calls_fail/three_rules.py"""
import sys, warnings, io, contextlib; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "research/model2"), str(ROOT), str(ROOT / "research/dividend_swing")]
_f = __file__; __file__ = str(ROOT / "research/model2/filter.py")
exec(compile(open(__file__).read().split("I0 = inc()")[0], __file__, "exec")); __file__ = _f
import study14
P = M.P; rk = kk + S0.groupby(P["m"]).rank(pct=True); rk = rk.where(S0.notna())
hh = ns["h"][["sym", "m", "dt", "c", "v"]].copy(); hh["val"] = hh.c * hh.v; hh = hh.sort_values(["sym", "dt"])
hh["med"] = hh.groupby("sym")["val"].transform(lambda x: x.rolling(31, min_periods=15).median())
LQ = hh.groupby(["sym", "m"])["med"].last().to_dict()
q0 = ns["p"]; eg = {(a, b): v for a, b, v in zip(A.sym, A.m, A.eg)}
q0["egx"] = [eg.get((a, b), np.nan) for a, b in zip(q0.sym, q0.m)]; q0["lq"] = [LQ.get((a, b), 0) for a, b in zip(q0.sym, q0.m)]


def income(prof, liq):
    q0["bx"] = q0.v2 & ((q0.egx >= 0) if prof else True) & ((q0.lq >= 5e6) if liq else True)
    lg = []; study14.run_w(q0, ns["mr"], "bx", "sir_sell", "y", log=lg); return dict(lg)


def growth(liq):
    held, out = set(), {}
    for m, g in P.assign(s=rk)[rk.notna()].groupby("m"):
        if m not in M.nx: continue
        o = g.sort_values("s", ascending=False)["sym"].tolist(); r_ = {x: i for i, x in enumerate(o)}
        ok = [x for x in o[:20] if not liq or LQ.get((x, m), 0) >= 5e6][:10] if liq else o[:10]
        held = {x for x in held if r_.get(x, 999) < 20} | {x for x in ok if (x, M.nx[m]) not in M.LOCK}
        held = set(sorted(held, key=lambda x: r_[x])[:20]); out[m] = {x: 1 / len(held) for x in held} if held else {}
    return out


def plan(wi, wg, cap=None, side=.005):
    out, wp, hit = {}, {}, []
    for m, n in M.nx.items():
        if m < "2015-01" or n > "2026-11": continue
        w = {}
        for part in (wi.get(m, {}), wg.get(m, {})):
            for x, v in part.items(): w[x] = w.get(x, 0) + v / 2
        hit.append(sum(v > .1 + 1e-9 for v in w.values()))
        if cap: w = {x: min(v, cap) for x, v in w.items()}
        r = (1 - sum(w.values())) * study5.rf_month(n)
        for x, v in w.items():
            y = np.nan_to_num(M.mr.at[x, n]) if x in M.mr.index else 0; new = max(v - wp.get(x, 0), 0)
            r += new * ((1 + y) / (1 + M.GAP.get((x, n), 0)) - 1) + (v - new) * y
        for x, v in wp.items(): r += max(v - w.get(x, 0), 0) * M.GAP.get((x, n), 0)
        out[n] = r - side * sum(abs(w.get(x, 0) - wp.get(x, 0)) for x in set(w) | set(wp)); wp = w
    return pd.Series(out), np.mean([h > 0 for h in hit])


I, G = {(a, b): income(a, b) for a in (0, 1) for b in (0, 1)}, {b: growth(b) for b in (0, 1)}
base, h0 = plan(I[0, 0], G[0]); print(f"{base.index[0]} to {base.index[-1]}; months with a stock above 10%: {h0:.0%}")
for n_, wi, wg, cap in (("live now", I[0, 0], G[0], None), ("1 max 10% in one stock", I[0, 0], G[0], .1), ("2 buys at Rs 5m+ a day", I[0, 1], G[1], None),
                        ("3 income: profit not falling", I[1, 0], G[0], None), ("all three", I[1, 1], G[1], .1)):
    x, hit = plan(wi, wg, cap); e = x - base; y = (1 + x).groupby(x.index.str[:4]).prod() - (1 + base).groupby(base.index.str[:4]).prod()
    w3 = (1 + x).rolling(36).apply(np.prod, raw=True).dropna(); ni = np.mean([len(w) for m, w in wi.items() if m >= "2015"])
    print(f"{n_:30s} {c(x):5.1f}% a year, worst fall {dd(x):6.1f}% | 15-20 {c(x[x.index<'2021']):5.1f} 21-26 {c(x[x.index>='2021']):5.1f} | extra {e.mean()*1200:+.1f} "
          f"(t {0 if e.std()==0 else e.mean()/e.std()*len(e)**.5:+.1f}, better {int((y>1e-6).sum())}/{len(y)} yrs) | worst 3 years {w3.min():.2f}x | income names {ni:.1f}")

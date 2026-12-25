"""Rs 40 lac plan (Umer, 25 Dec 2026): two engines at 80% + T-bills 20%, income buys only when the last quarter's profit is not
below a year ago and the stock trades Rs 5m+ a day, max 10% a stock (the excess waits in T-bills). Monthly, next open, 0.5% a
side. After tax = 15% of the final gain. Run: python research/plan40/plan.py"""
import sys, io, contextlib, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "research/model2"), str(ROOT), str(ROOT / "research/dividend_swing")]
_f = __file__; __file__ = str(ROOT / "research/model2/filter.py")
exec(compile(open(__file__).read().split("I0 = inc()")[0], __file__, "exec")); __file__ = _f
import study14
q0 = ns["p"]; eg = {(a, b): v for a, b, v in zip(A.sym, A.m, A.eg)}; q0["egx"] = [eg.get((a, b), np.nan) for a, b in zip(q0.sym, q0.m)]
hh = h.sort_values("date").groupby(["sym", "m"]).tail(1); liq = {(a, b): v for a, b, v in zip(hh.sym, hh.m.astype(str), hh.adtv)}
q0["lq"] = [liq.get((a, b), 0) >= 5e6 for a, b in zip(q0.sym, q0.m.astype(str))]
def incw(mask): q0["bx"] = mask; lg = []; study14.run_w(q0, ns["mr"], "bx", "sir_sell", "y", log=lg); return dict(lg)
def grow():
    s = (kk + S0.groupby(M.P["m"]).rank(pct=True)).where(S0.notna()); held, out = set(), {}; q = M.P.assign(s=s)[s.notna()]
    for m, g in q.groupby("m"):
        if m not in M.nx: continue
        o = g.sort_values("s", ascending=False)["sym"].tolist(); r_ = {x: i for i, x in enumerate(o)}
        held = {x for x in held if r_.get(x, 999) < 20} | {x for x in o[:10] if (x, M.nx[m]) not in M.LOCK}; held = set(sorted(held, key=lambda x: r_[x])[:20]); out[m] = {x: 1 / len(held) for x in held}
    return out
GW = grow()
def run(IW, eq=.8, capx=.10, side=.005):
    out, wp, st, nm = {}, {}, [], []
    for m, n in M.nx.items():
        if m < "2015-01" or m not in IW or m not in GW: continue
        w = {}
        for W_ in (IW[m], GW[m]):
            for s, v in W_.items(): w[s] = w.get(s, 0) + .5 * eq * v
        w = {s: min(v, capx) for s, v in w.items()}; r = (1 - sum(w.values())) * study5.rf_month(n); st.append(sum(w.values())); nm.append(len(w))
        for x, v in w.items():
            y = np.nan_to_num(M.mr.at[x, n]) if x in M.mr.index else 0; new = max(v - wp.get(x, 0), 0); r += new * ((1 + y) / (1 + M.GAP.get((x, n), 0)) - 1) + (v - new) * y
        for x, v in wp.items(): r += max(v - w.get(x, 0), 0) * M.GAP.get((x, n), 0)
        out[n] = r - side * sum(abs(w.get(x, 0) - wp.get(x, 0)) for x in set(w) | set(wp)); wp = w
    r = pd.Series(out); return r[r.index <= "2026-11"], np.mean(st), np.mean(nm)
L_, live, _n = {}, *run(incw(q0.v2))[:2]; new, s2, n2 = run(incw(q0.v2 & (q0.egx >= 0) & q0.lq)); full, s3, n3 = run(incw(q0.v2 & (q0.egx >= 0) & q0.lq), eq=1.0, capx=.12)
u = h.drop_duplicates("date")[["date", "uni_cw"]].copy(); u["m"] = u.date.astype(str).str[:7]; k = u.groupby("m").uni_cw.apply(lambda g: (1 + g).prod() - 1).reindex(live.index); rf = pd.Series({m: study5.rf_month(m) for m in live.index})
print(f"{live.index[0]} to {live.index[-1]}; plan: {s2:.0%} in stocks on average, {n2:.0f} names; without the T-bill part: {s3:.0%}")
tx = lambda x: 40 * (1 + .85 * (x - 1))
for nm, x in (("two engines 80% as live", live), ("PLAN: + profit check, liquid", new), ("plan without the 20% T-bills", full), ("KSE-100 with dividends", k), ("T-bills", rf)):
    x = x.fillna(0); print(f"\n{nm:30s} {c(x):5.1f}%/yr worst fall {dd(x):6.1f}% | 15-20 {c(x[x.index<'2021']):5.1f} 21-26 {c(x[x.index>='2021']):5.1f} | worst 12m {((1+x).rolling(12).apply(np.prod,raw=True)-1).min():+.0%}, 12m up {((1+x).rolling(12).apply(np.prod,raw=True).dropna()>1).mean():.0%}")
    for yrs in (4, 5):
        a = (1 + x).rolling(12 * yrs).apply(np.prod, raw=True).dropna(); t = tx(a); b = tx((1 + rf).rolling(12 * yrs).apply(np.prod, raw=True).dropna())
        print(f"   Rs 40 lac after {yrs}y and tax: worst {t.min():.0f} | 1 in 10 {t.quantile(.1):.0f} | middle {t.median():.0f} | 1 in 10 best {t.quantile(.9):.0f} | crore+ {(t>=100).mean():.0%} | below T-bills {(t<b).mean():.0%} | n {len(t)}; starts before 2019: middle {t[t.index<str(2019+yrs)].median():.0f}")
    print("   by year", {y: f"{((1+g).prod()-1)*100:+.0f}%" for y, g in x.groupby(x.index.str[:4])})
e = new - live; print(f"\nplan against live: {e.mean()*1200:+.1f}%/yr t {e.mean()/e.std()*len(e)**.5:.1f}")

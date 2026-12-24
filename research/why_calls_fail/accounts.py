"""How often did each plan make money / beat T-bills / beat the market, over every 6 to 60-month window since 2015 (monthly, next open,
0.5% a side as in research/model2)? Income share 50 / 70 / 80 / 100%. Run: python research/why_calls_fail/accounts.py"""
import sys, warnings, io, contextlib; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "research/model2"), str(ROOT), str(ROOT / "research/dividend_swing")]
_f = __file__; __file__ = str(ROOT / "research/model2/filter.py")
exec(compile(open(__file__).read().split("I0 = inc()")[0], __file__, "exec")); __file__ = _f
I0 = inc(); rank_k = kk + S0.groupby(M.P["m"]).rank(pct=True); G = M.port(rank_k.where(S0.notna())); G0 = M.port(S0)
u = h.drop_duplicates("date")[["date", "uni_cw", "uni_ew"]].copy(); u["m"] = u.date.astype(str).str[:7]; mk = u.groupby("m")[["uni_cw", "uni_ew"]].apply(lambda g: (1 + g).prod() - 1).reindex(I0.index)
rf = pd.Series({m: study5.rf_month(m) for m in I0.index}); r = {"income 100%": I0, "income 80 / growth 20": .8 * I0 + .2 * G, "income 70 / growth 30": .7 * I0 + .3 * G, "two engines 50 / 50 (live)": (I0 + G) / 2, "growth 100%": G, "KSE-100 (size weighted, dividends)": mk.uni_cw, "average KSE-100 stock": mk.uni_ew, "T-bills": rf}
print(f"{I0.index[0]} to {I0.index[-1]}")
for n_, x in r.items():
    x = x.reindex(I0.index).fillna(0); print(f"{n_:36s} a year {c(x):5.1f}% worst fall {dd(x):6.1f}% | 15-20 {c(x[x.index<'2021']):5.1f}% 21-26 {c(x[x.index>='2021']):5.1f}%", end="")
    for k in (6, 12, 24, 36, 60):
        w = lambda s: (1 + s).rolling(k).apply(np.prod, raw=True).dropna() - 1; a = w(x); print(f" | {k}m made {(a>0).mean():.0%} >bills {(a>w(rf)).mean():.0%} >KSE {(a>w(mk.uni_cw.fillna(0))).mean():.0%} worst {a.min():+.0%}", end="")
    print()

print("\nIncome half with a profit check at the purchase (last quarter not below a year ago / known and not a collapse)")
import study14
q0 = ns["p"]; eg = {(a, b): v for a, b, v in zip(A.sym, A.m, A.eg)}; q0["egx"] = [eg.get((a, b), np.nan) for a, b in zip(q0.sym, q0.m)]; q0["roe"] = [v for v in q0.get("roe5", pd.Series(np.nan, index=q0.index))]
V = {"live rule": q0.v2, "profit not falling": q0.v2 & (q0.egx >= 0), "no fall over 25%": q0.v2 & ~(q0.egx < -.25), "5-year ROE 15%+": q0.v2 & (q0.roe >= 15), "not a loss / fall over 25%, ROE 12%+": q0.v2 & ~(q0.egx < -.25) & (q0.roe >= 12)}
base = None
for n_, mk_ in V.items():
    q0["bx"] = mk_; lg = []; study14.run_w(q0, ns["mr"], "bx", "sir_sell", "y", log=lg); inc_w = dict(lg); x = inc(); base = x if base is None else base
    e = x - base; names = np.mean([len(w) for m_, w in inc_w.items() if m_ >= "2015"]); inv = np.mean([sum(w.values()) for m_, w in inc_w.items() if m_ >= "2015"])
    print(f"   {n_:38s} {c(x):5.1f}% worst {dd(x):6.1f}% 15-20 {c(x[x.index<'2021']):5.1f} 21-26 {c(x[x.index>='2021']):5.1f} | names {names:.1f}, invested {inv:.0%} | vs live {e.mean()*1200:+.1f}/yr t {0 if e.std()==0 else e.mean()/e.std()*len(e)**.5:+.1f} | with growth 50/50: {c((x+G)/2):.1f}% worst {dd((x+G)/2):.1f}%")

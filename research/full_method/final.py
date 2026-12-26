"""Step 7: the full method exactly as it would be called (daily, limit close + 2%, levels in rupees from the call-day close, max 8 open, 3 a sector)."""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
src = open(Path(__file__).with_name("core.py")).read(); exec(src[:src.index("i0 = int(")].replace("__file__", repr(str(Path(__file__)))))
sg = Mx["sector"].reindex(S).astype(str).values
cnt = lambda p: sum(np.nan_to_num(np.asarray(v, float)) for k, v in CH.items() if k[0] == p)
FQ, SQ, TQ = cnt("F"), cnt("S"), cnt("T"); r60, r250 = hi60 / P - 1, room
NEAR = np.clip(np.where(r60 >= .06, r60, np.where(r250 >= .06, r250, .10)), .06, .15) - .005
FULL = mem & (FQ == 4) & (SQ >= 2) & (TQ >= 5) & (y >= .08)
def public(sig, tg, stop, a="2012-01-01", z="2026-12-15", lim=.02, hold=120, slots=8, cap=3, side=.005, pay=0.):
    i0, i1 = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right"); op, out_, miss, sell, cash, nav = {}, [], 0, [], 1., []
    for i in range(i0, i1):
        for j in list(sell):
            if O[i, j] > 0:
                p = op.pop(j); sell.remove(j); e = p["e"]; px = O[i, j] * F[i, j]; dv = (T[i, j] / T[e, j]) / (P[i, j] / P[e, j]); r = px / p["b"] * dv * (1 - side) / (1 + side) - 1
                out_.append((D[e], S[j], r, CWv[i] / CWv[e] - 1, i - e, p["w"], sg[j], p["d"])); cash += p["c"] * (1 + r)
        if i > i0:
            eq = cash + sum(p["c"] * (P[i-1, j] / p["b"]) for j, p in op.items())
            for j in sorted([j for j in np.where(sig[i-1])[0] if j not in op], key=lambda j: -y[i-1, j]):
                if len(op) >= slots or sum(sg[q] == sg[j] for q in op) >= cap: continue
                if not (O[i, j] > 0 and C[i, j] > 0) or (H[i, j] == L[i, j] and P[i, j] > P[i-1, j] * 1.04): continue
                o = O[i, j] * F[i, j]
                if o > P[i-1, j] * (1 + lim): miss += 1; continue
                c = min(eq / slots, cash); cash -= c; op[j] = dict(e=i, b=o * (1 + pay), t=P[i-1, j] * (1 + tg[i-1, j]), s=P[i-1, j] * (1 - stop), c=c, d=0.)
        cash *= 1 + rf_d[i]
        for j, p in op.items():
            if j in sell or not P[i, j] > 0: continue
            p["d"] = min(p["d"], P[i, j] / p["b"] - 1); w = "target" if P[i, j] >= p["t"] else "stop" if P[i, j] <= p["s"] else "time" if i - p["e"] + 1 >= hold else None
            if w: p["w"] = w; sell.append(j)
        nav.append(cash + sum(p["c"] * P[i, j] / p["b"] for j, p in op.items() if P[i, j] > 0))
    return pd.DataFrame(out_, columns="d s r cw k why sec dip".split()), miss, {S[j]: D[p["e"]] for j, p in op.items()}, pd.Series(nav, index=D[i0:i1])
def say(t):
    w = t.r > 0; h = t[t.why == "target"]; return f"n {len(t):3d} won {w.mean():3.0%} target {len(h)/len(t):.0%} avg {t.r.mean():+5.1%} wins {t.r[w].mean():+4.0%} losses {t.r[~w].mean():+4.0%} | KSE same days {t.cw.mean():+.1%} | days {t.k.median():.0f} | worst {t.r.min():+.0%}"
c_ = lambda s: (s.iloc[-1] / s.iloc[0]) ** (248 / len(s)) - 1; dd = lambda s: (s / s.cummax() - 1).min()
FLAT = np.full((nD, nS), .15)
if __name__ == "__main__":
    for nm, sig, tg, st, kw in (("LIVE RULE", BASE, FLAT, .15, {}), ("FULL METHOD exit -20%", FULL, NEAR, .20, {}), ("FULL METHOD exit -15%", FULL, NEAR, .15, {}), ("FULL, buyer pays 2% more", FULL, NEAR, .20, dict(pay=.02)), ("FULL without the 8% yield", mem & (FQ == 4) & (SQ >= 2) & (TQ >= 5), NEAR, .20, {}), ("FULL, chart 4+", mem & (FQ == 4) & (SQ >= 2) & (TQ >= 4) & (y >= .08), NEAR, .20, {}), ("FULL, chart 6+", FULL & (TQ >= 6), NEAR, .20, {}), ("FULL, no chart", mem & (FQ == 4) & (SQ >= 2) & (y >= .08), NEAR, .20, {}), ("FULL, yield 7%", mem & (FQ == 4) & (SQ >= 2) & (TQ >= 5) & (y >= .07), NEAR, .20, {}), ("FULL, yield 9%", FULL & (y >= .09), NEAR, .20, {})):
        t, ms, o, nv = public(sig, tg, st, **kw); u = t[t.d >= P10]
        print(f"{nm:26s} all  {say(t)} | acct {c_(nv):+.1%} fall {dd(nv):.0%}\n{'':26s} 10y  {say(u)}\n{'':26s} 12-19 {say(t[t.d<'2020'])}\n{'':26s} 20-26 {say(t[t.d>='2020'])}")
        if nm in ("LIVE RULE", "FULL METHOD exit -20%"):
            print("   by year", {q: f"{len(g_)} {(g_.r>0).mean():.0%} {g_.r.mean():+.1%}" for q, g_ in t.groupby(t.d.str[:4])}, "\n   missed", ms, "open", o); h = u[u.why == "target"]
            b, m = 0, 0
            for x in (u.sort_values("d").r <= 0): b = b + 1 if x else 0; m = max(m, b)
            print("   losers in a row", m, "| target by session", {n: f"{(h.k<=n).sum()/len(u):.0%}" for n in (21, 42, 63, 84, 120)}, "| time to target", h.k.quantile([.25, .5, .75]).tolist(), "| dip middle", round(u.dip.median(), 3), "| exits", u.why.value_counts().to_dict(), "| months without a call", round(1 - u.d.str[:7].nunique() / 120, 2))

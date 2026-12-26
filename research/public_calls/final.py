"""The public rule exactly as it is called: limit = close + 2%, levels fixed in rupees from the call-day close (+15% / -15%), 120 sessions,
at most 8 open and 3 a sector. Every call kept, 0.5% a side, dividends in. python research/public_calls/final.py"""
from base import *
sg = pd.Series([str(Mx["sector"].get(s, "")) for s in S]).values
def public(sig=BASE, a="2012-01-01", z="2026-12-15", lim=.02, tgt=.15, stop=.15, hold=120, slots=8, cap=3, side=.005, anchor="close", pay=0.):
    i0, i1 = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right"); op, out, miss, sell = {}, [], 0, []
    for i in range(i0, i1):
        for j in list(sell):
            if O[i, j] > 0:
                p = op.pop(j); sell.remove(j); e = p["e"]; px = O[i, j] * F[i, j]; dv = (T[i, j] / T[e, j]) / (P[i, j] / P[e, j])
                out.append((D[e], S[j], px / p["b"] * dv * (1 - side) / (1 + side) - 1, CW[i] / CW[e] - 1, i - e, p["w"], sg[j]))
        if i > i0:
            for j in sorted([j for j in np.where(sig[i - 1])[0] if j not in op], key=lambda j: -sco[i - 1, j]):
                if len(op) >= slots or sum(sg[q] == sg[j] for q in op) >= cap: continue
                if not (O[i, j] > 0 and C[i, j] > 0) or (H[i, j] == L[i, j] and P[i, j] > P[i - 1, j] * 1.04): continue
                o = O[i, j] * F[i, j]
                if o > P[i - 1, j] * (1 + lim): miss += 1; continue
                b = o * (1 + pay); r0 = P[i - 1, j] if anchor == "close" else o; op[j] = dict(e=i, b=b, t=r0 * (1 + tgt), s=r0 * (1 - stop))
        for j, p in op.items():
            if j in sell or not P[i, j] > 0: continue
            w = "target" if P[i, j] >= p["t"] else "stop" if P[i, j] <= p["s"] else "time" if i - p["e"] + 1 >= hold else None
            if w: p["w"] = w; sell.append(j)
    return pd.DataFrame(out, columns="d s r cw k why sec".split()), miss, {S[j]: D[p["e"]] for j, p in op.items()}
def say(t):
    w = t.r > 0; m = t.groupby(t.d.str[:7]); return f"n {len(t):3d} won {w.mean():3.0%} avg {t.r.mean():+5.1%} | wins {t.r[w].mean():+4.0%} losses {t.r[~w].mean():+4.0%} | KSE-100 same days {t.cw.mean():+5.1%} | lost 10%+ {(t.r<-.10).mean():3.0%} worst {t.r.min():+4.0%} | days {t.k.median():.0f} | losers in a row {max(len(x) for x in ''.join('L' if v<=0 else 'W' for v in t.r).split('W'))}"
if __name__ == "__main__":
    for nm, k in (("AS CALLED", {}), ("levels from own entry", dict(anchor="entry")), ("no price limit", dict(lim=9)), ("no sector limit", dict(cap=9)), ("everyone pays the full 2% more", dict(pay=.02)), ("1% a side", dict(side=.01)), ("target 10%", dict(tgt=.10)), ("target 20%", dict(tgt=.20)), ("exit 10%", dict(stop=.10)), ("exit 20%", dict(stop=.20)), ("60 sessions", dict(hold=60)), ("180 sessions", dict(hold=180))):
        t, ms, o = public(**k); u = t[t.d >= P10]; print(f"{nm:32s} 10y {say(u)}\n{'':32s} 5y  {say(t[t.d>=P5])}\n{'':32s} 16-21 {say(t[(t.d>=P10)&(t.d<P5)])}")
    t, ms, o = public(); u = t[t.d >= P10]; print("\nmissed because the open was over the limit", ms, "of", ms + len(t), "| open at the end", o)
    print("by year", {q: (len(g), f"{(g.r>0).mean():.0%}", f"{g.r.mean():+.1%}") for q, g in t.groupby(t.d.str[:4])}); print("exits", u.why.value_counts().to_dict(), "sectors", u.sec.value_counts().head(6).to_dict())
    mth = u.groupby(u.d.str[:7]).size().reindex([str(x) for x in pd.period_range("2016-12", "2026-12", freq="M")], fill_value=0); print(f"calls a month {mth.mean():.1f}; months without a call {np.mean(mth==0):.0%} (since 2022 {np.mean(mth['2022-01':]==0):.0%}); longest quiet run {max(len(x) for x in ''.join('0' if v==0 else '1' for v in mth).split('1'))} months")

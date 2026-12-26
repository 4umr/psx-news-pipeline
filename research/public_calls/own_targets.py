"""Do stock-specific targets beat the same +15% / -15% / 120 sessions for every swing call? Same calls, only the exit changes.
Run: python research/public_calls/own_targets.py"""
from base import *
RV = AC.pct_change(fill_method=None).rolling(60, min_periods=40).std().values
SW = RV * np.sqrt(60)                                   # normal 60-session move of that stock
MED = np.nanmedian(SW[BASE]); print(f"normal 60-session move at the call: middle {MED:.1%}, 1 in 10 under {np.nanpercentile(SW[BASE],10):.1%}, 1 in 10 over {np.nanpercentile(SW[BASE],90):.1%}")
sc = np.clip(SW / MED, .5, 2)
top = np.clip(hi250 / P - 1, .08, .40)                  # last year's highest close
anchor = np.clip(y / .08 - 1, .08, .40)                 # price at which the dividend yield is 8%
flat = np.full((nD, nS), .15)
def one(i, j, tg, st, hold):
    e = i + 1
    if e >= nD or not (O[e, j] > 0 and C[e, j] > 0) or (H[e, j] == L[e, j] and P[e, j] > P[i, j] * 1.04): return None
    pe = O[e, j] * F[e, j]; w = None
    for k in range(e, min(e + hold, nD)):
        if not P[k, j] > 0: continue
        r = P[k, j] / pe - 1; w = "target" if r >= tg else "stop" if r <= -st else "time" if k - e + 1 >= hold else None
        if w: break
    if not w: return None
    q = k + 1
    while q < nD and not O[q, j] > 0: q += 1
    if q >= nD: return None
    px = O[q, j] * F[q, j]; dv = (T[q, j] / T[e, j]) / (P[q, j] / P[e, j])
    return (D[i], S[j], px / pe * dv * .995 / 1.005 - 1, CW[q] / CW[e] - 1, q - e, w)
base = calls(BASE)[["i", "j"]].values                   # the SAME 200-odd calls for every version
base = [(i, j) for i, j in base if D[i] < "2026-06-01"] # each has 120 sessions to finish
def show(nm, tg, st, hold=120):
    r = [one(i, j, tg[i, j] if np.isfinite(tg[i, j]) else .15, st[i, j] if np.isfinite(st[i, j]) else .15, hold(i, j) if callable(hold) else hold) for i, j in base]
    t = pd.DataFrame([x for x in r if x], columns="d s r cw k why".split()); a, b_ = t[t.d < "2020"], t[t.d >= "2020"]
    print(f"{nm:44s} n {len(t)} won {(t.r>0).mean():.0%} ({(a.r>0).mean():.0%}/{(b_.r>0).mean():.0%}) avg {t.r.mean():+.1%} ({a.r.mean():+.1%}/{b_.r.mean():+.1%}) over KSE {(t.r-t.cw).mean():+.1%} ({(a.r-a.cw).mean():+.1%}/{(b_.r-b_.cw).mean():+.1%}) worst tenth {t.r.quantile(.1):+.0%} days mid {t.k.median():.0f} avg {t.k.mean():.0f} per 60d {t.r.mean()/t.k.mean()*60:+.1%} | {dict((t.why.value_counts(normalize=True)*100).round())}")
    return t
t0 = show("same +15% / -15% / 120 (live)", flat, flat)
show("both sides by the stock's own swings", .15 * sc, .15 * sc)
show("target by own swings, stop 15%", .15 * sc, flat)
show("target 15%, stop by own swings", flat, .15 * sc)
show("target = last year's high, stop 15%", top, flat)
show("target = price at 8% yield, stop 15%", anchor, flat)
show("own swings, 60 sessions", .15 * sc, .15 * sc, 60)
show("same 15%, 60 sessions", flat, flat, 60)
show("same 15%, 250 sessions", flat, flat, 250)
print("held, live rule: sessions 1 in 4 under", t0.k.quantile(.25), "| 3 in 4 under", t0.k.quantile(.75))
for s, x in t0.groupby(pd.cut([sc[i, j] for i, j in base][:len(t0)], [0, .8, 1.25, 3], labels=["calm", "normal", "jumpy"])): print(s, len(x), f"won {(x.r>0).mean():.0%} avg {x.r.mean():+.1%} days {x.k.median():.0f}") if len(x) else None
i = nD - 1
for s in ("POL", "APL", "BAFL"): j = si[s]; print(s, D[i], f"normal 60-session move {SW[i,j]:.1%} -> own exits +/-{.15*sc[i,j]:.1%}; last year's high {hi250[i,j]/P[i,j]-1:+.1%}; 8% yield {y[i,j]/.08-1:+.1%}")

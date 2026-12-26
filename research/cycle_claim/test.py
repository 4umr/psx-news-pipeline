"""Checks a shared 'dividend cycle' write-up: price-drop ratio by yield and payout pattern, and buy after one ex-date / sell before the next against holding through. After 15% dividend tax, 15% CGT, 0.2% a side."""
import pickle, warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
ev = pickle.load(open("data/kse_cache.pkl", "rb"))["ev"].copy(); m = pickle.load(open("data/swing_mats.pkl", "rb"))
C, F, T, V, cw = m["c"], m["F"], m["tri"], m["adtv"], m["cw"]; D = list(C.index); pos = {d: i for i, d in enumerate(D)}
cw = (1 + cw.fillna(0)).cumprod()
ev["date"] = ev.date.astype(str).str[:10]; ev = ev[(ev.dps > 0) & ev.date.isin(pos) & ev.sym.isin(C.columns)].copy(); ev["i"] = ev.date.map(pos); ev = ev[ev.i > 0]
ev["bon"] = ev.bonus.fillna(0) > 0; ev["liq"] = [V[s].iloc[i - 1] for s, i in zip(ev.sym, ev.i)]
if len(sys.argv) > 1:
    for s in ("GRR", "POL", "BAFL"): print(s, ev[(ev.sym == s) & (ev.date >= "2024-06")][["date", "pc", "c", "dps", "dy"]].round(3).to_string(index=False))
    for s, ds in {"GRR": ["2024-12-30", "2025-08-11", "2025-10-10", "2026-07-29", "2026-10-06"], "POL": ["2025-12-24", "2026-10-13"], "BAFL": ["2026-11-03", "2026-11-04", "2026-11-10"]}.items(): print(s, {d: (round(C[s][d], 2) if d in C.index else None) for d in ds}, "GRR value traded Rs m" if s == "GRR" else "", round(V[s].iloc[-1] / 1e6, 1))
q = ev[(ev.liq >= 2e6) & ~ev.bon & (ev.date >= "2011-01-01")].copy(); q["mk"] = [cw.iloc[i] / cw.iloc[i - 1] - 1 for i in q.i]
q["y1"] = q.dps / q.pc; q["pdr"] = (q.pc - q.c) / q.dps; q["mapdr"] = (q.pc * (1 + q.mk) - q.c) / q.dps
q["n12"] = [((ev.sym == s) & (ev.i > i - 252) & (ev.i <= i)).sum() for s, i in zip(q.sym, q.i)]; q["kind"] = np.where(q.n12 == 1, "one payout a year", np.where(q.n12 == 2, "two", "three or more"))
for w in (10, 20): q[f"w{w}"] = [(cw.iloc[min(i + w, len(D) - 1)] / cw.iloc[i - 1] - T[s].iloc[min(i + w, len(D) - 1)] / T[s].iloc[i - 1]) if i + w < len(D) else np.nan for s, i in zip(q.sym, q.i)]
print(f"\n1) drop on the ex-date / dividend (market-adjusted median; pooled = total drop / total dividend), {len(q)} ex-dates, Rs 2m+ a day")
q["b"] = pd.cut(q.y1, [.005, .02, .04, .07, .10, .6], labels=["0.5-2%", "2-4%", "4-7%", "7-10%", "10%+"])
def ln(g): return f"n {len(g):4d} median {g.mapdr.median():.2f} pooled {(g.pc*(1+g.mk)-g.c).div(g.pc).sum()/g.y1.sum():.2f} | drop bigger than dividend {(g.mapdr>1).mean():.0%} | 20 sessions later vs market, dividend counted {-g.w20.mean():+.1%}"
for n, g in q.groupby("b"): print(f"  this payout {n:7s}", ln(g))
for n, g in q[q.y1 > .005].groupby("kind"): print(f"  {n:18s}", ln(g))
print("\n2) buy 10 sessions after an ex-date, then: A sell at the close before the next ex-date; B hold through it and sell 20 sessions later")
ct = .0020; rows = []
for s, g in ev[~ev.bon].sort_values("i").groupby("sym"):
    I = g.i.values; P = g.dps.values
    for a, b, dp in zip(I[:-1], I[1:], P[1:]):
        e, x, z = a + 10, b - 1, b + 20
        if x - e < 20 or b - a > 420 or z >= len(D) or V[s].iloc[a] < 2e6: continue
        f = F[s]; pe, px, pz = C[s].iloc[e] * f.iloc[e], C[s].iloc[x] * f.iloc[x], C[s].iloc[z] * f.iloc[z]
        if not (pe > 0 and px > 0 and pz > 0) or abs(f.iloc[z] / f.iloc[e] - 1) > .01: continue
        bu = pe * (1 + ct); A = px * (1 - ct) - bu; A -= .15 * max(A, 0); B = pz * (1 - ct) - bu; B = B - .15 * max(B, 0) + dp * f.iloc[b] * .85
        rows.append((s, D[e], x - e, A / bu, B / bu, cw.iloc[x] / cw.iloc[e] - 1, cw.iloc[z] / cw.iloc[e] - 1, dp / C[s].iloc[x], b - a))
R = pd.DataFrame(rows, columns=["s", "d", "n", "A", "B", "ka", "kb", "y", "gap"]); R["ann"] = R.gap > 200
def l2(g): h = (1.096 ** (g.n / 250) - 1); dm = (g.A - g.B); return f"n {len(g):4d} days {g.n.median():.0f} | sell before: won {(g.A>0).mean():.0%} avg {g.A.mean():+.1%} median {g.A.median():+.1%}, beat T-bills {(g.A>h).mean():.0%}, vs KSE after tax {(g.A-(g.ka*np.where(g.ka>0,.85,1))).mean():+.1%} | hold through: avg {g.B.mean():+.1%} | selling before was better {(dm>0).mean():.0%} of times, by {dm.mean():+.1%}"
for n, k in (("all", R.y > 0), ("one payout a year", R.ann), ("one payout, yield 7%+", R.ann & (R.y >= .07)), ("one payout, yield 10%+", R.ann & (R.y >= .10)), ("one payout, yield under 4%", R.ann & (R.y < .04)), ("several payouts", ~R.ann), ("one payout 7%+, 2011-19", R.ann & (R.y >= .07) & (R.d < "2020")), ("one payout 7%+, 2020-26", R.ann & (R.y >= .07) & (R.d >= "2020"))): print(f"  {n:27s}", l2(R[k]))
print("\n3) sell the day before the ex-date and buy back later, against simply holding (gain on the shares, after 15% dividend tax and 0.4% trading cost)")
for w in (0, 5, 10, 20):
    z = []
    for s, i, dp, pc, y, k in zip(q.sym, q.i, q.dps, q.pc, q.y1, q.kind):
        if i + w < len(D): b = C[s].iloc[i + w] * F[s].iloc[i + w] / F[s].iloc[i]; z.append((y, k, (pc * .998 - b * 1.002 - dp * .85) / pc))
    z = pd.DataFrame(z, columns=["y", "k", "g"]).dropna(); print(f"  buy back {w:2d} sessions after:", "; ".join(f"{n} {g.g.mean():+.1%} (won {(g.g>0).mean():.0%}, n {len(g)})" for n, g in (("all", z), ("payout 7%+", z[z.y >= .07]), ("payout 10%+", z[z.y >= .10]), ("one payout a year 7%+", z[(z.k == "one payout a year") & (z.y >= .07)]))))
f = lambda a, b: cw[b] / cw[a] - 1; print("\nmarket over GRR's windows", {k: f"{f(*k):+.0%}" for k in (("2024-12-30", "2025-08-11"), ("2025-10-10", "2026-07-29"))})
print("\n4) the same, for a holder already in profit: selling brings 15% CGT on the extra price, holding brings 15% dividend tax, so both are taxed alike")
for w in (0, 5, 10):
    z = []
    for s, i, dp, pc, y, d in zip(q.sym, q.i, q.dps, q.pc, q.y1, q.date):
        if i + w < len(D): b = C[s].iloc[i + w] * F[s].iloc[i + w] / F[s].iloc[i]; z.append((y, d, s, (.85 * (pc - b) - .85 * dp) / pc - .004))
    z = pd.DataFrame(z, columns=["y", "d", "s", "g"]).dropna()
    for n, g in (("under 4%", z[z.y < .04]), ("4-7%", z[(z.y >= .04) & (z.y < .07)]), ("7%+", z[z.y >= .07]), ("10%+", z[z.y >= .10]), ("7%+ 2011-19", z[(z.y >= .07) & (z.d < "2020")]), ("7%+ 2020-26", z[(z.y >= .07) & (z.d >= "2020")]), ("10%+ 2011-19", z[(z.y >= .10) & (z.d < "2020")]), ("10%+ 2020-26", z[(z.y >= .10) & (z.d >= "2020")])): t = g.g.mean() / (g.g.std() / len(g) ** .5); print(f"  {w:2d} sessions, payout {n:12s} {g.g.mean():+.1%} median {g.g.median():+.1%} won {(g.g>0).mean():.0%} n {len(g)} t {t:.1f} worst tenth {g.g.quantile(.1):+.1%}")
r = q[q.sym.isin(["GRR", "POL", "BAFL"]) & (q.date >= "2023")]; print(r[["sym", "date", "pc", "c", "dps", "pdr", "mapdr", "liq"]].round(2).to_string(index=False))

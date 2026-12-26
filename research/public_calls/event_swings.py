"""1) Swing calls whose +15% target sits at / above the old high. 2) Swings from ex-date to ex-date and from result to result.
Run: python research/public_calls/event_swings.py"""
from base import *
ATH = AC.cummax().values; t = calls(BASE); t = t[(t.why != "open") & (t.d < "2026-06-01")].copy()
t["ath"] = [ATH[i, j] / P[i, j] - 1 for i, j in zip(t.i, t.j)]
def d_(x, n): print(f"  {n:44s} n {len(x):4d} won {(x.r>0).mean():.0%} avg {x.r.mean():+.1%} target hit {(x.why=='target').mean():.0%} stop {(x.why=='stop').mean():.0%} days to target {x[x.why=='target'].k.median():.0f}")
print("1) +15% TARGET AND THE HIGHEST CLOSE SINCE 2010")
d_(t, "all calls"); d_(t[t.ath < .12], "target above the old high (under 12% away)"); d_(t[t.ath.between(.12, .19)], "target about at the old high (12-19% away)"); d_(t[t.ath > .19], "old high further away")
j = si["BAFL"]; print("  BAFL highest close", D[int(np.nanargmax(P[:, j]))], round(np.nanmax(P[:, j]) / P[-1, j] * C[-1, j], 2), "| to Rs 64:", end=" ")
for tg in (.08, .10, .12, .15):
    x = calls(BASE, tgt=tg); x = x[(x.why != "open") & (x.d < "2026-06-01")]; h = x[x.why == "target"]; bf = x[x.s == "BAFL"]
    print(f"\n  target {tg:.0%}: hit {len(h)/len(x):.0%} median {h.k.median():.0f} days, within 60 {(h.k<=60).sum()/len(x):.0%}, won {(x.r>0).mean():.0%} avg {x.r.mean():+.1%} | BAFL hit {(bf.why=='target').sum()} of {len(bf)}", end="")
def trade(a, z, j):                                              # buy at open a, sell at open z
    while a < nD and not O[a, j] > 0: a += 1
    if z >= nD or a >= z or not O[z, j] > 0: return None
    dv = (T[z, j] / T[a, j]) / (P[z, j] / P[a, j]); return (O[z, j] * F[z, j]) / (O[a, j] * F[a, j]) * dv * .995 / 1.005 - 1, CW[z] / CW[a] - 1, z - a
def rep(R, n):
    x = pd.DataFrame(R, columns="d s r cw k".split()); a, b_ = x[x.d < "2019"], x[x.d >= "2019"]; e = x.r - x.cw; m = e.groupby(x.d.str[:7]).mean(); q = x[x.s == "BAFL"]
    print(f"  {n:52s} n {len(x):4d} won {(x.r>0).mean():.0%} avg {x.r.mean():+.1%} med {x.r.median():+.1%} vs KSE {e.mean():+.1%} ({(a.r-a.cw).mean():+.1%}/{(b_.r-b_.cw).mean():+.1%}) t {m.mean()/m.std()*len(m)**.5:+.1f} days {x.k.median():.0f} | BAFL n {len(q)} won {(q.r>0).mean():.0%} avg {q.r.mean():+.1%}")
i12 = int(np.searchsorted(DA, "2012-01-01")); ex = {}
for i, k in zip(*np.where(exd & (np.nan_to_num(f("adtv")) >= 5e6) & b("member"))):
    if i >= i12: ex.setdefault(k, []).append(i)
print("\n\n2) EX-DATE TO EX-DATE (KSE-100 dividend payers, dividends counted when held on the ex-date)")
A_, B_, C2, E2, G = [], [], [], [], []
for k, L_ in ex.items():
    for u, v in zip(L_, L_[1:]):
        if not 30 <= v - u <= 280: continue
        for box, a, z in ((A_, u + 1, v - 1), (B_, u + 1, v + 1), (C2, u + 5, v - 1), (E2, v - 20, v - 1), (G, v - 40, v - 1)):
            r = trade(a, z, k)
            if r: box.append((D[a], S[k], *r))
rep(A_, "buy the day after ex-date, sell before the next one"); rep(B_, "same, but also take the next dividend"); rep(C2, "buy 5 sessions after, sell before the next"); rep(E2, "buy 20 sessions before ex-date, sell before it (*)"); rep(G, "buy 40 sessions before ex-date, sell before it (*)")
print("  (*) uses the real ex-date, which is announced only about 2 to 4 weeks ahead")
q = pd.read_csv(ROOT / "data/results.csv.gz"); q["date"] = q.date.astype(str).str[:10]; ds = np.array(D); res = {}
for s, g in q[q.date >= "2012"].groupby("sym"):
    if s in si: res[si[s]] = sorted({int(np.searchsorted(ds, d)) for d in g.date if d <= D[-1]})
print("\n3) RESULT TO RESULT (KSE-100 members)")
R0, R1, R2, R3, R4 = [], [], [], [], []
for k, L_ in res.items():
    for u, v in zip(L_, L_[1:]):
        if not 25 <= v - u <= 150 or u + 2 >= nD or not mem[u, k]: continue
        r = trade(u + 2, v - 1, k)
        if not r: continue
        row = (D[u], S[k], *r); R0.append(row); rx = P[u + 1, k] / P[u - 1, k] - 1
        if rx >= .03: R1.append(row)
        if rx <= -.03: R2.append(row)
        if BASE[u + 1, k]: R3.append(row)
        z = trade(v - 10, v - 1, k)
        if z: R4.append((D[v - 10], S[k], *z))
rep(R0, "buy 2 days after a result, sell before the next"); rep(R1, "only if it rose 3%+ on the result"); rep(R2, "only if it fell 3%+ on the result"); rep(R3, "only stocks passing our swing rule"); rep(R4, "buy 10 sessions before a result, sell before it")

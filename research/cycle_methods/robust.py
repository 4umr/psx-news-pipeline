import io, contextlib, sys
from pathlib import Path
src = (Path(__file__).parent / "test.py").read_text().split('print("after tax and costs"')[0]; __file__ = str(Path(__file__).parent / "test.py"); exec(src)
def show(n, b, s, r, **k):
    x, y, w = port(b, s, r, **k), port(b, s, r, z="2020-01-01", **k), port(b, s, r, a="2020-01-01", **k); print(n.ljust(58), f"{x[0]:+.1%} worst {x[1]:.0%} | {y[0]:+.1%} | {w[0]:+.1%} | {x[2]} trades", flush=True)
no = np.zeros_like(mem, bool); late = lambda n: np.r_[np.zeros(n), DIR[:-n]]
print("1) after tax: 2012-26 | 2012-19 | 2020-26")
show("cement + autos, only while SBP cuts", U & cem & W(DIR < 0), W(DIR > 0), mom)
show("cement + autos, always held", U & cem, no, mom)
show("cement only, while cutting", U & np.array(["CEMENT" in x for x in sect]) & W(DIR < 0), W(DIR > 0), mom)
show("autos only, while cutting", U & np.array(["AUTOMOBILE A" in x for x in sect]) & W(DIR < 0), W(DIR > 0), mom)
show("banks, while cutting", U & np.array(["BANK" in x and "INV" not in x for x in sect]) & W(DIR < 0), W(DIR > 0), mom)
show("largest shares of any sector, while cutting", U & W(DIR < 0), W(DIR > 0), z0(Mx["adtv"].values))
for n in (20, 60, 120): show(f"cement + autos, acting {n} sessions late", U & cem & W(late(n) < 0), W(late(n) > 0), mom)
show("cement + autos while cutting, picked by lowest price in range", U & cem & W(DIR < 0), W(DIR > 0), -z0(pos, nan=9))
i0 = int(np.searchsorted(DA, "2012-01-01")); v = 1.0; last = -1
for i in range(i0, nD - 1): v *= CW[i + 1] / CW[i] if DIR[i] < 0 else 1 + RT[i] / 100 * .8 / 248
print("KSE-100 only while cutting, T-bills otherwise, before tax", f"{v ** (248 / (nD - 1 - i0)) - 1:+.1%}")
print("\n2) phase by phase: average cement + auto share against the KSE-100 (before tax)")
e = np.flatnonzero(np.diff(DIR)) + 1; e = [0] + list(e) + [nD - 1]
for a, b in zip(e[:-1], e[1:]):
    if DIR[a] == 0 or b - a < 40: continue
    m = U[a] & cem; q = T[b, m] / T[a, m] - 1; q = q[np.isfinite(q)]
    if len(q): print(f"  {D[a]} to {D[b]} {'CUTTING' if DIR[a] < 0 else 'HIKING '} cement+autos {q.mean():+.0%} (median {np.median(q):+.0%}, {len(q)} shares), KSE-100 {CW[b] / CW[a] - 1:+.0%}")
print("last rate changes:", chg.tail(5).to_dict())
print("\n3) how long after the first cut does the money come? cement + autos minus KSE-100")
f = [i for i in range(1, nD) if DIR[i] < 0 and DIR[i - 1] > 0]
for a, b in ((0, 60), (60, 120), (120, 250), (250, 500)):
    o = []
    for i in f:
        if i + b < nD: m = U[i + a] & cem; o.append(np.nanmean(T[i + b, m] / T[i + a, m]) - CW[i + b] / CW[i + a])
    print(f"  sessions {a}-{b}:", ", ".join(f"{x:+.0%}" for x in o), "| starts", [D[i] for i in f] if a == 0 else "")

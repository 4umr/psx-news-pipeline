"""The weekly stay-away list exactly as sent: KSE-100, last profit down 30%+, below own 200-day (option nodiv: and no steady dividend), 10 most traded. python research/public_calls/avoid.py"""
from base import *
A = mem & (eg < -.3) & (P < MA200); A = A & ~cons if "nodiv" in sys.argv else A; tv = np.nan_to_num(f("adtv")); wk = np.arange(np.searchsorted(DA, "2012-01-01"), nD - 1, 5)
L10 = np.zeros_like(A)
for i in wk: js = np.where(A[i])[0]; L10[i, js[np.argsort(-tv[i, js])][:10]] = True
print("names on the list, average", L10[wk].sum(1).mean().round(1))
for h in (20, 60):
    fr = np.vstack([T[1 + h:] / T[1:-h] - 1, np.full((h + 1, nS), np.nan)])
    for lab, a, z in (("2012-26", "2012", "2027"), ("last 10 years", P10, "2027"), ("2016-21", P10, P5), ("2021-26", P5, "2027")):
        r = []
        for i in wk:
            if a <= D[i] < z and L10[i].sum() >= 3 and i + h + 1 < nD: x = np.where(mem[i], fr[i], np.nan); v = fr[i][L10[i]]; r.append((D[i][:7], np.nanmean(v), np.nanmean(x), np.nanmean(v < np.nanmedian(x)), np.nanmean(v < 0)))
        q = pd.DataFrame(r, columns="m v b be fell".split()); m = (q.v - q.b).groupby(q.m).mean().iloc[::max(1, h // 21)]; print(f"next {h} sessions {lab:14s}: list {q.v.mean():+5.1%} average KSE-100 stock {q.b.mean():+5.1%} gap {(q.v-q.b).mean():+5.1%} (t {m.mean()/m.std()*len(m)**.5:+.1f}); behind the middle stock {q.be.mean():.0%}; fell {q.fell.mean():.0%}; list lagged in {np.mean(q.v<q.b):.0%} of weeks")

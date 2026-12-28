"""How the KSE-100 (total return) and 3-month T-bills moved together since 2006: rate cycles, calendar years, growth of the same money.
Run: python3 -W ignore research/market_compass/together.py <pkrv.pkl>. Needs data/kse_ohlc.pkl."""
import sys
import numpy as np
import pandas as pd
k = pd.read_pickle('data/kse_ohlc.pkl'); c = (k['c'] if 'c' in getattr(k, 'columns', []) else k.iloc[:, -1]).astype(float)
c.index = pd.to_datetime(c.index); c = c.sort_index(); c = c[c.index != '2024-01-07']
y = pd.read_pickle(sys.argv[1]); y = y if isinstance(y, pd.DataFrame) else pd.DataFrame(y)
if 'date' in y.columns: y = y.set_index('date')
y.index = pd.to_datetime(y.index); y = y.sort_index()
print(y.columns.tolist(), y.index[0], y.index[-1], len(y))
y3 = y['3m'].dropna().astype(float)
y3 = y3[~y3.index.duplicated()]; D = c.index[(c.index >= y3.index[0])]; c = c[D]; r = y3.reindex(D.union(y3.index)).ffill().reindex(D)
days = pd.Series(D, D).diff().dt.days.fillna(0); bill = (1 + r.shift(1).fillna(r.iloc[0]) / 100 * days / 365).cumprod()
print('from', D[0].date(), 'to', D[-1].date(), 'KSE x', round(c.iloc[-1] / c.iloc[0], 2), 'T-bills x', round(bill.iloc[-1], 2))
yrs = (D[-1] - D[0]).days / 365.25; print('a year', [f'{x ** (1 / yrs) - 1:.1%}' for x in (c.iloc[-1] / c.iloc[0], bill.iloc[-1])])
# rate cycles: turning points of the yield, a turn = 2 points or more
def turns(s, step):
    piv, lo, hi, d = [], (s.index[0], s.iloc[0]), (s.index[0], s.iloc[0]), 0
    for t, v in s.items():
        if v > hi[1]: hi = (t, v)
        if v < lo[1]: lo = (t, v)
        if d >= 0 and hi[1] - v >= step: piv.append(hi); d = -1; lo = (t, v); hi = (t, v)
        elif d <= 0 and v - lo[1] >= step: piv.append(lo); d = 1; hi = (t, v); lo = (t, v)
    return piv
P = [(r.index[0], r.iloc[0])] + [p for p in turns(r, 2.0) if p[0] != r.index[0]] + [(r.index[-1], r.iloc[-1])]
print('\nrate cycles')
for (a, u), (b, v) in zip(P, P[1:]):
    n = (b - a).days / 365.25; kk, tt = c[b] / c[a] - 1, bill[b] / bill[a] - 1; w = c[a:b]
    print(a.date(), b.date(), f'{n:.1f}y yield {u:.1f} -> {v:.1f} | KSE {kk:+.0%} ({(1 + kk) ** (1 / n) - 1:+.0%} a yr) | T-bills {tt:+.0%} ({(1 + tt) ** (1 / n) - 1:+.0%} a yr) | worst KSE fall {(w / w.cummax() - 1).min():.0%}')
print('\nyears')
E = c.groupby(c.index.year).last(); B = bill.groupby(bill.index.year).last(); R = r.groupby(r.index.year).last(); w = 0; rows = []
for yy in E.index[1:]:
    kk, tt = E[yy] / E[yy - 1] - 1, B[yy] / B[yy - 1] - 1; rows.append((yy, kk, tt, R[yy - 1], R[yy])); print(yy, f'KSE {kk:+.1%} T-bills {tt:+.1%} yield {R[yy - 1]:.1f} -> {R[yy]:.1f}', 'KSE' if kk > tt else 'T-BILLS')
Y = pd.DataFrame(rows, columns=['y', 'k', 't', 'a', 'b']); dn, up = Y[Y.b < Y.a - .5], Y[Y.b > Y.a + .5]; fl = Y.drop(dn.index).drop(up.index)
for n, g in (('yield fell', dn), ('yield rose', up), ('flat', fl)): print(n, len(g), 'KSE won', int((g.k > g.t).sum()), 'mean KSE', f'{g.k.mean():.1%}', 'middle', f'{g.k.median():.1%}', g.y.tolist())
m = pd.DataFrame({'k': c, 'r': r}).resample('ME').last(); q = pd.DataFrame({'k': m.k.pct_change(6), 'r': m.r.diff(6), 'next': m.k.shift(-6) / m.k - 1}).dropna(subset=['k', 'r'])
print('\nsame six months: correlation', round(q.k.corr(q.r), 2), '| yield change then next six months of KSE', round(q.next.corr(q.r), 2))
for a, b in ((2006, 2015), (2016, 2026)):
    z = q[(q.index.year >= a) & (q.index.year <= b)]; print(a, b, round(z.k.corr(z.r), 2), round(z.next.corr(z.r), 2))
pd.DataFrame({'c': c, 'y': r, 'bill': bill}).to_pickle('data/together.pkl')

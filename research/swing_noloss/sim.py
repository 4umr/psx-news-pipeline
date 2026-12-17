"""Owner's question (17 Dec 2026): many small swing trades with all the money, never sell at a loss
unless the trend / fundamentals break. What does a year look like? KSE-100 proxy members, 2012-2026.
Entry: member, liquid, fell >= DIP over 5 sessions, (optionally) consistent dividend payer; next open.
Exit: total-return gain >= target (sell at that close), or a 'break' rule, else hold. 10 slots, 0.25% a side,
idle cash earns nothing. Benchmark: cap-weighted members (total return)."""
import sys
sys.path.insert(0, 'research/dividend_swing')
import numpy as np, pandas as pd
import kse

h = kse.load()['h']
h = h[h.date >= '2011-06-01'].copy()
h['r5'] = h.groupby('sym').tri.pct_change(5)
h['m200'] = h.groupby('sym').adj_c.transform(lambda s: s.rolling(200, min_periods=150).mean())
dates = sorted(h.date.unique())
month_end = set(pd.Series(dates).groupby(pd.Series(dates).str[:7]).max())
by = {d: g.set_index('sym') for d, g in h.groupby('date')}
bench = h.groupby('date').uni_cw.first().fillna(0)
COST = 0.0025


def run(target, dip=0.05, div=True, brk='none', slots=10):
    cash, pos, nav_hist, trades = 1.0, {}, [], []
    pend = []
    for i, d in enumerate(dates):
        day = by[d]
        # fill pending buys at the open (price proxy: tri scaled by open/close)
        for s in pend:
            if s in pos or s not in day.index or len(pos) >= slots:
                continue
            r = day.loc[s]
            px = r.tri * (r.o / r.c if r.c else 1)
            nav = cash + sum(p['u'] * day.loc[k].tri for k, p in pos.items() if k in day.index)
            amt = min(cash, nav / slots)
            if amt < nav / slots * 0.5:
                continue
            cash -= amt
            pos[s] = {'u': amt * (1 - COST) / px, 'px': px, 'd': d}
        pend = []
        # exits at the close
        for s in list(pos):
            if s not in day.index:
                continue
            r, p = day.loc[s], pos[s]
            g = r.tri / p['px'] - 1
            sell = g >= target
            if not sell and brk == 'trend' and d in month_end and g < 0 and r.adj_c < (r.m200 or 0):
                sell = True
            if not sell and brk == 'out' and not r.member and g < 0:
                sell = True
            if sell:
                cash += p['u'] * r.tri * (1 - COST)
                trades.append((p['d'], d, g, i - dates.index(p['d'])))
                del pos[s]
        nav = cash + sum(p['u'] * day.loc[k].tri for k, p in pos.items() if k in day.index)
        nav_hist.append((d, nav, len(pos)))
        # signals for tomorrow
        if len(pos) < slots:
            c = day[(day.member) & (day.liq) & (day.r5 <= -dip)]
            if div:
                c = c[c.cons == True]
            pend = list(c.sort_values('r5').index[: slots - len(pos)])
    nv = pd.DataFrame(nav_hist, columns=['d', 'nav', 'n']).set_index('d')
    return nv, pd.DataFrame(trades, columns=['in', 'out', 'g', 'days'])


def yearly(nv):
    s = nv.nav
    return s.groupby(s.index.str[:4]).last() / s.groupby(s.index.str[:4]).last().shift(1) - 1


b = (1 + bench).cumprod()
by_y = b.groupby(b.index.str[:4]).last()
by_y = by_y / by_y.shift(1) - 1
rows = []
for div in (True, False):
    for target in (0.05, 0.10, 0.15):
        for brk in ('none', 'trend'):
            nv, tr = run(target, div=div, brk=brk)
            y = yearly(nv).loc['2012':'2026']
            stuck = nv.n.mean()
            open_end = nv.n.iloc[-1]
            dd = (nv.nav / nv.nav.cummax() - 1).min()
            closed_loss = (tr.g < 0).mean() if len(tr) else 0
            rows.append(dict(div=div, target=target, brk=brk, cagr=(nv.nav.iloc[-1] / nv.nav.loc['2012-01-02':].iloc[0]) ** (1 / 14.95) - 1,
                             med_year=y.median(), worst_year=y.min(), best_year=y.max(),
                             beat=(y > by_y.loc[y.index]).mean(), trades_yr=len(tr) / 15, win=1 - closed_loss,
                             avg_days=tr.days.median(), dd=dd, avg_slots=stuck))
            if div and target == 0.10 and brk == 'none':
                print('per year (div payers, +10% target, no stop):')
                print(pd.DataFrame({'system': y, 'kse100_tr': by_y.loc[y.index]}).round(3).to_string())
r = pd.DataFrame(rows)
print('\nKSE-100 proxy (total return) CAGR 2012-2026:', round(b.iloc[-1] / b.loc['2012-01-02':].iloc[0] ** 1, 2))
print('KSE-100 proxy median year', round(by_y.loc['2012':'2026'].median(), 3), 'worst', round(by_y.loc['2012':'2026'].min(), 3))
pd.set_option('display.width', 220)
print(r.round(3).to_string(index=False))

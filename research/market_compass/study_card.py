"""Four-page study card: 3-month T-bills and the KSE-100 since 2006. Every figure is worked out here from data/together.pkl
(together.py) except the rule and swing-call results, which come from phase_check.out / phase_uses.out. Writes out/study/."""
import io, math, os, sys
import numpy as np, pandas as pd, yaml
from PIL import Image
sys.path.insert(0, '.')
from pipeline.notecard import (BAR, DOWN, GREEN, INK, L, LINE, MUTED, R, S, UP, YELLOW, Note, width)
cfg = yaml.safe_load(open('config.yaml')); O = 'out/study/'; os.makedirs(O, exist_ok=True)
T = pd.read_pickle('data/together.pkl'); c, y, b = T.c, T.y, T.bill; BLUE = '#8a5a00'; SH = '#f3efe2'
LEG = ['2006-01-03', '2008-11-10', '2009-03-02', '2011-01-27', '2016-07-28', '2019-09-03', '2020-07-15', '2023-09-14', '2026-01-23', '2026-12-28']
LEG = [pd.Timestamp(x) for x in LEG]; p = lambda v, d=0: f'{v * 100:+.{d}f}%'
legs = [(a, z, y[a], y[z], c[z] / c[a] - 1, b[z] / b[a] - 1) for a, z in zip(LEG, LEG[1:])]
rise, fall = [g for g in legs if g[3] > g[2]], [g for g in legs if g[3] < g[2]]
rw, fw = sum(g[5] > g[4] for g in rise), sum(g[4] > g[5] for g in fall); print('rising: T-bills won', rw, len(rise), '| falling: shares won', fw, len(fall)); assert (rw, len(rise), fw, len(fall)) == (4, 5, 3, 4)
E, B = c.groupby(c.index.year).last(), b.groupby(b.index.year).last(); Y = [(k, E[k] / E[k - 1] - 1, B[k] / B[k - 1] - 1) for k in E.index[1:]]
kw = sum(k > t for _, k, t in Y); print('years', len(Y), 'shares won', kw); assert (len(Y), kw) == (20, 10)
K, M = c.iloc[-1] / c.iloc[0], b.iloc[-1] / b.iloc[0]; n = (c.index[-1] - c.index[0]).days / 365.25; print(K, M, K ** (1 / n) - 1, M ** (1 / n) - 1)
# six-month cases, exactly as phase_check.py
# the 200-day average needs closes from before 2006
KK = pd.read_pickle('data/kse_ohlc.pkl').c.astype(float); KK.index = pd.to_datetime(KK.index); KK = KK[KK.index != '2024-01-07']
yy = y.reindex(KK.index); un, d = KK < KK.rolling(200).mean(), (yy - yy.shift(124)).round(6); six = KK.shift(-124) / KK - 1; bb = b.reindex(KK.index); tsix = bb.shift(-124) / bb - 1
def cases(m):
    i, o = -10 ** 9, []
    for j, v in enumerate(m.to_numpy()):
        if v and j - i >= 124: o.append(j); i = j
    return o
F = [(KK.index[j], six.iloc[j]) for j in cases(d <= -.5) if six.iloc[j] == six.iloc[j]]; H = [(KK.index[j], six.iloc[j], tsix.iloc[j]) for j in cases((d >= .5) & un) if six.iloc[j] == six.iloc[j]]
up, won = sum(x > 0 for _, x in F), sum(k > t for _, k, t in H); hi = sum(k > 0 for _, k, _ in H); print('falling', len(F), 'up', up, '| weak', len(H), 'beat T-bills', won); assert (len(F), up, len(H), won) == (19, 19, 12, 4)

class N(Note):
    def lines(self, h, series, log, fmt, ticks, x1=R - 86):
        """series: [(values, colour, width, name)] on the dates of c; bands where T-bill yields were rising."""
        y0, y1 = self.y + 14, self.y + h - 34; a, z = c.index[0], c.index[-1]; X = lambda t: L + (t - a) / (z - a) * (x1 - L)
        f = (math.log10 if log else float); lo, hi = f(ticks[0]), f(ticks[-1]); Yv = lambda v: y1 - (f(v) - lo) / (hi - lo) * (y1 - y0)
        for g in rise: self.rect(X(g[0]), y0, X(g[1]) - X(g[0]), y1 - y0, SH)
        for v in ticks: self.line(L, Yv(v), x1, Yv(v)); self.t(R, Yv(v), fmt(v), 21, 400, MUTED, 'rm')
        for s, col, w in series:
            s = s.iloc[::4]; self.d.line([(X(t) * S, Yv(v) * S) for t, v in s.items()], fill=col, width=round(w * S), joint='curve')
        for yr in range(2008, 2027, 3): self.t(X(pd.Timestamp(yr, 1, 1)), y1 + 18, str(yr), 21, 400, MUTED, 'mm')
        self.y += h + 8; return self
    def key(self, items):
        x = L
        for col, s, box in items:
            self.rect(x, self.y + (3 if box else 10), 30, 20 if box else 5, col); self.t(x + 40, self.y + 13, s, 22); x += 40 + width(s, 22) + 34
        self.y += 40; return self
    def big(self, items):
        w = (R - L) / len(items)
        for i, (lab, v, col) in enumerate(items):
            x = L + i * w + (18 if i else 0)
            if i: self.line(L + i * w, self.y, L + i * w, self.y + 88)
            self.t(x, self.y + 14, lab, 23, 400, MUTED); self.t(x, self.y + 62, v, 46, 800, col)
        self.y += 112; return self
    def strip(self, rows, lo=-40, hi=50):
        """One dot per case on a percentage line."""
        X = lambda v: L + 250 + (v - lo) / (hi - lo) * (R - L - 270); top = self.y + 6; hh = 104
        for v in range(-40, 51, 20): self.line(X(v), top, X(v), top + hh * len(rows), INK if v == 0 else LINE, 2 if v == 0 else 1); self.t(X(v), top + hh * len(rows) + 18, f'{v:+d}%' if v else '0%', 21, 400, MUTED, 'mm')
        for i, (a, sub, vals) in enumerate(rows):
            cy = top + hh * i + hh / 2; self.t(L, cy - 14, a, 24, 700); self.t(L, cy + 16, sub, 21, 400, MUTED); put = []
            for v in sorted(vals):
                k = 0
                while any(abs(X(v * 100) - px) < 17 and k == pk for px, pk in put): k += 1
                put.append((X(v * 100), k)); oy = [0, -18, 18, -36, 36][k]
                self.d.ellipse([(X(v * 100) - 8.5) * S, (cy + oy - 8.5) * S, (X(v * 100) + 8.5) * S, (cy + oy + 8.5) * S], fill=UP if v > 0 else DOWN)
        self.y = top + hh * len(rows) + 48; return self
D = 'Study, 28 December 2026'; out = []; mon = lambda t: f'{t:%b %Y}'
# 1
q = N(cfg, 'T-bills and the KSE-100', D); q.h1('Shares made more in the end, but T-bills won half of the years')
q.para('We put the same money into the KSE-100 (dividends included) and into 3-month T-bills in January 2006 and followed both to today.', 27)
q.big([('Rs 1 lakh in the KSE-100', f'Rs {K:.1f} lakh', GREEN), ('Rs 1 lakh in T-bills', f'Rs {M:.1f} lakh', BLUE)])
q.big([('KSE-100, a year', f'{K ** (1 / n) - 1:.1%}', GREEN), ('T-bills, a year', f'{M ** (1 / n) - 1:.1%}', BLUE), ('Worst KSE-100 fall', f'{(c / c.cummax() - 1).min():.0%}', DOWN)])
q.exhibit('What Rs 1 lakh became', 'Rs lakh, equal steps = equal % growth'); q.y += 8; q.key([(GREEN, 'KSE-100', 0), (BLUE, 'T-bills', 0), (SH, 'T-bill yields rising', 1)])
q.lines(400, [(b / b.iloc[0], BLUE, 3.4), (c / c.iloc[0], GREEN, 3.4)], True, lambda v: f'{v:g}', [.4, 1, 2, 5, 10, 20])
q.exhibit('3-month T-bill yield', '%'); q.lines(290, [(y, BLUE, 3.4)], False, lambda v: f'{v:g}%', [5, 10, 15, 20, 25])
q.para('Shaded periods: yields were rising. Inside them the green line mostly goes sideways or falls; the recovery of 2009 to 2011 is the big exception.', 26)
q.source('PSX (KSE-100 closes), Karachi Stocks (PKRV yields). T-bills rolled over at the 3-month yield. Before tax and costs.'); out.append(q.png('1 of 4'))
# 2
q = N(cfg, 'T-bills and the KSE-100', D); q.h1('When yields rose, T-bills usually won. When they fell, shares did')
q.para('We split 21 years into the stretches when T-bill yields moved at least 2 points one way.', 27)
def tab(g): return [(f'{mon(a)} to {mon(z)}', f'{u:.1f}% to {v:.1f}%', (p(k), k), p(t), 'Shares' if k > t else 'T-bills') for a, z, u, v, k, t in g]
al = [36, 23, 14, 13, 14]
q.exhibit(f'Yields rising: T-bills won {rw} of {len(rise)}'); q.table(['Period', 'T-bill yield', 'KSE-100', 'T-bills', 'Winner'], tab(rise), al, 'lrrrr')
q.exhibit(f'Yields falling: shares won {fw} of {len(fall)}'); q.table(['Period', 'T-bill yield', 'KSE-100', 'T-bills', 'Winner'], tab(fall), al, 'lrrrr')
q.para('The exception matters: in the crisis of late 2008 yields began to fall while shares were still crashing.', 26)
q.exhibit(f'Year by year: {kw} years to shares, {len(Y) - kw} to T-bills', '2026 to 28 December')
half = lambda g: lambda x, w: q.table(['Year', 'KSE-100', 'T-bills', 'Winner'], [(str(k), (p(a), a), p(t), 'Shares' if a > t else 'T-bills') for k, a, t in g], [20, 28, 25, 27], 'lrrr', x=x, w=w, pad=6)
q.pair(half(Y[:10]), half(Y[10:]))
q.source('PSX, Karachi Stocks, our calculation. Total change in each period, KSE-100 with dividends. The turning points are only known afterwards.'); out.append(q.png('2 of 4'))
# 3
q = N(cfg, 'T-bills and the KSE-100', D); q.h1('Could you have known in time? We tested it six months ahead')
q.para('Turning points are easy to see afterwards. So we used only what was known on the day: is the 3-month T-bill yield half a point away from its level six months earlier, and is the KSE-100 above or under its 200-day average?', 27)
q.exhibit('KSE-100 six months later, one dot for each separate case', 'since 2006')
q.strip([('Yields falling', f'{up} of {len(F)} ended higher', [x for _, x in F]), ('Weak phase', f'{hi} of {len(H)} ended higher', [k for _, k, _ in H])])
q.para(f'The weak phase is less clear-cut than the strong one: {hi} of its {len(H)} cases still ended higher, but only {won} beat T-bills. Counted by day it was higher 31% of the time, because nearly all of those days fall in three long slumps.', 26)
q.exhibit('All four phases, next six months', 'middle result, since 2008')
q.table(['Phase', 'KSE-100', 'Was higher', 'T-bills', 'Gold in Rs'], [('T-bill yields falling', ('+21%', 1), '89% of days', '+5%', '+9%'), ('Steady yields, up-trend', ('+7%', 1), '65% of days', '+5%', '+6%'), ('Mixed signals', ('+7%', 1), '68% of days', '+6%', '+10%'), ('Down-trend, yields rising', ('-4%', -1), '31% of days', '+7%', '+17%')], [36, 15, 20, 14, 15], 'lrrrr', tint=3)
q.exhibit('Holding T-bills only in the weak phase, checked once a month'); q.table(['Since July 2006', 'A year', 'Worst fall', 'Switches'], [('KSE-100 all the time', '14.7%', ('-69%', -1), '0'), ('T-bills all the time', '11.6%', 'none', '0'), ('T-bills only in the weak phase', '21.8%', ('-41%', -1), '12')], [46, 18, 18, 18], 'lrrr', tint=2)
q.para('Much of that gain comes from missing the 2008 crash. It was ahead of the KSE-100 in all three parts of the period (2006-12, 2013-19, 2020-26), but by less later: 15.7% against 13.4%, then 26.3% against 22.3%.', 26)
q.source('PSX, Karachi Stocks, our tests. 0.5% cost for each switch, before tax. A new case is counted at most every six months.'); out.append(q.png('3 of 4'))
# 4
lo = y.iloc[-1] ; q = N(cfg, 'T-bills and the KSE-100', D); q.h1('What we concluded')
q.points('Five conclusions', ['1. Interest rates told us more than the index did. Shares did best after T-bill yields had already dropped by half a point.',
 f'2. Falling yields were a strong sign: the KSE-100 was higher six months later in all {len(F)} cases.', f'3. A down-trend with rising yields was the weak phase, though less certain: shares beat T-bills in {won} of {len(H)} cases.',
 f'4. T-bills are a real competitor, not idle cash: they won {len(Y) - kw} of {len(Y)} years.', f'5. Time favours shares: over ten years the KSE-100 beat T-bills in 83% of starts. Rs 1 lakh became {K:.0f} lakh against {M:.0f}.'], 27)
q.exhibit('What the evidence supports in each phase'); q.table(['Phase', 'What history supports'], [('Yields falling', 'Being invested. Waiting on the side cost the most here'), ('Steady, up-trend', 'Staying invested, with normal expectations'), ('Mixed signals', 'Keeping to the plan, no big moves either way'), ('Down-trend, yields up', 'Buying slowly in parts, and letting T-bills earn meanwhile')], [30, 70], 'll', two_line=1, fs=25)
q.exhibit('Where we are now'); q.table(['', ''], [('Phase', ('Down-trend, yields rising: the weak one', -1)), ('KSE-100', '166,739, under its 200-day average of 170,544'), ('3-month T-bill', '12.3%, against 11.6% six months ago'), ('What would change it', 'A close above the average, or yields coming down')], [32, 68], 'll', fs=25)
q.points('What this study cannot tell you', [f'There were only {len(F)} and {len(H)} separate cases, so these are odds, not a forecast. Counted in other ways, falling yields were followed by a higher index in 87% to 100% of cases. The weak ones come mainly from three slumps: 2008-09, 2018-19 and 2021-23.', 'The two signs were chosen after looking at several rules. Other settings and both halves of the period gave the same picture.', 'It says nothing about single shares, and tax and costs would lower every figure.'], 25)
q.source('PSX, Karachi Stocks, our tests on daily data, January 2006 to December 2026.'); out.append(q.png('4 of 4', True))
im = [Image.open(io.BytesIO(x)).convert('RGB') for x in out]
for i, x in enumerate(im): x.save(f'{O}tbills-vs-kse100-{i + 1}.png'); print(x.size)
im[0].save(O + 'T-bills-vs-KSE-100-study.pdf', save_all=True, append_images=im[1:], resolution=130, quality=95)

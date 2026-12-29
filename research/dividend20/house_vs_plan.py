"""Rs 1.5 crore: the dividend mix, a plot, a house rented out, a house lived in. Estimates under one set of assumptions; every tax and dealing cost off.
House model as in alternatives.py (rent 5.7% of price, Global Property Guide Lahore Q1 2026; rent grows with the price; spare cash in T-bills at 10.9% after tax).
Mix = 65% shares (9.9% dividends after tax), 25% T-bills (10.9%), 10% gold; 15% tax on gains at the end; income reinvested in the same mix."""
C = 150.0   # lakh
def house(y, g, kind, gross=.057, buy=.045, sell=.02, dep=0., tb=.109):
    v = v0 = C / (1 + buy); cash = 0.; first = None
    for _ in range(y):
        r = v * gross
        inc = {'let': r * .95 * .92 - v * .01, 'live': r - v * .01, 'home': -v * .01, 'plot': -v * .003}[kind]
        first = inc if first is None else first
        cash = cash * (1 + tb) + inc; v *= 1 + g - (dep if kind != 'plot' else 0)
    return v * (1 - sell) - max(0, v * (1 - sell) - C) * .15 + cash, first
def mix(y, g, dg, gold, rent=0., rg=0., d=.099):
    s, t, a, basis, ab = C * .65, C * .25, C * .10, C * .65, C * .10; first = None; div = d
    for k in range(y):
        inc = s * div + t * .109; first = inc if first is None else first
        s *= 1 + g; a *= 1 + gold; div *= (1 + dg) / (1 + g)
        net = inc - rent * (1 + rg) ** k          # rent is paid out of the income; a shortfall sells some of everything
        w = s + a + t; s += net * s / w; basis += net * s / w; a += net * a / w; ab += net * a / w; t += net * t / w
    return s + t + a - .15 * max(0, s - basis), first
if __name__ == '__main__':
    f = lambda x, y: f'{x:.0f} ({(max(x,1)/C)**(1/y)-1:.1%})'; r0 = C / 1.045 * .057
    M = (('good', .065, .065, .06), ('flat prices', 0, .06, .06), ('slump', -.05, 0, 0.))
    for y in (5, 10):
        print(f'\n{y} years, Rs 150 lakh, sold at the end, all tax and costs off | property growth 3 / 8 / 12%')
        for k in ('plot', 'let', 'live'): print(f'  {k:5s}', [f(house(y, g, k)[0], y) for g in (.03, .08, .12)], 'first-year income', round(house(y, .08, k)[1], 2))
        for nm, g, dg, go in M: print(f'  mix {nm:12s}', f(mix(y, g, dg, go)[0], y), 'first-year income', round(mix(y, g, dg, go)[1], 2))
        print('  T-bills', f(C * 1.109 ** y, y), 'inflation 8%', f(C * 1.08 ** y, y))
        print('  YOU NEED A HOME (rent on the same house rises with property): own and live', [f(house(y, g, 'home')[0], y) for g in (.03, .08, .12)])
        for nm, g, dg, go in M: print(f'    mix {nm:12s} and pay rent', [f(mix(y, g, dg, go, r0, pg)[0], y) for pg in (.03, .08, .12)])
        for k in ('let', 'live'):
            lo, hi = 0., .4
            for _ in range(40):
                m = (lo + hi) / 2; lo, hi = (m, hi) if house(y, m, k)[0] < mix(y, *M[0][1:])[0] else (lo, m)
            print(f'  {k}: equals the mix at property growth of {lo:.1%}')
    print('rent at start, lakh a month', round(r0 / 12, 3))
    for g in (.045, .07): print('rent yield', g, 'let / live at 3, 8, 12%', [round(house(5, x, k, gross=g)[0]) for k in ('let', 'live') for x in (.03, .08, .12)])

"""The live value swing calls as REAL MONEY: Rs 200,000 from 15 Dec 2023 to 15 Dec 2026. Same rule and exits as swingcall.py.
Whole shares, 0.5% a side, 15% tax withheld on dividends, 15% capital gains tax on each year's net gain, idle cash in
T-bills (15% tax on the interest). Every other 3-year start since 2012 is run too. Run: python research/swing_finder/real_money.py"""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import *
SIG = SET["D4 value + above own 200-day"]; DV = np.nan_to_num(f("div")); DA = np.array(D); PX = P
def money(a, z, cap=200_000, slots=8, side=.005, wht=.15, cgt=.15, whole=True, idle=True, tgt=.15, stop=.15, hold=120, late=0, monthly=0):
    i0, i1 = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right"); cash, pos, log, nav, out = float(cap), {}, [], [], []
    gain, tax = {}, dict(cost=0., div=0., cgt=0., tb=0.); divs = tb = 0.; yr = D[i0][:4]; paid = cap
    for i in range(i0, i1):
        if D[i][:4] != yr:
            g = gain.get(yr, 0); t = max(g, 0) * cgt; cash -= t; tax["cgt"] += t; yr = D[i][:4]
        if monthly and i > i0 and D[i][:7] != D[i - 1][:7]: cash += monthly; paid += monthly
        for j in list(out):
            if O[i, j] > 0:
                p = pos.pop(j); out.remove(j); v = p["u"] * O[i, j] * F[i, j]; cash += v * (1 - side); tax["cost"] += v * side
                g = v * (1 - side) - p["paid"]; gain[yr] = gain.get(yr, 0) + g; log.append(dict(sym=S[j], buy=p["d"], sell=D[i], sh=round(p["raw"]), bp=p["bp"], sp=O[i, j], paid=p["paid"], pl=g + p["div"], r=(g + p["div"]) / p["paid"], k=i - p["i"], why=p["why"]))
        eq = cash + sum(p["u"] * PX[i - 1, j] for j, p in pos.items()); new = set()
        if i - 1 - late >= i0 - 1 and len(pos) < slots:
            js = [j for j in np.where(SIG[i - 1 - late])[0] if j not in pos and O[i, j] > 0 and C[i, j] > 0 and not (H[i, j] == L[i, j] and PX[i, j] > PX[i - 1, j] * 1.04)]
            for j in sorted(js, key=lambda j: -sco[i - 1 - late, j])[:slots - len(pos)]:
                v = min(eq / slots, cash)
                if v < eq / slots * .5: break
                raw = v / (1 + side) / O[i, j]; raw = np.floor(raw) if whole else raw
                if raw <= 0: continue
                c = raw * O[i, j] * (1 + side); cash -= c; tax["cost"] += raw * O[i, j] * side
                pos[j] = dict(u=raw / F[i, j], raw=raw, i=i, d=D[i], bp=O[i, j], e=O[i, j] * F[i, j], paid=c, div=0.); new.add(j)
        if idle: x = cash * rf_d[i]; cash += x * (1 - wht); tb += x * (1 - wht); tax["tb"] += x * wht
        for j, p in pos.items():
            if j not in new and DV[i, j] > 0: x = p["u"] * DV[i, j]; cash += x * (1 - wht); p["div"] += x * (1 - wht); divs += x * (1 - wht); tax["div"] += x * wht
            r = PX[i, j] / p["e"] - 1
            if j not in out:
                w = "target" if r >= tgt else "stop" if r <= -stop else "time" if i - p["i"] + 1 >= hold else None
                if w: p["why"] = w; out.append(j)
        nav.append(cash + sum(p["u"] * PX[i, j] for j, p in pos.items()))
    t = max(gain.get(yr, 0), 0) * cgt; tax["cgt"] += t; nav[-1] -= t
    op = [dict(sym=S[j], buy=p["d"], sh=round(p["raw"]), bp=p["bp"], now=C[i1 - 1, j], paid=p["paid"], pl=p["u"] * PX[i1 - 1, j] + p["div"] - p["paid"], r=(p["u"] * PX[i1 - 1, j] + p["div"]) / p["paid"] - 1) for j, p in pos.items()]
    return pd.Series(nav, index=D[i0:i1]), pd.DataFrame(log), pd.DataFrame(op), tax, divs, tb, paid
def line(lab, r, cap=200_000):
    n, l = r[0], r[1]; print(f"{lab:46s} Rs {n.iloc[-1]:>9,.0f}  {(n.iloc[-1]/cap)**(248/len(n))-1:+6.1%}/yr  worst fall {(n/n.cummax()-1).min():4.0%}  lowest {n.min():>8,.0f}  closed {len(l):3d}  won {(l.pl>0).mean():4.0%}  avg {l.r.mean():+5.1%}")
if __name__ == "__main__":
    a, z = "2023-12-15", "2026-12-15"; i0, i1 = np.searchsorted(DA, a), np.searchsorted(DA, z, side="right")
    nv, tr = sim(SIG, (120, .15, .15, 0, 0), a, z); chk = money(a, z, wht=0, cgt=0, whole=False); print(f"check: engine.py x{nv.iloc[-1]:.3f}, this file without tax and with part shares x{chk[0].iloc[-1]/2e5:.3f}\n")
    b = money(a, z); nav, l, op, tax, divs, tb, _ = b; line("REAL MONEY (8 slots, all costs and taxes)", b)
    print("taxes and costs", {k: round(v) for k, v in tax.items()}, "| dividends net", round(divs), "| T-bill interest net", round(tb))
    print("lowest value on", nav.idxmin(), "| worst fall from", nav[:(nav / nav.cummax()).idxmin()].idxmax(), "to", (nav / nav.cummax()).idxmin(), "| losing calls in a row at most", max((len(list(g)) for v, g in __import__("itertools").groupby(l.pl <= 0) if v), default=0))
    k = lev.values[i0:i1]; q = pd.Series(k / k[0]); print(f"KSE-100 with dividends, no cost or tax: Rs {2e5*q.iloc[-1]:,.0f}, after 15% tax on the gain Rs {2e5+.85*2e5*(q.iloc[-1]-1):,.0f}, worst fall {(q/q.cummax()-1).min():.0%}; T-bills after tax Rs {2e5*np.prod(1+rf_d[i0:i1]*.85):,.0f}")
    y4 = nav.index.str[:4]; prev = 2e5; kp = 0
    for y_ in sorted(set(y4)):
        w = np.where(y4 == y_)[0]; g = l[l.sell.str[:4] == y_]; print(f"   {y_}: end Rs {nav.iloc[w[-1]]:>9,.0f} {nav.iloc[w[-1]]/prev-1:+6.1%} | KSE-100+div {k[w[-1]]/k[kp]-1:+6.1%} | closed {len(g):2d} won {(g.pl>0).sum():2d} profit Rs {g.pl.sum():+9,.0f}"); prev = nav.iloc[w[-1]]; kp = w[-1]
    print("\nclosed calls"); print(l.round(3).to_string(index=False)); print("\nstill open"); print(op.round(3).to_string(index=False)); print("\nby exit"); print(l.groupby("why").agg(n=("r", "size"), won=("r", lambda x: (x > 0).mean()), avg=("r", "mean"), rs=("pl", "sum"), days=("k", "median")).round(3).to_string())
    ls = l[l.pl <= 0]; print("losers avg", round(ls.pl.mean()), "winners avg", round(l[l.pl > 0].pl.mean()), "best", round(l.pl.max()), "worst", round(l.pl.min())); s = l.pl.sort_values(ascending=False); print("profit from the best 5 calls", f"{s.head(5).sum()/s.sum():.0%}")
    print("\nchanges"); line("5 slots", money(a, z, slots=5)); line("4 slots", money(a, z, slots=4)); line("costs 1% a side", money(a, z, side=.01)); line("bought a day late", money(a, z, late=1)); line("idle cash earns nothing", money(a, z, idle=False)); line("no stop", money(a, z, stop=9)); line("target 25%", money(a, z, tgt=.25))
    m = money(a, z, monthly=10_000); print(f"with Rs 10,000 added every month: put in {m[6]:,.0f}, ends {m[0].iloc[-1]:,.0f}")
    st_ = [d for d in sorted({min(x for x in D if x[:7] == mm) for mm in sorted({x[:7] for x in D})}) if "2012-01" <= d <= "2023-12-31"]; rows = []
    for d in st_:
        e = str(int(d[:4]) + 3) + d[4:]; e = min(e, z); n, ll, *_ = money(d, e); j0, j1 = np.searchsorted(DA, d), np.searchsorted(DA, e, side="right"); rows.append((d, n.iloc[-1], (n / n.cummax() - 1).min(), 2e5 * lev.values[j1 - 1] / lev.values[j0], 2e5 * np.prod(1 + rf_d[j0:j1] * .85), len(ll)))
    W = pd.DataFrame(rows, columns=["start", "end", "dd", "kse", "tb", "n"]); W.to_csv(Path(__file__).with_name("real_money_windows.csv"), index=False)
    print(f"\nRs 200,000 over every 3-year stretch, {len(W)} monthly starts {W.start.min()} to {W.start.max()}")
    for nm, g in (("all", W), ("start 2012-2018", W[W.start < "2019"]), ("start 2019-2023", W[W.start >= "2019"])): print(f"   {nm:16s} calls: worst {g.end.min():,.0f} 1 in 10 {g.end.quantile(.1):,.0f} middle {g.end.median():,.0f} best {g.end.max():,.0f} | KSE-100+div: worst {g.kse.min():,.0f} middle {g.kse.median():,.0f} best {g.kse.max():,.0f} | T-bills middle {g.tb.median():,.0f} | beat KSE {(g.end>g.kse).mean():.0%}, beat T-bills {(g.end>g.tb).mean():.0%}, lost money {(g.end<2e5).mean():.0%} (KSE {(g.kse<2e5).mean():.0%}) | worst fall {g.dd.min():.0%}")

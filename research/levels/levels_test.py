"""Do our chart levels (buy zone / fails-below / target 1) work, and which filters help? (11 Dec 2026)

Same formulas as pipeline/levels.py swing_levels + setup: s1 = highest 5/10/20/60/120-session low below price*0.995,
r1 = lowest such high above price*1.005; zone s1..min(s1*1.03, r1*0.99); fails = s2 if s2 >= s1*0.92 else s1*0.95.
Plans made every 5th session (2012-2026) for liquid stocks (20-day median value >= Rs 10m), adjusted prices.
Fill: first of the next 5 sessions whose low <= zone top, at min(open, zone top). Then up to 20 sessions:
LEVELS exit = target (high >= r1, at r1) or a close below fails (at that close), else day-20 close.
HOLD exit = day-20 close from the same fill. Edge = return - 0.6% cost - equal-weight liquid market over the same days.
Control: every plan day, buy next open and hold 20 sessions (no levels) -> is buying at support any better?
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices

COST = 0.006
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
df = prices.adjust(raw).sort_values(["sym", "date"])
dates = np.array(sorted(df.date.unique()))
di = {d: i for i, d in enumerate(dates)}
df["di"] = df.date.map(di)
df["val20"] = df.groupby("sym")["val"].transform(lambda s: s.rolling(20, min_periods=15).median())
df["r1d"] = df.groupby("sym")["ac"].pct_change()
liq = df[df.val20 >= 10e6]
mkt = liq.groupby("di")["r1d"].mean().reindex(range(len(dates))).fillna(0).clip(-0.1, 0.1)
M = np.cumprod(1 + mkt.values)
def mret(a, b):  # market from close of day a to close of day b
    return M[b] / M[a] - 1

rows = []
for sym, g in df.groupby("sym", sort=False):
    g = g.reset_index(drop=True)
    if len(g) < 200:
        continue
    o, h, l, c = (g[k].values.astype(float) for k in ("ao", "ah", "al", "ac"))
    v20 = g.val20.values; dd = g.di.values; yrs = g.date.dt.year.values
    tr = np.maximum(h - l, np.maximum(abs(h - np.roll(c, 1)), abs(l - np.roll(c, 1)))); tr[0] = h[0] - l[0]
    atr = pd.Series(tr).rolling(14).mean().values
    ma200 = pd.Series(c).rolling(200).mean().values
    lows = {n: pd.Series(l).rolling(n).min().values for n in (5, 10, 20, 60, 120)}
    highs = {n: pd.Series(h).rolling(n).max().values for n in (5, 10, 20, 60, 120)}
    n = len(g)
    for t in range(200, n - 26, 5):
        if yrs[t] < 2012 or not (v20[t] >= 10e6) or not atr[t] > 0:
            continue
        p = c[t]
        lw = sorted({round(lows[k][t], 4) for k in lows}, reverse=True)
        hg = sorted({round(highs[k][t], 4) for k in highs})
        sup = [x for x in lw if x < p * 0.995]; res = [x for x in hg if x > p * 1.005]
        # control: next open, hold 20
        e0 = o[t + 1]
        ctrl = c[t + 20] / e0 - 1 - COST - mret(dd[t], dd[t + 20]) if e0 > 0 else np.nan
        if not sup or not res:
            rows.append(dict(sym=sym, y=yrs[t], ctrl=ctrl, plan=0)); continue
        s1 = sup[0]; s2 = next((x for x in sup[1:] if x < s1 * 0.98), None); r1 = res[0]
        top = max(min(s1 * 1.03, r1 * 0.99), s1)
        fails = s2 if (s2 and s2 >= s1 * 0.92) else s1 * 0.95
        f = None
        for k in range(t + 1, t + 6):
            if l[k] <= top:
                f = k; e = min(o[k], top); break
        base = dict(sym=sym, y=yrs[t], ctrl=ctrl, plan=1, atrp=atr[t] / p, dT=(r1 - p) / atr[t], dR=(p - fails) / atr[t],
                    rr=(r1 - top) / max(top - fails, 1e-9), inz=int(s1 <= p <= top), up200=int(p > ma200[t]) if ma200[t] > 0 else -1,
                    gapT=(r1 / p - 1))
        if f is None:
            rows.append({**base, "fill": 0}); continue
        if e < fails:  # gapped through the fail line
            rows.append({**base, "fill": 0, "gapfail": 1}); continue
        ex, why = None, "time"
        for k in range(f, min(f + 20, n - 1) + 1):
            if k > f and o[k] >= r1:
                ex, why = o[k], "target"; break
            if h[k] >= r1 and k > f:
                ex, why = r1, "target"; break
            if c[k] < fails:
                ex, why = c[k], "fail"; break
        kx = k
        if ex is None:
            ex = c[kx]
        lev = ex / e - 1 - COST - mret(dd[f - 1], dd[kx])
        kh = min(f + 20, n - 1)
        hold = c[kh] / e - 1 - COST - mret(dd[f - 1], dd[kh])
        rows.append({**base, "fill": 1, "lev": lev, "hold": hold, "why": why, "days": kx - f})
r = pd.DataFrame(rows)
r.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "levels_trades.csv.gz"), index=False)

def s(x):
    x = x.dropna()
    if len(x) < 30: return f"n {len(x)}"
    return f"n {len(x):6d}  avg {x.mean()*100:+5.2f}%  med {x.median()*100:+5.2f}%  beat {(x>0).mean()*100:3.0f}%"
def yrs(d, col):
    m = d.groupby("y")[col].mean(); return f"{(m>0).sum()}/{len(m)} yrs +, 2012-18 {d[d.y<=2018][col].mean()*100:+.2f} / 2019-26 {d[d.y>=2019][col].mean()*100:+.2f}"
print("ALL plan days, control (buy next open, hold 20):", s(r.ctrl))
F = r[r.fill == 1]
print("Filled at the zone, HOLD 20  :", s(F.hold), "|", yrs(F, "hold"))
print("Filled at the zone, LEVELS   :", s(F.lev), "|", yrs(F, "lev"))
print("  exits:", F.why.value_counts(normalize=True).round(3).to_dict())
print("  fill rate", round(r[r.plan == 1].fill.mean(), 3), " gapped through fail", int(r.get("gapfail", pd.Series()).fillna(0).sum()))
print("\nBy target distance in ATRs (dT):")
for a, b in [(0, 1), (1, 2), (2, 4), (4, 7), (7, 99)]:
    x = F[(F.dT >= a) & (F.dT < b)]
    print(f"  {a}-{b} ATR  levels: {s(x.lev)}  | hold: {s(x.hold)}  target hit {(x.why=='target').mean()*100:.0f}%")
print("\nBy reward/risk:")
for a, b in [(0, 0.5), (0.5, 1), (1, 1.5), (1.5, 3), (3, 99)]:
    x = F[(F.rr >= a) & (F.rr < b)]
    print(f"  {a}-{b}  levels: {s(x.lev)}  | hold: {s(x.hold)}")
print("\nBy daily volatility (ATR %):")
for a, b in [(0, .02), (.02, .035), (.035, .05), (.05, .07), (.07, 1)]:
    x = F[(F.atrp >= a) & (F.atrp < b)]
    print(f"  {a*100:.1f}-{b*100:.1f}%  levels: {s(x.lev)}  | hold: {s(x.hold)}")
print("\nTrend: above 200-day:", s(F[F.up200 == 1].lev), " below:", s(F[F.up200 == 0].lev))
print("Already in the zone at the close:", s(F[F.inz == 1].lev), " not:", s(F[F.inz == 0].lev))
q = F[(F.dT >= 1) & (F.dT <= 7) & (F.rr >= 1.5) & (F.atrp < .05)]
print("\nFILTERED (target 1-7 ATR, R/R >= 1.5, ATR < 5%): levels", s(q.lev), "|", yrs(q, "lev"), "| hold", s(q.hold))
q2 = q[q.up200 == 1]
print("  + above 200-day:", s(q2.lev), "|", yrs(q2, "lev"), "| hold", s(q2.hold))

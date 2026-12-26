"""Sell to lock in a gain, buy the same share back cheaper: does it leave a holder with more than simply holding?
KSE-100 members 2012-2026. Signal at the close, sold at the next open, limit order k% under the sale price; not filled in N sessions = bought
back at the market. 0.25% a side. Extra = total return kept, after 15% tax, against holding through (dividends counted)."""
import sys; sys.path.insert(0, "research/public_calls")
from base import *
mode = sys.argv[1]
Pd, Td = pd.DataFrame(P), pd.DataFrame(T)
ma = lambda n: Pd.rolling(n, min_periods=int(n * .8)).mean().values
m50, m200 = ma(50), ma(200)
hi250 = Pd.rolling(250, min_periods=200).max().values; pk = Pd.shift(20).rolling(230, min_periods=150).max().values
dl = Pd.diff(); up = dl.clip(lower=0).ewm(alpha=1/14, min_periods=14).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1/14, min_periods=14).mean()
rsi = (100 - 100 / (1 + up / dn)).values
r20, r5, r60 = (Pd / Pd.shift(20) - 1).values, (Pd / Pd.shift(5) - 1).values, (Pd / Pd.shift(60) - 1).values
vol = Pd.pct_change().rolling(60, min_periods=40).std().values
OP, LP = O * F, L * F
M = np.asarray(mem).astype(bool) & (np.nan_to_num(np.asarray(adtv if "adtv" in globals() else np.ones_like(P)*1e9)) >= 5e6)
cwS = pd.Series(CW); mk20 = (cwS / cwS.shift(20) - 1).values[:, None]
SIG = {"any day (control)": np.ones_like(M), "up 10%+ in 20 sessions": r20 >= .10, "up 15%+ in 20 sessions": r20 >= .15, "up 20%+ in 20 sessions": r20 >= .20, "up 30%+ in 20 sessions": r20 >= .30,
       "up 10%+ in 5 sessions": r5 >= .10, "RSI over 70": rsi >= 70, "RSI over 80": rsi >= 80, "15%+ above 50-day average": P / m50 >= 1.15, "25%+ above 50-day average": P / m50 >= 1.25,
       "30%+ above 200-day average": P / m200 >= 1.30, "back at last year's high": (P >= .98 * pk) & (P <= 1.03 * pk), "new 1-year high": P >= hi250, "up 40%+ in 60 sessions": r60 >= .40,
       "big move for this stock (3 sigma, 20 d)": r20 >= 3 * vol * np.sqrt(20) , "market up 10%+ in 20 sessions": np.repeat(mk20 >= .10, nS, 1)}
pu = np.asarray(pup).astype(bool)
def run(sig, k, N, give=None):
    """give: also buy back when it closes this much ABOVE the sale (admit it)."""
    out = []; busy = np.full(nS, -1); a = np.searchsorted(DA, "2012-01-01")
    for i in range(a, nD - N - 3):
        for j in np.where(sig[i] & M[i])[0]:
            if busy[j] > i or not OP[i + 1, j] > 0 or not T[i + 1, j] > 0: continue
            s = i + 1; ps = OP[s, j]; ts = T[s, j] * ps / P[s, j]; lim = ps * (1 - k); pb = None
            for q in range(s + 1, s + 1 + N):
                if not P[q, j] > 0: continue
                if LP[q, j] <= lim: pb = min(OP[q, j] if OP[q, j] > 0 else lim, lim); w = 1; break
                if give and P[q, j] >= ps * (1 + give): pb = P[q, j]; w = 0; break
            else: 
                while q < nD - 1 and not P[q, j] > 0: q += 1
                pb = P[q, j]; w = 0
            busy[j] = i + 20
            if not (pb > 0 and T[q, j] > 0): continue
            tb = T[q, j] * pb / P[q, j]
            out.append((D[i], i, j, .85 * (ts / tb * (1 - .0025) / (1 + .0025) - 1), w, q - s, bool(pu[i, j])))
    return pd.DataFrame(out, columns="d i j x w n good".split())
def line(t):
    if len(t) < 30: return f"n {len(t)}"
    m = t.groupby(t.d.str[:7]).x.mean(); y = t.groupby(t.d.str[:4]).x.mean()
    return f"n {len(t):5d} bought lower {t.w.mean():3.0%} better off {(t.x>0).mean():3.0%} avg {t.x.mean():+5.1%} med {t.x.median():+5.1%} worst tenth {t.x.quantile(.1):+4.0%} t {m.mean()/m.std()*len(m)**.5:+4.1f} | 12-19 {t.x[t.d<'2020'].mean():+5.1%} 20-26 {t.x[t.d>='2020'].mean():+5.1%} yrs+ {(y>0).sum()}/{len(y)}"
def save(name, t): t.to_pickle(f"/tmp/claude-0/s/835112288022/scratchpad/lg_{name}.pkl")
if mode in "ab":
    names = list(SIG)[::2] if mode == "a" else list(SIG)[1::2]
    for nm in names:
        for k, N in ((.05, 20), (.08, 40), (.10, 60)):
            t = run(SIG[nm], k, N); print(f"{nm:42s} -{k:.0%}/{N:2d}d {line(t)}")
            if k == .08: print(f"{'   profit up / not up':42s}          {line(t[t.good])}\n{'':42s}          {line(t[~t.good])}")
if mode == "c":
    down = P < m200
    for nm, s in (("bounce 10%+ in 20 d, still under 200-day", (r20 >= .10) & down), ("bounce to the 50-day from below, under 200-day", down & (P >= m50) & (pd.DataFrame(P < m50).shift(5).fillna(False).values.astype(bool))),
                  ("just closed under its 50-day after +20% in 60 d", (P < m50) & (Pd.shift(1).values >= pd.DataFrame(m50).shift(1).values) & (hi250 / m200 >= 1.2)),
                  ("closed under its 200-day", (P < m200) & (Pd.shift(1).values >= pd.DataFrame(m200).shift(1).values)),
                  ("up 20%+ in 20 d, profit not up", (r20 >= .20) & ~pu), ("last year's high, profit not up", SIG["back at last year's high"] & ~pu), ("last year's high, market up 10%+", SIG["back at last year's high"] & SIG["market up 10%+ in 20 sessions"])):
        for k, N in ((.05, 20), (.08, 40), (.10, 60)): print(f"{nm:50s} -{k:.0%}/{N:2d}d {line(run(s, k, N))}")
if mode == "d":
    for nm in ("up 20%+ in 20 sessions", "back at last year's high", "25%+ above 50-day average"):
        for g in (.03, .05): print(f"{nm:34s} -8%/40d, buy back if {g:.0%} above: {line(run(SIG[nm], .08, 40, g))}")

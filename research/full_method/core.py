"""Full-method study: fundamentals + the teacher's rules + chart, on KSE-100 members, point in time.
Every member is looked at once a week; entry next open, 0.5% a side, dividends in, exit at the open after the exit close."""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "public_calls"))
from base import *
DA = np.array(D); CWv = np.asarray(CW); N = 120
ym = [d[:7] for d in D]
def col(c, lag=1, fill=0):
    x = A.pivot_table(index="m", columns="sym", values=c); x.index = [str(pd.Period(m) + lag) for m in x.index]
    x = x.reindex(sorted(set(ym) | set(x.index))); x = x.ffill(limit=fill) if fill else x
    return x.reindex(ym).reindex(columns=S).values.astype(float)
ROE, LOSS, EP, VOLm = col("roe5", fill=11), col("loss_any", fill=11), col("ep", fill=3), col("vol")
up_, dn_ = d1.clip(lower=0).ewm(alpha=1/14).mean(), (-d1.clip(upper=0)).ewm(alpha=1/14).mean(); RSI = (100 - 100 / (1 + up_ / dn_)).values
MA50 = ma(50); lo60 = AC.rolling(60, min_periods=40).min().values; hi60 = AC.rolling(60, min_periods=40).max().values
macd = AC.ewm(span=12).mean() - AC.ewm(span=26).mean(); MAC = (macd > macd.ewm(span=9).mean()).values
RV = AC.pct_change(fill_method=None).rolling(60, min_periods=40).std().values; SW = RV * np.sqrt(60)
room = hi250 / P - 1; mret = CW / pd.Series(CWv).shift(60).values - 1
since = np.full((nD, nS), 999.); last = np.full(nS, -999)
xd = exd & cons
for i in range(nD): last[xd[i]] = i; since[i] = i - last
CH = {  # name: (group, table)
 "F profit not falling": pup, "F 5-year ROE 15%+": ROE >= 15, "F no loss in the record": LOSS == 0, "F P/E under 8": EP >= .125,
 "S dividend 10x rule (yield 10%+)": v2, "S pays every year": cons, "S 8-35% below last year's peak": (room >= .08) & (room <= .35), "S within 30 sessions after an ex-date": since <= 30, "S dividend raised": b("raised"),
 "T above 200-day": P > MA200, "T above 50-day": P > MA50, "T 20-day above 50-day": MA20 > MA50, "T RSI 45-65": (RSI >= 45) & (RSI <= 65), "T MACD up": MAC, "T sector in the top half": sec > .5, "T calmer than usual stock": SW < np.nanmedian(np.where(mem, SW, np.nan), axis=1)[:, None], "T near support (within 8% of 60-day low)": P / lo60 - 1 <= .08,
 "M KSE-100 above its 200-day": np.repeat(UP[:, None], nS, 1)}
i0 = int(np.searchsorted(DA, "2012-01-01"))
I, J = [], []
for i in range(i0, nD - 2, 5):
    for j in np.where(mem[i])[0]:
        if O[i+1, j] > 0 and C[i+1, j] > 0 and not (H[i+1, j] == L[i+1, j] and P[i+1, j] > P[i, j] * 1.04): I.append(i); J.append(j)
I, J = np.array(I), np.array(J); E0 = I + 1; PE = O[E0, J] * F[E0, J]
pad = lambda M: np.vstack([M, np.full((N + 2, nS), np.nan)])
OP = np.where(O > 0, O * F, P); K = E0[:, None] + np.arange(N + 1)
R_ = (pad(P)[K, J[:, None]] / PE[:, None] - 1).astype("f4"); OX = (pad(OP)[K, J[:, None]] / PE[:, None]).astype("f4")
DV = (pad(T / P)[K, J[:, None]] / (T / P)[E0, J][:, None]).astype("f4"); IX = (np.r_[CWv, np.full(N + 2, np.nan)][K] / CWv[E0][:, None]).astype("f4")
X = pd.DataFrame({k: v[I, J] for k, v in CH.items()}); META = pd.DataFrame({"d": DA[I], "s": S.values[J], "i": I, "j": J})
def out(tg, st, hold=N, idx=None):
    """first close at or beyond the target / stop, sold at the next open; unfinished calls dropped"""
    idx = np.arange(len(I)) if idx is None else idx; r = R_[idx][:, :hold]; tg = np.broadcast_to(np.asarray(tg, float), len(idx)); st = np.broadcast_to(np.asarray(st, float), len(idx))
    a = r >= tg[:, None]; z = r <= -st[:, None]; fa = np.where(a.any(1), a.argmax(1), 999); fz = np.where(z.any(1), z.argmax(1), 999)
    k = np.minimum(np.minimum(fa, fz), hold - 1); why = np.where(fa < fz, "target", np.where(fz < fa, "stop", "time")); q = k + 1; n = np.arange(len(idx))
    ret = OX[idx][n, q] * DV[idx][n, q] * .995 / 1.005 - 1; ix = IX[idx][n, q] - 1
    t = META.iloc[idx].assign(r=ret, cw=ix, k=q, why=why).dropna(subset=["r"]); return t[t.i + 1 + hold < nD]
def dedupe(t):
    """one running call per stock"""
    keep, busy = [], {}
    for n, i, j, k in zip(t.index, t.i, t.j, t.k):
        if busy.get(j, -1) < i: keep.append(n); busy[j] = i + k
    return t.loc[keep]
def line(t):
    if len(t) < 15: return f"n {len(t)}"
    e = t.r - t.cw; m = e.groupby(t.d.str[:7]).mean(); return f"n {len(t):5d} won {(t.r>0).mean():.0%} hit {(t.why=='target').mean():.0%} avg {t.r.mean():+5.1%} vs KSE {e.mean():+5.1%} (t {m.mean()/m.std()*len(m)**.5:+.1f}) worst10 {t.r.quantile(.1):+.0%} days {t.k.median():.0f}"
split = lambda t: (t[t.d < "2020"], t[t.d >= "2020"])

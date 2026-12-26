"""Ways people trade cycles on PSX, each run as money: up to 10 equal slots, KSE-100 members trading Rs 5m+ a day, signal on the close, traded at the next
open, 0.5% a side, idle cash at the policy rate less 20% tax, dividends in (15% tax), 15% CGT on each closed gain. Holding = KSE-100 (one 15% CGT at the end)."""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "public_calls")); sys.path.insert(0, ".")
from base import *
from pipeline.pf.data import POLICY
rate = pd.Series({str(k)[:10]: v for k, v in POLICY.items()}).sort_index() if hasattr(POLICY, "items") else pd.Series({str(k)[:10]: v for k, v in POLICY}).sort_index()
RT = np.array([rate[:d].iloc[-1] for d in D]); chg = rate.diff().replace(0, np.nan).dropna(); DIR = np.array([np.sign(chg[:d].iloc[-1]) if len(chg[:d]) else 0 for d in D])
PF = P.copy() if isinstance(P, np.ndarray) else P.values; PD_ = pd.DataFrame(PF); lo = PD_.rolling(250, min_periods=200).min().values; hi = PD_.rolling(250, min_periods=200).max().values; m200 = PD_.rolling(200, min_periods=150).mean().values
liq = Mx["adtv"].values >= 5e6; U = mem & liq; sect = np.array([str(x).upper() for x in Mx["sector"].reindex(S)])
cyc = np.array([any(w in x for w in ("CEMENT", "ENGINEERING", "AUTOMOBILE", "REFINERY", "CHEMICAL", "GLASS", "CABLE")) for x in sect]); cem = np.array([("CEMENT" in x) or ("AUTOMOBILE A" in x) for x in sect])
pos = (PF - lo) / (hi - lo); up1 = PF > np.vstack([PF[:20], PF[:-20]]); OP = np.where(O > 0, O * F, np.nan); TR = T / PF
kma = pd.Series(CW).rolling(200, min_periods=150).mean().values; pf_ = pup if pup.shape == mem.shape else np.ones_like(mem)
def port(buy, sell, rank, a="2012-01-01", z=None, n=10, tax=True, hold=9999):
    i0 = int(np.searchsorted(DA, a)); i1 = nD - 1 if z is None else int(np.searchsorted(DA, z)) - 1; cash = 1.0; H = {}; nav = []; tr = []
    for i in range(i0, i1):
        cash *= 1 + RT[i] / 100 * .8 / 248; v = cash + sum(q * PF[i, j] for j, (q, c, e) in H.items()) if H else cash; nav.append(v)
        for j in list(H):
            q, c, e = H[j]
            if TR[i, j] > TR[i - 1, j] * 1.0005 and i - 1 >= e: cash += q * PF[i, j] * (TR[i, j] / TR[i - 1, j] - 1) * .85
            if not OP[i + 1, j] > 0: continue
            if sell[i, j] or i - e >= hold:
                g = q * OP[i + 1, j] * .995; t_ = .15 * max(g - c, 0) if tax else 0; cash += g - t_; tr.append((g / c - 1, i - e)); del H[j]
        f = n - len(H)
        if f > 0 and cash > .01 * v:
            k = [j for j in np.where(buy[i])[0] if j not in H and OP[i + 1, j] > 0]; k = sorted(k, key=lambda j: -rank[i, j])[:f]
            for j in k:
                amt = min(v / n, cash)
                if amt < .02 * v: break
                H[j] = (amt * .995 / OP[i + 1, j], amt, i + 1); cash -= amt
    nav = np.array(nav); yrs = len(nav) / 248; r = np.array([x for x, _ in tr]) if tr else np.array([0.0])
    return nav[-1] ** (1 / yrs) - 1, (nav / np.maximum.accumulate(nav) - 1).min(), len(tr), (r > 0).mean(), np.median([d for _, d in tr]) if tr else 0
def hold_k(a, z=None):
    i0 = int(np.searchsorted(DA, a)); i1 = nD - 1 if z is None else int(np.searchsorted(DA, z)) - 1; s = CW[i0:i1]; m = 1 + (s[-1] / s[0] - 1) * .85; return m ** (248 / len(s)) - 1, (s / np.maximum.accumulate(s) - 1).min()
W = lambda c: np.repeat(np.asarray(c)[:, None], nS, 1); z0 = np.nan_to_num
fall = z0(-PF / hi, nan=-9); mom = z0(PF / np.vstack([np.full((120, nS), np.nan), PF[:-120]]), nan=0); cheap = z0(Mx["y"].reindex(columns=S).values)
R = {"1 range: buy near 1-yr low, sell near 1-yr high": (U & (pos <= .10), pos >= .90, -z0(pos, nan=9)),
 "2 the same, only if profit is not falling": (U & (pos <= .15) & pf_, pos >= .90, -z0(pos, nan=9)),
 "3 the same, and wait for a 20-day turn up": (U & (pos <= .25) & pf_ & up1, pos >= .90, -z0(pos, nan=9)),
 "4 trend: buy above 200-day, sell below": (U & (PF > m200 * 1.02), PF < m200 * .98, mom),
 "5 rate cycle: cement and autos while SBP cuts": (U & cem & W(DIR < 0), W(DIR > 0), mom),
 "6 all cyclical sectors while SBP cuts": (U & cyc & W(DIR < 0), W(DIR > 0), mom),
 "7 cyclicals when rates rise, sold when cut (reverse)": (U & cyc & W(DIR > 0), W(DIR < 0), mom),
 "8 value cycle: 10% yield + profit ok, sell at 8%": (U & v2 & pf_, cheap < .08, cheap),
 "9 the same + above 200-day when bought": (U & v2 & pf_ & (PF > m200), cheap < .08, cheap)}
print("after tax and costs".ljust(56), "2012-26".ljust(42), "2012-19", "   2020-26")
h = [hold_k(*x) for x in (("2012-01-01",), ("2012-01-01", "2020-01-01"), ("2020-01-01",))]; print("HOLD the KSE-100".ljust(56), f"{h[0][0]:+.1%} worst {h[0][1]:.0%}".ljust(42), f"{h[1][0]:+.1%}   {h[2][0]:+.1%}")
for n, (b, s, r) in R.items():
    b = np.asarray(b, bool); s = np.asarray(s, bool); x = port(b, s, r); y = port(b, s, r, z="2020-01-01"); w = port(b, s, r, a="2020-01-01")
    print(n.ljust(56), f"{x[0]:+.1%} worst {x[1]:.0%} | {x[2]} trades, won {x[3]:.0%}, {x[4]:.0f} days".ljust(42), f"{y[0]:+.1%}   {w[0]:+.1%}", flush=True)
print("\nKSE-100 itself: buy after a fall, sell at a new high (cash at the policy rate in between)")
hh = np.maximum.accumulate(CW)
for d in (.10, .20, .30):
    i0 = int(np.searchsorted(DA, "2012-01-01")); v = 1.0; on = False; t = 0; inn = 0
    for i in range(i0, nD - 2):
        v *= (CW[i + 1] / CW[i]) if on else 1 + RT[i] / 100 * .8 / 248; inn += on
        if not on and CW[i + 1] / hh[i + 1] - 1 <= -d: on = True; v *= .995; t += 1
        elif on and CW[i + 1] >= hh[i + 1]: on = False; v *= .995
    print(f"  bought {d:.0%} below the high: {v ** (248 / (nD - 2 - i0)) - 1:+.1%} a year before tax, {t} buys, invested {inn / (nD - 2 - i0):.0%} of the time")
print("  always held:", f"{(CW[-1] / CW[i0]) ** (248 / (nD - 1 - i0)) - 1:+.1%} before tax")

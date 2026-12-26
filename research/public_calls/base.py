"""Every call judged on its own (no slots), the way a community would follow it. Shared by the scripts in this folder.
A stock is not called again while its call is running. Entry = next open, 0.5% a side, dividends in, sold at the open after the exit close."""
import sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "swing_finder"))
from engine import *
DA = np.array(D); BASE = SET["D4 value + above own 200-day"]
cumT = T; EW = (1 + Mx["ew"].fillna(0)).cumprod().values; CW = lev.values
def calls(sig, hold=120, stop=.15, tgt=.15, a="2012-01-01", z="2026-12-15", side=.005, entry="open", trail=0):
    """entry: open (next open) | high (worst price of that day) | close (that close) | d2 / d5 (close 2 / 5 sessions later)"""
    i0, i1 = np.searchsorted(DA, a), min(np.searchsorted(DA, z, side="right"), nD); out = []; busy = np.full(nS, -1)
    late = {"open": 0, "high": 0, "close": 0, "d2": 1, "d5": 4}[entry]
    for i in range(i0, i1 - 1):
        for j in np.where(sig[i])[0]:
            if busy[j] >= i: continue
            e = i + 1 + late
            if e >= nD or not (O[i + 1, j] > 0 and C[i + 1, j] > 0) or not C[e, j] > 0: continue
            if H[i + 1, j] == L[i + 1, j] and P[i + 1, j] > P[i, j] * 1.04: continue
            raw = O[e, j] if entry == "open" else H[e, j] if entry == "high" else C[e, j]
            pe = raw * F[e, j]; hi = pe; x = None
            for k in range(e, min(e + hold, nD)):
                if not P[k, j] > 0: continue
                hi = max(hi, P[k, j]); r = P[k, j] / pe - 1
                w = "target" if tgt and r >= tgt else "stop" if stop and r <= -stop else "trail" if trail and P[k, j] <= hi * (1 - trail) else "time" if k - e + 1 >= hold else None
                if w: x = (k, w); break
            if x is None: busy[j] = nD; k = nD - 1; w = "open"; px = P[k, j]; q = k
            else:
                k, w = x; q = k + 1
                while q < nD and not O[q, j] > 0: q += 1
                if q >= nD: q = nD - 1; px = P[q, j]
                else: px = O[q, j] * F[q, j]
                busy[j] = q
            dv = (T[q, j] / T[e, j]) / (P[q, j] / P[e, j]) if T[e, j] > 0 and P[q, j] > 0 else 1.0
            ret = px / pe * dv * (1 - side) / (1 + side) - 1
            seg = P[e:q + 1, j] / pe - 1
            out.append((D[i], S[j], ret, EW[q] / EW[e] - 1, CW[q] / CW[e] - 1, q - e, w, np.nanmin(seg), np.nanmax(seg), i, j))
    return pd.DataFrame(out, columns="d s r ew cw k why low high i j".split())
def desc(t, ref="cw"):
    t = t[t.why != "open"]
    if len(t) < 5: return f"n {len(t)}"
    w = t.r > 0; m = (t.r - t[ref]).groupby(t.d.str[:7]).mean()
    return f"n {len(t):4d} won {w.mean():3.0%} avg {t.r.mean():+5.1%} med {t.r.median():+5.1%} | wins {t.r[w].mean():+4.0%} losses {t.r[~w].mean():+4.0%} | lost 10%+ {(t.r<-.10).mean():3.0%} | vs KSE-100 {(t.r-t.cw).mean():+5.1%} (t {m.mean()/m.std()*len(m)**.5:+.1f}) vs avg stock {(t.r-t.ew).mean():+5.1%} | days {t.k.median():3.0f}"
P5, P10 = "2021-12-15", "2016-12-15"

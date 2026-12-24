"""Same stocks, same entries, different handling: does a tight stop and a target ruin a good call? Calls = income rule with profit not
falling (KSE-100, 2012-2026), bought at the next open, 1% round trip, dividends included. Run: python research/why_calls_fail/same_stocks.py"""
import contextlib, io, sys, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
with contextlib.redirect_stdout(io.StringIO()):
    _f = __file__; exec(open(ROOT / "research/why_calls_fail/rules.py").read().split('print("1. WHAT MOVED')[0])
def run(mk, stop, tgt, hold):
    out = []
    for i, j, m in zip(i_[mk], j_[mk], A.m[mk]):
        if i + hold >= n: continue
        o = ov[i + 1, j]; c0 = cv[i + 1, j]
        if not (o > 0 and c0 > 0): continue
        p = pvv[i + 1:i + hold + 1, j] / o; x = hold - 1; how = "time"
        if stop or tgt:
            hit = np.where((p <= 1 - stop if stop else False) | (p >= 1 + tgt if tgt else False))[0]
            if len(hit): x = hit[0]; how = "stop" if stop and p[x] <= 1 - stop else "target"
        r = tv[i + 1 + x, j] / (tv[i + 1, j] * o / c0) - 1 - .01; out.append((m, r, x + 1, how))
    return pd.DataFrame(out, columns=["m", "r", "d", "how"])
A["v2"] = A.v2.astype(bool); good = (A.v2 & (A.eg >= 0) & (A.m >= "2012")).values; anyi = (A.v2 & (A.m >= "2012")).values
for nm, mk in (("income rule", anyi), ("income rule, profit not falling", good)):
    print(nm, int(mk.sum()), "calls")
    for lab, s, t, k in (("stop 7%, target 10%, 40 sessions (channel style)", .07, .10, 40), ("stop 7%, target 15%, 60 sessions", .07, .15, 60), ("stop 7% only, 126 sessions", .07, None, 126), ("stop 20% only, 252 sessions", .20, None, 252), ("hold 60 sessions", None, None, 60), ("hold 126 sessions", None, None, 126), ("hold 252 sessions", None, None, 252)):
        q = run(mk, s, t, k); lose, win = q[q.r <= 0].r.mean(), q[q.r > 0].r.mean()
        print(f"   {lab:50s} made money {(q.r > 0).mean():.0%} avg {q.r.mean():+.1%} (win {win:+.0%}, loss {lose:+.0%}) stopped {(q.how == 'stop').mean():.0%}, days {q.d.mean():.0f}, Rs 1 lac a call = Rs {q.r.mean() * 1e5:,.0f}")

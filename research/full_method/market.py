"""Step 5: the weak years. Does the market or the pace of falling explain them? Final version, exit -20%."""
from core import *
src = open(Path(__file__).with_name("stress.py")).read(); exec(src[src.index("g = {"):src.index("part = sys.argv")])
t = run(ix, .20); up = X["M KSE-100 above its 200-day"].values; lv = pd.Series(CWv); up50 = (lv > lv.rolling(50).mean()).values; m20 = (lv / lv.shift(20) - 1).values
two("KSE above its 200-day at the call", t[up[t.index]]); two("KSE below", t[~up[t.index]]); two("KSE above its 50-day", t[up50[t.i]]); two("KSE below its 50-day", t[~up50[t.i]]); two("KSE fell 5%+ in 20 sessions", t[m20[t.i] <= -.05])
for y_ in ("2022", "2026"): x = t[t.d.str[:4] == y_]; print(y_, x.why.value_counts().to_dict(), f"KSE same days {x.cw.mean():+.1%}", x.sort_values("d")[["d", "s", "r", "why"]].round(2).values.tolist())
b_ = [s for s in ("POL", "APL", "BAFL")]; print({s: f"{len(x)} calls {(x.r>0).mean():.0%} {x.r.mean():+.1%}" for s, x in t[t.s.isin(b_)].groupby("s")})

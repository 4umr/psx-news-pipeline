"""Step 4: the exit line with the average holding, for the final version (all three families, exit after a close 20% down)."""
from core import *
import re
src = open(Path(__file__).with_name("stress.py")).read(); exec(src[src.index("g = {"):src.index("part = sys.argv")])
t = run(ix, .20); two("FINAL: exit -20%", t); two("live rule", run(np.where(BASE[I, J])[0], .15, 120, .15))
print("ends", t.why.value_counts(normalize=True).round(2).to_dict(), {k: round(x.r.mean(), 3) for k, x in t.groupby("why")}); h_ = t[t.why == "target"]
print("reached by session:", {n: round((h_.k <= n).sum() / len(t), 2) for n in (10, 21, 42, 63, 84, 120)}, "calls a year", round(len(t) / 15, 1), "2020-26", round((t.d >= "2020").sum() / 7, 1))
w = (t.sort_values("d").r > 0).values; run_, best = 0, 0
for v in w: run_ = 0 if v else run_ + 1; best = max(best, run_)
print("longest losing run", best, "| win avg", round(t.r[t.r > 0].mean(), 3), "loss avg", round(t.r[t.r <= 0].mean(), 3), "| months without a call", round(1 - t.d.str[:7].nunique() / len(set(x[:7] for x in D if x >= "2012")), 2))
rg = np.random.default_rng(7); by = {}; [by.setdefault(i, []).append(n) for n, i in enumerate(I)]
z = [(lambda q: ((q.r > 0).mean(), q.r.mean(), (q.r - q.cw).mean()))(out(near[t.index], .20, 120, np.array([rg.choice(by[i]) for i in t.i]))) for _ in range(40)]; print("random, same days / targets / exit: won, avg, over KSE", np.mean(z, 0).round(3)); e = t.r - t.cw; print("ours over KSE", round(e.mean(), 4))
print("by year", {a: f"{len(x)} {(x.r>0).mean():.0%} {x.r.mean():+.1%}" for a, x in t.groupby(t.d.str[:4])})

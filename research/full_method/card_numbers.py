"""The figures printed on the cards: live picks, sold just under the nearest old high (6-15% away), out 20% down, last 10 years."""
import sys; sys.path.insert(0, "research/full_method"); from final import *
for nm, sig in (("ALL CALLS", BASE), ("GRADE A", BASE & FULL)):
    t, ms, o, nv = public(sig, NEAR, .20); u = t[t.d >= P10]; h = u[u.why == "target"]; m = b_ = 0
    for x in u.sort_values("d").r <= 0: b_ = b_ + 1 if x else 0; m = max(m, b_)
    print(nm, "10y", say(u), "\n  time to target", h.k.quantile([.25, .5, .75]).tolist(), "reached", {n: f"{(h.k<=n).sum()/len(u):.0%}" for n in (21, 42, 63, 84, 120)}, "losers in a row", m, "| buyer pays 2% more:", say(public(sig, NEAR, .20, pay=.02)[0].query("d >= @P10")))
    print("  by year", {q: f"{len(g_)} {(g_.r>0).mean():.0%} {g_.r.mean():+.1%}" for q, g_ in t.groupby(t.d.str[:4])}, "| months without a call", round(1 - u.d.str[:7].nunique() / 120, 2), "| target size", np.nanpercentile(NEAR[sig], [10, 50, 90]).round(3))
rg = np.random.default_rng(3); up2 = mem & (P > MA200); r_ = []
for _ in range(12):
    q = up2 & (rg.random(up2.shape) < BASE.sum() / up2.sum()); t = public(q, NEAR, .20)[0]; t = t[t.d >= P10]; r_.append(((t.r > 0).mean(), t.r.mean()))
print("random members above their 200-day, same exits, 12 tries:", np.mean(r_, 0).round(3), "best", np.max(r_, 0).round(3))

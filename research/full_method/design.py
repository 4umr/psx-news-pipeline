"""Step 2: choose gates and exits on 2012-19 only, then read 2020-26. One running call per stock."""
from core import *
from itertools import product
g = {p: X[[c for c in CH if c[0] == p]].sum(axis=1).values for p in "FST"}; g["T"] = g["T"] + 0
V = X["S dividend 10x rule (yield 10%+)"].values; PR = X["F profit not falling"].values; T2 = X["T above 200-day"].values; YL = y[I, J]
r60, r250 = (hi60 / P - 1)[I, J], room[I, J]
near = np.where(r60 >= .06, r60, np.where(r250 >= .06, r250, .10)); near = np.clip(near, .06, .15) - .005     # just under the nearest old high that is 6%+ away; none = 10%
sw = np.clip(np.nan_to_num(SW[I, J], nan=.14), .08, .20); sup = np.clip(1 - .98 * lo60[I, J] / P[I, J], .06, .15)
TG = {"+8%": .08, "+10%": .10, "+12%": .12, "+15%": .15, "nearest old high": near, "own swing": sw}
ST = {"-8%": .08, "-10%": .10, "-15%": .15, "under support": sup, "own swing": sw, "none": 9.}
GATE = {}
for v, f_, s_, c_ in product(("yield 10%+", "yield 8%+", "any"), (2, 3, 4), (1, 2, 3), (0, 4, 5)):
    q = (V if v == "yield 10%+" else YL >= .08 if v == "yield 8%+" else np.ones(len(I), bool)) & (g["F"] >= f_) & (g["S"] >= s_) & (g["T"] >= c_) & PR
    GATE[f"{v}, profit not falling, fund {f_}+/4 sir {s_}+/5 chart {c_}+/8"] = np.where(q)[0]
rows = []
for (gn, ix), (tn, tg), (sn, st), h_ in product(GATE.items(), TG.items(), ST.items(), (60, 120)):
    t = dedupe(out(tg if np.isscalar(tg) else tg[ix], st if np.isscalar(st) else st[ix], h_, ix)); a, z = split(t)
    if len(a) < 60 or len(z) < 40: continue
    e = a.r - a.cw; m = e.groupby(a.d.str[:7]).mean(); e2 = z.r - z.cw
    rows.append(dict(gate=gn, tgt=tn, stop=sn, hold=h_, n1=len(a), win1=(a.r > 0).mean(), avg1=a.r.mean(), ex1=e.mean(), t1=m.mean() / m.std() * len(m) ** .5, w101=a.r.quantile(.1), pd1=a.r.sum() / a.k.sum() * 21,
                     n2=len(z), win2=(z.r > 0).mean(), hit2=(z.why == "target").mean(), avg2=z.r.mean(), ex2=e2.mean(), w102=z.r.quantile(.1), days2=z.k.median(), pd2=z.r.sum() / z.k.sum() * 21))
Rz = pd.DataFrame(rows); Rz.to_csv(Path(__file__).with_name("design.csv"), index=False, float_format="%.4f"); pd.set_option("display.width", 260, "display.max_colwidth", 80)
print("versions", len(Rz)); fmt = lambda q: q.round(3).to_string(index=False)
print("\nBEST 15 ON 2012-19 (t of return over the KSE-100), read on 2020-26\n" + fmt(Rz.sort_values("t1", ascending=False).head(15)))
print("\nBEST 10 BY WIN RATE 2012-19 (average 4%+)\n" + fmt(Rz[Rz.avg1 >= .04].sort_values("win1", ascending=False).head(10)))
print("\nMIDDLE OF ALL VERSIONS by exit part (2012-19 / 2020-26)")
for c in ("tgt", "stop", "hold"): print(Rz.groupby(c)[["win1", "avg1", "ex1", "pd1", "w101", "win2", "avg2", "ex2", "pd2", "w102", "days2"]].median().round(3).to_string())
print("\nby gate"); G_ = Rz.groupby("gate")[["n1", "win1", "avg1", "ex1", "n2", "win2", "avg2", "ex2"]].median(); print(G_.sort_values("ex1", ascending=False).head(20).round(3).to_string())
print("rank link 2012-19 -> 2020-26: win", round(Rz.win1.corr(Rz.win2, "spearman"), 2), "excess", round(Rz.ex1.corr(Rz.ex2, "spearman"), 2))

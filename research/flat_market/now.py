import pickle, sys, warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
A = pickle.load(open("data/model2_v2.pkl", "rb"))["A"]; sys.path.insert(0, "."); from datetime import datetime; from pipeline.pf.data import index_series; k = index_series(datetime(2026, 12, 26)); k.index = pd.to_datetime(k.index); print(sorted(A.m.unique())[-3:])
LM = A.dropna(subset=["ep"]).groupby("m").size().pipe(lambda s: s[s > 60]).index.max()
for m in ("2014-12", "2017-05", "2019-08", "2021-06", "2023-06", "2025-12", LM):
    q = A[A.m == m]; e = q.ep[q.ep > 0]; print(m, "KSE", round(k[:m].iloc[-1]), "members' middle P/E", round(1 / q.ep.median(), 1) if q.ep.median() > 0 else None, "| P/E under 6:", f"{(q.ep>=1/6).mean():.0%}", "| middle yield", f"{q.dy.median():.1%}", "| yield 6%+:", f"{(q.dy>=.06).mean():.0%}", "| profit growing", f"{(q.eg>0).sum()/q.eg.notna().sum():.0%}")
q = A[A.m == LM].copy(); q["ok"] = (q.dy >= .10) & (q.eg >= 0) & (q.roe5 >= 15); q["b"] = (q.dy >= .06) & (q.eg >= 0) & (q.roe5 >= 15) & (q.ep >= 1/12)
c = ["sym", "sector", "dy", "ep", "eg", "roe5", "above200", "vol", "loss_any"]; q["pe"] = 1 / q.ep
print(q[q.ok | q.b].assign(core=q.ok).sort_values(["core", "dy"], ascending=False)[["core", "sym", "sector", "dy", "pe", "eg", "roe5", "above200"]].round(3).to_string())
# full five-year picture: how long until a new high after the 2008 and 2017 peaks
for p in ("2008-04-18", "2017-05-24"): x = k[p:]; n = x[x > x.iloc[0]]; print(p, "new high", n.index[1].date() if len(n) > 1 else None)
# drawdowns 10%+ while above the prior-year level etc: after a fall of 10-20% from a record that lasted 11 months
r = k / k.cummax() - 1; mx = k.cummax(); age = pd.Series([(d - k[:d].idxmax()).days for d in k.resample('ME').last().index], k.resample('ME').last().index); mm = k.resample('ME').last(); f = mm.shift(-12) / mm - 1; s = (age > 300) & (age < 370); print(pd.DataFrame({"age": age[s], "below": (mm / mm.cummax() - 1)[s].round(2), "next12": f[s].round(2)}).to_string())
